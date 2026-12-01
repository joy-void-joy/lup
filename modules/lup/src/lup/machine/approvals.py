"""`Approvals`: the machine's part keeping which commit of each project the operator approved to run, and what to ask them before another does.

Nothing of a project runs that the operator hasn't approved: each of its parts
runs the commit they approved last, from its files as `Trees` writes them out.
An approval comes from the review of a landing, whose yes approves the commit
it lands (`landed`, the machine's), or from the operator answering the
question asked when a project's running branch moved with no review of
theirs: a pull, a push of their own, a first run (`approve`, theirs). The
question says what changed since the commit approved before, read from each
object's own bytes, the files of a part holding something and the
dependencies called out, as a review highlights what's held; the whole diff
comes from both commits written out, so what's shown is what would run
(`README.md` here, *Approvals*).
"""

from pathlib import PurePosixPath
from typing import ClassVar, Literal
lazy from pathlib import Path

from pydantic import TypeAdapter

import lup
from lup.core.command_line.filled import Repository
from lup.core.doors.done import Done
from lup.core.doors.parties import Machine, Operator
from lup.core.doors.door import RefusedError
from lup.core.doors.parts import Data, Declared, Part
from lup.core.running.plan import Name, Plan
from lup.core.shell.blocks import (
    Blocks,
    Diff,
    FileBytes,
    FileText,
    Line,
    Offer,
    Viewing,
)
from lup.core.types import Model
from lup.inbox.part import Inboxes
from lup.inbox.records import Item, Laid
from lup.inbox.said import Posting, Settling
from lup.machine.trees import Change, Commit, Comparing, Exported, Exporting, Trees
lazy from lup.core.module import Core
lazy from lup.machine.projects import Projects


class Approving(Model):
    """A commit of a repository's to approve to run."""

    commit: Commit
    repository: Repository


class CommitApproved(Done):
    """A commit of a repository's the operator approved to run."""

    line: ClassVar[str] = "approved {commit:.12} of {repository} to run"
    commit: Commit
    repository: str


class Approval(Model):
    """A commit of a project the operator approved, and how."""

    commit: Commit
    how: Literal["landing", "asked"]
    """As a landing's review said yes, or as the operator answered the
    question asked before it ran."""


APPROVALS = TypeAdapter(list[Approval])


class Asking(Model):
    """A project, asked about by its name."""

    project: Name


class Approved(Model):
    """The commit of a project the operator approved last; none before their first approval."""

    commit: Commit | None = None


class Questioning(Model):
    """What to ask the operator before a project's commit runs: the project, its common git directory, the commit, and its plan, where it's known, which says what each part holds."""

    project: Name
    common: Path
    tip: Commit
    plan: Plan | None = None


class Question(Model):
    """What the operator is asked before a commit runs: what changed since the commit approved before, what of it a part holding something runs, and whether the dependencies changed."""

    project: Name
    before: Commit | None
    """The commit approved before; none for a first approval, which shows
    every file."""
    tip: Commit
    changes: list[Change] = []
    holding: list[Change] = []
    """The changes in a directory holding a part that holds something, which
    the question shows first, as a review shows what's held."""
    dependencies: bool = False
    """Whether a lockfile or a project's `pyproject.toml` changed: every
    part's dependencies, which the question shows first too."""


def holding_of(changes: list[Change], plan: Plan | None) -> list[Change]:
    """Return the changes in a directory holding a part that holds something, as `plan` says where each part's class is defined; none where there's no plan.

    >>> from lup.core.doors.parts import Holds
    >>> from lup.core.running.plan import PartPlan
    >>> plan = Plan(parts=[PartPlan(module="chat", part="Bot", holds=Holds(secrets=["token"]), source="src/chat/bot.py")])
    >>> [str(each.path) for each in holding_of([Change(path=PurePosixPath("src/chat/api.py"), how="changed"), Change(path=PurePosixPath("README.md"), how="changed")], plan)]
    ['src/chat/api.py']
    """
    if plan is None:
        return []
    directories = [
        PurePosixPath(each.source).parent
        for each in plan.apart()
        if each.source is not None
    ]
    return [
        change
        for change in changes
        if any(change.path.is_relative_to(each) for each in directories)
    ]


class Waiting(Model):
    """A commit of a project waiting on the operator's approval, as its item in the project's inbox says: the project, its common git directory, the commit approved before, none for a first, the one waiting, and the item, by its number."""

    project: Name
    common: Path
    before: Commit | None = None
    tip: Commit
    item: int


class Asked(Model):
    """What an approval's item says of the commit it asks about, its kind's own fields: the project, its common git directory, the commit approved before, none for a first, and the one waiting."""

    project: Name
    common: Path
    before: Commit | None = None
    tip: Commit


class ApprovalWaits(Item):
    """A commit of a project waiting on the operator's approval, posted by lup itself: laid out as a fold opening on its review, offering to approve it or keep what runs."""

    kind: str = "machine:approval-waits"
    project: Name
    common: Path
    before: Commit | None = None
    tip: Commit

    def waits(self) -> bool:
        """Say it waits on the operator, until they approve it or keep what runs."""
        return True

    def laid(self) -> Laid:
        """Return its review under a fold of the approval kind, offering to approve it, and to keep what runs."""
        waiting = Waiting(
            project=self.project,
            common=self.common,
            before=self.before,
            tip=self.tip,
            item=self.number or 0,
        )
        return Laid(
            fold="approval",
            summary=f"{self.project} at {self.tip:.12}",
            opens=Viewing.of(Approvals.review, waiting, module="machine"),
            offers=[
                Offer.of(Approvals.yes, waiting, module="machine"),
                Offer.of(Approvals.keep_running, waiting, module="machine"),
            ],
        )


class Waited(Model):
    """The commit of a project whose approval waits in its inbox, and the item asking."""

    tip: Commit
    item: int


class Questioned(Model):
    """A commit of a project to ask the operator's approval of in the inbox: the project, its common git directory, and the commit."""

    project: Name
    common: Path
    tip: Commit


class ApprovalAsked(Done):
    """A commit of a project waiting on the operator's approval in its inbox: what's asked of it, and the item asking."""

    line: ClassVar[str] = "{project}'s {tip:.12} waits on your approval, @{item}"
    project: str
    tip: Commit
    item: int
    question: Question


class ApprovedRunning(Done):
    """A commit the operator approved, which its project runs from now."""

    line: ClassVar[str] = "approved {commit:.12} of {repository}, which runs it now"
    commit: Commit
    repository: str


class ApprovedForTheMachine(Done):
    """A commit of the home repository the operator approved: its project runs it from now, and the machine's own parts from their next start."""

    line: ClassVar[str] = (
        "approved {commit:.12} of {repository}: its containers run it now, and "
        "the machine's own parts from `lup restart`"
    )
    commit: Commit
    repository: str


class CommitKept(Done):
    """A commit the operator didn't approve: what ran before runs on."""

    line: ClassVar[str] = "kept what runs of {repository}, not {commit:.12}"
    commit: Commit
    repository: str


def said_of(question: Question) -> str:
    """Return what an approval's item says of what's asked: how many files changed, and those a part holding something runs and the dependencies, called out.

    >>> print(said_of(Question(project="lup", before=None, tip="0" * 40, dependencies=True)))
    lup at 000000000000, approved before: nothing. 0 files changed; every part's dependencies changed.
    """
    before = "nothing" if question.before is None else f"{question.before:.12}"
    holding = ", ".join(str(each.path) for each in question.holding)
    return "".join(
        [
            f"{question.project} at {question.tip:.12}, approved before: {before}. ",
            f"{len(question.changes)} files changed",
            f"; where a part holding something runs: {holding}" if holding else "",
            "; every part's dependencies changed" if question.dependencies else "",
            ".",
        ]
    )


class Approvals(Part, machine=True, shared=True):
    """The machine's part keeping which commit of each project the operator approved to run, and what to ask them before another does."""

    records: Data
    """Each project's approvals, a JSON file each, in the order they came."""
    declared: Declared
    """The project's every module: the core's settings name the home
    repository, whose approval the machine's own parts run from too."""

    def kept(self, project: str) -> list[Approval]:
        """Return each approval of `project`, in the order they came."""
        file = self.records.path / f"{project}.json"
        if not file.exists():
            return []
        return APPROVALS.validate_json(file.read_bytes())

    def waited(self, project: str) -> Waited | None:
        """Return the commit of `project` whose approval waits in its inbox, with its item; none where none waits."""
        file = self.records.path / "waiting" / f"{project}.json"
        return Waited.model_validate_json(file.read_bytes()) if file.exists() else None

    def waits_with(self, project: str, waited: Waited | None) -> None:
        """Keep `waited` as the commit of `project` whose approval waits in its inbox; none where none does any more."""
        file = self.records.path / "waiting" / f"{project}.json"
        if waited is None:
            file.unlink(missing_ok=True)
            return
        file.parent.mkdir(exist_ok=True)
        file.write_text(waited.model_dump_json())

    async def answered(self, waiting: Waiting, text: str) -> None:
        """Answer the item asking for `waiting`'s approval in `text`, and keep that none waits for its project, where it was that one."""
        await Inboxes.settle(
            Settling(repository=waiting.project, item=waiting.item, text=text)
        )
        found = self.waited(waiting.project)
        if found is not None and found.item == waiting.item:
            self.waits_with(waiting.project, None)

    def kept_with(self, approving: Approving, approval: Approval) -> None:
        """Keep `approval` of `approving`'s project after those before it."""
        file = self.records.path / f"{approving.repository}.json"
        kept = [*self.kept(approving.repository), approval]
        file.write_bytes(APPROVALS.dump_json(kept))

    @lup.service
    async def landed(self, approving: Approving, by: Machine) -> None:
        """Approve the commit a landing lands, as the operator's yes to its review says: the machine's code that lands it records it here."""
        del by
        self.kept_with(approving, Approval(commit=approving.commit, how="landing"))

    @lup.command
    async def approve(self, approving: Approving, by: Operator) -> CommitApproved:
        """Approve a commit of a project to run.

        As you answer the question asked before it runs.
        """
        del by
        self.kept_with(approving, Approval(commit=approving.commit, how="asked"))
        return CommitApproved(commit=approving.commit, repository=approving.repository)

    @lup.service
    async def approval(self, asking: Asking, by: Machine) -> Approved:
        """Return the commit of a project the operator approved last, which is what of it runs; none before their first approval."""
        del by
        kept = self.kept(asking.project)
        return Approved(commit=kept[-1].commit if kept else None)

    @lup.service
    async def question(self, questioning: Questioning, by: Machine) -> Question:
        """Say what to ask the operator before a project's commit runs: what changed since the commit approved last, read from each object's own bytes, what of it a part holding something runs, and whether the dependencies changed.

        Raise `TreeError` where an object can't be read or isn't what its id
        says.
        """
        del by
        approved = await self.approval(Asking(project=questioning.project), Machine())
        return await self.compared(questioning, approved.commit)

    async def compared(
        self, questioning: Questioning, before: Commit | None
    ) -> Question:
        """Say what changed in `questioning`'s project from `before` to its tip, as its question asks it.

        Raise `TreeError` where an object can't be read or isn't what its id
        says.
        """
        compared = await Trees.compared(
            Comparing(
                repository=questioning.project,
                common=questioning.common,
                before=before,
                after=questioning.tip,
            )
        )
        return Question(
            project=questioning.project,
            before=before,
            tip=questioning.tip,
            changes=compared.changes,
            holding=holding_of(compared.changes, questioning.plan),
            dependencies=any(
                each.path.name in ["uv.lock", "pyproject.toml"]
                for each in compared.changes
            ),
        )

    @lup.command
    async def ask(self, questioned: Questioned, by: Operator) -> ApprovalAsked:
        """Ask for your approval of a project's commit in its inbox.

        As `lup` does as it asks at your terminal, or where it can't: an item
        of lup's own, waiting on you, opening on its review, and offering to
        approve it or keep what runs. Asked again of the same commit, it's the
        same item; of a later one, the earlier is answered, saying the later
        waits.
        """
        del by
        question = await self.question(
            Questioning(
                project=questioned.project,
                common=questioned.common,
                tip=questioned.tip,
            ),
            Machine(),
        )
        found = self.waited(questioned.project)
        if found is not None and found.tip == questioned.tip:
            return ApprovalAsked(
                project=questioned.project,
                tip=questioned.tip,
                item=found.item,
                question=question,
            )
        asked = Asked(
            project=questioned.project,
            common=questioned.common,
            before=question.before,
            tip=questioned.tip,
        )
        posted = await Inboxes.post(
            Posting.of(
                ApprovalWaits,
                asked,
                repository=questioned.project,
                text=said_of(question),
            )
        )
        if found is not None:
            await Inboxes.settle(
                Settling(
                    repository=questioned.project,
                    item=found.item,
                    text=f"a later commit waits on your approval, @{posted.number}",
                )
            )
        self.waits_with(
            questioned.project, Waited(tip=questioned.tip, item=posted.number)
        )
        return ApprovalAsked(
            project=questioned.project,
            tip=questioned.tip,
            item=posted.number,
            question=question,
        )

    @lup.view
    async def review(self, waiting: Waiting, by: Operator) -> Blocks:
        """Show what a commit waiting on your approval changes.

        What a part holding something runs and the dependencies first, as its
        question says them, then each file's diff, read from both commits
        written out, so what's shown is what would run.
        """
        del by
        question = await self.compared(
            Questioning(
                project=waiting.project, common=waiting.common, tip=waiting.tip
            ),
            waiting.before,
        )
        after = await Trees.exported(
            Exporting(
                repository=waiting.project, common=waiting.common, commit=waiting.tip
            )
        )
        before = (
            None
            if waiting.before is None
            else await Trees.exported(
                Exporting(
                    repository=waiting.project,
                    common=waiting.common,
                    commit=waiting.before,
                )
            )
        )

        def side(
            written: Exported | None, path: PurePosixPath
        ) -> FileText | FileBytes | None:
            """Return the file at `path` as written out in `written`, none where it isn't there."""
            if written is None:
                return None
            file = written.path / path
            if not file.is_file():
                return None
            content = file.read_bytes()
            try:
                return FileText(text=content.decode())
            except UnicodeDecodeError:
                return FileBytes(size=len(content))

        called_out = [
            *(
                [
                    Line.of(
                        "holding",
                        f"where a part holding something runs: {', '.join(str(each.path) for each in question.holding)}",
                    )
                ]
                if question.holding
                else []
            ),
            *(
                [Line.of("dependencies", "every part's dependencies changed")]
                if question.dependencies
                else []
            ),
        ]
        return Blocks.of(
            Line.of("said", said_of(question)),
            *called_out,
            *[
                Diff(
                    id=str(each.path),
                    path=str(each.path),
                    before=side(before, each.path),
                    after=side(after, each.path),
                )
                for each in question.changes
            ],
        )

    @lup.command(verb="done", says="approve it to run")
    async def yes(
        self, waiting: Waiting, by: Operator
    ) -> ApprovedRunning | ApprovedForTheMachine | CommitApproved:
        """Approve a commit waiting on you, and run it.

        Its project runs it from now, where it's open; the home repository's,
        the machine's own parts too, from `lup restart`. The item asking is
        answered.
        """
        del by
        approving = Approving(commit=waiting.tip, repository=waiting.project)
        self.kept_with(approving, Approval(commit=waiting.tip, how="asked"))
        await self.answered(waiting, f"approved {waiting.tip:.12}")
        try:
            opening = await Projects.registered(Asking(project=waiting.project))
        except RefusedError:
            return CommitApproved(commit=waiting.tip, repository=waiting.project)
        await Projects.opened(opening)
        if self.home() == opening.common:
            return ApprovedForTheMachine(commit=waiting.tip, repository=waiting.project)
        return ApprovedRunning(commit=waiting.tip, repository=waiting.project)

    @lup.command(verb="decline", says="keep what runs")
    async def keep_running(self, waiting: Waiting, by: Operator) -> CommitKept:
        """Keep what runs of a project, not the commit waiting on you.

        The item asking is answered; the question comes again as the
        project's running branch moves.
        """
        del by
        await self.answered(waiting, f"kept what runs, not {waiting.tip:.12}")
        return CommitKept(commit=waiting.tip, repository=waiting.project)

    def home(self) -> Path | None:
        """Return the home repository's common git directory, as the core's settings name it (`Core.home`); none where they name none."""
        cores = [each for each in self.declared.modules if isinstance(each, Core)]
        return next((each.home for each in cores if each.home is not None), None)
