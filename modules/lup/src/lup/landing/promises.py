"""Landing's promises: what an agent landing a branch, and the operator putting it on trial and accepting it, can count on.

Merging is what only git can say, so these run it for real, in a temporary
directory: a remote's bare repository, and a clone of it, the project, where
the promise makes the commits an agent would and runs the gate on them as an
agent does, through a project's lup, its steps' programs stood in for. The
machine's parts are started on lup's defaults and `Hosting`, podman left out,
so opening a project at what's approved is refused, said in each answer, while
everything else runs (`README.md` here, *Promises*).
"""

import asyncio
import json
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

import lup
from lup import (
    Agent,
    Blocks,
    Codebase,
    Diff,
    Fold,
    Line,
    Machine,
    Markdown,
    Model,
    Operator,
    Part,
    Viewed,
)
from lup.core.testing import (
    Accepted,
    Acting,
    Answered,
    Answering,
    Delivered,
    Hello,
    Mark,
    Marked,
    Opened,
    Quote,
    RealGit,
    Refused,
    Repository,
    Scripted,
    Send,
    Testing,
    Unanswered,
    Watch,
)
from lup.inbox import Citing

if TYPE_CHECKING:
    from collections.abc import Generator

    from lup.core.testing import Started

PROJECT = "harmon"
"""The project the promises land on, as it's registered with lup."""


def declared(configuration: Path) -> str:
    """Return the home repository's declaration, as lup's own declares it, lup's default modules and the machine's parts, the operator's configuration read in `configuration`, never where theirs is; the queue trying a branch twice rather than fifteen times, so a run of a promise where it can't stays small, `Private` dropped so its own step doesn't run, its gate one step, `checked`, which tells what it prints, as a step listing what's due does, and whose program the promises stand in for passing, saying `TOLD`: the gate as an agent runs it, on the files the promise committed."""
    return f"""
from pathlib import Path

from lup import Gate, Landing, Modules, Project, Step, Steps
from lup.machine.module import Hosting

project = Project(
    modules=Modules.default()
    .edit(Gate(steps=Steps.of(Step(name="checked", command=["checked"], tells=True))))
    .edit(Landing(attempts=2), why="a branch the queue can't take is tried twice")
    .drop("private", why="the promises' gate runs its one step alone")
    .add(Hosting(configuration=Path({str(configuration)!r})))
)
"""


TOLD = "historical-voice: main.py:3"
"""What the gate's step tells where it passes."""


class Found(Model):
    """What a gate step finds without failing, as it writes it to the file the gate gives it."""

    about: str = "harness"
    title: str = "a check that held on its second run"
    text: str = "it failed once, then held"


class Checked(Model, Acting):
    """The gate's step `checked`, stood in for: it passes, saying `TOLD`, and writes one finding to the file the gate gives it."""

    def ran(
        self,
        arguments: list[str],
        given: bytes | None,
        env: dict[str, str],
        cwd: Path | None,
    ) -> Answering:
        """Write the finding, and pass."""
        del arguments, given, cwd
        for each in env.values():
            Path(each).write_text(Found().model_dump_json() + "\n")
        return Answering(output=TOLD)


class Clashing(Model, Acting):
    """The gate's step `checked`, stood in for as two changes that each pass alone and break together: it fails where both `first.txt` and `second.txt` are in what it checks, and passes otherwise."""

    def ran(
        self,
        arguments: list[str],
        given: bytes | None,
        env: dict[str, str],
        cwd: Path | None,
    ) -> Answering:
        """Fail where both files are there, saying so; pass otherwise."""
        del arguments, given, env
        assert cwd is not None
        if (cwd / "first.txt").exists() and (cwd / "second.txt").exists():
            return Answering(status=1, output="first and second break together")
        return Answering(output=TOLD)


PLAN: dict[str, int | list[str]] = {"format": 1, "parts": [], "tools": [], "files": []}
"""The project's plan, as planning its declaration prints it: no part of its own,
so opening it starts no container, and a room of it adds no package."""

NO_GATE = "this room has nothing the gate needs"
"""What the gate's check says, stood in for, in a room with no session in it,
where it ends failing."""


class Podman(Model, Acting):
    """podman as the promises stand it in: its images there, the project's plan rendered, every start and stop succeeding, and each container a room runs with no session in it running git for real where that's what it runs, while the gate's check there records nothing, ending as `failing` says: the machine then reads whatever run the promise recorded on those files."""

    failing: list[str] = []
    """The files whose presence in the worktree a room's gate is run on has
    it end failing, as a room lacking what the gate needs, or a gate failing
    where the promise recorded a failing run on those files; it passes
    otherwise."""

    def ran(
        self,
        arguments: list[str],
        given: bytes | None,
        env: dict[str, str],
        cwd: Path | None,
    ) -> Answering:
        """Answer each run as podman would, running git for real in a room run to its end."""
        del given, env, cwd
        match arguments:
            case ["version", *_]:
                return Answering(output="6.1.0\n")
            case ["image", "exists", *_]:
                return Answering()
            case ["run", "--interactive", *_] if any(
                each.startswith("--name=lup-plan-") for each in arguments
            ):
                return Answering(output=json.dumps(PLAN))
            case ["run", "--interactive", *rest]:
                workdir = next(
                    Path(each.removeprefix("--workdir="))
                    for each in rest
                    if each.startswith("--workdir=")
                )
                image = next(
                    index for index, each in enumerate(rest) if not each.startswith("-")
                )
                match rest[image + 1 :]:
                    case ["git", *_] as command:
                        done = lup.programs.run(*command, cwd=workdir, checked=False)
                        return Answering(status=done.status, error=done.said())
                    case _:
                        if any((workdir / each).exists() for each in self.failing):
                            return Answering(status=1, error=NO_GATE)
                        return Answering(output=TOLD)
            case ["run", "--detach", *_] | ["stop", *_]:
                return Answering()
            case ["ps", *_]:
                return Answering(output="[]")
            case _:
                return Answering(status=125, error="podman as stood in has no answer")


def unattended(started: Started) -> list[list[str]]:
    """Return the options podman was given, then the image and its command, for each container a room ran with no session in it, in order."""
    found: list[list[str]] = []
    for run in started.ran("podman"):
        match run:
            case ["run", "--interactive", *rest] if not any(
                each.startswith("--name=lup-plan-") for each in rest
            ):
                found = [*found, rest]
            case _:
                pass
    return found


def contained(started: Started) -> list[list[str]]:
    """Return the command each container a room ran with no session in it was given, after its image, in order."""
    return [
        rest[next(i for i, each in enumerate(rest) if not each.startswith("-")) + 1 :]
        for rest in unattended(started)
    ]


def contained_with(started: Started, variable: str) -> bool:
    """Say whether each container a room ran with no session in it was given `variable`."""
    return all(
        any(each.startswith(f"--env={variable}=") for each in rest)
        for rest in unattended(started)
    )


class Places(Model):
    """Where a promise's repositories are: the remote's, and the project's clone of it; and the operator's configuration, holding the machine's layer."""

    remote: Path
    project: Path
    configuration: Path
    who: list[str] = ["-c", "user.name=Agent", "-c", "user.email=agent@localhost"]
    """Who the promise's own commits are by, as git is told it."""

    def git(self, *arguments: str) -> str:
        """Run git in the project's clone, as an agent would in their worktree, and return what it printed."""
        return lup.programs.run("git", *self.who, *arguments, cwd=self.project).text()

    def committed(self, branch: str, path: str, text: str) -> str:
        """Commit `text` as the file at `path` on `branch`, made from where it's checked out, and return the commit."""
        self.git("checkout", "--quiet", branch)
        (self.project / path).write_text(text)
        self.git("add", path)
        self.git("commit", "--quiet", "-m", f"{path} on {branch}")
        return self.git("rev-parse", "HEAD")

    def branched(self, branch: str, start: str = "dev") -> None:
        """Make `branch` from `start`, as an agent's worktree starts."""
        self.git("branch", branch, start)

    def remote_file(self, ref: str, path: str) -> str | None:
        """Return the file at `path` on `ref` in the remote, as it holds it; none where it doesn't."""
        shown = lup.programs.run(
            "git", "show", f"{ref}:{path}", cwd=self.remote, checked=False
        )
        return shown.text() if shown.status == 0 else None

    def file_at(self, commit: str, path: str) -> str | None:
        """Return the file at `path` in `commit`, as the project's store holds it; none where it doesn't."""
        shown = lup.programs.run(
            "git", "show", f"{commit}:{path}", cwd=self.project, checked=False
        )
        return shown.text() if shown.status == 0 else None


@contextmanager
def places() -> Generator[Places]:
    """Make a remote holding `dev` with one file, and a clone of it, the project, in a temporary directory, beside the operator's configuration, holding the machine's layer, which no container is to be lent."""
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        remote, project = root / "remote.git", root / "project"
        configuration = root / "configuration"
        machine = configuration / "lup" / "lup_project.local.py"
        machine.parent.mkdir(parents=True)
        machine.write_text("project = None\n")
        lup.programs.run("git", "init", "--quiet", "--bare", str(remote))
        lup.programs.run("git", "init", "--quiet", "--initial-branch=dev", str(project))
        at = Places(remote=remote, project=project, configuration=configuration)
        at.git("remote", "add", "origin", str(remote))
        (project / "README.md").write_text("harmon\n")
        at.git("add", "README.md")
        at.git("commit", "--quiet", "-m", "harmon")
        at.git("push", "--quiet", "origin", "dev")
        yield at


class Gating(Model):
    """What the gate is asked, as `lup check` takes it."""

    directory: Path


class LandingAsked(Model):
    """A branch an agent lands, as their project's code asks the machine."""

    agent: Agent
    branch: str
    message: str


class Naming(Model):
    """A landing, by its repository and its branch."""

    repository: str = PROJECT
    branch: str


class Accepting(Model):
    """A landing on trial the operator accepts, waiting for what comes of it."""

    repository: str = PROJECT
    branch: str
    wait: bool = True


class Reviewing(Model):
    """A landing the operator says yes to, at the tip whose review they read."""

    repository: str = PROJECT
    branch: str
    tip: str


def reviewing(at: Places, branch: str) -> Reviewing:
    """Return the operator's yes to `branch`'s review at its tip as it stands."""
    return Reviewing(branch=branch, tip=at.git("rev-parse", branch))


class Registering(Model):
    """A project registered with lup: its name and where git keeps it."""

    repository: str = PROJECT
    common: Path


class Approving(Model):
    """A project whose approval to read."""

    project: str = PROJECT


class Approval(Model):
    """A commit of the repository the operator approves to run, and where git keeps it."""

    repository: str = PROJECT
    common: Path
    commit: str


class TrialOf(Model):
    """A repository whose landings to show."""

    repository: str = PROJECT


class Nothing(Model):
    """Nothing to give."""


class Titled(Model):
    """A concern of the project's inbox, by its title."""

    title: str


class Standing(Model):
    """What waits on the operator in the project's inbox, by number, what's cleared, and its concerns, frictions among them."""

    waiting: list[int] = []
    cleared: list[int] = []
    concerns: list[Titled] = []


class Wanting(Model):
    """An agent asking for a branch on trial to be accepted, and why."""

    agent: Agent
    branch: str
    why: str = "my branch needs it"


class Ending(Model):
    """An agent whose untold items to tell, in the project's inbox."""

    repository: str = PROJECT
    agent: Agent


class ToldItem(Model):
    """An item told to an agent: its words."""

    text: str


class Told(Model):
    """What's told to an agent at their next call."""

    items: list[ToldItem] = []


class Seen(Model):
    """A `# lup: defer` a landing says its branch changes: the file, and what the branch does to it."""

    path: str
    how: str


class LandedDeferrals(Model):
    """What a landing says of the work left undone it lands."""

    deferrals: list[Seen] = []


class LandedItem(Model):
    """The item a landing posted, by its number."""

    item: int | None = None


class Waits(Model):
    """What an accept that doesn't wait answers: the branches before it in the queue."""

    ahead: list[str]


class Holding(Model):
    """The commit of the integration branch a landing says its branch holds, which its review is read against."""

    onto: str


async def standing(started: Started) -> Standing:
    """Return what the project's inbox holds, as its code reads it."""
    read = await started.serve("standing", Nothing(), Codebase(repository=PROJECT))
    assert isinstance(read, Accepted)
    assert isinstance(read.output, Model)
    return Standing.model_validate(read.output.model_dump())


async def wanted(started: Started, branch: str, agent: Agent) -> int:
    """Ask, for `agent`, for `branch` on trial to be accepted, as the project's code asks, and return the number of the item asking: the one waiting on the operator that didn't before."""
    before = await waiting(started)
    asked = await started.serve(
        "wants", Wanting(agent=agent, branch=branch), Codebase(repository=PROJECT)
    )
    assert isinstance(asked, Accepted), asked
    [item] = [each for each in await waiting(started) if each not in before]
    return item


async def waiting(started: Started) -> list[int]:
    """Return the numbers of what waits on the operator in the project's inbox."""
    return (await standing(started)).waiting


async def told(started: Started, agent: Agent) -> list[str]:
    """Return the words of what's told `agent` at their next call."""
    read = await started.serve("told", Ending(agent=agent), Machine())
    assert isinstance(read, Accepted)
    assert isinstance(read.output, Model)
    return [each.text for each in Told.model_validate(read.output.model_dump()).items]


def item_of(answered: Accepted | Refused) -> int:
    """Return the number of the item a landing posted, which it must have."""
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Model)
    number = LandedItem.model_validate(answered.output.model_dump()).item
    assert number is not None
    return number


class AgentNamed(Model):
    """An agent of the project named, as their session says its name."""

    repository: str = PROJECT
    agent: Agent
    name: str


class Questioned(Model):
    """A commit of the project whose approval the operator asks for in its inbox."""

    project: str = PROJECT
    common: Path
    tip: str


class Asked(Model):
    """The item an approval asked for waits in."""

    item: int


class Shown(Model):
    """What waits on the operator in the project, or its parties."""

    repository: str = PROJECT


class Buffer(Model):
    """A party of the project whose buffer to show, by its name."""

    repository: str = PROJECT
    name: str


class Cited(Model):
    """An item of the project cited, as `lup show` cites it."""

    repository: str = PROJECT
    cite: str


class Approved(Model):
    """The commit of a project approved to run last; none before."""

    commit: str | None = None


async def machine(
    by: Testing,
    at: Places,
    step: Acting | None = None,
    podman: Podman | None = None,
    home: str = "harness",
) -> Started:
    """Start the machine's parts, git run for real, podman stood in for (`Podman`), with the project at `at` registered, the integration branch's tip approved, as the operator answers at its first run, and the project open, as it is while its agents land: its `remote`, which landing reaches the remote through, holding the project's git directory, ssh stood in for, never run; the gate's step `step`, or `Checked`, and podman as `podman` says, or a room's gate passing; the home repository `home`, whose dashboard the harness serves: the project itself, as lup's own repository is lup's home, where it's `PROJECT`."""
    started = await by.started(
        Repository(declaration=declared(at.configuration)),
        repository=home,
        programs={
            "git": RealGit(),
            "ssh": Scripted(),
            "uv": Scripted(answers=[Answering(output="/srv/python\n")]),
            "checked": Checked() if step is None else step,
            "podman": Podman() if podman is None else podman,
            "curl": Scripted(),
        },
        machine=True,
        git=at.project / ".git",
    )
    registered = await started.run(
        "machine", "register", Registering(common=at.project / ".git"), Operator()
    )
    first = await approve(started, at, at.git("rev-parse", "dev"))
    opened = await started.run(
        "machine", "open", Registering(common=at.project / ".git"), Operator()
    )
    assert isinstance(registered, Accepted)
    assert isinstance(first, Accepted)
    assert isinstance(opened, Accepted), opened
    return started


async def approve(started: Started, at: Places, commit: str) -> Accepted | Refused:
    """Approve `commit` of the project to run, as the operator does answering the question lup asks at their terminal when its running branch moved."""
    return await started.run(
        "machine",
        "approve",
        Approval(common=at.project / ".git", commit=commit),
        Operator(),
    )


async def merge_gated(started: Started, at: Places, branch: str) -> bool:
    """Run the gate on `branch` merged onto the integration branch's tip on the remote, as a merge lup makes holds it, in a checkout of the promise's own, and say whether it passed: its run is recorded on those files, which the machine reads as it would a room's; the checkout is back on `branch` after."""
    at.git("fetch", "--quiet", "origin")
    at.git("checkout", "--quiet", "-B", "merged", "origin/dev")
    at.git("merge", "--quiet", "--no-edit", branch)
    checked = await started.run(
        "gate", "check", Gating(directory=at.project), Operator()
    )
    at.git("checkout", "--quiet", branch)
    at.git("branch", "--quiet", "-D", "merged")
    return isinstance(checked, Accepted)


async def gated(started: Started, at: Places) -> None:
    """Run the gate on the project's checkout as it stands, as an agent does in their worktree, its step passing."""
    checked = await started.run(
        "gate", "check", Gating(directory=at.project), Operator()
    )
    assert isinstance(checked, Accepted)


async def landed(started: Started, branch: str, agent: Agent) -> Accepted | Refused:
    """Land `branch` as the project's code asks for `agent`."""
    return await started.serve(
        "lands",
        LandingAsked(agent=agent, branch=branch, message=f"Merge {branch}"),
        Codebase(repository=PROJECT),
    )


async def approved(started: Started) -> str | None:
    """Return the commit of the project approved to run last."""
    found = await started.serve("approval", Approving(), Machine())
    assert isinstance(found, Accepted)
    assert isinstance(found.output, Model)
    return Approved.model_validate(found.output.model_dump()).commit


class Called(Model):
    """A command run, by its module and its name."""

    module: str
    command: str


async def done(started: Started, item: int) -> Called:
    """Type `lup done` on the landing's item `item`, as the operator does in the project's worktree, and return the command it ran, which it must have."""
    typed = await started.typed(["done", f"@{item}", "-r", PROJECT], Operator())
    assert typed.status == 0, typed.error
    assert typed.call is not None
    return Called.model_validate(typed.call.model_dump())


def held(at: Places, commit: str | None, paths: list[str]) -> list[str | None]:
    """Return each file at `paths` in `commit`, as the project's store holds it, none for each it doesn't hold, or where there's no commit."""
    return [None if commit is None else at.file_at(commit, each) for each in paths]


def fold_cites(shown: Accepted | Refused, branch: str) -> list[str]:
    """Return what `branch`'s fold in what's on trial cites of the inbox, as `@` cites it; none where it cites nothing, or isn't shown."""
    assert isinstance(shown, Accepted), shown
    assert isinstance(shown.output, Blocks)
    return [
        Citing.model_validate(span.refers.given).cite
        for each in shown.output.blocks
        if isinstance(each, Fold) and each.id == f"landing-{branch}"
        for span in each.summary
        if span.refers is not None
    ]


async def cited_on(started: Started, branch: str) -> int:
    """Return the number of the item `branch`'s fold in what's on trial cites, once it cites one, waiting for the queue to get there, as long as an hour of the harness's clock."""
    looks = 0
    found = fold_cites(
        await started.view("landing", "trial", TrialOf(), Operator()), branch
    )
    while not found and looks < 60:
        await asyncio.sleep(60)
        looks += 1
        found = fold_cites(
            await started.view("landing", "trial", TrialOf(), Operator()), branch
        )
    [cite] = found
    return int(cite.removeprefix("@"))


class Keeping(Model):
    """The operator keeping what runs rather than a commit of the project the machine's item asks about, by the item."""

    project: str = PROJECT
    common: Path
    tip: str
    item: int


def offered(shown: Blocks, branch: str) -> list[str]:
    """Return the commands what's on trial offers on `branch`'s landing, by name; none where it doesn't show it."""
    return [
        offer.command
        for each in shown.blocks
        if isinstance(each, Fold) and each.id == f"landing-{branch}"
        for offer in each.offers
    ]


def live_line(shown: Accepted | Refused) -> Line:
    """Return the line of what's on trial saying what the project runs, which it must have."""
    assert isinstance(shown, Accepted), shown
    assert isinstance(shown.output, Blocks)
    [found] = [
        each
        for each in shown.output.blocks
        if isinstance(each, Line) and each.id == "live"
    ]
    return found


def cited(line: Line) -> list[str]:
    """Return what `line` cites of the inbox, as `@` cites it, each by the view its span refers to; none where it cites nothing."""
    return [
        Citing.model_validate(each.refers.given).cite
        for each in line.spans
        if each.refers is not None
    ]


class LandingPromises(Part):
    """What an agent landing a branch, and the operator putting it on trial and accepting it, can count on."""

    @lup.scenario
    async def a_branch_lands_gated_and_merging_cleanly_whatever_moved_since(
        self, by: Testing
    ) -> None:
        """A branch lands once the gate passed on its files and on its merge onto the integration branch's tip on the remote, which is clean, whether or not it holds that tip: before it's gated, it's refused; gated, it waits on the operator's review, read against the commit of the integration branch it holds, so what moved there since isn't shown as its own; a merge whose files the gate passed on already, wherever, runs nothing more."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            start = at.git("rev-parse", "dev")
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            ungated = await landed(started, "feature", agent)
            at.committed("dev", "other.txt", "other\n")
            at.git("push", "--quiet", "origin", "dev")
            at.git("checkout", "--quiet", "feature")
            await gated(started, at)
            assert await merge_gated(started, at, "feature")
            behind = await landed(started, "feature", agent)
            reviewed = await started.view(
                "landing", "review", Naming(branch="feature"), Operator()
            )
            rooms = contained(started)
        assert isinstance(ungated, Refused)
        assert rooms == []
        assert isinstance(behind, Accepted)
        assert isinstance(behind.output, Model)
        assert Holding.model_validate(behind.output.model_dump()).onto == start
        assert isinstance(reviewed, Accepted)
        assert isinstance(reviewed.output, Blocks)
        paths = [each.path for each in reviewed.output.blocks if isinstance(each, Diff)]
        assert "feature.txt" in paths
        assert "other.txt" not in paths

    @lup.scenario
    async def a_merge_the_gate_never_ran_on_is_gated_in_a_room_with_no_session(
        self, by: Testing
    ) -> None:
        """Where the gate never ran on a landing's merge with the integration branch's tip, lup runs it in a room of the project's with no session in it, on a worktree of the merge made apart and removed after, the declaration's layers read where the machine reads them; where it passes there, the branch lands, and accepting it needs no gate again, lup having kept how it went on those files."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            at.committed("dev", "other.txt", "other\n")
            at.git("push", "--quiet", "origin", "dev")
            assert isinstance(
                await approve(started, at, at.git("rev-parse", "dev")), Accepted
            )
            at.git("checkout", "--quiet", "feature")
            await gated(started, at)
            gated_in_room = await landed(started, "feature", agent)
            rooms = contained(started)
            layered = contained_with(started, "XDG_CONFIG_HOME")
            worktrees = at.git("worktree", "list", "--porcelain")
            await started.run("landing", "yes", reviewing(at, "feature"), Operator())
            accepted = await started.run(
                "landing", "accept", Accepting(branch="feature"), Operator()
            )
            after = contained(started)
            on_dev = at.remote_file("dev", "feature.txt")
        assert isinstance(gated_in_room, Accepted)
        added, checked, removed = rooms
        assert added[-4:-2] == ["add", "--detach"]
        assert checked == ["uv", "run", "--frozen", "lup", "check"]
        assert removed[-4:-1] == ["remove", "--force", "--force"]
        assert layered
        assert added[-2] not in worktrees
        assert isinstance(accepted, Accepted)
        assert len(after) == len(rooms)
        assert on_dev == "feature"

    @lup.scenario
    async def a_merge_a_room_cant_gate_lands_nothing(self, by: Testing) -> None:
        """Where the room lup runs a landing's merge's gate in ends failing with no failing run recorded on its files, as one lacking what the gate needs, the branch lands nothing, and nothing waits on the operator."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at, podman=Podman(failing=["feature.txt"]))
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            at.committed("dev", "other.txt", "other\n")
            at.git("push", "--quiet", "origin", "dev")
            at.git("checkout", "--quiet", "feature")
            await gated(started, at)
            unrun = await landed(started, "feature", agent)
            waits = await waiting(started)
        assert isinstance(unrun, Refused)
        assert waits == []

    @lup.scenario
    async def a_branch_whose_merge_fails_the_gate_is_refused_saying_what_failed(
        self, by: Testing
    ) -> None:
        """A branch whose own files pass the gate, but whose merge with the integration branch's tip fails it, as two changes that break together, is refused, naming the step that failed, and waits on nobody."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at, Clashing(), Podman(failing=["first.txt"]))
            at.branched("feature")
            at.committed("feature", "first.txt", "first\n")
            at.committed("dev", "second.txt", "second\n")
            at.git("push", "--quiet", "origin", "dev")
            at.git("checkout", "--quiet", "feature")
            await gated(started, at)
            merge_passed = await merge_gated(started, at, "feature")
            refused = await landed(started, "feature", agent)
            waits = await waiting(started)
        assert not merge_passed
        assert isinstance(refused, Refused)
        assert "feature" in refused.rejection.about
        assert waits == []

    @lup.scenario
    async def a_branch_conflicting_with_the_integration_branch_is_refused_naming_its_files(
        self, by: Testing
    ) -> None:
        """A branch whose merge onto the integration branch's tip conflicts is refused, naming the files it conflicts in, and lands once its agent merged the integration branch in, resolved it and ran the gate."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "README.md", "feature\n")
            at.committed("dev", "README.md", "dev\n")
            at.git("push", "--quiet", "origin", "dev")
            at.git("checkout", "--quiet", "feature")
            await gated(started, at)
            conflicting = await landed(started, "feature", agent)
            lup.programs.run(
                "git", *at.who, "merge", "--quiet", "dev", cwd=at.project, checked=False
            )
            (at.project / "README.md").write_text("feature and dev\n")
            at.git("add", "README.md")
            at.git("commit", "--quiet", "--no-edit")
            await gated(started, at)
            resolved = await landed(started, "feature", agent)
            dev = at.git("rev-parse", "dev")
        assert isinstance(conflicting, Refused)
        assert "README.md" in conflicting.rejection.about
        assert isinstance(resolved, Accepted)
        assert isinstance(resolved.output, Model)
        assert Holding.model_validate(resolved.output.model_dump()).onto == dev

    @lup.scenario
    async def a_yes_runs_the_branch_reviewed_and_approves_it(self, by: Testing) -> None:
        """The operator's yes puts a branch on trial: what the project runs, approved, is the integration branch with each branch on trial and picked merged in at the tip they reviewed; a branch taken out runs no more, and a commit added after the yes runs only once it lands again and is said yes to."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            for branch in ["first", "second"]:
                at.branched(branch)
                at.committed(branch, f"{branch}.txt", f"{branch}\n")
                await gated(started, at)
                assert isinstance(await landed(started, branch, agent), Accepted)
                said = await started.run(
                    "landing", "yes", reviewing(at, branch), Operator()
                )
                assert isinstance(said, Accepted)
            both = await approved(started)
            at.committed("second", "later.txt", "later\n")
            toggled = await started.run(
                "landing", "toggle", Naming(branch="first"), Operator()
            )
            assert isinstance(toggled, Accepted)
            alone = await approved(started)
            assert both is not None
            assert alone is not None
            assert at.file_at(both, "first.txt") == "first"
            assert at.file_at(both, "second.txt") == "second"
            assert at.file_at(alone, "first.txt") is None
            assert at.file_at(alone, "second.txt") == "second"
            assert at.file_at(alone, "later.txt") is None

    @lup.scenario
    async def a_branch_that_doesnt_merge_is_left_out_of_what_runs(
        self, by: Testing
    ) -> None:
        """A branch on trial that conflicts with one before it is left out of what runs, and the other still runs."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            for branch in ["apple", "banana"]:
                at.branched(branch)
                at.committed(branch, "README.md", f"{branch}\n")
                await gated(started, at)
                assert isinstance(await landed(started, branch, agent), Accepted)
                await started.run("landing", "yes", reviewing(at, branch), Operator())
            runs = await approved(started)
            assert runs is not None
            assert at.file_at(runs, "README.md") == "apple"

    @lup.scenario
    async def what_waits_and_whats_on_trial_shows_with_what_it_changed(
        self, by: Testing
    ) -> None:
        """What's on trial shows each landing waiting on the operator or on trial, offering a yes on what waits and an accept on what's on trial, each opening on its review: what the gate told on its tip, then a file for each file its branch changed."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            for branch in ["waiting", "trying"]:
                at.branched(branch)
                at.committed(branch, f"{branch}.txt", f"{branch}\n")
                await gated(started, at)
                assert isinstance(await landed(started, branch, agent), Accepted)
            await started.run("landing", "yes", reviewing(at, "trying"), Operator())
            shown = await started.view("landing", "trial", TrialOf(), Operator())
            reviewed = await started.view(
                "landing", "review", Naming(branch="waiting"), Operator()
            )
        assert isinstance(shown, Accepted)
        assert isinstance(shown.output, Blocks)
        assert isinstance(reviewed, Accepted)
        assert isinstance(reviewed.output, Blocks)
        waiting = offered(shown.output, "waiting")
        assert "yes" in waiting
        assert "accept" not in waiting
        assert "accept" in offered(shown.output, "trying")
        paths = [each.path for each in reviewed.output.blocks if isinstance(each, Diff)]
        assert "waiting.txt" in paths
        assert "trying.txt" not in paths
        told = [
            each.text for each in reviewed.output.blocks if isinstance(each, Markdown)
        ]
        assert any(TOLD in each for each in told)

    @lup.scenario
    async def a_landing_waits_on_the_operator_until_they_answer_it(
        self, by: Testing
    ) -> None:
        """A landing waits on the operator in the agent's conversation until they answer it, their yes told to the agent; landing the branch again answers the one before, the tip it landed at since waiting in its place."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            first = item_of(await landed(started, "feature", agent))
            before = await waiting(started)
            at.committed("feature", "more.txt", "more\n")
            await gated(started, at)
            second = item_of(await landed(started, "feature", agent))
            again = await waiting(started)
            await told(started, agent)
            await started.run("landing", "yes", reviewing(at, "feature"), Operator())
            after = await waiting(started)
            heard = await told(started, agent)
        assert first in before
        assert first not in again
        assert second in again
        assert second not in after
        assert heard

    @lup.scenario
    async def what_waits_draws_with_a_landing_and_an_approval_in_it(
        self, by: Testing
    ) -> None:
        """What waits on the operator, the buffers of the agent who landed a branch and of lup, and each item cited draw with a landing and an approval waiting in them, each in a fold of its own module's kind, every view checked against what the project's modules declare as the dashboard checks it."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            named = await started.serve(
                "agent_named", AgentNamed(agent=agent, name="lander"), Machine()
            )
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            landing = item_of(await landed(started, "feature", agent))
            asked = await started.run(
                "machine",
                "ask",
                Questioned(
                    common=at.project / ".git", tip=at.git("rev-parse", "feature")
                ),
                Operator(),
            )
            assert isinstance(asked, Accepted), asked
            assert isinstance(asked.output, Model)
            approval = Asked.model_validate(asked.output.model_dump()).item
            drawn = [
                await started.view("inbox", view, given, Operator())
                for view, given in [
                    ("waiting", Shown()),
                    ("party", Buffer(name="lander")),
                    ("party", Buffer(name="lup")),
                    ("cited", Cited(cite=f"@{landing}")),
                    ("cited", Cited(cite=f"@{approval}")),
                ]
            ]
        assert isinstance(named, Accepted), named
        blocks = [each.output for each in drawn if isinstance(each, Accepted)]
        assert len(blocks) == len(drawn), drawn
        kinds = [
            fold.kind
            for each in blocks
            if isinstance(each, Blocks)
            for fold in each.every()
            if isinstance(fold, Fold)
        ]
        assert "landing" in kinds
        assert "approval" in kinds

    @lup.scenario
    async def a_landing_says_the_work_left_undone_it_lands(self, by: Testing) -> None:
        """A landing says each `# lup: defer` its branch adds and removes in a Python file against the integration branch it holds, and none it only moves to another line."""
        agent = Agent.of("landing")
        with places() as at:
            at.committed("dev", "kept.py", '# lup: defer(issue=1, why="moved")\n')
            at.committed("dev", "gone.py", '# lup: defer(issue=2, why="done")\n')
            at.git("push", "--quiet", "origin", "dev")
            started = await machine(by, at)
            at.branched("feature")
            at.committed(
                "feature", "kept.py", 'x = 1\n# lup: defer(issue=1, why="moved")\n'
            )
            at.committed("feature", "gone.py", "y = 2\n")
            at.committed("feature", "new.py", '# lup: defer(issue=3, why="later")\n')
            await gated(started, at)
            answered = await landed(started, "feature", agent)
        assert isinstance(answered, Accepted)
        assert isinstance(answered.output, Model)
        seen = LandedDeferrals.model_validate(answered.output.model_dump()).deferrals
        assert Seen(path="new.py", how="adds") in seen
        assert Seen(path="gone.py", how="removes") in seen
        assert all(each.path != "kept.py" for each in seen)

    @lup.scenario
    async def what_the_gate_found_is_filed_as_the_branch_lands(
        self, by: Testing
    ) -> None:
        """What the gate's steps found without failing on the landing's tip shows in its review, and is filed as a friction of the agent landing it, under its subject."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            answered = await landed(started, "feature", agent)
            reviewed = await started.view(
                "landing", "review", Naming(branch="feature"), Operator()
            )
            filed = (await standing(started)).concerns
        assert isinstance(answered, Accepted)
        assert isinstance(reviewed, Accepted)
        assert isinstance(reviewed.output, Blocks)
        assert any(
            Found().title in each.said()
            for each in reviewed.output.blocks
            if isinstance(each, Line)
        )
        assert Titled(title=Found().title) in filed

    @lup.scenario
    async def a_branch_landed_again_with_only_the_integration_branch_merged_in_stays_on_trial(
        self, by: Testing
    ) -> None:
        """A branch on trial landed again with nothing on top of the tip the operator said yes to but a merge of the integration branch that git makes alone stays on trial at its new tip, their yes carried over: nothing waits on them, it's accepted as it stands, and its agent is told."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            item = item_of(await landed(started, "feature", agent))
            await started.run("landing", "yes", reviewing(at, "feature"), Operator())
            at.committed("dev", "other.txt", "other\n")
            at.git("push", "--quiet", "origin", "dev")
            assert isinstance(
                await approve(started, at, at.git("rev-parse", "dev")), Accepted
            )
            at.git("checkout", "--quiet", "feature")
            at.git("merge", "--quiet", "--no-edit", "dev")
            await gated(started, at)
            await told(started, agent)
            again = await landed(started, "feature", agent)
            heard = await told(started, agent)
            waits = await waiting(started)
            accepted = await started.run(
                "landing", "accept", Accepting(branch="feature"), Operator()
            )
            after = at.remote_file("dev", "feature.txt")
        assert isinstance(again, Accepted)
        assert item_of(again) == item
        assert item not in waits
        assert heard
        assert isinstance(accepted, Accepted)
        assert after == "feature"

    @lup.scenario
    async def a_branch_landed_again_after_a_conflict_is_reviewed_for_its_resolution_alone(
        self, by: Testing
    ) -> None:
        """A branch on trial landed again with the integration branch merged in by hand, a conflict resolved, waits on the operator's review of what's new since their yes alone, read against git's own merge of the tip they said yes to: the resolution, not the files it changed before."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            at.committed("feature", "README.md", "feature\n")
            await gated(started, at)
            assert isinstance(await landed(started, "feature", agent), Accepted)
            await started.run("landing", "yes", reviewing(at, "feature"), Operator())
            at.committed("dev", "README.md", "dev\n")
            at.git("push", "--quiet", "origin", "dev")
            assert isinstance(
                await approve(started, at, at.git("rev-parse", "dev")), Accepted
            )
            at.git("checkout", "--quiet", "feature")
            lup.programs.run(
                "git", *at.who, "merge", "--quiet", "dev", cwd=at.project, checked=False
            )
            (at.project / "README.md").write_text("feature and dev\n")
            at.git("add", "README.md")
            at.git("commit", "--quiet", "--no-edit")
            await gated(started, at)
            again = await landed(started, "feature", agent)
            unreviewed = await started.run(
                "landing", "accept", Accepting(branch="feature"), Operator()
            )
            reviewed = await started.view(
                "landing", "review", Naming(branch="feature"), Operator()
            )
            said = await started.run(
                "landing", "yes", reviewing(at, "feature"), Operator()
            )
            accepted = await started.run(
                "landing", "accept", Accepting(branch="feature"), Operator()
            )
            after = at.remote_file("dev", "README.md")
        assert isinstance(again, Accepted)
        assert isinstance(unreviewed, Refused)
        assert isinstance(reviewed, Accepted)
        assert isinstance(reviewed.output, Blocks)
        paths = [each.path for each in reviewed.output.blocks if isinstance(each, Diff)]
        assert "README.md" in paths
        assert "feature.txt" not in paths
        assert isinstance(said, Accepted)
        assert isinstance(accepted, Accepted)
        assert after == "feature and dev"

    @lup.scenario
    async def branches_accepted_in_turn_are_each_merged_onto_what_the_one_before_left(
        self, by: Testing
    ) -> None:
        """Two branches landed on the same tip of the integration branch and accepted in turn each reach it: the second merged onto what the first left, once the gate passed on that merge."""
        with places() as at:
            started = await machine(by, at)
            for branch in ["first", "second"]:
                at.branched(branch)
                at.committed(branch, f"{branch}.txt", f"{branch}\n")
                await gated(started, at)
                assert isinstance(
                    await landed(started, branch, Agent.of(branch)), Accepted
                )
                await started.run("landing", "yes", reviewing(at, branch), Operator())
            one = await started.run(
                "landing", "accept", Accepting(branch="first"), Operator()
            )
            two = await started.run(
                "landing", "accept", Accepting(branch="second"), Operator()
            )
            first = at.remote_file("dev", "first.txt")
            second = at.remote_file("dev", "second.txt")
        assert isinstance(one, Accepted)
        assert isinstance(two, Accepted)
        assert first == "first"
        assert second == "second"

    @lup.scenario
    async def an_accepted_merge_failing_the_gate_stays_off_the_integration_branch_and_goes_back_to_its_agent(
        self, by: Testing
    ) -> None:
        """A branch accepted after another, whose merge onto what that one left fails the gate though each passed it alone, stays off the integration branch and on trial, and its agent is told, which starts their session again where it ended, so they merge it in and land it again; nothing waits on the operator."""
        with places() as at:
            started = await machine(by, at, Clashing(), Podman(failing=["second.txt"]))
            for branch in ["first", "second"]:
                at.branched(branch)
                at.committed(branch, f"{branch}.txt", f"{branch}\n")
                await gated(started, at)
                assert isinstance(
                    await landed(started, branch, Agent.of(branch)), Accepted
                )
                await started.run("landing", "yes", reviewing(at, branch), Operator())
            await started.run(
                "landing", "accept", Accepting(branch="first"), Operator()
            )
            merge_passed = await merge_gated(started, at, "second")
            before = await told(started, Agent.of("second"))
            refused = await started.run(
                "landing", "accept", Accepting(branch="second"), Operator()
            )
            heard = await told(started, Agent.of("second"))
            after = at.remote_file("dev", "second.txt")
            shown = await started.view("landing", "trial", TrialOf(), Operator())
            waits = await waiting(started)
        assert before
        assert not merge_passed
        assert isinstance(refused, Refused)
        assert heard
        assert after is None
        assert isinstance(shown, Accepted)
        assert isinstance(shown.output, Blocks)
        assert "accept" in offered(shown.output, "second")
        assert waits == []

    @lup.scenario
    async def an_accept_that_conflicts_goes_back_to_its_agent(
        self, by: Testing
    ) -> None:
        """A branch accepted after another it conflicts with stays off the integration branch and on trial, and its agent is told, so they merge it in, resolve it and land it again."""
        with places() as at:
            started = await machine(by, at)
            for branch in ["apple", "banana"]:
                at.branched(branch)
                at.committed(branch, "README.md", f"{branch}\n")
                await gated(started, at)
                assert isinstance(
                    await landed(started, branch, Agent.of(branch)), Accepted
                )
                await started.run("landing", "yes", reviewing(at, branch), Operator())
            await told(started, Agent.of("banana"))
            apple = await started.run(
                "landing", "accept", Accepting(branch="apple"), Operator()
            )
            banana = await started.run(
                "landing", "accept", Accepting(branch="banana"), Operator()
            )
            heard = await told(started, Agent.of("banana"))
            after = at.remote_file("dev", "README.md")
        assert isinstance(apple, Accepted)
        assert isinstance(banana, Refused)
        assert "banana" in banana.rejection.about
        assert heard
        assert after == "apple"

    @lup.scenario
    async def an_accept_that_doesnt_wait_is_queued_and_reaches_the_integration_branch(
        self, by: Testing
    ) -> None:
        """An accept that doesn't wait answers at once that the branch waits to be accepted, nothing before it, and the queue, run apart from the call, puts it on the integration branch while other calls go on."""
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            assert isinstance(
                await landed(started, "feature", Agent.of("landing")), Accepted
            )
            await started.run("landing", "yes", reviewing(at, "feature"), Operator())
            queued = await started.run(
                "landing",
                "accept",
                Accepting(branch="feature", wait=False),
                Operator(),
            )
            looks = 0
            while at.remote_file("dev", "feature.txt") is None and looks < 60:
                await asyncio.sleep(60)
                looks += 1
            after = at.remote_file("dev", "feature.txt")
        assert isinstance(queued, Accepted)
        assert isinstance(queued.output, Model)
        assert Waits.model_validate(queued.output.model_dump()).ahead == []
        assert after == "feature"

    @lup.scenario
    async def a_landings_item_is_cleared_by_its_yes_and_offers_accept_no_more(
        self, by: Testing
    ) -> None:
        """`lup done` on a landing's item, as Space d on it, puts the branch on trial and clears the item, which waits no more; on it again, it offers nothing of the landing's, so it accepts nothing, the landing living in what's on trial from then on, which offers its accept."""
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            item = item_of(await landed(started, "feature", Agent.of("landing")))
            first = await done(started, item)
            runs = await approved(started)
            running = None if runs is None else at.file_at(runs, "feature.txt")
            after = await standing(started)
            second = await done(started, item)
            on_dev = at.remote_file("dev", "feature.txt")
            trial = await started.view("landing", "trial", TrialOf(), Operator())
        assert first == Called(module="landing", command="yes")
        assert running == "feature"
        assert item in after.cleared
        assert item not in after.waiting
        assert second == Called(module="inbox", command="clear")
        assert on_dev is None
        assert isinstance(trial, Accepted)
        assert isinstance(trial.output, Blocks)
        assert "accept" in offered(trial.output, "feature")

    @lup.scenario
    async def an_agents_ask_to_merge_is_an_item_whose_done_accepts_the_branch(
        self, by: Testing
    ) -> None:
        """An agent asking for a branch on trial to be accepted posts an item waiting on the operator; `lup done` on it, as Space d, accepts the branch, which reaches the integration branch, and clears the item, the agent who asked told."""
        asking = Agent.of("asking")
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            assert isinstance(
                await landed(started, "feature", Agent.of("landing")), Accepted
            )
            await started.run("landing", "yes", reviewing(at, "feature"), Operator())
            await told(started, asking)
            item = await wanted(started, "feature", asking)
            ran = await done(started, item)
            after = await standing(started)
            heard = await told(started, asking)
            looks = 0
            while at.remote_file("dev", "feature.txt") is None and looks < 60:
                await asyncio.sleep(60)
                looks += 1
            on_dev = at.remote_file("dev", "feature.txt")
        assert ran == Called(module="landing", command="accept")
        assert item in after.cleared
        assert item not in after.waiting
        assert heard
        assert on_dev == "feature"

    @lup.scenario
    async def an_ask_to_merge_clears_as_its_branch_is_accepted_or_taken_off_trial(
        self, by: Testing
    ) -> None:
        """An agent's ask to accept a branch clears once the operator accepts the branch from what's on trial, or takes it off trial, the agent who asked told each time."""
        asking = Agent.of("asking")
        with places() as at:
            started = await machine(by, at)
            for branch in ["kept", "dropped"]:
                at.branched(branch)
                at.committed(branch, f"{branch}.txt", f"{branch}\n")
                await gated(started, at)
                assert isinstance(
                    await landed(started, branch, Agent.of("landing")), Accepted
                )
                await started.run("landing", "yes", reviewing(at, branch), Operator())
            await told(started, asking)
            kept = await wanted(started, "kept", asking)
            dropped = await wanted(started, "dropped", asking)
            accepted = await started.run(
                "landing", "accept", Accepting(branch="kept"), Operator()
            )
            taken = await started.run(
                "landing", "drop", Naming(branch="dropped"), Operator()
            )
            after = await standing(started)
            heard = await told(started, asking)
        assert isinstance(accepted, Accepted), accepted
        assert isinstance(taken, Accepted), taken
        assert kept in after.cleared
        assert dropped in after.cleared
        assert kept not in after.waiting
        assert dropped not in after.waiting
        assert len(heard) >= 2

    @lup.scenario
    async def a_landing_is_accepted_from_whats_on_trial_under_lups_own_document(
        self, by: Testing
    ) -> None:
        """What runs and what's on trial shows under lup's own document on the project's dashboard, read for the project whose dashboard it is: a landing said yes to shows there offering its accept under `done`, and that mark, sent, puts it on the integration branch."""
        with places() as at:
            started = await machine(by, at, home=PROJECT)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            assert isinstance(
                await landed(started, "feature", Agent.of("landing")), Accepted
            )
            await started.run("landing", "yes", reviewing(at, "feature"), Operator())
            page = await started.dashboard()
            await page.say(Hello(token=page.token))
            opened = await page.told()
            assert isinstance(opened, Opened)
            [own] = [
                each.kind for each in opened.looks.layouts if each.kind.name == "lup"
            ]
            [trial] = [
                pane.shows
                for column in own.columns
                for pane in column.panes
                if isinstance(pane, Viewed)
                and pane.shows is not None
                and pane.shows.view == "trial"
            ]
            assert trial is not None
            await page.say(Watch(watch=1, viewing=trial))
            answered = await page.told()
            while not isinstance(answered, Answered):
                assert answered is not None, "the page was told nothing more"
                assert not isinstance(answered, Unanswered), answered.reason
                answered = await page.told()
            [fold] = [
                each
                for each in answered.blocks.blocks
                if isinstance(each, Fold) and each.id == "landing-feature"
            ]
            [accept] = [each for each in fold.offers if each.verb == "done"]
            await page.say(
                Mark(
                    marked=Marked(
                        id="accept",
                        on=Quote(viewing=trial, block=fold.id),
                        offer=accept,
                    )
                )
            )
            await page.say(Send())
            went = await page.told()
            while not isinstance(went, Delivered):
                assert went is not None, "the page was told nothing more"
                went = await page.told()
            looks = 0
            while at.remote_file("dev", "feature.txt") is None and looks < 60:
                await asyncio.sleep(60)
                looks += 1
            after = at.remote_file("dev", "feature.txt")
            await page.leave()
        assert accept.command == "accept"
        assert went.went == ["accept"]
        assert after == "feature"

    @lup.scenario
    async def a_yes_is_to_the_tip_whose_review_was_read(self, by: Testing) -> None:
        """A yes names the tip whose review the operator read: where the branch landed again since, at a tip they haven't read, it's refused and nothing of the tip it landed at since runs."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "seen.txt", "seen\n")
            await gated(started, at)
            assert isinstance(await landed(started, "feature", agent), Accepted)
            read = reviewing(at, "feature")
            at.committed("feature", "unseen.txt", "unseen\n")
            await gated(started, at)
            assert isinstance(await landed(started, "feature", agent), Accepted)
            stale = await started.run("landing", "yes", read, Operator())
            runs = await approved(started)
            assert runs is not None
            unseen = at.file_at(runs, "unseen.txt")
        assert isinstance(stale, Refused)
        assert unseen is None

    @lup.scenario
    async def a_branch_named_like_the_integration_branch_stands_in_for_nothing(
        self, by: Testing
    ) -> None:
        """A branch on the remote whose name ends as the integration branch's does, `x/refs/heads/dev`, is never read as it: a branch built on it lands against the real one, so its review shows what the decoy holds beyond it."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            at.branched("decoy")
            at.committed("decoy", "hidden.txt", "hidden\n")
            at.git("push", "--quiet", "origin", "decoy:refs/heads/a/refs/heads/dev")
            at.branched("feature", "decoy")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            assert isinstance(await landed(started, "feature", agent), Accepted)
            reviewed = await started.view(
                "landing", "review", Naming(branch="feature"), Operator()
            )
        assert isinstance(reviewed, Accepted)
        assert isinstance(reviewed.output, Blocks)
        paths = [each.path for each in reviewed.output.blocks if isinstance(each, Diff)]
        assert "hidden.txt" in paths

    @lup.scenario
    async def a_store_reading_anothers_objects_pushes_nothing(
        self, by: Testing
    ) -> None:
        """Accepting pushes nothing from a store that reads objects from outside it, through `alternates` or `http-alternates`, whose history a push would send: the integration branch on the remote stays as it was."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            assert isinstance(await landed(started, "feature", agent), Accepted)
            await started.run("landing", "yes", reviewing(at, "feature"), Operator())
            info = at.project / ".git" / "objects" / "info"
            info.mkdir(parents=True, exist_ok=True)

            async def refused_with(name: str) -> bool:
                (info / name).write_text(f"{at.remote / 'objects'}\n")
                accepted = await started.run(
                    "landing", "accept", Accepting(branch="feature"), Operator()
                )
                (info / name).unlink()
                return isinstance(accepted, Refused)

            refused = [
                await refused_with(name) for name in ["alternates", "http-alternates"]
            ]
            after = at.remote_file("dev", "feature.txt")
        assert all(refused)
        assert after is None

    @lup.scenario
    async def a_branch_the_integration_branch_holds_is_accepted_with_nothing_pushed(
        self, by: Testing
    ) -> None:
        """Accepting a branch the integration branch holds already, merged there another way, pushes nothing and ends its trial."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            assert isinstance(await landed(started, "feature", agent), Accepted)
            await started.run("landing", "yes", reviewing(at, "feature"), Operator())
            at.git("push", "--quiet", "origin", "feature:dev")
            before = at.git("ls-remote", "origin", "refs/heads/dev")
            accepted = await started.run(
                "landing", "accept", Accepting(branch="feature"), Operator()
            )
            after = at.git("ls-remote", "origin", "refs/heads/dev")
            shown = await started.view("landing", "trial", TrialOf(), Operator())
        assert isinstance(accepted, Accepted)
        assert before == after
        assert isinstance(shown, Accepted)
        assert isinstance(shown.output, Blocks)
        assert offered(shown.output, "feature") == []

    @lup.scenario
    async def accepting_pushes_the_reviewed_tip_onto_the_integration_branch(
        self, by: Testing
    ) -> None:
        """Accepting a branch on trial pushes its reviewed tip, merged, onto the integration branch on the remote, which nothing else of landing moves; refused for a landing not said yes to."""
        agent = Agent.of("landing")
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            assert isinstance(await landed(started, "feature", agent), Accepted)
            unreviewed = await started.run(
                "landing", "accept", Accepting(branch="feature"), Operator()
            )
            before = at.remote_file("dev", "feature.txt")
            await started.run("landing", "yes", reviewing(at, "feature"), Operator())
            on_trial = at.remote_file("dev", "feature.txt")
            accepted = await started.run(
                "landing", "accept", Accepting(branch="feature"), Operator()
            )
            after = at.remote_file("dev", "feature.txt")
        assert isinstance(unreviewed, Refused)
        assert isinstance(accepted, Accepted)
        assert before is None
        assert on_trial is None
        assert after == "feature"

    @lup.scenario
    async def a_push_of_the_operators_own_they_approved_waits_no_more_and_an_accept_merges_onto_it(
        self, by: Testing
    ) -> None:
        """Where the integration branch moved by a push of the operator's own, outside the queue, what's on trial names as waiting on their approval the commit the machine's item asks about, citing the item, and once they approve it there, nothing waits, nor is anything lup ran before named; an accept then merges onto that tip on the remote, and what runs is that merge, holding the push."""
        with places() as at:
            started = await machine(by, at)
            at.branched("first")
            at.committed("first", "first.txt", "first\n")
            await gated(started, at)
            assert isinstance(
                await landed(started, "first", Agent.of("first")), Accepted
            )
            await started.run("landing", "yes", reviewing(at, "first"), Operator())
            await started.run(
                "landing", "accept", Accepting(branch="first"), Operator()
            )
            ran = await approved(started)
            assert ran is not None
            at.git("fetch", "--quiet", "origin")
            at.git("checkout", "--quiet", "dev")
            at.git("merge", "--quiet", "--ff-only", "origin/dev")
            at.branched("second")
            pushed = at.committed("dev", "outside.txt", "outside\n")
            at.git("push", "--quiet", "origin", "dev")
            asked = await started.run(
                "machine",
                "ask",
                Questioned(common=at.project / ".git", tip=pushed),
                Operator(),
            )
            assert isinstance(asked, Accepted), asked
            assert isinstance(asked.output, Model)
            item = Asked.model_validate(asked.output.model_dump()).item
            asking = live_line(
                await started.view("landing", "trial", TrialOf(), Operator())
            )
            answered = await done(started, item)
            runs_after = await approved(started)
            after = live_line(
                await started.view("landing", "trial", TrialOf(), Operator())
            )
            at.committed("second", "second.txt", "second\n")
            await gated(started, at)
            assert isinstance(
                await landed(started, "second", Agent.of("second")), Accepted
            )
            await started.run("landing", "yes", reviewing(at, "second"), Operator())
            accepted = await started.run(
                "landing", "accept", Accepting(branch="second"), Operator()
            )
            at.git("fetch", "--quiet", "origin")
            tip = at.git("rev-parse", "origin/dev")
            runs = await approved(started)
            running = None if runs is None else at.file_at(runs, "outside.txt")
            on_dev = [
                at.remote_file("dev", each) for each in ["outside.txt", "second.txt"]
            ]
            settled = live_line(
                await started.view("landing", "trial", TrialOf(), Operator())
            )
        assert answered == Called(module="machine", command="yes")
        assert runs_after == pushed
        assert runs_after != ran
        assert cited(after) == []
        assert cited(asking) == [f"@{item}"]
        assert isinstance(accepted, Accepted), accepted
        assert on_dev == ["outside", "second"]
        assert runs == tip
        assert running == "outside"
        assert cited(settled) == []

    @lup.scenario
    async def what_runs_is_built_on_the_local_integration_branch_the_operator_approved(
        self, by: Testing
    ) -> None:
        """What runs is built on the local integration branch's tip the operator approved, pushed or not: a branch put on trial runs with a commit of theirs they approved before pushing it, and keeps running with it as they take the branch out and put it back; a commit on the local integration branch they haven't approved, as a room could write, isn't run, and what's on trial cites the item asking them of it."""
        with places() as at:
            started = await machine(by, at)
            own = at.committed("dev", "own.txt", "own\n")
            assert isinstance(await approve(started, at, own), Accepted)
            at.branched("feature", "origin/dev")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            assert isinstance(
                await landed(started, "feature", Agent.of("landing")), Accepted
            )
            await started.run("landing", "yes", reviewing(at, "feature"), Operator())
            both = held(at, await approved(started), ["own.txt", "feature.txt"])
            for _ in range(2):
                await started.run(
                    "landing", "toggle", Naming(branch="feature"), Operator()
                )
            again = held(at, await approved(started), ["own.txt", "feature.txt"])
            at.committed("dev", "unreviewed.txt", "unreviewed\n")
            for _ in range(2):
                await started.run(
                    "landing", "toggle", Naming(branch="feature"), Operator()
                )
            runs = held(at, await approved(started), ["own.txt", "unreviewed.txt"])
            asking = live_line(
                await started.view("landing", "trial", TrialOf(), Operator())
            )
            waits = await waiting(started)
        assert both == ["own", "feature"]
        assert again == ["own", "feature"]
        assert runs == ["own", None]
        [cite] = cited(asking)
        assert int(cite.removeprefix("@")) in waits

    @lup.scenario
    async def approving_a_new_tip_of_the_integration_branch_keeps_whats_on_trial_running(
        self, by: Testing
    ) -> None:
        """Approving a new tip of the integration branch through the machine's question, its item's done as the terminal's yes, runs that tip with every branch on trial merged in, approved the same way, and what's on trial waits on nothing more."""
        with places() as at:
            started = await machine(by, at)
            at.branched("feature")
            at.committed("feature", "feature.txt", "feature\n")
            await gated(started, at)
            assert isinstance(
                await landed(started, "feature", Agent.of("landing")), Accepted
            )
            await started.run("landing", "yes", reviewing(at, "feature"), Operator())
            tip = at.committed("dev", "own.txt", "own\n")
            asked = await started.run(
                "machine",
                "ask",
                Questioned(common=at.project / ".git", tip=tip),
                Operator(),
            )
            assert isinstance(asked, Accepted), asked
            assert isinstance(asked.output, Model)
            item = Asked.model_validate(asked.output.model_dump()).item
            answered = await done(started, item)
            runs = await approved(started)
            running = held(at, runs, ["own.txt", "feature.txt"])
            after = live_line(
                await started.view("landing", "trial", TrialOf(), Operator())
            )
        assert answered == Called(module="machine", command="yes")
        assert runs != tip
        assert running == ["own", "feature"]
        assert cited(after) == []

    @lup.scenario
    async def an_accept_onto_a_push_the_operator_hasnt_approved_waits_on_its_review(
        self, by: Testing
    ) -> None:
        """Accepting a branch while the integration branch holds a push from outside the queue the operator hasn't approved merges nothing onto it, and runs none of it: the accept waits on their review of it, the machine's item, which the branch's line in what's on trial cites and the agent who asked for it is told of; once they approve it there, the queue goes on by itself, and the branch reaches the integration branch on top of the push, what runs holding both. Kept rather than approved, the accept is refused, nothing merged, the branch stays on trial, and the commit kept isn't asked of again as what's on trial changes."""
        asking = Agent.of("asking")
        with places() as at:
            started = await machine(by, at)
            for branch in ["first", "second"]:
                at.branched(branch)
                at.committed(branch, f"{branch}.txt", f"{branch}\n")
                await gated(started, at)
                assert isinstance(
                    await landed(started, branch, Agent.of(branch)), Accepted
                )
                await started.run("landing", "yes", reviewing(at, branch), Operator())
            at.committed("dev", "outside.txt", "outside\n")
            at.git("push", "--quiet", "origin", "dev")
            await told(started, asking)
            await wanted(started, "first", asking)
            accepting = asyncio.create_task(
                started.run("landing", "accept", Accepting(branch="first"), Operator())
            )
            item = await cited_on(started, "first")
            unmerged = [
                at.remote_file("dev", "first.txt"),
                *held(at, await approved(started), ["outside.txt"]),
            ]
            heard = await told(started, asking)
            answered = await done(started, item)
            accepted = await accepting
            landed_on = [
                at.remote_file("dev", each) for each in ["outside.txt", "first.txt"]
            ]
            running = held(at, await approved(started), ["outside.txt", "first.txt"])
            at.committed("dev", "again.txt", "again\n")
            at.git("fetch", "--quiet", "origin")
            at.git("merge", "--quiet", "--no-edit", "origin/dev")
            again = at.git("rev-parse", "dev")
            at.git("push", "--quiet", "origin", "dev")
            declining = asyncio.create_task(
                started.run("landing", "accept", Accepting(branch="second"), Operator())
            )
            kept_item = await cited_on(started, "second")
            kept = await started.run(
                "machine",
                "keep_running",
                Keeping(common=at.project / ".git", tip=again, item=kept_item),
                Operator(),
            )
            refused = await declining
            second = at.remote_file("dev", "second.txt")
            unasked = await waiting(started)
            for _ in range(2):
                await started.run(
                    "landing", "toggle", Naming(branch="second"), Operator()
                )
            asked_again = [
                each for each in await waiting(started) if each not in unasked
            ]
            shown = await started.view("landing", "trial", TrialOf(), Operator())
        assert unmerged == [None, None]
        assert any(f"@{item}" in each for each in heard)
        assert answered == Called(module="machine", command="yes")
        assert isinstance(accepted, Accepted), accepted
        assert landed_on == ["outside", "first"]
        assert running == ["outside", "first"]
        assert isinstance(kept, Accepted), kept
        assert isinstance(refused, Refused)
        assert "second" in refused.rejection.about
        assert second is None
        assert asked_again == []
        assert isinstance(shown, Accepted)
        assert isinstance(shown.output, Blocks)
        assert "accept" in offered(shown.output, "second")
