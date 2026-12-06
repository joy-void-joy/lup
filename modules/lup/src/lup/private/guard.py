"""What refuses what never leaves under the operator's name: each project's `Guard` at `Publishing`, and the gate's `private` step, both asking the machine's `Withholding`, which alone holds the list."""

import asyncio
from pathlib import Path
from typing import ClassVar

import lup
from lup.core.doors.done import Done
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Agent, Operator
from lup.core.doors.parts import Part, Program
from lup.core.doors.service import UnreachedError
from lup.core.programs.git.answers import tab_separated
from lup.core.programs.git.running import Git
from lup.core.programs.git.worktrees import Worktree
from lup.core.publishing.events import Changed, Commit, Line, Post, Publishing, Push
from lup.core.types import Model
from lup.gate.layout import GateLayout
from lup.private.checking import Binary, Checked, Checking, Text
from lup.private.withholding import Withholding


def lines_of(text: str) -> list[Line]:
    r"""Return each line of `text`, numbered from 1.

    >>> [each.number for each in lines_of("a\nb")]
    [1, 2]
    """
    return [
        Line(number=number, text=each)
        for number, each in enumerate(text.splitlines(), start=1)
    ]


def committed(commit: Commit) -> Checking:
    """Return what a commit publishes, to check: its message, as prose, each path it adds or changes, and each file's added lines, or its bytes where it isn't text."""
    short = commit.id

    def changed(each: Changed) -> list[Text]:
        return [
            Text(within=f"{short}'s path", lines=[Line(number=1, text=each.path)]),
            Text(within=f"{short} {each.path}", lines=each.added),
        ]

    return Checking(
        texts=[
            Text(
                within=f"{short}'s message", lines=lines_of(commit.message), prose=True
            ),
            *(text for each in commit.changed for text in changed(each)),
        ],
        binaries=[
            Binary(within=f"{short} {each.path}", content=each.content)
            for each in commit.changed
            if each.content is not None
        ],
    )


class Guard(Part, project=True, calls=[Withholding]):
    """Each project's part refusing at `Publishing` what never leaves under the operator's name, as the machine's `Withholding` finds it."""

    @lup.on(Publishing)
    async def heard(self, publishing: Publishing) -> None:
        """Refuse a push or a post holding what never leaves, saying where, never what."""
        match publishing.published:
            case Push(ref=ref, commit=commit):
                checking = Checking(
                    texts=[
                        Text(
                            within="the ref it updates",
                            lines=[Line(number=1, text=ref)],
                        )
                    ]
                )
                if commit is not None:
                    made = committed(commit)
                    checking = Checking(
                        texts=[*checking.texts, *made.texts], binaries=made.binaries
                    )
                what = f"this push to `{ref}`"
                after = (
                    "A push sends every commit the remote lacks, so rewrite the commit "
                    "that carries it (amend it, or rebase) and push again: a commit on "
                    "top leaves it in what's pushed."
                )
            case Post(what=posted, parts=parts):
                checking = Checking(
                    texts=[
                        Text(
                            within=f"the {each.name}",
                            lines=lines_of(each.text),
                            prose=True,
                        )
                        for each in parts
                    ]
                )
                what, after = posted, ""
        checked = await Withholding.checked(checking)
        if checked.places:
            raise RefusedError(
                "\n".join([checked.told(what), *([after] if after else [])])
            )


class Unchecked(Model):
    """A worktree to check: the one it's typed in, or the one `directory` is in."""

    directory: Path | None = None
    """A directory in the worktree to check; left out, where it's typed."""


class NothingPrivate(Done):
    """A worktree's files and its unpushed commits, holding nothing that never leaves."""

    line: ClassVar[str] = (
        "nothing that never leaves in {files} files and {commits} commits the "
        "remotes lack"
    )
    files: int
    commits: int


class CheckedAsPushed(Done):
    """lup's own merge, gated where the machine's list isn't reached, so unchecked there: what lup pushes of it is checked as it leaves (`Guard`)."""

    line: ClassVar[str] = (
        "nothing checked: the machine's list isn't reached where lup gates its "
        "merge {merge}, which is checked as lup pushes it"
    )
    merge: str


async def merged_apart(worktree: Worktree) -> str | None:
    """Return the commit `worktree` has checked out where it's lup's merge, checked out where the machine checks a commit out to run the gate on it apart from every worktree (`GateLayout.apart`); none for a worktree anywhere else."""
    head = await worktree.head()
    if head is None:
        return None
    place = GateLayout(common=worktree.common).apart(head)
    return head if worktree.root.resolve() == place.resolve() else None


class Checker(Part, calls=[Withholding]):
    """The gate's `private` step: the worktree's files, and the commits the remotes lack, checked as `Withholding` checks what's about to leave."""

    git: Program = Program(
        name="git",
        optional=True,
        why="lists the worktree's files and the commits its remotes lack",
        install="https://git-scm.com",
    )

    @lup.command(here=True)
    async def check(
        self, unchecked: Unchecked, by: Agent | Operator
    ) -> NothingPrivate | CheckedAsPushed:
        """Check a worktree for what never leaves under your name.

        Its files, and the messages of the commits its remotes lack; refused
        where any holds one, saying where, never what, and where the machine's
        list isn't reached, since a check that didn't run lets nothing
        through. lup's own merge, gated in a room reaching nothing of the
        machine's, is the exception: checked out where the gate checks a
        commit out apart (`merged_apart`), it passes unchecked, saying so, as
        what lup pushes of it is checked as it leaves (`Guard`). A session's
        room reaches the list, so its check runs wherever it's typed.
        """
        del by
        within = unchecked.directory or Path.cwd()
        worktree = await Git.located(within, through=self.git)
        if worktree is None:
            message = "`lup private check` runs in a worktree, and this is none"
            raise RefusedError(message)
        files = await worktree.files()
        contents = [
            await asyncio.to_thread((worktree.root / each).read_bytes) for each in files
        ]
        texts: list[Text] = []
        binaries: list[Binary] = []
        for path, content in zip(files, contents, strict=True):
            try:
                text = content.decode()
            except UnicodeDecodeError:
                binaries = [*binaries, Binary(within=str(path), content=content)]
                continue
            texts = [*texts, Text(within=str(path), lines=lines_of(text))]
        unpushed = await worktree.done("rev-list", "HEAD", "--not", "--remotes")
        commits = [row[0] for row in tab_separated(unpushed.text())]
        messages = [
            Text(
                within=f"{each}'s message",
                lines=lines_of(
                    (await worktree.done("show", "-s", "--format=%B", each)).text()
                ),
                prose=True,
            )
            for each in commits
        ]
        try:
            checked: Checked = await Withholding.checked(
                Checking(
                    texts=[*texts, *messages],
                    binaries=binaries,
                    repository=worktree.main.name,
                )
            )
        except UnreachedError:
            merge = await merged_apart(worktree)
            if merge is None:
                raise
            return CheckedAsPushed(merge=merge)
        if checked.places:
            raise RefusedError(checked.told("this worktree"))
        return NothingPrivate(files=len(files), commits=len(commits))
