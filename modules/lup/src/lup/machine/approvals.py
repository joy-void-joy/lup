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

What runs is the last approval kept, whichever approved it: a landing's
records what the trial composes, which is the integration branch's tip again
where every branch is taken off trial, so the commit approved last is the last
recorded, never the newest. The operator's approval never rolls what runs
back, however it's reached, an item answered, the command typed or the
loader's question at their terminal: approving a commit what runs holds in its
history, as git reads it (`Trees.in_history`), is refused, as is approving again a
commit approved before where a later commit was approved after it
(`replacing`), held or not. What runs goes back on purpose by a revert on the
running branch, approved as any change is. So an approval names the
repository's common git directory beside the commit, the one lup registered
for it where the machine's code approves, and the one the command line is
typed in for the operator's own (`Common`).
"""

from pathlib import PurePosixPath
from typing import ClassVar, Literal
lazy from pathlib import Path

from pydantic import TypeAdapter

import lup
from lup.core.command_line.filled import Common, Repository
from lup.core.doors.done import Done
from lup.core.doors.door import RefusedError
from lup.core.doors.events import Event
from lup.core.doors.parties import Machine, Operator
from lup.core.doors.parts import Data, Part
from lup.core.running.plan import Name, Plan
from lup.core.types import Model
from lup.machine.trees import Change, Commit, Comparing, Holding, Trees


class Approving(Model):
    """A commit of a repository's to approve to run, and where git keeps the repository, whose history says whether what runs holds it already."""

    commit: Commit
    repository: Repository
    common: Common
    """The repository's common git directory."""


class CommitApproved(Done):
    """A commit of a repository's the operator approved to run."""

    line: ClassVar[str] = "approved {commit:.12} of {repository} to run"
    commit: Commit
    repository: str


class CommitDecided(Event):
    """The operator's answer on running a commit of a project: approved to run, or what runs kept rather than it.

    Told to the machine's own parts hearing it as the operator answers, so one
    composing what runs on what they approve composes it on this, as what's
    on trial does (`lup.landing`). A part hearing it reads what's approved
    from `Approvals` itself, never from this, which says only when to look.
    """

    fired: ClassVar[bool] = True
    project: Name
    commit: Commit
    approved: bool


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
    """The commit of a project the operator approved last, and how; none before their first approval."""

    commit: Commit | None = None
    how: Literal["landing", "asked"] | None = None
    """As a landing's review composed it, or as the operator approved it
    themselves, answering the question asked before it ran."""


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


def replacing(kept: list[Approval], commit: Commit) -> Commit | None:
    """Return the later commit approved since `commit` was last, one first approved after it was, which approving `commit` again would roll back; none where none was, as for a commit never approved, or for one approved again since every later one.

    >>> a, b = "a" * 40, "b" * 40
    >>> kept = [Approval(commit=a, how="asked"), Approval(commit=b, how="asked")]
    >>> replacing(kept, a) == b, replacing(kept, b)
    (True, None)
    >>> replacing([*kept, Approval(commit=a, how="landing")], b)
    """
    firsts = list(dict.fromkeys(each.commit for each in kept))
    if commit not in firsts:
        return None
    last = max(at for at, each in enumerate(kept) if each.commit == commit)
    later = [
        each.commit
        for each in kept[last + 1 :]
        if firsts.index(each.commit) > firsts.index(commit)
    ]
    return later[-1] if later else None


class Approvals(Part, machine=True, shared=True, calls=[Trees]):
    """The machine's part keeping which commit of each project the operator approved to run, and what to ask them before another does."""

    records: Data
    """Each project's approvals, a JSON file each, in the order they came."""

    def kept(self, project: str) -> list[Approval]:
        """Return each approval of `project`, in the order they came."""
        file = self.records.path / f"{project}.json"
        if not file.exists():
            return []
        return APPROVALS.validate_json(file.read_bytes())

    def kept_with(self, approving: Approving, approval: Approval) -> None:
        """Keep `approval` of `approving`'s project after those before it."""
        file = self.records.path / f"{approving.repository}.json"
        kept = [*self.kept(approving.repository), approval]
        file.write_bytes(APPROVALS.dump_json(kept))

    async def rolling_back(self, approving: Approving) -> None:
        """Refuse approving `approving`'s commit where it would roll what runs back: what runs holds it in its history, other than being it, or a later commit was approved after it (`replacing`), held or not.

        Where the store no longer holds what runs, as a commit lup made that
        git pruned, its history can't be read, and `replacing` alone says.
        Raise `RefusedError` saying so, and how to go back on purpose: revert
        on the running branch, and approve that; `GitError` where git can't
        say whether what runs holds it.
        """
        kept = self.kept(approving.repository)
        if not kept:
            return
        runs = kept[-1].commit
        later = replacing(kept, approving.commit)
        held = (
            runs != approving.commit
            and (
                await Trees.in_history(
                    Holding(
                        repository=approving.repository,
                        common=approving.common,
                        ancestor=approving.commit,
                        commit=runs,
                    )
                )
            ).held
            is True
        )
        if later is None and not held:
            return
        why = (
            f"{runs:.12}, which runs, holds it already"
            if held
            else f"it was approved before {later:.12}, a later commit approved after it"
        )
        message = (
            f"{approving.commit:.12} of {approving.repository} is behind what runs: "
            f"{why}, so approving it would roll {approving.repository} back, and "
            f"{runs:.12} runs on. To go back to its code, revert what came after "
            "it on the running branch, and approve that commit"
        )
        raise RefusedError(message, about=[approving.commit])

    @lup.service
    async def landed(self, approving: Approving, by: Machine) -> None:
        """Approve the commit a landing lands, as the operator's yes to its review says: the machine's code that lands it records it here.

        Never refused as a rollback: what the trial composes goes back where
        the operator takes a branch out of it, as their own act.
        """
        del by
        self.kept_with(approving, Approval(commit=approving.commit, how="landing"))

    @lup.service
    async def granted(self, approving: Approving, by: Machine) -> None:
        """Approve a commit as the operator did, answering its question where it waited on them (`Reviews.yes`): the machine's code offering it records it here.

        Raise `RefusedError` where what runs holds it, or a later commit was
        approved after it, which approving it would roll back.
        """
        del by
        await self.approved_by_them(approving)

    @lup.command
    async def approve(self, approving: Approving, by: Operator) -> CommitApproved:
        """Approve a commit of a project to run.

        As you answer the question asked before it runs. Refused where what
        runs holds it in its history, or a later commit was approved after it:
        approving it would roll back what runs. To go back on purpose, revert
        on the running branch, and approve that.
        """
        del by
        await self.approved_by_them(approving)
        return CommitApproved(commit=approving.commit, repository=approving.repository)

    async def approved_by_them(self, approving: Approving) -> None:
        """Keep the operator's own approval of `approving`'s commit, where it doesn't roll what runs back (`rolling_back`), and tell the machine's parts hearing it (`CommitDecided`), as what's on trial composes on it.

        What they make of it is theirs: the approval stands whatever they
        answer, and one that can't be told, as where the loader approves
        before the machine's up, reads it from here as it next composes.
        """
        await self.rolling_back(approving)
        self.kept_with(approving, Approval(commit=approving.commit, how="asked"))
        await lup.heeded(
            CommitDecided(
                project=approving.repository, commit=approving.commit, approved=True
            )
        )

    @lup.service
    async def approval(self, asking: Asking, by: Machine) -> Approved:
        """Return the commit of a project the operator approved last, the last of its approvals kept, which is what of it runs, and how it was approved; none before their first approval."""
        del by
        kept = self.kept(asking.project)
        if not kept:
            return Approved()
        return Approved(commit=kept[-1].commit, how=kept[-1].how)

    @lup.service
    async def question(self, questioning: Questioning, by: Machine) -> Question:
        """Say what to ask the operator before a project's commit runs: what changed since the commit approved last, read from each object's own bytes, what of it a part holding something runs, and whether the dependencies changed.

        Raise `TreeError` where an object can't be read or isn't what its id
        says.
        """
        del by
        approved = await self.approval(Asking(project=questioning.project), Machine())
        return await compared(questioning, approved.commit)


async def compared(questioning: Questioning, before: Commit | None) -> Question:
    """Say what changed in `questioning`'s project from `before` to its tip, as its question asks it: each file, those a part holding something runs, and whether the dependencies changed, read from each object's own bytes (`Trees.compared`).

    Raise `TreeError` where an object can't be read or isn't what its id says.
    """
    changed = await Trees.compared(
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
        changes=changed.changes,
        holding=holding_of(changed.changes, questioning.plan),
        dependencies=any(
            each.path.name in ["uv.lock", "pyproject.toml"] for each in changed.changes
        ),
    )
