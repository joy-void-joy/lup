"""`Following`: the review's views and the operator's marks, read from what the rooms' parts kept and from git's objects, each checked against its id, never from a worktree."""

from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import ClassVar

import lup
from lup.core.doors.done import Done
from lup.core.doors.parties import Agent, Machine, Operator
from lup.core.doors.parts import Declared, GitDirectory, Part, Program
from lup.core.programs.git import Git, GitError, Store
from lup.core.roles import Roles
from lup.core.shell.blocks import (
    Blocks,
    Diff,
    FileBytes,
    FileText,
    Fold,
    Line,
    Offer,
    Span,
    When,
    counted,
)
from lup.core.store import door as store
from lup.core.types import Model, MutableModel
from lup.review import LandingFiles, Marking, WritesOf
from lup.review.reading import docstring, flagged, package_of
from lup.review.records import FileWrite, Mark, Writes
lazy from lup.landing.module import Landing
lazy from lup.review.module import Review


def theirs(agent: Agent, version: Writes) -> bool:
    """Say whether `version` is a call of `agent`'s, or of a subagent of theirs: a subagent's id is made from their session's (`Agent.of`)."""
    return version.agent is not None and (
        version.agent == agent.id or version.agent.startswith(f"{agent.id}/")
    )


def how(write: FileWrite) -> str:
    """Say what a call did to a file: added it, removed it, or changed it."""
    if write.before is None:
        return "added"
    if write.after is None:
        return "removed"
    return "changed"


def shown(content: bytes) -> FileText | FileBytes:
    """Return a file's content as a change shows it: its text, or its size where it isn't text."""
    try:
        return FileText(text=content.decode())
    except UnicodeDecodeError:
        return FileBytes(size=len(content))


class Marks(Model):
    """Every file's latest mark, of every branch."""

    each: list[Mark] = []

    def of(self, branch: str | None, path: str) -> Mark | None:
        """Return the latest mark of the file at `path` on `branch`; none where there's none, or no branch."""
        return next(
            (
                mark
                for mark in self.each
                if branch is not None and mark.branch == branch and mark.path == path
            ),
            None,
        )


class Change(Model):
    """A file's two versions a review shows: the one it's read from, and the one it stands at, as git names their content; none where the file isn't there."""

    before: str | None = None
    after: str | None = None


class Docstrings(MutableModel):
    """The docstrings of the Python files a review read, by their blobs, each read once."""

    git: Store
    read: dict[str, str | None] = {}

    async def of(self, blob: str) -> str | None:
        """Return the docstring of the Python file `blob` is, by its summary; none where it has none, or isn't text."""
        if blob not in self.read:
            [content] = await self.git.verified("blob", [blob])
            text = shown(content)
            self.read = {
                **self.read,
                blob: docstring(text.text) if isinstance(text, FileText) else None,
            }
        return self.read.get(blob)


class Files(Model):
    """A branch's files at the two versions a review compares, each by its path, as its blob: the one it's read from, and the one it stands at."""

    then: dict[str, str]
    now: dict[str, str]


class MarkedReviewed(Done):
    """Files marked reviewed, each at the version shown."""

    line: ClassVar[str] = "marked {count} reviewed"
    count: int


class Following(Part):
    """What an agent wrote, as their room's part kept it, and how far the operator has reviewed it."""

    module: Review
    declared: Declared
    """The project's every module: the roles they declare, which each file is
    shown by, and landing's integration branch, where a branch's review starts."""
    repository: GitDirectory
    """The project's git directory, where the rooms' parts kept each version,
    read pinned, each object checked against its id."""
    git: Program = Program(
        name="git",
        optional=True,
        why="reads the versions the rooms' parts kept, each object checked against its id",
        install="https://git-scm.com",
    )

    def store(self) -> Store:
        """Return the project's store, git pinned to it."""
        return Git.pinned(self.repository.path, through=self.git)

    @lup.view
    async def writes(self, of: WritesOf, by: Agent | Operator) -> Blocks:
        """Show an agent's calls that changed files, newest first.

        Each call a line, its tool and when it finished, then each file it
        added, changed or removed, with the file's role: the agent's own calls
        and their subagents', in every worktree their session worked in, as
        their room's part kept them after each call.
        """
        del by
        roles = Roles.declared(self.declared)
        versions = [
            version
            for each in await self.places(of.agent)
            for version in await store.versions(each.key, Writes)
            if theirs(of.agent, version)
        ]
        newest = sorted(versions, key=lambda each: each.at, reverse=True)
        return Blocks.of(
            *(
                block
                for version in newest
                for block in [
                    Line(
                        id=f"call:{version.call}",
                        spans=[
                            Span(text=version.tool or "a call", tone="strong"),
                            Span(
                                text=counted(len(version.changed), "file"),
                                apart=True,
                            ),
                            Span.at(
                                When(at=version.at, after=" ago"),
                                datetime.now(UTC),
                                "muted",
                                apart=True,
                            ),
                        ],
                    ),
                    *(
                        Line(
                            id=f"write:{version.call}:{write.path}",
                            spans=[
                                Span(text=f"  {how(write)}"),
                                Span(text=f"  {write.path}", tone="strong"),
                                Span(text=f"  {roles.of(write.path)}", tone="muted"),
                            ],
                        )
                        for write in version.changed
                    ),
                ]
            )
        )

    @lup.view
    async def changes(self, of: WritesOf, by: Agent | Operator) -> Blocks:
        """Show what an agent's branch changed since you reviewed it.

        For each worktree their session worked in, as its room's part last kept
        it: each file that differs from the version you last marked reviewed on
        its branch, else from where the branch left the integration branch, its
        change whole, a test, data or generated file folded whole under its
        header, scratch never; then each file standing as you marked it, folded
        under one line saying how many. Space d on a file marks it reviewed at
        the version shown, and it's shown again only with what changes after.
        """
        del by
        roles = Roles.declared(self.declared)
        marks = Marks(each=await store.nodes(Mark))
        return Blocks.of(
            *[
                block
                for place in await self.places(of.agent)
                for block in await self.place(place, marks, roles)
            ]
        )

    @lup.command(verb="done", says="mark it reviewed")
    async def reviewed(self, marking: list[Marking], by: Operator) -> MarkedReviewed:
        """Mark each file reviewed at the version shown.

        Its review starts from that version from then on: standing there, it's
        settled; written again, only what changed since shows. The version's
        text is kept with the mark, so it outlasts git pruning a version that
        was never committed.
        """
        del by
        marks = Marks(each=await store.nodes(Mark))
        for each in marking:
            text = None if each.blob is None else await self.text(each.blob)
            last = marks.of(each.branch, each.path)
            await store.kept(
                Mark(
                    key=0 if last is None else last.key,
                    branch=each.branch,
                    path=each.path,
                    blob=each.blob,
                    text=text,
                )
            )
        return MarkedReviewed(count=len(marking))

    @lup.service
    async def landing_files(self, landing: LandingFiles, by: Machine) -> Blocks:
        """Return the files a landing changes, as the review shows them.

        Each file differing between the trees the landing is read against and
        lands, read from the version the operator marked on its branch where
        they did, with what it's flagged for and what it's for; then those
        standing as marked, settled, folded under one line: what a landing's
        review shows, so the operator reads at landing only what they haven't
        marked.
        """
        del by
        git = self.store()
        roles = Roles.declared(self.declared)
        files = Files(
            then=await self.listed(git, landing.before, roles),
            now=await self.listed(git, landing.after, roles),
        )
        marks = Marks(each=await store.nodes(Mark, repository=landing.repository))
        return Blocks.of(*await self.compared(git, landing.branch, files, marks, roles))

    async def text(self, blob: str) -> str | None:
        """Return the text of `blob`, read from the store and checked against its id; none where it isn't text."""
        [content] = await self.store().verified("blob", [blob])
        read = shown(content)
        return read.text if isinstance(read, FileText) else None

    async def places(self, agent: Agent) -> list[Writes]:
        """Return the writes, as they stand, of each worktree `agent`'s session worked in."""
        return [
            each for each in await store.nodes(Writes) if each.session == agent.session
        ]

    async def base(self, git: Store, head: str | None) -> str | None:
        """Return where `head` left the integration branch, landing's: their one common commit, else the integration branch's tip; none where there's no `head`, no landing, no such branch, or no common history."""
        landing = next(
            (each for each in self.declared.modules if isinstance(each, Landing)),
            None,
        )
        if head is None or landing is None:
            return None
        try:
            tip = await git.branch(landing.integration)
        except GitError:
            return None
        match await git.bases(head, [tip]):
            case []:
                return None
            case [one]:
                return one
            case _:
                return tip

    async def listed(self, git: Store, tree: str, roles: Roles) -> dict[str, str]:
        """Return each file of `tree` the review shows, by its path, as its blob: all but those whose role it hides."""
        hidden = list(self.module.hidden.given())
        return {
            str(each.path): each.object
            for each in await git.files(tree)
            if roles.of(each.path) not in hidden
        }

    async def place(
        self, place: Writes, marks: Marks, roles: Roles
    ) -> list[Diff | Fold | Line]:
        """Return a worktree's part of the review: a line saying which it is, each file to review, then those settled, folded."""
        git = self.store()
        base = await self.base(git, place.head)
        then = (
            {} if base is None else await self.listed(git, await git.tree(base), roles)
        )
        now = await self.listed(git, place.tree, roles)
        return [
            Line(
                id=f"place:{place.worktree}",
                spans=[
                    Span(text=place.branch or "a detached HEAD", tone="strong"),
                    Span(text=f"  in {place.worktree}", tone="muted"),
                ],
            ),
            *await self.compared(
                git, place.branch, Files(then=then, now=now), marks, roles
            ),
        ]

    async def compared(
        self,
        git: Store,
        branch: str | None,
        files: Files,
        marks: Marks,
        roles: Roles,
    ) -> list[Diff | Fold]:
        """Return each file differing between `files`' two versions, each read from the version the operator marked on `branch` where they did, then those standing as marked, settled, folded under one line."""
        paths = sorted(files.then.keys() | files.now.keys())
        docstrings = Docstrings(git=git)

        def seen(path: str) -> str | None:
            mark = marks.of(branch, path)
            return files.then.get(path) if mark is None else mark.blob

        to_review = [
            await self.file(
                git,
                branch,
                path,
                marks.of(branch, path),
                Change(before=seen(path), after=files.now.get(path)),
                roles,
                await self.purpose(path, files.now, docstrings),
            )
            for path in paths
            if seen(path) != files.now.get(path)
        ]
        settled = [
            Line(
                id=f"settled:{branch}:{path}",
                spans=[Span(text=path), Span(text="  reviewed", tone="muted")],
            )
            for path in paths
            if seen(path) == files.now.get(path) and marks.of(branch, path) is not None
        ]
        return [
            *to_review,
            *(
                [
                    Fold(
                        id=f"settled:{branch}",
                        kind="reviewed",
                        summary=[Span(text=f"{len(settled)} reviewed", tone="muted")],
                        content=list(settled),
                    )
                ]
                if settled
                else []
            ),
        ]

    async def purpose(
        self, path: str, files: dict[str, str], docstrings: Docstrings
    ) -> list[str]:
        """Return what the file at `path` is for: the docstring of the package holding it, then its own, each by its summary, among the worktree's `files`, by their blobs."""
        package = package_of(path, list(files))
        own = files.get(path) if PurePosixPath(path).suffix in [".py", ".pyi"] else None
        found = [
            *(
                [await docstrings.of(files[package])]
                if package is not None and package != path and package in files
                else []
            ),
            *([await docstrings.of(own)] if own is not None else []),
        ]
        return [each for each in found if each is not None]

    async def file(
        self,
        git: Store,
        branch: str | None,
        path: str,
        mark: Mark | None,
        change: Change,
        roles: Roles,
        purpose: list[str],
    ) -> Diff:
        """Return a file's change since the version the operator marked, or since the integration branch: its header saying why it's open and what it's for, the lines that matter marked, folded whole where its role says so, offering to mark it reviewed at the version shown."""

        async def side(blob: str | None) -> FileText | FileBytes | None:
            if blob is None:
                return None
            [content] = await git.verified("blob", [blob])
            return shown(content)

        role = roles.of(path)
        folded = role in self.module.folded.given()
        before = (
            FileText(text=mark.text)
            if mark is not None and mark.text is not None
            else await side(change.before)
        )
        after = await side(change.after)
        read = flagged(path, before, after)
        return Diff(
            id=f"file:{branch}:{path}",
            path=path,
            before=before,
            after=after,
            says=[*([role] if folded else []), *read.says, *purpose],
            marks=read.marks,
            open=not folded,
            version=change.after or "removed",
            offers=(
                []
                if branch is None
                else [
                    Offer.of(
                        Following.reviewed,
                        Marking(branch=branch, path=path, blob=change.after),
                    )
                ]
            ),
        )
