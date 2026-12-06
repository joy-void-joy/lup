"""`Landings`: the machine's part keeping each project's landings and what's on trial, computing what runs, and accepting a branch onto the integration branch.

A landing is a branch an agent says is done: it holds the integration branch's
tip and the gate passed on its files. It waits on the operator's review; their
yes puts it on trial, and the project runs `live`, the integration branch with
each branch on trial they picked merged in, at the tip they reviewed. Once
they've lived with it, they accept it onto the integration branch, which this
part pushes as they would. It's the machine's own, since only the machine's
parts read the repository's store hash-checked, record an approval and restart
a project's containers (`README.md` here).

What runs is built on the local integration branch, as the operator approved
it, not on the remote's: a commit they approved before pushing it runs on,
and an accept, which merges onto the remote's tip since that's what it pushes,
meets it there (`Landings.based`, `Landings.live`). Rooms write the store and
can move the local branch, so a tip of it the operator hasn't approved isn't
run: lup asks them, as for any change of the running branch. Nor is an accept
merged onto a remote's tip holding commits they haven't approved, which it
would run once pushed: it waits on their review of them, through the same
question, and goes on once they approve it (`Landings.unreviewed`).
"""

import asyncio
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import ClassVar, Literal

from pydantic import TypeAdapter
from tenacity import (
    AsyncRetrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

import lup
from lup.code_rules import Defer, changed_deferrals
from lup.core.command_line.filled import Repository
from lup.core.doors.done import Done
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Agent, Codebase, Operator
from lup.core.doors.parts import Data, Part, Program
from lup.core.programs.git import Entry, Git, Store
from lup.core.shell.blocks import (
    Blocks,
    Fold,
    Line,
    Markdown,
    Offer,
    Span,
    Viewing,
    When,
)
from lup.core.types import Model
from lup.gate.checking import Run, keyed, last, passed
from lup.gate.findings import Finding
from lup.gate.layout import GateLayout
from lup.inbox.inbox import first_line
from lup.inbox.part import Inboxes
from lup.inbox.records import Item, Laid
from lup.inbox.said import Citing, FrictionSaid, Posting, Settling, Spoken
from lup.landing.merging import Composed, Unmerged, apart
from lup.machine.approvals import (
    Approvals,
    Approved,
    Approving,
    Asking,
    CommitDecided,
)
from lup.machine.projects import Locating, Opening, Projects
from lup.machine.reviews import Questioned, Reviews
from lup.machine.rooms.part import Rooms, Unattended, mounted
from lup.machine.trees import Commit
from lup.remote import remotes
from lup.remote.remotes import (
    Fetching,
    Lease,
    Listing,
    Remotes,
    Update,
    Updates,
)
from lup.review import LandingFiles
from lup.review.following import Following
lazy from lup.landing.module import Landing

LUP = "lup <lup@localhost>"
"""Who a commit of `live` is by: lup's own, never pushed."""


class LandingAsked(Model):
    """A branch an agent lands: who, which branch, what its merge says, and the integration branch and remote it lands on, as the project's landing module says."""

    agent: Agent
    branch: str
    message: str
    """What the merge onto the integration branch will say: what changed and
    why, how it was tested."""
    integration: str = "dev"
    remote: str = "origin"
    released: str = "main"
    """The branch a release lands on, which only the operator merges into, so
    no branch of that name lands."""


class Wanted(Model):
    """An agent asking the operator to accept a branch on trial, and why."""

    agent: Agent
    why: str
    item: int | None = None
    """The number of the item asking, in the agent's conversation, which the
    operator's Space d on accepts the branch; none for an ask kept before
    asking posted one."""


class Deferred(Model):
    """A `# lup: defer` a landing adds, removes or rewords: the work left undone that lands with it, in its file."""

    path: str
    """The file, from the repository's root."""
    how: Literal["adds", "removes", "rewords"]
    defer: Defer
    """The deferral as the branch's tip says it; as the integration branch did,
    where the branch removes it."""

    def said(self) -> str:
        """Say it in a line: what the branch does to it, where, what tracks it, and why.

        >>> Deferred(path="a.py", how="adds", defer=Defer(line=3, column=1, why="later", issue=12)).said()
        'adds a.py:3, #12: later'
        """
        tracked = (
            f"#{self.defer.issue}"
            if isinstance(self.defer.issue, int)
            else self.defer.issue or f"when {self.defer.when}"
        )
        return f"{self.how} {self.path}:{self.defer.line}, {tracked}: {self.defer.why}"


class Held(Model):
    """What a branch holding an earlier tip of the integration branch holds of it, and lup's merge of it onto today's tip, which the gate runs on as it lands."""

    onto: Commit
    """The commit of the integration branch it holds: its merge base with
    today's tip."""
    merge: Commit
    """lup's merge of it onto today's tip, never pushed: its files are what
    the gate runs on."""


class Gated(Model):
    """How the gate went on a merge lup made: whether it passed, the run recorded on its files where one is, and what the room said."""

    passed: bool
    run: Run | None = None
    said: str = ""

    def failed(self) -> str:
        r"""Say what failed, a line each: each step that failed and what it said, or what the room said where no run says.

        >>> Gated(passed=False, said="no node").failed()
        '\n- no node'
        """
        if self.run is None:
            return f"\n- {self.said}"
        return "".join(
            f"\n- {each.name}: {each.said}"
            for each in self.run.steps
            if not each.passed
        )


class Verdicts(Model):
    """How the gate went on each merge of a project's lup ran it on itself, by what a pass is keyed on: its files and the repository's own layer of the declaration (`keyed`)."""

    passed: dict[str, bool] = {}


class Vetted(Model):
    """A branch as `land` found it before its merge's gate: where its project is, the trial it lands in, its tip and files, what it holds of the integration branch, the gate's pass on its files, and lup's merge of it where it doesn't hold today's tip."""

    opening: Opening
    trial: Trial
    tip: Commit
    tree: str
    onto: Commit
    run: Run
    merge: Commit | None = None


class Landed(Model):
    """A branch landed, as this part keeps it."""

    branch: str
    tip: Commit
    """The commit it landed at, last."""
    onto: Commit
    """The commit of the integration branch it holds, which its review and
    deferrals are read against: the tip on the remote as it landed, or the last
    of it the branch merged in, where it merges onto that tip cleanly."""
    agent: Agent
    message: str
    at: datetime
    reviewed: Commit | None = None
    """The tip the operator said yes to, which `live` runs; none before."""
    against: str | None = None
    """Where it landed again on top of the tip the operator said yes to, the
    tree git's own merge of that tip onto `onto` makes, conflict markers and
    all, which its review is read against: what's new since their yes, a
    conflict's resolution among it. None where its review is read against
    `onto`, the whole branch."""
    picked: bool = True
    """Whether `live` runs it while it's on trial: the operator's toggle."""
    queued: datetime | None = None
    """When the operator accepted it, which the queue takes what waits to be
    accepted in the order of; none where it doesn't wait to be."""
    refused: str | None = None
    """Why accepting it last didn't put it on the integration branch: the files
    it conflicts in, or what failed the gate on its merge, told to its agent;
    none where it wasn't refused."""
    wanted: list[Wanted] = []
    ended: Literal["accepted", "dropped"] | None = None
    item: int | None = None
    """The number of the item that waits on the operator in the agent's
    conversation for its last landing; none before it's posted."""
    deferrals: list[Deferred] = []
    """The `# lup: defer` comments its tip adds, removes and rewords against
    the integration branch's tip it holds, in its Python files."""
    findings: list[Finding] = []
    """What the gate's steps found without failing on its tip, which its
    landing files as frictions."""
    filed: list[str] = []
    """What came of filing each of `findings` as its landing came, a line
    each: kept with nothing, said to the agent landing it."""

    def waiting(self) -> bool:
        """Say whether it waits on the operator's review: landed at a tip they haven't said yes to."""
        return self.ended is None and self.tip != self.reviewed

    def on_trial(self) -> bool:
        """Say whether it's on trial: said yes to, and neither accepted nor dropped."""
        return self.ended is None and self.reviewed is not None


class Unreviewed(Model):
    """A tip of the integration branch on the remote holding commits the operator hasn't approved, and the machine's item asking their approval of it, which the queue waits on before merging onto it."""

    tip: Commit
    item: int


class Trial(Model):
    """A project's landings, and what it runs.

    Its integration branch, remote and release branch are set by its first
    landing, and a later one naming others is refused: the code asking is the
    project's, whatever runs in its container, so it doesn't move where the
    operator's accept pushes.
    """

    integration: str = "dev"
    remote: str = "origin"
    released: str = "main"
    landings: list[Landed] = []
    accepted: Commit | None = None
    """The integration branch's tip this part last pushed, which the operator
    accepted; none before their first accept."""
    base: Commit | None = None
    """The commit of the integration branch `live` was last built on, which
    the operator approved: the local integration branch's tip as they
    approved it, or the merge this part pushed on their accept; none before
    the first yes (`Landings.based`)."""
    live: Commit | None = None
    """What lup last computed for the project to run: `base`, with the merge
    this part last pushed where `base` doesn't hold it, and each branch on
    trial picked merged in; none before the first yes. `ran` approves it, as
    it's made of what the operator approved and reviewed alone. What runs is
    the commit they approved last (`Approvals.approval`), which is this: a
    commit they approve themselves, through the machine's question, is built
    on as this part hears it (`Landings.decided`), with what's on trial."""
    out: list[Unmerged] = []
    """Each branch on trial and picked that `live` leaves out, as it doesn't
    merge with what's before it."""
    awaits: Unreviewed | None = None
    """The integration branch's tip on the remote the queue waits on the
    operator's review of before merging anything onto it, and the item
    asking; none where it waits on none."""
    kept: Commit | None = None
    """The commit the operator last kept what runs rather than, through the
    machine's question: the local integration branch at it isn't run, and
    isn't asked of again as the trial changes, only once it moves."""

    def landing(self, branch: str) -> Landed:
        """Return the landing of `branch`, which hasn't ended; raise `RefusedError` where there's none."""
        found = next(
            (
                each
                for each in self.landings
                if each.branch == branch and each.ended is None
            ),
            None,
        )
        if found is None:
            message = f"no landing of {branch} waits or is on trial"
            raise RefusedError(message, about=[branch])
        return found

    def with_landing(self, landed: Landed) -> Trial:
        """Return this trial with `landed` in place of the landing of its branch that hasn't ended, or added."""
        kept = [
            each
            for each in self.landings
            if each.branch != landed.branch or each.ended is not None
        ]
        return self.model_copy(update={"landings": [*kept, landed]})


TRIALS = TypeAdapter(Trial)


class Naming(Model):
    """A landing, by its branch and its repository."""

    branch: str
    repository: Repository


class Reviewing(Model):
    """A landing the operator says yes to, at the tip whose review they read: a tip landed since is another review."""

    branch: str
    tip: Commit
    repository: Repository


class TrialOf(Model):
    """A repository whose landings to show."""

    repository: Repository


class Wanting(Model):
    """An agent asking for a branch on trial to be accepted, and why."""

    agent: Agent
    branch: str
    why: str


class Live(Model):
    """What a project runs once `live` is computed: its commit, the branches merged into it, and those left out."""

    commit: Commit
    merged: list[str] = []
    out: list[Unmerged] = []


class LeftOut(Done):
    """A branch on trial left out of what runs, and why."""

    line: ClassVar[str] = "{branch} is left out of what runs: {why}"
    branch: str
    why: str


class RunsAsItWas(Done):
    """What a project runs, unchanged, since what it would run can't be computed."""

    line: ClassVar[str] = "what runs stays as it was: {why}"
    why: str


class AwaitsReview(Done):
    """A commit of the integration branch that moved without the operator's review, which lup asks them about before running it: in the project's inbox, by its item."""

    line: ClassVar[str] = (
        "{integration} moved to {tip} without your review: lup asks you before "
        "running it, @{item}"
    )
    integration: str
    tip: Commit
    item: int


class Unasked(Done):
    """A commit of the integration branch that moved without the operator's review, which lup didn't run, and couldn't ask them about."""

    line: ClassVar[str] = (
        "{integration} moved to {tip} without your review, which lup runs once "
        "you approve it, and couldn't ask you: {why}"
    )
    integration: str
    tip: Commit
    why: str


class RunsOnceOpen(Done):
    """What a project runs, approved, once it opens, and why it didn't."""

    line: ClassVar[str] = "{repository} runs {commit} once it opens: {why}"
    repository: str
    commit: Commit
    why: str


class RunsAt(Done):
    """What a project runs, opened at it."""

    line: ClassVar[str] = "{repository} runs {commit}"
    repository: str
    commit: Commit


type Outcome = RunsAsItWas | RunsOnceOpen | RunsAt
"""What came of a change to a project's trial for what it runs."""


class Effect(Model):
    """What a change to a project's trial did to what it runs: how it runs, each branch left out, and the integration branch's tip it didn't run, unreviewed."""

    runs: Outcome
    left_out: list[LeftOut] = []
    asked: AwaitsReview | Unasked | None = None


class Based(Model):
    """What a project's trial is built on: the commit of the integration branch the operator approved, none where none is known; and the local integration branch's tip, where it moved past it without their review."""

    base: Commit | None = None
    moved: Commit | None = None


class OnTrial(Done, Effect):
    """A branch put on trial, at the tip whose review the operator read."""

    line: ClassVar[str] = "{branch} is on trial"
    branch: str


class StaysOnTrial(Done, Effect):
    """A branch landed again changing nothing beyond git's own merge of the integration branch into the tip the operator said yes to: on trial at its new tip, their yes carried over."""

    line: ClassVar[str] = (
        "{branch} landed again at {tip}, changing nothing beyond git's own merge "
        "of {integration} into {reviewed}, which you said yes to: on trial at {tip}"
    )
    branch: str
    tip: Commit
    reviewed: Commit
    integration: str


class PutBack(Done, Effect):
    """A branch on trial put back into what runs."""

    line: ClassVar[str] = "{branch} runs again"
    branch: str


class TakenOut(Done, Effect):
    """A branch on trial taken out of what runs."""

    line: ClassVar[str] = "{branch} is taken out of what runs"
    branch: str


class OffTrial(Done, Effect):
    """A branch taken off trial, or a landing declined: nothing of it runs."""

    line: ClassVar[str] = "{branch} is off trial"
    branch: str


class Accepting(Model):
    """A branch on trial the operator accepts, by its branch and its repository, and whether they wait for what comes of it."""

    branch: str
    repository: Repository
    wait: bool = False
    """Wait until it's on the integration branch, or refused, and say which;
    left out, it's queued and this answers at once."""


class Queued(Done):
    """A branch waiting in its project's queue to be accepted onto the integration branch, and those before it."""

    line: ClassVar[str] = "{branch} waits to be accepted; before it: {ahead}"
    branch: str
    ahead: list[str] = []


class SentBackError(RefusedError):
    """A branch the queue can't put on the integration branch whose answer is its agent's: it conflicts, its review was read against what the integration branch doesn't hold, or its merge fails the gate."""


class UnpushedError(RefusedError):
    """A merge the remote refused, its integration branch not having moved: a value never published in it, a store reading another's objects, a credential refused. Not tried again."""


class UnreviewedError(RefusedError):
    """A branch the queue holds back, as the integration branch's tip on the remote holds commits the operator hasn't approved: it waits on their review of them, the machine's item asking (`waits`), and goes on once they approve it."""

    def __init__(
        self, message: str, *, waits: Unreviewed, about: list[str] | None = None
    ) -> None:
        """Say why it's held back, and what it waits on."""
        super().__init__(message, about=about)
        self.waits = waits
        """The tip it waits on the operator's review of, and the item asking."""


class HeldBack(Done):
    """A branch waiting to be accepted, held back until the operator approves the integration branch's tip it would merge onto, which holds commits they haven't: in the project's inbox, by its item."""

    line: ClassVar[str] = (
        "{branch} waits to be accepted until you approve {integration} at {tip}, "
        "which it merges onto, @{item}"
    )
    branch: str
    integration: str
    tip: Commit
    item: int


class UnqueuedError(RefusedError):
    """A branch that left the queue as it was being accepted: landed again since the operator's yes, taken off trial, or accepted already."""


class Awaited(Model):
    """A branch in a project's queue an accept waits on, by its project, its name, and when it was queued: accepted again after it left the queue, it's another wait."""

    project: str
    branch: str
    queued: datetime


class Unmoved(Done):
    """The repository's tracking ref of the integration branch, left where it was, and why."""

    line: ClassVar[str] = "the tracking ref stays where it was: {why}"
    why: str


class Undeleted(Done):
    """A branch accepted, left on the remote, and why."""

    line: ClassVar[str] = "{branch} stays on {remote}: {why}"
    branch: str
    remote: str
    why: str


class AcceptedOnto(Done, Effect):
    """A branch on trial accepted onto the integration branch, merged at the tip reviewed."""

    line: ClassVar[str] = "{branch} is accepted onto {integration} as {merge}"
    branch: str
    integration: str
    merge: Commit
    kept: list[Unmoved | Undeleted] = []
    """What of cleaning up after it failed, the accept standing."""


class Landings(
    Part,
    machine=True,
    shared=True,
    calls=[Approvals, Following, Inboxes, Projects, Remotes, Reviews, Rooms],
):
    """The machine's part keeping each project's landings and what's on trial, computing what it runs, and accepting a branch onto its integration branch."""

    git: Program = Program(
        name="git",
        optional=True,
        why="reads and merges a project's commits, and pushes what the operator accepts",
        install="https://git-scm.com/downloads",
    )
    records: Data
    """Each project's trial, a JSON file each."""
    changing: dict[str, asyncio.Lock] = {}
    """Each project's lock, held while its landings or trial change, so two
    changes never read the same trial and keep it one over the other, and one
    project's wait on git or its remote holds no other's."""

    queues: dict[str, asyncio.Task[None]] = {}
    """Each project's queue run apart from any call, as an accept that doesn't
    wait starts it: kept so it runs to its end."""
    gates: Data
    """How the gate went on each merge lup ran it on itself, a JSON file a
    project, which no room writes."""
    gatings: dict[str, asyncio.Lock] = {}
    """The lock each look at a merge's gate holds, by what its pass is keyed
    on, so two looks at the same files run it once."""
    module: Landing
    draining: list[str] = []
    """The projects whose queue runs, in a call or apart: one runs at a time."""
    outcomes: dict[Awaited, asyncio.Future[AcceptedOnto]] = {}
    """What came of each branch an accept waits on, answered as the queue
    takes it."""

    def lock(self, project: str) -> asyncio.Lock:
        """Return `project`'s lock, made the first time it's asked for, as anything of its landings is first touched since the machine started: its queue started again then, where a branch waits to be accepted (`resumed`)."""
        found = self.changing.get(project)
        if found is None:
            found = asyncio.Lock()
            self.changing = {**self.changing, project: found}
            self.resumed(project)
        return found

    def kept(self, project: str) -> Trial:
        """Return `project`'s trial, as kept; an empty one before its first landing."""
        file = self.records.path / f"{project}.json"
        return TRIALS.validate_json(file.read_bytes()) if file.exists() else Trial()

    def keep(self, project: str, trial: Trial) -> None:
        """Keep `trial` as `project`'s, written beside its place and moved there whole."""
        file = self.records.path / f"{project}.json"
        writing = file.with_suffix(".writing")
        writing.write_bytes(TRIALS.dump_json(trial))
        writing.replace(file)

    def repository(self, opening: Opening) -> Store:
        """Return the store of the project at `opening`'s repository, git pinned to it, read hash-checked."""
        return Git.pinned(opening.common, through=self.git)

    async def remote_tip(self, project: str, trial: Trial) -> Commit:
        """Return the integration branch's tip on the remote, fetched into the repository's store: the remote's word, never a ref a room writes, read through the project's `remote`, which holds the operator's credentials.

        Raise `RefusedError` where the remote hasn't the branch, or `remote`
        can't reach it.
        """
        ref = f"refs/heads/{trial.integration}"
        with lup.within(project):
            listed = await Remotes.listed(Listing(remote=trial.remote, for_push=True))
        tip = next((each.object for each in listed.refs if each.name == ref), None)
        if tip is None:
            message = f"{trial.remote} has no branch {trial.integration} to land on"
            raise RefusedError(message)
        with lup.within(project):
            await Remotes.fetched(
                Fetching(
                    remote=trial.remote, wanted=[remotes.Wanted(object=tip, name=ref)]
                )
            )
        return tip

    async def pushed(
        self, project: str, remote: str, update: Update, lease: str
    ) -> None:
        """Push `update` through the project's `remote`, as the machine's, leased on the tip `lease` it read, so it's refused where the remote moved since.

        Raise `RefusedError` where it's refused or fails, saying why.
        """
        with lup.within(project):
            pushed = await Remotes.pushed(
                Updates(
                    remote=remote,
                    updates=[update],
                    leases=[Lease(ref=update.destination, expected=lease)],
                )
            )
        failed = [each.error for each in pushed.updates if each.error is not None]
        if failed:
            message = "\n".join([*([pushed.said] if pushed.said else []), *failed])
            raise RefusedError(message)

    @lup.service
    async def lands(self, landing: LandingAsked, by: Codebase) -> Landed:
        """Land an agent's branch for the operator's review: the gate passed on its files, and on its merge onto the integration branch's tip on the remote, which is clean.

        A branch holding an earlier tip of the integration branch lands as one
        holding today's does, where it merges onto today's without a conflict
        and the gate passes on that merge: lup merges it apart and runs the
        gate on the merge in a room of the project's (`gated`), the call
        waiting on it, so its agent merges the integration branch in only where
        git can't, or where the merge fails the gate. The lock on the project's
        landings isn't held while the gate runs. Landing a branch again, as
        after the operator's comment, puts its new tip before them. Raise
        `RefusedError` where the project isn't registered, the branch isn't
        there, it doesn't merge cleanly onto the integration branch, or the gate
        didn't pass on its files or on its merge, each saying what to do.
        """
        project = by.repository
        async with self.lock(project):
            vetted = await self.vetted(landing, project)
        if vetted.merge is not None:
            gate = await self.gated(vetted.opening, vetted.merge, rooms=True)
            if not gate.passed:
                failed = gate.failed()
                message = (
                    f"{landing.branch} merged onto {vetted.trial.integration} at its "
                    f"tip fails the gate, though its own files pass:{failed}\nMerge "
                    f"it in (`git merge {vetted.trial.remote}/"
                    f"{vetted.trial.integration}`), fix what fails, run the gate "
                    "(`lup check`), and land again"
                )
                raise RefusedError(message, about=[landing.branch])
        async with self.lock(project):
            return await self.recorded(landing, project, vetted)

    async def vetted(self, landing: LandingAsked, project: str) -> Vetted:
        """Return `landing`'s branch as it lands, before its merge's gate: its tip holding the integration branch's tip on the remote, or merging cleanly onto it, lup's merge made, and the gate passed on its files.

        Raise `RefusedError` where the project isn't registered, the branch is
        the integration or release branch or isn't there, the project lands
        elsewhere, it doesn't merge cleanly, or the gate didn't pass on its
        files: where it doesn't hold the integration branch's tip on the
        remote, that refusal says to merge it in first, as a branch behind it
        runs a `lup check` of its own, which may record its pass where `land`
        doesn't look.
        """
        opening = await Projects.registered(Asking(project=project))
        git = self.repository(opening)
        if landing.branch in [landing.integration, landing.released]:
            message = (
                f"{landing.branch} is the integration branch or the release "
                "branch, which only the operator moves: land a branch of your own"
            )
            raise RefusedError(message)
        kept = self.kept(project)
        asked = [landing.integration, landing.remote, landing.released]
        if kept.landings and asked != [kept.integration, kept.remote, kept.released]:
            message = (
                f"{project} lands on {kept.integration} at {kept.remote}, "
                f"{kept.released} its release branch: a landing naming others "
                "is refused, as where the operator's accept pushes is theirs"
            )
            raise RefusedError(message)
        tip = await git.branch(landing.branch)
        trial = kept.model_copy(
            update={
                "integration": landing.integration,
                "remote": landing.remote,
                "released": landing.released,
            }
        )
        tree = await git.tree(tip)
        layered = await Projects.layered(Asking(project=project))
        run = passed(GateLayout(common=opening.common), keyed(tree, layered.own))
        dev = await self.remote_tip(project, trial)
        holds = await git.holds(dev, tip)
        if run is None:
            upstream = f"{trial.remote}/{trial.integration}"
            behind = (
                ""
                if holds
                else (
                    f"merge {upstream} in (`git merge {upstream}`), since "
                    f"{landing.branch} is behind it and its own `lup check` may "
                    "record a pass `land` doesn't find, then "
                )
            )
            message = (
                f"the gate hasn't passed on {landing.branch}'s files at {tip}: "
                f"{behind}commit everything, run `lup check` in its worktree, and "
                "land again"
            )
            raise RefusedError(message)
        if holds:
            return Vetted(
                opening=opening, trial=trial, tip=tip, tree=tree, onto=dev, run=run
            )
        held = await self.held(opening, trial, landing.branch, tip, dev)
        return Vetted(
            opening=opening,
            trial=trial,
            tip=tip,
            tree=tree,
            onto=held.onto,
            run=run,
            merge=held.merge,
        )

    async def recorded(
        self, landing: LandingAsked, project: str, vetted: Vetted
    ) -> Landed:
        """Keep `landing` as `vetted` found it, in the project's trial as it is when it's kept: waiting on the operator's review, or, where it changes nothing beyond git's own merge of the integration branch into the tip they said yes to, on trial at its new tip, their yes carried over."""
        git = self.repository(vetted.opening)
        tip, onto = vetted.tip, vetted.onto
        kept = self.kept(project)
        settings = [
            vetted.trial.integration,
            vetted.trial.remote,
            vetted.trial.released,
        ]
        if kept.landings and settings != [
            kept.integration,
            kept.remote,
            kept.released,
        ]:
            message = (
                f"{project} lands on {kept.integration} at {kept.remote}, "
                f"{kept.released} its release branch, as a landing kept while this "
                "one was gated says: land again"
            )
            raise RefusedError(message)
        trial = kept.model_copy(
            update={
                "integration": vetted.trial.integration,
                "remote": vetted.trial.remote,
                "released": vetted.trial.released,
            }
        )
        before = next(
            (
                each
                for each in trial.landings
                if each.branch == landing.branch and each.ended is None
            ),
            None,
        )
        reviewed = None if before is None else before.reviewed
        against = (
            await self.remerged(vetted.opening, onto, reviewed)
            if reviewed is not None
            and reviewed != tip
            and await git.holds(reviewed, tip)
            else None
        )
        carried = reviewed is not None and (reviewed == tip or against == vetted.tree)
        landed = Landed(
            branch=landing.branch,
            tip=tip,
            onto=onto,
            agent=landing.agent,
            message=landing.message,
            at=datetime.now(UTC),
            deferrals=await deferred(git, onto, tip),
            findings=[found for step in vetted.run.steps for found in step.findings],
            reviewed=tip if carried else reviewed,
            against=None if carried else against,
            picked=True if before is None else before.picked,
            wanted=[] if before is None else before.wanted,
            queued=None if before is None or not carried else before.queued,
        )
        if carried and before is not None and reviewed is not None:
            landed = landed.model_copy(update={"item": before.item})
            effect = await self.ran(project, trial.with_landing(landed))
            stays = StaysOnTrial(
                branch=landing.branch,
                tip=tip,
                reviewed=reviewed,
                integration=trial.integration,
                **dict(effect),
            )
            await self.settled(project, before, stays, item_laid(project, landed))
        else:
            if before is not None and before.queued is not None:
                message = (
                    f"{landing.branch} landed again, at {tip}, before it was accepted"
                )
                self.answered(
                    Awaited(
                        project=project, branch=landing.branch, queued=before.queued
                    ),
                    UnqueuedError(message, about=[landing.branch]),
                )
            if before is not None and before.item is not None:
                await self.settled(
                    project,
                    before,
                    f"landed again, at {tip}",
                    superseded(project, before.branch, tip),
                )
            posted = await Inboxes.post(
                Posting.of(
                    WaitsOnReview,
                    Waited(branch=landing.branch, tip=tip),
                    by=landing.agent,
                    repository=project,
                    text=f"`{landing.branch}` waits on your review.\n\n{landing.message}",
                )
            )
            landed = landed.model_copy(update={"item": posted.number})
            self.keep(project, trial.with_landing(landed))
        filed = [
            await filed_as(project, each, landing.agent) for each in landed.findings
        ]
        return landed.model_copy(update={"filed": filed})

    @lup.service
    async def wants(self, wanting: Wanting, by: Codebase) -> str:
        """Ask the operator to accept a branch on trial, saying why: an item of its own in the agent's conversation, opening on the branch's review, whose Space d accepts it, and the ask on the branch's line in what's on trial.

        The agent asking again answers their ask before, the later one in its
        place. Raise `RefusedError` where the branch isn't on trial.
        """
        project = by.repository
        async with self.lock(project):
            trial = self.kept(project)
            landed = trial.landing(wanting.branch)
            if not landed.on_trial():
                message = f"{wanting.branch} isn't on trial: it waits on the operator's review"
                raise RefusedError(message, about=[wanting.branch])
            posted = await Inboxes.post(
                Posting.of(
                    WantsMerge,
                    Merging(branch=wanting.branch, integration=trial.integration),
                    by=wanting.agent,
                    repository=project,
                    text=(
                        f"Asks to merge `{wanting.branch}` into "
                        f"{trial.integration}: {wanting.why}"
                    ),
                )
            )
            before = [each for each in landed.wanted if each.agent == wanting.agent]
            for each in before:
                await self.answered_want(
                    project, landed, each, f"asked again, @{posted.number}"
                )
            asked = landed.model_copy(
                update={
                    "wanted": [
                        *(each for each in landed.wanted if each not in before),
                        Wanted(
                            agent=wanting.agent, why=wanting.why, item=posted.number
                        ),
                    ]
                }
            )
            self.keep(project, trial.with_landing(asked))
            return (
                f"asked to merge {wanting.branch}, @{posted.number}: you're told "
                f"once it's on {trial.integration}"
            )

    @lup.on(CommitDecided)
    async def decided(self, decided: CommitDecided) -> None:
        """Hear the operator approve a commit of a project to run, or keep what runs rather than it: approved, what's on trial runs on it, composed as `composed` does and approved the same way, the project opened by whoever approved it, and a queue held back on their review goes on; kept rather than the tip the queue waits on, each branch waiting to be accepted is refused (`declined`).

        What's approved is read from `Approvals`, never from the event, which
        says only when to look: the queue started again reads whether the tip
        it waits on is approved by then, and waits on it again where it isn't, as
        where the operator approved another commit. A project with nothing on
        trial composes nothing, the commit approved running as it stands; one
        whose trial can't be composed, git failing say, runs it alone until
        its trial next changes, which composes it again. A tip kept rather
        than approved isn't asked of again as the trial changes (`Trial.kept`).
        """
        project = decided.project
        async with self.lock(project):
            trial = self.kept(project)
            held = trial.awaits
            declining = (
                held is not None and not decided.approved and held.tip == decided.commit
            )
            if declining:
                trial = trial.model_copy(update={"awaits": None})
                self.keep(project, trial)
            declined = self.queued(project) if declining else []
            if not decided.approved:
                trial = trial.model_copy(update={"kept": decided.commit})
                self.keep(project, trial)
            if decided.approved and any(each.on_trial() for each in trial.landings):
                try:
                    opening = await Projects.registered(Asking(project=project))
                    await self.composed(project, trial, opening)
                except RefusedError:
                    pass
        if decided.approved and held is not None:
            self.queue(project)
        for each in declined:
            await self.declined(project, each, trial.integration, decided.commit)

    async def declined(
        self, project: str, landed: Landed, integration: str, tip: Commit
    ) -> None:
        """Refuse accepting `landed`, which waited on the operator's review of the integration branch's tip `tip`, as they kept what runs rather than approve it: said on its line and to whoever asked for it, the `accept` waiting on it refused, and it stays on trial; its agent isn't told, as it's nothing of theirs to do."""
        if landed.queued is None:
            return
        why = (
            f"you kept what runs rather than approve {integration} at {tip}, which "
            "accepting it merges onto: approve that, or put back what you approve, "
            "and accept it again"
        )
        await self.refused(project, landed.branch, landed.queued, why, told=False)
        self.answered(
            Awaited(project=project, branch=landed.branch, queued=landed.queued),
            RefusedError(why, about=[landed.branch]),
        )
        await self.settled_wants(
            project, landed, f"{landed.branch} isn't on {integration}: {why}"
        )

    @lup.command(verb="done", says="put it on trial")
    async def yes(self, reviewing: Reviewing, by: Operator) -> OnTrial:
        """Put a branch on trial, at the tip whose review you read.

        Your lup runs it, saying yes to its review. Refused where the branch landed again since, at a tip whose review you
        haven't read.
        """
        del by
        async with self.lock(reviewing.repository):
            trial = self.kept(reviewing.repository)
            landed = trial.landing(reviewing.branch)
            if landed.tip != reviewing.tip:
                message = (
                    f"{reviewing.branch} landed again since, at {landed.tip}: read "
                    "its review there before saying yes"
                )
                raise RefusedError(message, about=[reviewing.branch])
            yes = landed.model_copy(update={"reviewed": landed.tip, "against": None})
            trial = trial.with_landing(yes)
            effect = await self.ran(reviewing.repository, trial)
            done = OnTrial(branch=reviewing.branch, **dict(effect))
            await self.settled(
                reviewing.repository, landed, done, item_laid(reviewing.repository, yes)
            )
            return done

    @lup.command(verb="toggle", says="run it or not")
    async def toggle(self, naming: Naming, by: Operator) -> PutBack | TakenOut:
        """Take a branch on trial out of what runs, or put it back.

        Your lup runs what's left.
        """
        del by
        async with self.lock(naming.repository):
            trial = self.kept(naming.repository)
            landed = trial.landing(naming.branch)
            picked = not landed.picked
            trial = trial.with_landing(landed.model_copy(update={"picked": picked}))
            effect = await self.ran(naming.repository, trial)
            if picked:
                return PutBack(branch=naming.branch, **dict(effect))
            return TakenOut(branch=naming.branch, **dict(effect))

    @lup.command(verb="decline", says="take it off trial")
    async def drop(self, naming: Naming, by: Operator) -> OffTrial:
        """Take a branch off trial, or decline its landing.

        Nothing of it runs, and it's left as it is.
        """
        del by
        async with self.lock(naming.repository):
            trial = self.kept(naming.repository)
            landed = trial.landing(naming.branch)
            dropped = landed.model_copy(update={"ended": "dropped"})
            trial = trial.with_landing(dropped)
            if landed.queued is not None:
                message = f"{naming.branch} was taken off trial before it was accepted"
                self.answered(
                    Awaited(
                        project=naming.repository,
                        branch=naming.branch,
                        queued=landed.queued,
                    ),
                    UnqueuedError(message, about=[naming.branch]),
                )
            effect = await self.ran(naming.repository, trial)
            done = OffTrial(branch=naming.branch, **dict(effect))
            await self.settled(
                naming.repository, landed, done, item_laid(naming.repository, dropped)
            )
            await self.settled_wants(naming.repository, landed, done)
            return done

    @lup.command(verb="done", says="accept it onto the integration branch")
    async def accept(self, accepting: Accepting, by: Operator) -> AcceptedOnto | Queued:
        """Accept a branch on trial onto the integration branch.

        It waits in the project's queue, which takes each branch you accept in
        the order you accepted them, one at a time: it merges the tip you
        reviewed onto the integration branch as it stands, runs the gate on the
        merge, pushes it as you would, and deletes the branch on the remote
        where it's there at that tip. Where the merge conflicts or fails the
        gate, it's told to the branch's agent, who merges the integration
        branch in and lands it again, and it stays on trial. Where the
        integration branch holds commits you haven't approved, as a push from
        outside the queue, nothing is merged onto them: it waits on your review
        of them, lup's item in the project's inbox, cited on its line and told
        to whoever asked for it, and goes on once you approve them there; kept
        rather than approved, it's refused, saying why. With `wait`, this
        answers once it's on the integration branch, or says why not;
        otherwise at once. Refused where it waits on your review, or landed
        again since your yes.
        """
        del by
        project = accepting.repository
        async with self.lock(project):
            trial = self.kept(project)
            landed = trial.landing(accepting.branch)
            if landed.reviewed is None:
                message = (
                    f"{accepting.branch} waits on your review: say yes to it first"
                )
                raise RefusedError(message, about=[accepting.branch])
            if landed.tip != landed.reviewed:
                message = (
                    f"{accepting.branch} landed again since your yes, at {landed.tip}: "
                    "say yes to its review there first, or take it off trial"
                )
                raise RefusedError(message, about=[accepting.branch])
            stamp = landed.queued or datetime.now(UTC)
            ahead = [
                each.branch
                for each in trial.landings
                if each.ended is None
                and each.queued is not None
                and each.queued < stamp
            ]
            if landed.queued is None:
                queued = landed.model_copy(update={"queued": stamp, "refused": None})
                self.keep(project, trial.with_landing(queued))
                waits = Queued(branch=accepting.branch, ahead=ahead)
                await self.settled_wants(project, landed, waits)
            if not accepting.wait:
                self.queue(project)
                return Queued(branch=accepting.branch, ahead=ahead)
            waited = Awaited(project=project, branch=accepting.branch, queued=stamp)
            outcome = self.outcomes.get(waited)
            if outcome is None:
                outcome = asyncio.get_running_loop().create_future()
                self.outcomes = {**self.outcomes, waited: outcome}
        if project not in self.draining:
            self.draining = [*self.draining, project]
            await self.accepting(project, until=waited)
        return await asyncio.shield(outcome)

    def queue(self, project: str) -> None:
        """Start `project`'s queue apart from any call where it isn't running: it accepts what waits to be accepted, one at a time, until nothing does."""
        if project not in self.draining:
            self.draining = [*self.draining, project]
            task = asyncio.get_running_loop().create_task(self.accepting(project))
            self.queues = {**self.queues, project: task}

    def resumed(self, project: str) -> None:
        """Start `project`'s queue where a branch waits to be accepted and none runs, so an accept outlives a restart: as anything of its landings is first touched since the machine started, the operator's look at what's on trial among it, the projects having opened by then, and what refuses it meanwhile tried again (`retried`)."""
        if any(each.queued is not None for each in self.queued(project)):
            self.queue(project)

    def queued(self, project: str) -> list[Landed]:
        """Return `project`'s branches waiting to be accepted, in the order the operator accepted them."""
        return sorted(
            (
                each
                for each in self.kept(project).landings
                if each.ended is None and each.queued is not None
            ),
            key=lambda each: each.queued or datetime.min.replace(tzinfo=UTC),
        )

    async def accepting(self, project: str, until: Awaited | None = None) -> None:
        """Accept what waits to be accepted in `project`, in the order the operator accepted it, one at a time: each put on the integration branch, or refused, the operator's `accept` waiting on it answered either way.

        Run apart from any call until nothing waits, or in an `accept` that
        waits where the queue isn't running, until its own branch is taken,
        what waits after it handed to a queue run apart. Only one runs for a
        project at a time, its caller marking it in `draining` before it
        starts, which it clears as it ends. Each `accept` waiting on a branch
        that left the queue meanwhile, landed again or taken off trial, is
        answered so as it ends. Held back on the operator's review
        (`held_back`), it isn't started again until they answer it
        (`decided`), or the machine starts again.
        """
        held = False
        try:
            held = await self.drained(project, until)
        finally:
            self.draining = [each for each in self.draining if each != project]
        queued = self.queued(project)
        for waited in list(self.outcomes):
            if waited.project == project and not any(
                each.branch == waited.branch and each.queued == waited.queued
                for each in queued
            ):
                message = f"{waited.branch} left the queue before it was accepted"
                self.answered(waited, UnqueuedError(message, about=[waited.branch]))
        if queued and not held:
            self.queue(project)

    def answered(self, waited: Awaited, said: AcceptedOnto | Exception) -> None:
        """Answer the `accept` waiting on `waited`, where one does: what came of it, or why it didn't reach the integration branch."""
        outcome = self.outcomes.get(waited)
        if outcome is None:
            return
        self.outcomes = {
            each: found for each, found in self.outcomes.items() if each != waited
        }
        if outcome.done():
            return
        if isinstance(said, Exception):
            outcome.set_exception(said)
        else:
            outcome.set_result(said)

    async def drained(self, project: str, until: Awaited | None) -> bool:
        """Take what waits to be accepted in `project`, one at a time, until nothing does, or `until` is taken, as `accepting` runs it; say whether it stopped held back on the operator's review of the integration branch's tip it would merge onto (`UnreviewedError`).

        What fails in taking one, beyond a refusal, is kept on its line and
        answers the `accept` waiting on it, and the queue goes on. Held back,
        nothing is answered: each branch stays queued, and goes on once the
        operator approves the tip.
        """
        while True:
            async with self.lock(project):
                waiting = self.queued(project)
            if not waiting:
                return False
            branch = waiting[0].branch
            stamp = waiting[0].queued or datetime.now(UTC)
            waited = Awaited(project=project, branch=branch, queued=stamp)
            try:
                done = await self.retried(project, branch, stamp)
            except UnreviewedError as unreviewed:
                await self.held_back(project, unreviewed.waits)
                return True
            except UnqueuedError as left:
                self.answered(waited, left)
            except SentBackError as sent:
                await self.refused(project, branch, stamp, str(sent))
                self.answered(waited, sent)
            except RefusedError as unreached:
                why = f"lup couldn't accept it: {unreached}"
                await self.refused(project, branch, stamp, why, told=False)
                self.answered(waited, unreached)
            except Exception as failed:
                why = f"lup failed accepting it: {failed!r}"
                await self.refused(project, branch, stamp, why, told=False)
                self.answered(waited, failed)
            else:
                self.answered(waited, done)
            if waited == until:
                return False

    async def held_back(self, project: str, waits: Unreviewed) -> None:
        """Keep that `project`'s queue waits on the operator's review of the integration branch's tip it would merge onto, `waits`, and tell each agent who asked for a branch in it to be accepted, citing the item asking; once for each item, however often the queue's started again."""
        async with self.lock(project):
            trial = self.kept(project)
            if trial.awaits == waits:
                return
            self.keep(project, trial.model_copy(update={"awaits": waits}))
            queued = self.queued(project)
        for each in queued:
            held = HeldBack(
                branch=each.branch,
                integration=trial.integration,
                tip=waits.tip,
                item=waits.item,
            )
            await self.settled_wants(project, each, held)

    async def unreviewed(
        self, project: str, opening: Opening, trial: Trial, dev: Commit
    ) -> Unreviewed | None:
        """Return what the integration branch's tip on the remote, `dev`, waits on before the queue merges onto it, where it holds commits the operator hasn't approved, as a push from outside the queue: their review of them, asked in the project's inbox (`asked`), comparing it with the commit of it what runs is built on; none where they approved all it holds, it being what this part last pushed, or what runs, or held by it.

        Accepting merges what the operator reviewed onto it and pushes it, so
        what runs after holds it: it's reviewed first, as any change of the
        running branch is.
        """
        if dev in [trial.accepted, trial.base]:
            return None
        approved = await Approvals.approval(Asking(project=project))
        runs = approved.commit
        git = self.repository(opening)
        if runs is not None and (dev == runs or await git.holds(dev, runs)):
            return None
        asked = await self.asked(project, opening, trial, dev, trial.base or runs)
        match asked:
            case AwaitsReview(item=item):
                return Unreviewed(tip=dev, item=item)
            case Unasked(why=why):
                message = (
                    f"{trial.integration} on {trial.remote} holds commits you "
                    f"haven't approved, at {dev}, and lup couldn't ask you to: {why}"
                )
                raise RefusedError(message)

    async def retried(
        self, project: str, branch: str, queued: datetime
    ) -> AcceptedOnto:
        """Accept `branch`, queued at `queued` (`accepted`), trying again, further apart each time, as many times as `Landing.attempts` says, where what refused it is neither the branch's nor its leaving the queue: the project not open yet as the machine starts, the remote out of reach, a room unable to run the gate.

        Raise the last refusal once that's past, or at once one that's its
        agent's to answer (`SentBackError`), its leaving the queue
        (`UnqueuedError`), the remote refusing its merge (`UnpushedError`), or
        its waiting on the operator's review (`UnreviewedError`).
        """
        async for attempt in AsyncRetrying(
            retry=retry_if_exception(
                lambda error: (
                    isinstance(error, RefusedError)
                    and not isinstance(
                        error,
                        SentBackError | UnqueuedError | UnpushedError | UnreviewedError,
                    )
                )
            ),
            wait=wait_exponential(max=self.module.pausing.total_seconds()),
            stop=stop_after_attempt(self.module.attempts),
            reraise=True,
        ):
            with attempt:
                return await self.accepted(project, branch, queued)
        message = f"{branch} was never tried"
        raise RefusedError(message)

    def taken(self, trial: Trial, branch: str, queued: datetime) -> Landed:
        """Return `branch`'s landing in `trial` as the queue took it, queued at `queued` and said yes to at its tip; raise `UnqueuedError` where it left the queue since: landed again, taken off trial, or accepted."""
        landed = next(
            (
                each
                for each in trial.landings
                if each.branch == branch and each.ended is None
            ),
            None,
        )
        if landed is None or landed.queued != queued or landed.reviewed is None:
            message = f"{branch} doesn't wait to be accepted any more"
            raise UnqueuedError(message, about=[branch])
        if landed.tip != landed.reviewed:
            message = (
                f"{branch} landed again since the operator's yes, at {landed.tip}: "
                "its review there waits on them first"
            )
            raise UnqueuedError(message, about=[branch])
        return landed

    async def accepted(
        self, project: str, branch: str, queued: datetime
    ) -> AcceptedOnto:
        """Put `branch`'s reviewed tip on `project`'s integration branch: merged onto its tip on the remote, the gate run on the merge outside the lock, by lup alone, pushed leased on that tip, merged and gated again where it moved meanwhile; then its branch deleted on the remote, what runs computed again and its agent told.

        It merges onto the remote's tip, since that's what it pushes onto,
        while what runs is built on the local integration branch the operator
        approved (`based`): the merge pushed becomes what runs is built on
        where it holds what that was, so a local branch behind it, not pulled
        yet, drops nothing; and where it doesn't, as where they approved local
        commits they hadn't pushed, what runs merges it in (`live`).

        Raise `UnqueuedError` where it left the queue (`taken`),
        `UnreviewedError` where the remote's tip holds commits the operator
        hasn't approved (`unreviewed`), and `SentBackError` where its review
        was read against what the integration branch doesn't hold, it
        conflicts, or its merge fails the gate; any other refusal where the
        remote, git or a room refuses.
        """
        while True:
            async with self.lock(project):
                trial = self.kept(project)
                landed = self.taken(trial, branch, queued)
                reviewed = landed.reviewed or landed.tip
                opening = await Projects.registered(Asking(project=project))
                git = self.repository(opening)
                dev = await self.remote_tip(project, trial)
                waits = await self.unreviewed(project, opening, trial, dev)
                if waits is None and trial.awaits is not None:
                    trial = trial.model_copy(update={"awaits": None})
                    self.keep(project, trial)
                if waits is not None:
                    message = (
                        f"{trial.integration} on {trial.remote} holds commits you "
                        f"haven't approved, at {dev}: {branch} waits on your "
                        f"approval of them before it's merged onto them, @{waits.item}"
                    )
                    raise UnreviewedError(message, waits=waits, about=[branch])
                upstream = f"{trial.remote}/{trial.integration}"
                if not await git.holds(landed.onto, dev):
                    message = (
                        f"{trial.integration} doesn't hold {landed.onto}, which "
                        f"{branch}'s review was read against: merge it in (`git "
                        f"merge {upstream}`) and land {branch} again"
                    )
                    raise SentBackError(message, about=[branch])
                merge = (
                    dev
                    if await git.holds(reviewed, dev)
                    else await self.merged(opening, trial, landed, dev)
                )
            if merge != dev:
                gate = await self.gated(opening, merge, rooms=False)
                if not gate.passed:
                    message = (
                        f"{branch} merged onto {trial.integration} at {dev} fails "
                        f"the gate:{gate.failed()}\nMerge it in (`git merge "
                        f"{upstream}`), fix what fails, run the gate (`lup check`), "
                        f"and land {branch} again"
                    )
                    raise SentBackError(message, about=[branch])
            async with self.lock(project):
                trial = self.kept(project)
                landed = self.taken(trial, branch, queued)
                if landed.reviewed != reviewed:
                    continue
                if merge != dev:
                    try:
                        await self.pushed(
                            project,
                            trial.remote,
                            Update(
                                source=merge,
                                destination=f"refs/heads/{trial.integration}",
                            ),
                            dev,
                        )
                    except RefusedError as unpushed:
                        if await self.remote_tip(project, trial) != dev:
                            continue
                        raise UnpushedError(str(unpushed), about=[branch]) from unpushed
                accepted = landed.model_copy(
                    update={"ended": "accepted", "queued": None}
                )
                try:
                    onto = trial.base is None or await git.holds(trial.base, merge)
                except RefusedError:
                    onto = False
                trial = trial.with_landing(accepted).model_copy(
                    update={
                        "accepted": merge,
                        "base": merge if onto else trial.base,
                    }
                )
                self.keep(project, trial)
                cleaned = await self.cleaned(project, git, trial, landed, merge)
                try:
                    effect = await self.ran(project, trial)
                except RefusedError as unrun:
                    effect = Effect(runs=RunsAsItWas(why=str(unrun)))
                done = AcceptedOnto(
                    branch=branch,
                    integration=trial.integration,
                    merge=merge,
                    kept=cleaned,
                    **dict(effect),
                )
                await self.settled(project, landed, done, item_laid(project, accepted))
                await self.settled_wants(project, landed, done)
                return done

    async def refused(
        self,
        project: str,
        branch: str,
        queued: datetime,
        why: str,
        *,
        told: bool = True,
    ) -> None:
        """Take `branch`, queued at `queued`, out of `project`'s queue, saying why on its line in what's on trial, and, where `told`, tell its agent, which starts their session again where it ended, so they merge the integration branch in and land it again; nothing where it left the queue meanwhile."""
        async with self.lock(project):
            trial = self.kept(project)
            landed = next(
                (
                    each
                    for each in trial.landings
                    if each.branch == branch
                    and each.ended is None
                    and each.queued == queued
                ),
                None,
            )
            if landed is None:
                return
            left = landed.model_copy(update={"queued": None, "refused": why})
            self.keep(project, trial.with_landing(left))
        if told:
            said = (
                f"The operator accepted {branch}, and lup couldn't put it on "
                f"{trial.integration}: {why}"
            )
            await self.settled(project, landed, said, item_laid(project, left))
            await self.settled_wants(
                project, landed, f"{branch} isn't on {trial.integration} yet: {why}"
            )

    async def settled(
        self, project: str, landed: Landed, said: Done | str, laid: Laid
    ) -> None:
        """Tell the agent who landed `landed` what came of it, `said`, in the lines the operator reads of it where it's what the operator did, answering its item so it waits no more, and laid out from then on as `laid` says, as the landing stands after (`item_laid`): so `lup done` on it, or Space d, does what can be done with it next; nothing where it has none."""
        if landed.item is not None:
            text = said if isinstance(said, str) else said.shown().text()
            await Inboxes.settle(
                Settling(repository=project, item=landed.item, text=text, laid=laid)
            )

    async def settled_wants(
        self, project: str, landed: Landed, said: Done | str
    ) -> None:
        """Tell each agent who asked for `landed` to be accepted what came of it, `said`, answering their ask so it waits no more."""
        for each in landed.wanted:
            await self.answered_want(project, landed, each, said)

    async def answered_want(
        self, project: str, landed: Landed, wanted: Wanted, said: Done | str
    ) -> None:
        """Tell the agent who asked for `landed` to be accepted, as `wanted` says, what came of it, `said`, answering their ask, laid out from then on offering nothing; nothing where their ask has no item."""
        if wanted.item is not None:
            text = said if isinstance(said, str) else said.shown().text()
            naming = Naming(repository=project, branch=landed.branch)
            await Inboxes.settle(
                Settling(
                    repository=project,
                    item=wanted.item,
                    text=text,
                    laid=Laid(
                        fold="landing",
                        summary=f"{landed.branch}: {first_line(text)}",
                        opens=Viewing.of(Landings.review, naming, module=Landing.name),
                    ),
                )
            )

    async def held(
        self, opening: Opening, trial: Trial, branch: str, tip: Commit, dev: Commit
    ) -> Held:
        """Return the commit of the integration branch `branch`'s `tip` holds, which doesn't hold its tip on the remote, `dev`, and lup's merge of `tip` onto `dev`, made apart and kept in the repository's store, by lup and never pushed: where `tip` merges onto `dev` without a conflict.

        Raise `RefusedError` where it doesn't, naming the files it conflicts in,
        or where it shares no single base with `dev`, saying what to do.
        """
        merge_in = (
            f"merge it in (`git merge {trial.remote}/{trial.integration}`), resolve "
            "it, run the gate (`lup check`), and land again"
        )
        async with apart(self.git, opening.common) as store:
            composed = await store.merged(dev, {branch: tip})
            match composed:
                case Unmerged(files=[], why=why):
                    message = (
                        f"{branch} doesn't merge onto {trial.integration} at {dev}, "
                        f"as {why}: {merge_in}"
                    )
                    raise RefusedError(message, about=[branch])
                case Unmerged(files=files):
                    named = ", ".join(str(each) for each in files)
                    message = (
                        f"{branch} conflicts with {trial.integration} at {dev}, in "
                        f"{named}: {merge_in}"
                    )
                    raise RefusedError(message, about=[branch, *map(str, files)])
                case Composed(tree=tree):
                    [base] = await store.repository.bases(tip, [dev])
                    merge = await store.committed(
                        await store.kept(tree),
                        [dev, tip],
                        LUP,
                        f"{branch} merged onto {trial.integration} for its gate",
                        datetime.now(UTC),
                    )
                    return Held(onto=base, merge=merge)

    async def gated(self, opening: Opening, commit: Commit, *, rooms: bool) -> Gated:
        """Return how the gate went on `commit`'s files, lup's merge: as lup last ran it on them, else as a room's run recorded it where `rooms` lets a room's word count, else as the gate runs in a room of the project's with no session in it (`Rooms.unattended`), on a worktree of `commit` made apart and removed after.

        What lup ran is kept where no room writes (`gates`), by the files and
        the repository's own layer of the declaration (`keyed`), so a merge gated as it lands
        needs nothing more as it's accepted, where the integration branch
        hasn't moved; a room's record, which a room could write, counts as it
        lands, where the agent's own pass does, and never as it's accepted. The
        room's verdict is how `lup check` ended there, what its record says
        read beside it. The room runs the branch's code, which the operator
        hasn't approved, so it's lent the repository's own layer alone, as the
        container planning the project is (`Projects.layered`), mounted where
        the machine reads it, so its record is keyed as `land` looks a pass up;
        never the machine's layer, which holds what's never lent to a
        container (`lup.private`), nor a socket to the machine, so the gate's
        `private` step leaves the merge to its push, which is checked as it
        leaves. Two looks at the same files run it once. Raise `RefusedError`
        where the project isn't running, git can't check `commit` out, or the
        gate couldn't run there: it ended failing with no failing run recorded
        on those files.
        """
        git = self.repository(opening)
        layout = GateLayout(common=opening.common)
        layered = await Projects.layered(Asking(project=opening.repository))
        key = keyed(await git.tree(commit), layered.own)
        async with self.gating(key):
            verdicts = self.verdicts(opening.repository)
            known = verdicts.passed.get(key)
            if known is not None:
                return Gated(passed=known, run=last(layout, key))
            found = passed(layout, key) if rooms else None
            if found is not None:
                return Gated(passed=True, run=found)
            located = await Projects.located(Locating(repository=opening.repository))
            place = layout.apart(commit)
            name = f"gate-{commit}"
            worktree = [
                "git",
                f"--git-dir={opening.common}",
                "-c",
                "core.hooksPath=/dev/null",
                "-c",
                "core.fsmonitor=false",
                "worktree",
            ]

            def alone(called: str, workdir: Path, command: list[str]) -> Unattended:
                return Unattended(
                    repository=opening.repository,
                    common=opening.common,
                    name=called,
                    workdir=workdir,
                    command=command,
                    packages=located.opened.plan.packages,
                    secret_files=located.opened.plan.secret_files,
                    read=[layered.own],
                    env={"XDG_CONFIG_HOME": str(layered.configuration)},
                )

            removing = [*worktree, "remove", "--force", "--force", str(place)]
            if place.exists():
                await Rooms.unattended(
                    alone(f"{name}-left", mounted(opening.common), removing)
                )
            added = await Rooms.unattended(
                alone(
                    f"{name}-add",
                    mounted(opening.common),
                    [*worktree, "add", "--detach", str(place), commit],
                )
            )
            if added.status != 0:
                message = (
                    f"git couldn't check {commit} out for the gate: {added.said()}"
                )
                raise RefusedError(message)
            try:
                checked = await Rooms.unattended(
                    alone(name, place, ["uv", "run", "--frozen", "lup", "check"])
                )
            finally:
                await Rooms.unattended(
                    alone(f"{name}-remove", mounted(opening.common), removing)
                )
            run = last(layout, key)
            verdict = checked.status == 0
            if not verdict and (run is None or run.passed):
                message = (
                    f"the gate couldn't run on {commit}: it ended failing, and "
                    f"recorded no failing run on its files: {checked.said()}"
                )
                raise RefusedError(message)
            self.keep_verdicts(
                opening.repository,
                verdicts.model_copy(
                    update={"passed": {**verdicts.passed, key: verdict}}
                ),
            )
            return Gated(passed=verdict, run=run, said=checked.said())

    def gating(self, key: str) -> asyncio.Lock:
        """Return the lock two looks at the same files' gate share, so it runs once: made the first time it's asked for."""
        found = self.gatings.get(key)
        if found is None:
            found = asyncio.Lock()
            self.gatings = {**self.gatings, key: found}
        return found

    def verdicts(self, project: str) -> Verdicts:
        """Return how the gate went on each merge of `project`'s lup ran it on itself, as kept; none before the first."""
        file = self.gates.path / f"{project}.json"
        return (
            Verdicts.model_validate_json(file.read_bytes())
            if file.exists()
            else Verdicts()
        )

    def keep_verdicts(self, project: str, verdicts: Verdicts) -> None:
        """Keep `verdicts` as `project`'s, written beside their place and moved there whole."""
        file = self.gates.path / f"{project}.json"
        writing = file.with_suffix(".writing")
        writing.write_bytes(verdicts.model_dump_json().encode())
        writing.replace(file)

    async def remerged(
        self, opening: Opening, onto: Commit, reviewed: Commit
    ) -> str | None:
        """Return the tree git's own merge of `reviewed` onto `onto` makes, conflict markers and all, kept in the repository's store: what a branch landed again on top of the tip the operator said yes to is read against, so their review shows what's new since, a resolution among it. None where the two share no single base."""
        async with apart(self.git, opening.common) as store:
            bases = await store.repository.bases(reviewed, [onto])
            if len(bases) != 1:
                return None
            [base] = bases
            made = await store.store.merged(
                await store.tree(base),
                await store.tree(onto),
                await store.tree(reviewed),
            )
            return await store.kept(made.tree)

    async def merged(
        self, opening: Opening, trial: Trial, landed: Landed, dev: Commit
    ) -> Commit:
        """Return the merge of `landed`'s reviewed tip onto `dev`, by the operator, with its message, in the repository's store; raise `RefusedError` where it doesn't merge."""
        reviewed = landed.reviewed or landed.tip
        async with apart(self.git, opening.common) as store:
            composed = await store.merged(dev, {landed.branch: reviewed})
            match composed:
                case Unmerged(files=files, why=why):
                    named = ", ".join(str(each) for each in files)
                    message = (
                        f"{landed.branch} doesn't merge onto {trial.integration} as it "
                        f"stands, {named or why}: its agent merges {trial.integration} "
                        "in and lands it again"
                    )
                    raise SentBackError(message, about=[landed.branch])
                case Composed(merged=[]):
                    return dev
                case Composed(tree=tree):
                    kept = await store.kept(tree)
                    return await store.committed(
                        kept,
                        [dev, reviewed],
                        await self.who(),
                        landed.message,
                        datetime.now(UTC),
                    )

    async def cleaned(
        self, project: str, git: Store, trial: Trial, landed: Landed, merge: Commit
    ) -> list[Unmoved | Undeleted]:
        """Move the repository's tracking ref of the integration branch to `merge`, as `git push` would, and delete `landed`'s branch on the remote through the project's `remote` where it's there at its reviewed tip, leased on it; say what of it failed, the accept standing."""
        said: list[Unmoved | Undeleted] = []
        try:
            await git.moved(f"refs/remotes/{trial.remote}/{trial.integration}", merge)
        except RefusedError as unmoved:
            said = [*said, Unmoved(why=str(unmoved))]
        branch = f"refs/heads/{landed.branch}"
        try:
            with lup.within(project):
                listed = await Remotes.listed(
                    Listing(remote=trial.remote, for_push=True)
                )
            there = next(
                (each.object for each in listed.refs if each.name == branch), None
            )
            if there is not None and there == landed.reviewed:
                await self.pushed(
                    project,
                    trial.remote,
                    Update(source=None, destination=branch),
                    there,
                )
        except RefusedError as kept:
            stays = Undeleted(branch=landed.branch, remote=trial.remote, why=str(kept))
            said = [*said, stays]
        return said

    async def who(self) -> str:
        """Return who a merge the operator accepts is by: their own name and address, as their git is configured, else lup's."""
        name = await self.git.ran("config", "--global", "--get", "user.name")
        email = await self.git.ran("config", "--global", "--get", "user.email")
        if name.status != 0 or email.status != 0:
            return LUP
        return f"{name.text().strip()} <{email.text().strip()}>"

    async def ran(self, project: str, trial: Trial) -> Effect:
        """Keep `trial`, compute what `project` runs from it and approve that (`composed`), open the project at it, and say what came of it.

        `trial` is kept first, so a change stands where what runs can't be
        computed, git failing say, which is said.
        """
        self.keep(project, trial)
        opening = await Projects.registered(Asking(project=project))
        effect = await self.composed(project, trial, opening)
        if not isinstance(effect.runs, RunsAt):
            return effect
        try:
            await Projects.opened(opening)
        except RefusedError as unopened:
            runs = RunsOnceOpen(
                repository=project, commit=effect.runs.commit, why=str(unopened)
            )
            return effect.model_copy(update={"runs": runs})
        return effect

    async def composed(self, project: str, trial: Trial, opening: Opening) -> Effect:
        """Compute what `project` runs from `trial`, built on the commit of its integration branch the operator approved (`based`), keep it, approve it, as it's made of what they approved and reviewed alone, and say so, the project not opened at it yet; where the local integration branch moved past that commit without their review, ask them, as the machine asks of any change of the running branch, and run it once they approve it.

        Where what runs can't be computed, git failing say, or nothing of the
        integration branch is known to be approved, what runs stays as it was,
        which is said. A tip the operator kept what runs rather than isn't
        asked of again (`Trial.kept`).
        """
        git = self.repository(opening)
        approved = await Approvals.approval(Asking(project=project))
        try:
            local = await git.branch(trial.integration)
            based = await self.based(git, trial, approved, local)
        except RefusedError as uncomputed:
            return Effect(runs=RunsAsItWas(why=str(uncomputed)))
        asked = (
            None
            if based.moved is None or based.moved == trial.kept
            else await self.asked(project, opening, trial, based.moved, based.base)
        )
        if based.base is None:
            why = f"nothing of {trial.integration} you approved is known to build on"
            return Effect(runs=RunsAsItWas(why=why), asked=asked)
        try:
            live = await self.live(opening, trial, based.base)
        except RefusedError as uncomputed:
            return Effect(runs=RunsAsItWas(why=str(uncomputed)), asked=asked)
        trial = trial.model_copy(
            update={"live": live.commit, "out": live.out, "base": based.base}
        )
        self.keep(project, trial)
        out = [
            LeftOut(
                branch=each.branch,
                why=(
                    f"it conflicts in {', '.join(str(path) for path in each.files)}"
                    if each.files
                    else each.why
                ),
            )
            for each in live.out
        ]
        if approved.commit != live.commit:
            await Approvals.landed(
                Approving(repository=project, common=opening.common, commit=live.commit)
            )
        return Effect(
            runs=RunsAt(repository=project, commit=live.commit),
            left_out=out,
            asked=asked,
        )

    async def based(
        self, git: Store, trial: Trial, approved: Approved, local: Commit
    ) -> Based:
        """Return what `trial`'s project is built on, from the local integration branch's tip, `local`, and the commit approved last, `approved`, which is what runs.

        The base is the commit of the integration branch the operator
        approved: the one they approved last themselves, through the
        machine's question, else the one what runs was last built on
        (`Trial.base`). It moves to `local` where `local` holds it and what
        runs holds `local`, so nothing `local` brings is new, as a merge this
        part pushed on their accept, pulled. Where `local` is behind it, what
        runs stays on it, since building on `local` would drop what they
        approved, and asking would be refused as a rollback
        (`lup.machine.approvals`). Where `local` moved past it otherwise, a
        commit of their own or one a room wrote, since rooms write the store,
        `local` isn't built on: the base is, and `local` waits on their
        review. Where no base is known, `local` is built on where what runs
        holds it, and nothing otherwise.
        """
        known = approved.commit if approved.how == "asked" else trial.base

        async def run_holds() -> bool:
            runs = approved.commit
            return runs is not None and (local == runs or await git.holds(local, runs))

        if known is None:
            return Based(base=local) if await run_holds() else Based(moved=local)
        if local == known or await git.holds(local, known):
            return Based(base=known)
        if await git.holds(known, local) and await run_holds():
            return Based(base=local)
        return Based(base=known, moved=local)

    async def asked(
        self,
        project: str,
        opening: Opening,
        trial: Trial,
        tip: Commit,
        before: Commit | None,
    ) -> AwaitsReview | Unasked:
        """Ask the operator's approval of `tip`, a commit of the integration branch that moved without their review, in the project's inbox, its review showing what changed since `before`, the commit of it they approved (`Reviews.approval_asked`); asked again of the same commit, it's the same item. Say so, or why it couldn't be asked, which leaves `tip` unrun all the same."""
        try:
            waits = await Reviews.approval_asked(
                Questioned(
                    project=project, common=opening.common, tip=tip, before=before
                )
            )
        except RefusedError as unasked:
            return Unasked(integration=trial.integration, tip=tip, why=str(unasked))
        return AwaitsReview(integration=trial.integration, tip=tip, item=waits.item)

    async def live(self, opening: Opening, trial: Trial, base: Commit) -> Live:
        """Return what the project at `opening` runs from `trial`: `base`, the commit of the integration branch the operator approved, with the merge this part last pushed on their accept merged in where `base` doesn't hold it, as where their approval of `base` came before it was pulled, then each branch on trial and picked, by name, at the tip they reviewed, each that doesn't merge with what's before it left out, and each holding a commit of the integration branch what runs doesn't."""
        git = self.repository(opening)
        trying = [
            each
            for each in trial.landings
            if each.on_trial() and each.picked and each.reviewed is not None
        ]
        pushed = (
            {}
            if trial.accepted is None
            else {f"{trial.remote}/{trial.integration}": trial.accepted}
        )
        async with apart(self.git, opening.common) as store:

            async def composed(
                onto: Commit, tips: dict[str, str], out: list[Unmerged]
            ) -> Live:
                found = await store.merged(onto, tips)
                match found:
                    case Unmerged(branch=branch):
                        left = {
                            name: tip for name, tip in tips.items() if name != branch
                        }
                        return await composed(onto, left, [*out, found])
                    case Composed(merged=[]):
                        return Live(commit=onto, out=out)
                    case Composed(tree=tree, merged=merged):
                        kept = await store.kept(tree)
                        commit = await store.committed(
                            kept,
                            [onto, *(tips[name] for name in merged)],
                            LUP,
                            f"live: {trial.integration} with {', '.join(merged)}",
                            datetime.now(UTC),
                        )
                        return Live(commit=commit, merged=merged, out=out)

            accepted = await composed(base, pushed, [])
            held = [await git.holds(each.onto, accepted.commit) for each in trying]
            tips = {
                each.branch: each.reviewed
                for each, holds in zip(trying, held, strict=True)
                if holds and each.reviewed is not None
            }
            unheld = [
                Unmerged(
                    branch=each.branch,
                    why=(
                        f"its review was read against {each.onto}, which what runs "
                        f"of {trial.integration} doesn't hold: it runs once you "
                        "approve that, or its agent lands it again"
                    ),
                )
                for each, holds in zip(trying, held, strict=True)
                if not holds
            ]
            trying_on = await composed(accepted.commit, tips, [*accepted.out, *unheld])
            return trying_on.model_copy(
                update={"merged": [*accepted.merged, *trying_on.merged]}
            )

    @lup.view
    async def trial(self, of: TrialOf, by: Operator) -> Blocks:
        """Show what a project runs, and what's on trial.

        What runs first: the commit you approved last, the integration branch
        and each branch on trial merged into it where it's what lup computed;
        then the commit lup asks your approval of in the project's inbox,
        where one waits there and isn't what runs, citing its item. Then each
        landing waiting on you or on trial, with who landed it, since when,
        who wants it accepted, the item its accept waits on where the
        integration branch holds commits you haven't approved, and its review
        under it. The dashboard shows it
        under lup's own document, for the project whose dashboard it is
        (`Landing.panes`).

        What runs and what waits are the machine's word, read as it's shown,
        never this part's record: you approve a tip of the integration branch
        through the machine's question too (`lup.machine.reviews`), which
        this part composes what's on trial on as it hears it (`decided`).
        """
        del by
        self.lock(of.repository)
        trial = self.kept(of.repository)
        out = [each.branch for each in trial.out]
        asking = Asking(project=of.repository)
        approved = await Approvals.approval(asking)
        asked = (await Reviews.approval_waiting(asking)).waited
        merged = [
            each.branch
            for each in trial.landings
            if each.on_trial() and each.picked and each.branch not in out
        ]
        running = (
            f"nothing of {of.repository} is approved to run yet"
            if approved.commit is None
            else f"{of.repository} runs {trial.integration} with "
            f"{', '.join(merged)}, at {approved.commit}"
            if merged and trial.live == approved.commit
            else f"{of.repository} runs {approved.commit}"
        )
        waiting = (
            []
            if asked is None or asked.tip == approved.commit
            else [
                cites(
                    of.repository,
                    asked.item,
                    f"{asked.tip} waits on your approval, @{asked.item}",
                )
            ]
        )
        return Blocks.of(
            Line(id="live", spans=[Span(text=running), *waiting]),
            *(
                landing_fold(
                    of.repository,
                    each,
                    left_out=each.branch in out,
                    held=(
                        []
                        if trial.awaits is None or each.queued is None
                        else [
                            cites(
                                of.repository,
                                trial.awaits.item,
                                f"until you approve {trial.integration} at "
                                f"{trial.awaits.tip}, @{trial.awaits.item}",
                            )
                        ]
                    ),
                )
                for each in trial.landings
                if each.ended is None
            ),
        )

    @lup.view
    async def review(self, naming: Naming, by: Operator) -> Blocks:
        """Show a landing's change, and how the gate went on its tip.

        What a step that tells said, then each file its tip changes since the
        integration branch's commit it holds, as the review shows it
        (`lup docs review`): from the version you marked reviewed on its branch
        where you did, a file standing as you marked it settled, folded under
        one line, so you read at landing only what you haven't marked; where it
        landed again on top of the tip you said yes to, only what's new since,
        against git's own merge of that tip, a resolution among it.
        """
        del by
        trial = self.kept(naming.repository)
        landed = trial.landing(naming.branch)
        opening = await Projects.registered(Asking(project=naming.repository))
        git = self.repository(opening)
        layered = await Projects.layered(Asking(project=naming.repository))
        run = last(
            GateLayout(common=opening.common),
            keyed(await git.tree(landed.tip), layered.own),
        )
        landing = LandingFiles(
            repository=naming.repository,
            branch=landed.branch,
            before=(
                await git.tree(landed.onto)
                if landed.against is None
                else landed.against
            ),
            after=await git.tree(landed.tip),
        )
        with lup.within(naming.repository):
            files = await Following.landing_files(landing)

        since = (
            []
            if landed.against is None
            else [
                Line.of(
                    "since",
                    f"Since your yes at {landed.reviewed}: what it changes beyond "
                    f"git's own merge of that tip with {trial.integration} at "
                    f"{landed.onto}, a conflict's resolution among it.",
                    "strong",
                )
            ]
        )
        return Blocks.of(
            *gate_lines(run),
            *deferral_lines(landed.deferrals),
            *since,
            *files.blocks,
        )


async def filed_as(project: str, finding: Finding, by: Agent) -> str:
    """File what the gate found on a landing's tip as a friction of the agent landing it, in `project`, under `frictions/` and the finding's subject, and say what came of it in a line; where it can't be filed, why, the landing standing."""
    said = FrictionSaid(
        text=finding.text,
        title=finding.title,
        under=f"frictions/{finding.about}",
        repository=project,
    )
    try:
        await Inboxes.friction(Spoken(agent=by, said=said))
    except RefusedError as unfiled:
        return f"What the gate found, {finding.title}, isn't filed: {unfiled}"
    return (
        f"What the gate found is filed under frictions/{finding.about}: {finding.title}"
    )


async def deferred(git: Store, onto: Commit, tip: Commit) -> list[Deferred]:
    """Return the `# lup: defer` comments `tip` adds, removes and rewords against `onto`, in each Python file it changes, read from each object's own bytes; a deferral moved to another line is neither."""
    before = {str(each.path): each for each in await git.held(onto)}
    after = {str(each.path): each for each in await git.held(tip)}
    changed = [
        path
        for path in sorted(before.keys() | after.keys())
        if PurePosixPath(path).suffix == ".py" and before.get(path) != after.get(path)
    ]

    async def text(entry: Entry | None) -> str | None:
        if entry is None or entry.kind != "blob":
            return None
        [content] = await git.verified("blob", [entry.object])
        return content.decode(errors="replace")

    async def of(path: str) -> list[Deferred]:
        deferrals = changed_deferrals(
            await text(before.get(path)), await text(after.get(path))
        )
        return [
            *(Deferred(path=path, how="adds", defer=each) for each in deferrals.added),
            *(
                Deferred(path=path, how="removes", defer=each)
                for each in deferrals.removed
            ),
            *(
                Deferred(path=path, how="rewords", defer=each.after)
                for each in deferrals.reworded
            ),
        ]

    per = [await of(path) for path in changed]
    return [each for found in per for each in found]


def deferral_lines(deferrals: list[Deferred]) -> list[Line]:
    """Return the work left undone a landing adds, removes and rewords, a line each, or that it touches none."""
    if not deferrals:
        return [Line.of("deferrals", "It adds and removes no `# lup: defer`.", "muted")]
    return [
        Line.of("deferrals", "The `# lup: defer` comments it changes:", "strong"),
        *(
            Line.of(f"deferral-{index}", each.said())
            for index, each in enumerate(deferrals)
        ),
    ]


def gate_lines(run: Run | None) -> list[Line | Markdown]:
    """Return how the gate went on a landing's tip, a line each step, what a step that failed or tells said under it, indented as code; or that it never ran there."""
    if run is None:
        return [Line.of("gate", "The gate hasn't run on these files.", "muted")]
    outcome = "passed" if run.passed else "failed"
    return [
        Line.of("gate", f"The gate {outcome} on these files.", "strong"),
        *(
            Line.of(
                f"gate-found-{index}",
                f"found, about {each.about}: {each.title}. {each.text}",
            )
            for index, each in enumerate(
                found for step in run.steps for found in step.findings
            )
        ),
        *(
            block
            for each in run.steps
            for block in [
                Line.of(
                    f"gate-{each.name}",
                    f"{'passed' if each.passed else 'failed'}  {each.name}  "
                    f"{each.seconds:.1f} s",
                ),
                *(
                    [
                        Markdown(
                            id=f"gate-{each.name}-said",
                            text="".join(
                                f"    {line}\n" for line in each.said.splitlines()
                            ),
                            tone="muted",
                        )
                    ]
                    if each.said
                    else []
                ),
            ]
        ),
    ]


class Waited(Model):
    """What a landing's item says of it beyond its words: the branch, and the tip that landed."""

    branch: str
    tip: Commit


class WaitsOnReview(Item):
    """A branch that waits on the operator's review, as the agent who landed it says in their conversation: opening on its review, and offering the operator's yes on the tip that landed, or declining it."""

    kind: str = "landing:waits-on-review"
    branch: str
    tip: Commit

    def waits(self) -> bool:
        """Say it waits on the operator, until what came of it answers it."""
        return True

    def laid(self) -> Laid:
        """Return its review under a fold of the landing kind, offering a yes to the tip that landed, and declining it."""
        naming = Naming(repository=self.repository, branch=self.branch)
        reviewing = Reviewing(
            repository=self.repository, branch=self.branch, tip=self.tip
        )
        return Laid(
            fold="landing",
            summary=f"{self.branch} at {self.tip}",
            opens=Viewing.of(Landings.review, naming, module="landing"),
            offers=[
                Offer.of(Landings.yes, reviewing, module="landing"),
                Offer.of(Landings.drop, naming, module="landing"),
            ],
        )


class Merging(Model):
    """What an agent's ask to accept a branch says of it beyond its words: the branch, and the integration branch it's to be merged into."""

    branch: str
    integration: str


class WantsMerge(Item):
    """An agent asking the operator to accept a branch on trial, in their conversation: opening on its review, and offering to accept it, which Space d, or `lup done`, does, clearing it."""

    kind: str = "landing:wants-merge"
    branch: str
    integration: str

    def waits(self) -> bool:
        """Say it waits on the operator, until what came of the branch answers it."""
        return True

    def laid(self) -> Laid:
        """Return the branch's review under a fold of the landing kind, offering to accept it."""
        naming = Naming(repository=self.repository, branch=self.branch)
        accepting = Accepting(repository=self.repository, branch=self.branch)
        return Laid(
            fold="landing",
            summary=f"{self.branch}: asks to merge it into {self.integration}",
            opens=Viewing.of(Landings.review, naming, module="landing"),
            offers=[Offer.of(Landings.accept, accepting, module="landing")],
        )


def standing(landed: Landed, *, left_out: bool = False) -> str:
    """Say how a landing stands, as its line in what's on trial and its item's fold say it: waiting on the operator's review or to be accepted, left out of what runs, on trial and running or not, accepted, taken off trial, or declined."""
    match landed.ended:
        case "accepted":
            return "accepted"
        case "dropped":
            return "declined" if landed.reviewed is None else "off trial"
        case None:
            pass
    return (
        "waits on your review"
        if landed.waiting()
        else "waits to be accepted"
        if landed.queued is not None
        else "doesn't merge, left out"
        if left_out
        else "on trial"
        if landed.picked
        else "on trial, not running"
    )


def offered(project: str, landed: Landed) -> list[Offer]:
    """Return what can be done with a landing as it stands, one action under each verb, as its line in what's on trial offers it: Space d says yes to what waits on the operator's review and accepts once nothing does, as accepting is refused till then; a toggle once it's been on trial; and taking it off trial, or declining it. Nothing once it's ended."""
    if landed.ended is not None:
        return []
    naming = Naming(repository=project, branch=landed.branch)
    reviewing = Reviewing(repository=project, branch=landed.branch, tip=landed.tip)
    accepting = Accepting(repository=project, branch=landed.branch)
    drop = Offer.of(Landings.drop, naming, module=Landing.name)
    if landed.waiting() and landed.reviewed is None:
        return [Offer.of(Landings.yes, reviewing, module=Landing.name), drop]
    return [
        Offer.of(Landings.yes, reviewing, module=Landing.name)
        if landed.waiting()
        else Offer.of(Landings.accept, accepting, module=Landing.name),
        Offer.of(Landings.toggle, naming, module=Landing.name),
        drop,
    ]


def item_laid(project: str, landed: Landed) -> Laid:
    """Return how a landing's item is laid out once what came of it settled it: a fold of the landing kind saying its branch, its tip and how it stands, opening on its review, offering nothing, as the landing lives in what's on trial from then on, which offers what can be done with it (`offered`)."""
    naming = Naming(repository=project, branch=landed.branch)
    return Laid(
        fold="landing",
        summary=f"{landed.branch} at {landed.tip}: {standing(landed)}",
        opens=Viewing.of(Landings.review, naming, module=Landing.name),
    )


def superseded(project: str, branch: str, tip: Commit) -> Laid:
    """Return how a landing's item is laid out once its branch landed again at `tip`, whose review waits in the item posted for it: offering nothing, as that item offers what can be done."""
    naming = Naming(repository=project, branch=branch)
    return Laid(
        fold="landing",
        summary=f"{branch} landed again, at {tip}",
        opens=Viewing.of(Landings.review, naming, module=Landing.name),
    )


def cites(project: str, item: int, text: str) -> Span:
    """Return a span saying `text`, set apart, citing `project`'s item `item`, which it opens."""
    return Span(
        text=text,
        refers=Viewing.of(
            Inboxes.cited,
            Citing(cite=f"@{item}", repository=project),
            module="inbox",
        ),
        apart=True,
    )


def landing_fold(
    project: str, landed: Landed, *, left_out: bool, held: list[Span]
) -> Fold:
    """Return a landing's fold in a project's trial: its branch, how it stands, what its accept waits on where it's `held` back, who landed it and since when, who wants it accepted, and its review under it, offering what can be done with it (`offered`); a comment on it reaches who landed it."""
    naming = Naming(repository=project, branch=landed.branch)
    wanted = [
        Span(text=f"wanted by {each.agent.id}: {each.why}", tone="muted", apart=True)
        for each in landed.wanted
    ]
    refused = (
        []
        if landed.refused is None
        else [Span(text=f"not accepted: {landed.refused}", tone="muted", apart=True)]
    )
    return Fold(
        id=f"landing-{landed.branch}",
        kind="landing",
        summary=[
            Span(text=landed.branch, tone="strong"),
            Span(text=standing(landed, left_out=left_out), apart=True),
            *held,
            Span(text=landed.agent.id, tone="muted", apart=True),
            Span.at(
                When(at=landed.at, after=" ago"),
                datetime.now(UTC),
                "muted",
                apart=True,
            ),
            *wanted,
            *refused,
        ],
        content=Viewing.of(Landings.review, naming),
        offers=offered(project, landed),
        reaches=landed.agent,
        standing="waiting" if landed.waiting() else None,
    )
