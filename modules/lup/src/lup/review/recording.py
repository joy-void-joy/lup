"""`Recorder`: each call that changed an agent's worktree, kept as it left it, by the part in their session's own room.

The room is where the worktree is, and the wall already: the machine never
reads a worktree a room writes, so whatever reads an agent's writes later reads
what this part kept, git's objects in the repository's store, each checked
against its id, and a record in lup's store.

At the session's start, the worktree is kept as the agent finds it, so what was
there before isn't counted as theirs; then after every call, whichever
conversation of the session made it, the worktree is snapshotted as `git add
--all` would commit it, through an index of its own (`Worktree.staged`), and
where that differs from the last version kept, the call is kept as a version of
the session's `Writes`, with each file it changed. A command's writes are seen
as a file tool's are, since nothing reads what a call was given. Calls running
side by side are told apart only by which finished first: one finishing while
another still writes may be kept with some of the other's files.

Snapshotting costs what `git add --all` does with its index's stat cache, a few
milliseconds on a worktree of a few hundred files, so it runs at every call
rather than guessing which calls write. Scratch, by its path's role, is left out
of what a call changed. The blobs and trees are loose objects nothing names,
which `git gc` prunes once they're older than its expiry, two weeks by default:
a version older than that may be gone from git, its record still saying what
changed.
"""

import asyncio
from pathlib import Path

import lup
from lup.core.doors.door import RefusedError
from lup.core.doors.events import CallFinished, SessionStarted
from lup.core.doors.parties import Agent
from lup.core.doors.parts import Declared, Part, Program
from lup.core.programs.git import Git, Worktree
from lup.core.roles import Roles
from lup.core.store import door as store
from lup.review.records import FileWrite, Writes
lazy from lup.review.module import Review


class Recorder(Part):
    """Each call that changed the session's worktree, kept as it left it, in the session's own room."""

    module: Review
    declared: Declared
    """The project's every module, for the roles they declare: those the review
    hides, scratch, are left out of what a call changed."""
    git: Program = Program(
        name="git",
        optional=True,
        why="snapshots the worktree after each call, as `git add --all` would commit it",
        install="https://git-scm.com",
    )
    worktree: Path | None = None
    """The worktree the session runs in, as its start says; until then, the
    one the room's program started in."""
    kept: dict[str, Writes] = {}
    """The last version kept of each worktree's writes, by its root."""
    told: list[str] = []
    """Each failure said already, so each is said once (`DESIGN.md`, *Said
    once*)."""
    lock: asyncio.Lock = asyncio.Lock()
    """Held while a snapshot is taken and kept, so calls finishing together
    are kept one after another, each against the one before."""

    @lup.on(SessionStarted)
    async def found(self, started: SessionStarted) -> str | None:
        """Keep the worktree as the agent finds it, so what was there before them isn't counted as theirs; where it can't be kept, say why, for the agent to pass on."""
        self.worktree = started.worktree
        return await self.snapshot(started.agent, call=None, tool=None)

    @lup.on(CallFinished)
    async def recorded(self, finished: CallFinished) -> str | None:
        """Keep the call where it changed the worktree, with each file it changed; where it can't be kept, say why, for the agent to pass on."""
        return await self.snapshot(
            finished.agent, call=finished.call, tool=finished.tool
        )

    async def located(self) -> Worktree | None:
        """Return the session's worktree, as git finds it; none where it's in none."""
        return await Git.located(self.worktree or Path.cwd(), through=self.git)

    async def last(self, agent: Agent, root: Path) -> Writes | None:
        """Return the last version kept of the session's writes in the worktree at `root`, as the store holds it where this part hasn't kept one since it started."""
        known = self.kept.get(str(root))
        if known is not None:
            return known
        return next(
            (
                each
                for each in await store.nodes(Writes)
                if each.session == agent.session and each.worktree == str(root)
            ),
            None,
        )

    async def snapshot(
        self, agent: Agent, *, call: str | None, tool: str | None
    ) -> str | None:
        """Snapshot the session's worktree, and keep it as a version of its writes where it changed since the last, by `agent`'s `call`, or as the agent found it where `call` is none; say why where git or the store refuses it.

        A refusal is said rather than raised, once for each: raised at a call's
        end, it would stand for the call's refusal, and what the other parts
        hearing it said would go unsaid.
        """
        try:
            await self.kept_now(agent, call=call, tool=tool)
        except RefusedError as unkept:
            said = f"lup couldn't keep what this call changed for the operator's review: {unkept}"
            if said in self.told:
                return None
            self.told = [*self.told, said]
            return said
        return None

    async def kept_now(
        self, agent: Agent, *, call: str | None, tool: str | None
    ) -> None:
        """Snapshot the session's worktree, and keep it as a version of its writes where it changed since the last (`snapshot`)."""
        async with self.lock:
            worktree = await self.located()
            if worktree is None:
                return
            tree = await worktree.staged()
            last = await self.last(agent, worktree.root)
            if last is not None and last.tree == tree:
                return
            # With nothing kept before, what's there isn't the call's: it's the
            # worktree as the session is first seen, as a part started again
            # mid-session first sees it.
            found = last is None or call is None
            changed = (
                [] if last is None else await self.changed(worktree, last.tree, tree)
            )
            if not found and not changed:
                return
            version = Writes(
                key=0 if last is None else last.key,
                session=agent.session,
                agent=None if found else agent.id,
                worktree=str(worktree.root),
                branch=await worktree.branch(),
                head=await worktree.head(),
                tree=tree,
                call=None if found else call,
                tool=None if found else tool,
                changed=changed,
            )
            self.kept[str(worktree.root)] = await store.kept(version, by=agent)

    async def changed(
        self, worktree: Worktree, before: str, after: str
    ) -> list[FileWrite]:
        """Return each file that differs between the trees `before` and `after`, in path order, scratch left out."""
        kept = Git.pinned(worktree.common, through=self.git)
        then = {str(each.path): each.object for each in await kept.files(before)}
        now = {str(each.path): each.object for each in await kept.files(after)}
        roles = Roles.declared(self.declared)
        return [
            FileWrite(path=path, before=then.get(path), after=now.get(path))
            for path in sorted(then.keys() | now.keys())
            if then.get(path) != now.get(path)
            and roles.of(path) not in self.module.hidden.given()
        ]
