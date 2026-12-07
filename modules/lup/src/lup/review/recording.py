"""`Recorder`: each call that changed an agent's worktree, snapshotted as it left it by the part in their session's own room, and handed to the project's own part to keep.

The room is where the worktree is, and the wall already: the machine never
reads a worktree a room writes, so whatever reads an agent's writes later reads
what was kept, git's objects in the repository's store, each checked against
its id, and a record in lup's store. The room's code is the agent's own, which
the store keeps nothing from (`lup.store`), so this part hands each version to
`Keeper`, the project's own part, which keeps it as the session's whose room
calls, as lup vouches for it.

At the session's start, the worktree is snapshotted as the agent finds it, so
what was there before isn't counted as theirs; then after every call, whichever
conversation of the session made it, the worktree is snapshotted as `git add
--all` would commit it, through an index of its own (`Worktree.staged`), and
where that differs from the last version kept, the call is handed over as a
version of the session's `Writes`, with each file it changed. A command's
writes are seen as a file tool's are, since nothing reads what a call was
given. Calls running side by side are told apart only by which finished first:
one finishing while another still writes may be kept with some of the other's
files.

Snapshotting costs what `git add --all` does with its index's stat cache, a few
milliseconds on a worktree of a few hundred files, so it runs at every call
rather than guessing which calls write; only a call that changed the worktree
crosses to the project's part. Scratch, by its path's role, is left out of what
a call changed. The blobs and trees are loose objects nothing names, which `git
gc` prunes once they're older than its expiry, two weeks by default: a version
older than that may be gone from git, its record still saying what changed.

Nothing this part can't do is said to the agent, at a call's end or later:
it's lup's failure, not theirs, and the operator is told of it instead
(`Keeper.tell`).
"""

import asyncio
from pathlib import Path

import lup
from lup.core.doors.door import RefusedError
from lup.core.doors.events import CallFinished, SessionStarted
from lup.core.doors.parties import Agent
from lup.core.doors.parts import Declared, Part, Program
from lup.core.programs.git import Git, GitError, Worktree
from lup.core.roles import Roles
from lup.review import Snapshot, Unkept, WritesIn
from lup.review.keeping import Keeper
from lup.review.records import FileWrite, Writes
lazy from lup.review.module import Review


class Recorder(Part, calls=[Keeper]):
    """Each call that changed the session's worktree, snapshotted in the session's own room, and handed to the project's part keeping it."""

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
    lock: asyncio.Lock = asyncio.Lock()
    """Held while a snapshot is taken and kept, so calls finishing together
    are kept one after another, each against the one before."""

    @lup.on(SessionStarted)
    async def found(self, started: SessionStarted) -> None:
        """Keep the worktree as the agent finds it, so what was there before them isn't counted as theirs."""
        self.worktree = started.worktree
        await self.snapshot(started.agent, call=None, tool=None)

    @lup.on(CallFinished)
    async def recorded(self, finished: CallFinished) -> None:
        """Keep the call where it changed the worktree, with each file it changed."""
        await self.snapshot(finished.agent, call=finished.call, tool=finished.tool)

    async def located(self) -> Worktree | None:
        """Return the session's worktree, as git finds it; none where it's in none."""
        return await Git.located(self.worktree or Path.cwd(), through=self.git)

    async def last(self, root: Path) -> Writes | None:
        """Return the last version kept of the session's writes in the worktree at `root`, as the project's part keeping them says where this part hasn't kept one since it started."""
        known = self.kept.get(str(root))
        if known is not None:
            return known
        return (await Keeper.last_writes(WritesIn(worktree=str(root)))).version

    async def snapshot(
        self, agent: Agent, *, call: str | None, tool: str | None
    ) -> None:
        """Snapshot the session's worktree, and keep it as a version of its writes where it changed since the last, by `agent`'s `call`, or as the agent found it where `call` is none; where it can't be, say nothing to the agent.

        What the project's part refuses to keep, it tells the operator of
        itself; where git can't snapshot the worktree here, it's handed why, to
        tell them (`unkept`); where it can't be reached, nobody is told.
        Nothing is raised: raised at a call's end, it would stand for the
        call's refusal, and what the other parts hearing it said would go
        unsaid.
        """
        try:
            await self.kept_now(agent, call=call, tool=tool)
        except GitError as unread:
            await self.unkept(str(unread))
        except RefusedError:
            return

    async def unkept(self, why: str) -> None:
        """Hand the project's part keeping the session's writes `why` git couldn't snapshot the worktree, for it to tell the operator; where it can't be reached, nobody is told."""
        try:
            await Keeper.writes_unkept(Unkept(why=why))
        except RefusedError:
            return

    async def kept_now(
        self, agent: Agent, *, call: str | None, tool: str | None
    ) -> None:
        """Snapshot the session's worktree, and hand it over to be kept as a version of its writes where it changed since the last (`snapshot`)."""
        async with self.lock:
            worktree = await self.located()
            if worktree is None:
                return
            tree = await worktree.staged()
            last = await self.last(worktree.root)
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
            snapshot = Snapshot(
                worktree=str(worktree.root),
                branch=await worktree.branch(),
                head=await worktree.head(),
                tree=tree,
                agent=None if found else agent,
                call=None if found else call,
                tool=None if found else tool,
                changed=changed,
            )
            self.kept[str(worktree.root)] = await Keeper.keep_writes(snapshot)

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
