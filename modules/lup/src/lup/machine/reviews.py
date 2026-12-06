"""`Reviews`: a commit waiting on the operator's approval, asked in its project's inbox, opening on its review, until they approve it or keep what runs.

Where `lup` can't ask at the operator's terminal, or as it does, it asks here
(`ask`): an item of lup's own, posted without an agent, under lup's party
(`ApprovalWaits`), laid out as a fold of the machine's `approval` kind opening
on its review (`review`: what the question calls out, then a diff of each file
changed, from both commits written out, so what's shown is what would run),
and offering `done`, approving it (`yes`: the approval recorded by `Approvals`,
the project opened again at it where it's registered), and `decline`, keeping
what runs (`keep_running`). Either answers the item. Asked again of the same
commit, it's the same item; of a later one, the earlier is answered, saying the
later waits (`README.md` here, *Approvals*). The machine's own parts ask the
same (`approval_asked`), told to the operator as anything waiting on them is,
its review comparing the commit with one they name where it isn't the one
approved last: what's on trial asks so of the integration branch's commits it
won't run or merge onto unreviewed. An item answered offers neither
from then on, so the operator's Space d on it clears it (`Inbox.laid`), and
either, reached on it another way, is refused (`still_asked`): only the item
waiting answers for its project. A yes to a commit what runs holds, or one a
later approval replaced, would roll back what runs, and is refused
(`Approvals`).
"""

from pathlib import PurePosixPath
from typing import ClassVar
lazy from pathlib import Path

import lup
from lup.core.doors.done import Done
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Machine, Operator
from lup.core.doors.parts import Data, Declared, Part
from lup.core.module import Core
from lup.core.running.plan import Name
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
from lup.machine.approvals import (
    Approvals,
    Approving,
    Asking,
    CommitApproved,
    CommitDecided,
    Question,
    Questioning,
    compared,
)
from lup.machine.projects import Projects
from lup.machine.trees import Commit, Exported, Exporting, Trees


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
            opens=Viewing.of(Reviews.review, waiting, module="machine"),
            offers=[
                Offer.of(Reviews.yes, waiting, module="machine"),
                Offer.of(Reviews.keep_running, waiting, module="machine"),
            ],
        )


class Waited(Model):
    """The commit of a project whose approval waits in its inbox, and the item asking."""

    tip: Commit
    item: int


class Awaiting(Model):
    """What of a project waits on the operator's approval in its inbox: the commit and the item asking; none where nothing does."""

    waited: Waited | None = None


class Questioned(Model):
    """A commit of a project to ask the operator's approval of in the inbox: the project, its common git directory, the commit, and the one its review shows what changed since, where it isn't the one approved last."""

    project: Name
    common: Path
    tip: Commit
    before: Commit | None = None
    """The commit the review shows what changed since, as what's on trial
    asks of the integration branch's commits beyond the one what runs is
    built on (`lup.landing`); none for the commit approved last."""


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


class Reviews(
    Part, machine=True, shared=True, calls=[Approvals, Inboxes, Projects, Trees]
):
    """The machine's part asking for the operator's approval of a commit in its project's inbox, showing its review, and recording their answer."""

    records: Data
    """The commit of each project whose approval waits in its inbox, and the
    item asking, a JSON file each, under `waiting/`."""
    declared: Declared
    """The project's every module: the core's settings name the home
    repository, whose approval the machine's own parts run from too."""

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

    def still_asked(self, waiting: Waiting) -> None:
        """Refuse answering `waiting`'s item where it asks nothing more: answered already, or asked again of a later commit, whose item answers for its project.

        Raise `RefusedError` where it names no item, as a review laid before
        its item was numbered does, or one that isn't the item waiting for its
        project, naming the one that is, where one is.
        """
        if waiting.item < 1:
            message = (
                f"the approval of {waiting.project} at {waiting.tip:.12} names no "
                "item of the inbox to answer"
            )
            raise RefusedError(message, about=[waiting.project])
        found = self.waited(waiting.project)
        if found is not None and found.item == waiting.item:
            return
        since = (
            "it was answered"
            if found is None
            else f"{found.tip:.12} waits on your approval in its place, @{found.item}"
        )
        message = f"@{waiting.item} asks nothing more of {waiting.project}: {since}"
        raise RefusedError(message, about=[waiting.project])

    @lup.service
    async def approval_waiting(self, asking: Asking, by: Machine) -> Awaiting:
        """Return the commit of a project whose approval waits on the operator in its inbox, and the item asking; none where none does.

        What another part's view names as waiting on the operator's approval,
        as what's on trial does (`lup.landing`), so it names the commit the item
        asks about, and nothing once the item is answered.
        """
        del by
        return Awaiting(waited=self.waited(asking.project))

    async def answered(self, waiting: Waiting, text: str) -> None:
        """Answer the item asking for `waiting`'s approval in `text`, and keep that none waits for its project, where it was that one."""
        await Inboxes.settle(
            Settling(repository=waiting.project, item=waiting.item, text=text)
        )
        found = self.waited(waiting.project)
        if found is not None and found.item == waiting.item:
            self.waits_with(waiting.project, None)

    @lup.command
    async def ask(self, questioned: Questioned, by: Operator) -> ApprovalAsked:
        """Ask for your approval of a project's commit in its inbox.

        As `lup` does as it asks at your terminal, or where it can't: an item
        of lup's own, waiting on you, opening on its review, and offering to
        approve it or keep what runs. Asked again of the same commit, it's the
        same item; of a later one, the earlier is answered, saying the later
        waits. It's your own act's, so no desktop notice tells you of it.
        """
        del by
        return await self.asking(questioned, their_own=True)

    @lup.service
    async def approval_asked(
        self, questioned: Questioned, by: Machine
    ) -> ApprovalAsked:
        """Ask for the operator's approval of a project's commit in its inbox, as `ask` does, for the machine's own parts: what's on trial asks so of the integration branch's commits it won't run unreviewed (`lup.landing`), and the operator is told of it as of anything waiting on them."""
        del by
        return await self.asking(questioned, their_own=False)

    async def asking(self, questioned: Questioned, *, their_own: bool) -> ApprovalAsked:
        """Ask for the operator's approval of `questioned`'s commit in its project's inbox, as `ask` says, its review showing what changed since the commit it names, else since the one approved last; `their_own` where it's the operator's own act, which no desktop notice tells them of."""
        tip = Questioning(
            project=questioned.project,
            common=questioned.common,
            tip=questioned.tip,
        )
        question = (
            await Approvals.question(tip)
            if questioned.before is None
            else await compared(tip, questioned.before)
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
                their_own=their_own,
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
        question = await compared(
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

        Its project runs it from now, where it's open, with what's on trial
        merged in (`lup.landing`, told as `Approvals` records it); the home
        repository's, the machine's own parts too, from `lup restart`. The
        item asking is answered. Refused where it asks nothing more, or where approving it
        would roll back what runs: what runs holds it, or a later commit was
        approved after it.
        """
        del by
        self.still_asked(waiting)
        approving = Approving(
            commit=waiting.tip, repository=waiting.project, common=waiting.common
        )
        await Approvals.granted(approving)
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

        The item asking is answered, and the machine's parts hearing it are
        told (`CommitDecided`), as what's on trial waiting on it is; the
        question comes again as the project's running branch moves. Refused
        where it asks nothing more.
        """
        del by
        self.still_asked(waiting)
        await self.answered(waiting, f"kept what runs, not {waiting.tip:.12}")
        await lup.heeded(
            CommitDecided(project=waiting.project, commit=waiting.tip, approved=False)
        )
        return CommitKept(commit=waiting.tip, repository=waiting.project)

    def home(self) -> Path | None:
        """Return the home repository's common git directory, as the core's settings name it (`Core.home`); none where they name none."""
        cores = [each for each in self.declared.modules if isinstance(each, Core)]
        return next((each.home for each in cores if each.home is not None), None)
