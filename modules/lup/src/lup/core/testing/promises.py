"""The testing submodule's promises: what a module's author can count on of how their promises are checked.

Each is checked through the harness over an example module, a counter, whose
own promises the harness checks as the gate does (`Started.checked`). Its count
is its part's `State`, made afresh each time lup starts; a party reads it
through a tool. Its bump reads the count, waits, then writes it, so two bumps
that overlap lose one: a race an invariant catches only where calls interleave
(`README.md` here, *Invariants*). It rings a bell, a program the harness
stands in for, where a party rings it and where it chimes, which an invariant
over what calls run catches; and it swings, either coming back within the call
or left swinging, which an invariant checked at rest tells apart.

The guard's promises run pytest itself on a scratch repository, as the gate
does, since what they promise is how a check fares against the clock and the
processor, which nothing in the process checking them can stand in for.
"""

import asyncio
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from pydantic import Field

import lup
from lup import (
    Agent,
    Model,
    Module,
    Modules,
    Operator,
    Part,
    Parts,
    Program,
    Project,
    ProjectError,
    State,
)
from lup.core.programs import run
from lup.core.testing import (
    Accepted,
    Answering,
    Broken,
    BrokenInvariantError,
    Kept,
    Scripted,
    Settled,
    Step,
    Testing,
    ToolCall,
    raises,
)


class Tally(Model):
    """How far the counter has counted, as its part keeps it while lup runs."""

    count: int = 0


class Bumping(Model):
    """How far to move the count."""

    by: int


class Climbing(Model):
    """How far to move the count up."""

    by: int = Field(ge=0)


class Asking(Model):
    """Nothing: what reading the count takes."""


class Count(Model):
    """How far the counter has counted: its state, as a party sees it."""

    count: int


class Swinging(Model):
    """Whether the counter is swinging, as its part keeps it while lup runs."""

    swinging: bool = False


class Small(Model):
    """A number a scenario promises is small, which it isn't always."""

    number: int = Field(ge=0)


BELL = {"bell": Scripted(answers=[Answering(when=["ring"])])}
"""The counter's bell, stood in for wherever lup starts the counter: it rings."""


class CounterPart(Part):
    """The counter's tools: one moves the count and one reads it, two sound its bell, and two swing it."""

    tally: State[Tally] = Tally()
    """How far it has counted."""
    swing: State[Swinging] = Swinging()
    """Whether it's swinging."""
    bell: Program = Program(name="bell", why="rings for the counter")

    @lup.tool
    async def bump(self, bumping: Bumping) -> Count:
        """Move the count by as much as asked.

        It reads the count, waits, then writes it, so a bump overlapping
        another loses it.
        """
        count = self.tally.count
        await asyncio.sleep(0)
        self.tally = Tally(count=count + bumping.by)
        return Count(count=self.tally.count)

    @lup.tool
    async def rang(self, _asking: Asking) -> Count:
        """Ring the bell."""
        await self.bell.ran("ring")
        return Count(count=self.tally.count)

    @lup.tool
    async def chimed(self, _asking: Asking) -> Count:
        """Chime the bell, as a clock does."""
        await self.bell.ran("chime")
        return Count(count=self.tally.count)

    @lup.tool
    async def swung(self, _asking: Asking) -> Count:
        """Swing, and come back to rest within the call."""
        self.swing = Swinging(swinging=True)
        await asyncio.sleep(0)
        self.swing = Swinging()
        return Count(count=self.tally.count)

    @lup.tool
    async def pushed(self, _asking: Asking) -> Count:
        """Set the counter swinging, and leave it."""
        self.swing = Swinging(swinging=True)
        return Count(count=self.tally.count)

    @lup.tool(reads=True)
    async def counted(self, _asking: Asking) -> Count:
        """Read how far the counter has counted."""
        return Count(count=self.tally.count)


class CounterPromises(Part):
    """The counter's promises: invariants it keeps and invariants it breaks, alone or only where bumps overlap, over its part's state or what its tool reads, and a scenario of each."""

    @lup.invariant
    def reading_changes_nothing(self, step: Step[Count]) -> bool:
        """Reading the count never moves it, as its tool reads it."""
        match step.call:
            case ToolCall(tool="counted"):
                return step.after.count == step.before.count
            case _:
                return True

    @lup.invariant
    def moves_by_what_its_bumped(self, step: Step[Tally]) -> bool:
        """The count moves by what a bump asks, on the slice that ends it, and not at all otherwise, which two bumps overlapping break."""
        moved = step.after.count - step.before.count
        match step.call:
            case ToolCall(tool="bump", arguments=arguments) if isinstance(
                step.answered, Accepted
            ):
                return moved == Bumping.model_validate(arguments).by
            case _:
                return moved == 0

    @lup.invariant
    def never_goes_back(self, step: Step[Tally]) -> bool:
        """The count never goes down, which a bump by a negative number breaks."""
        return step.after.count >= step.before.count

    @lup.invariant
    def the_bell_sounds_only_when_rung(self, step: Step) -> bool:
        """The bell sounds only where a party rings it, which a chime breaks."""
        match step.call:
            case ToolCall(tool="rang"):
                return True
            case _:
                return not step.ran("bell")

    @lup.invariant
    def still_once_settled(self, settled: Settled[Swinging]) -> bool:
        """Once lup settles, the counter isn't swinging, which a swing coming back within its call never breaks, and a push leaving it swinging does."""
        return not settled.state.swinging

    @lup.scenario
    async def counts_what_its_told(self, by: Testing) -> None:
        """A bump up moves the count up by what it asks."""
        started = await by.started(counter(), programs=BELL)
        bumping = by.any(Climbing)
        agent = by.any(Agent)
        await started.call("bump", bumping, agent)
        counted = await started.call("counted", Asking(), agent)
        assert isinstance(counted, Accepted)
        assert counted.output == Count(count=bumping.by)

    @lup.scenario
    async def a_swing_comes_to_rest(self, by: Testing) -> None:
        """A swing leaves the counter as it was, once lup settles."""
        started = await by.started(counter(), programs=BELL)
        agent = by.any(Agent)
        await started.call("swung", Asking(), agent)
        await asyncio.sleep(1)
        counted = await started.call("counted", Asking(), agent)
        assert isinstance(counted, Accepted)
        assert counted.output == Count(count=0)

    @lup.scenario
    async def every_number_is_small(self, by: Testing) -> None:
        """Every number is below ten, which ten breaks."""
        assert by.any(Small).number < 10

    @lup.scenario
    async def every_byte_is_ascii(self, by: Testing) -> None:
        """Every byte drawn is ASCII, which a byte past it, as in `b"\\x80"`, breaks."""
        assert by.any(bytes).isascii()

    @lup.scenario(every_project=True)
    async def the_project_counts(self, by: Testing) -> None:
        """Whichever project's gate checks this selects the counter."""
        started = await by.started(by.project(), programs=BELL)
        assert any(each.name == Counter.name for each in started.modules)


class Counter(Module):
    """Counting, which the harness's promises check it with.

    Counting: an example module the testing submodule's promises check the harness with.
    """

    name = "counter"
    parts: Parts = Parts.of(CounterPart, CounterPromises)


def counter() -> Project:
    """Return a project of lup's default modules and the counter."""
    return Project(modules=Modules.default().add(Counter()))


class Checked(Model):
    """How one check of a run of pytest ended, as its report says."""

    name: str
    failed: bool
    told: str = ""
    """What its failure told, where it failed."""
    properties: dict[str, str]
    """What the gate's plugin marked it with, by name: why the guard halted it
    (`lup-halted`), the processor's seconds it took past its `slow`
    (`lup-slow`), or how it failed before it held (`lup-flaky`)."""


def gated(files: dict[str, str], limits: dict[str, float]) -> list[Checked]:
    """Run pytest, as the gate does, on a scratch repository holding `files`, by their names, its guard's limits in seconds `limits`, and say how each check ended."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for name, text in files.items():
            (root / name).write_text(text)
        report = root / "report.xml"
        settings = [
            each
            for name, value in limits.items()
            for each in ["-o", f"lup_{name}={value}"]
        ]
        run(
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            f"--junitxml={report}",
            *settings,
            cwd=root,
            checked=False,
        )
        # lup: ignore("S314", why="the XML is the report of a run of pytest this promise started")
        cases = ET.parse(report).getroot().iter("testcase")
        return [checked(case) for case in cases]


def checked(case: ET.Element) -> Checked:
    """Read how one check ended from its case in pytest's JUnit report."""
    failure = case.find("failure")
    return Checked(
        name=case.get("name", ""),
        failed=failure is not None,
        told="" if failure is None else "".join(failure.itertext()),
        properties={
            each.get("name", ""): each.get("value", "")
            for each in case.iter("property")
        },
    )


STUCK = """
import threading

import pytest


@pytest.mark.unpromised(why="stuck on purpose, for the guard's promise")
def test_stuck():
    held = threading.Lock()
    held.acquire()
    held.acquire()


@pytest.mark.unpromised(why="the check after a stuck one, for the guard's promise")
def test_after():
    pass
"""
"""A check stuck on a lock nothing releases, and one after it."""

SPINNING = """
import time

import pytest


@pytest.mark.unpromised(why="spending the processor's time on purpose, for the guard's promise")
def test_spinning():
    began = time.process_time()
    while time.process_time() - began < {seconds}:
        pass
"""
"""A check spending as many seconds of the processor's time as `seconds` says."""

FLAKY = """
from pathlib import Path

import lup
from lup import Module, Modules, Part, Parts, Project
from lup.core.testing import Testing

MARK = Path(__file__).parent / "failed"


class FlakyPromises(Part):
    \"\"\"A promise that fails the first time it's checked.\"\"\"

    @lup.scenario
    async def holds_once_it_failed(self, by: Testing) -> None:
        \"\"\"It holds once it has failed.\"\"\"
        failed = MARK.exists()
        MARK.touch()
        assert failed


class Flaky(Module):
    \"\"\"A module whose promise depends on more than its tree.\"\"\"

    name = "flaky"
    parts: Parts = Parts.of(FlakyPromises)


project = Project(modules=Modules.default().add(Flaky()))
"""
"""A declaration whose module's promise fails the first time it's checked and holds after, as one depending on more than its tree does."""

BROKEN = """
import lup
from lup import Module, Modules, Part, Parts, Project
from lup.core.testing import Testing


class BrokenPromises(Part):
    \"\"\"A promise every number below ten breaks.\"\"\"

    @lup.scenario
    async def every_number_is_ten_or_more(self, by: Testing) -> None:
        \"\"\"Every number is ten or more.\"\"\"
        assert by.any(int) >= 10


class Broken(Module):
    \"\"\"A module whose promise doesn't hold.\"\"\"

    name = "broken"
    parts: Parts = Parts.of(BrokenPromises)


project = Project(modules=Modules.default().add(Broken()))
"""
"""A declaration whose module's promise any number below ten breaks, the smallest being 0."""


class TestingPromises(Part):
    """What a module's author can count on of how their promises are checked."""

    @lup.scenario
    async def an_invariant_is_checked_after_every_call_a_scenario_makes(
        self, by: Testing
    ) -> None:
        """Every invariant of every module a scenario starts is checked over each call it makes, and one that doesn't hold fails the scenario there."""
        started = await by.started(counter(), programs=BELL)
        agent = by.any(Agent)
        await started.call("bump", Bumping(by=1), agent)
        with raises(BrokenInvariantError) as broken:
            await started.call("bump", Bumping(by=-1), agent)
        step = broken.raised().step
        assert isinstance(step, Step)
        assert isinstance(step.before, Tally)
        assert step.before.count == 1

    @lup.scenario
    async def an_invariant_reads_what_each_slice_of_a_call_ran(
        self, by: Testing
    ) -> None:
        """An invariant reads what each slice of a call ran, the programs and their arguments, credited to that call: reading no state, it sees what calls do rather than what a module holds, and one a call breaks fails it there."""
        started = await by.started(counter(), programs=BELL)
        agent = by.any(Agent)
        await started.call("rang", Asking(), agent)
        with raises(BrokenInvariantError) as broken:
            await started.call("chimed", Asking(), agent)
        failed = broken.raised()
        assert failed.invariant == "CounterPromises.the_bell_sounds_only_when_rung"
        assert any("chime" in each for each in failed.step.ran("bell"))

    @lup.scenario
    async def an_invariant_at_rest_sees_lup_once_it_settles(self, by: Testing) -> None:
        """An invariant over lup at rest is checked whenever nothing is ready to run: what a call changes and puts back before lup settles holds it, and what lup settles on breaks it, told with the shortest run that does."""
        started = await by.started(counter(), programs=BELL)
        [kept] = await started.checked("counter", "a_swing_comes_to_rest")
        [broken] = await started.checked("counter", "still_once_settled")
        assert isinstance(kept, Kept)
        assert isinstance(broken, Broken)
        assert isinstance(broken.error, BrokenInvariantError)
        assert isinstance(broken.error.step, Settled)
        [call] = broken.calls
        assert isinstance(call, ToolCall)
        assert call.tool == "pushed"

    @lup.scenario
    async def a_broken_invariant_is_told_with_the_shortest_run_that_breaks_it(
        self, by: Testing
    ) -> None:
        """An invariant that a run of calls through its project's doors breaks is reported broken, with the shortest run hypothesis finds, its last call the one that broke it."""
        started = await by.started(counter(), programs=BELL)
        [broken] = await started.checked("counter", "never_goes_back")
        assert isinstance(broken, Broken)
        assert isinstance(broken.error, BrokenInvariantError)
        [call] = broken.calls
        assert isinstance(call, ToolCall)
        assert Bumping.model_validate(call.arguments).by == -1

    @lup.scenario
    async def an_invariant_broken_only_where_calls_overlap_is_told_with_how_they_interleaved(
        self, by: Testing
    ) -> None:
        """An invariant that only calls overlapping break, each slice of a call a step of its own, is reported broken with the calls and the order their slices ran in."""
        started = await by.started(counter(), programs=BELL)
        [broken] = await started.checked("counter", "moves_by_what_its_bumped")
        assert isinstance(broken, Broken)
        assert isinstance(broken.error, BrokenInvariantError)
        first, second = broken.calls
        assert all(isinstance(each, ToolCall) for each in (first, second))
        ends = max(at for at, each in enumerate(broken.slices) if each == first)
        assert broken.slices.index(second) < ends

    @lup.scenario
    async def a_run_never_waits_on_real_time(self, by: Testing) -> None:
        """A run's clock moves only when nothing else can run, straight to the next timer: an hour's sleep passes at once, its clock an hour on."""
        loop = asyncio.get_running_loop()
        began = loop.time()
        await asyncio.sleep(3600)
        assert loop.time() - began >= 3600

    @lup.scenario
    async def work_handed_to_a_thread_runs_within_a_run(self, by: Testing) -> None:
        """Work handed to a thread (`asyncio.to_thread`), as code moving blocking file work off the loop does, runs within a run, taking no time on its clock: what it gives is what's awaited, and what it raises is raised there."""
        loop = asyncio.get_running_loop()
        began = loop.time()
        number = by.any(int)
        assert await asyncio.to_thread(abs, number) == abs(number)
        with raises(ValueError):
            await asyncio.to_thread(int, "not a number")
        assert loop.time() == began

    @lup.scenario
    async def a_promise_that_holds_is_kept(self, by: Testing) -> None:
        """An invariant that holds over every run, and a scenario that holds for every value it draws, are kept."""
        started = await by.started(counter(), programs=BELL)
        [invariant] = await started.checked("counter", "reading_changes_nothing")
        [scenario] = await started.checked("counter", "counts_what_its_told")
        assert isinstance(invariant, Kept)
        assert isinstance(scenario, Kept)

    @lup.scenario
    async def a_promise_about_every_project_is_checked_over_the_one_checking_it(
        self, by: Testing
    ) -> None:
        """A promise about every project is checked over the project whose gate checks it, as that project declares it."""
        started = await by.started(counter(), programs=BELL)
        [kept] = await started.checked("counter", "the_project_counts")
        assert isinstance(kept, Kept)

    @lup.scenario
    async def a_broken_scenario_is_told_with_the_smallest_values_it_drew(
        self, by: Testing
    ) -> None:
        """A scenario that a value it draws breaks is reported broken, with the smallest values hypothesis finds."""
        started = await by.started(counter(), programs=BELL)
        [broken] = await started.checked("counter", "every_number_is_small")
        assert isinstance(broken, Broken)
        [small] = broken.drawn
        assert isinstance(small, Small)
        assert small.number == 10

    @lup.scenario
    async def a_promise_may_draw_a_value_of_any_kind(self, by: Testing) -> None:
        """A scenario may draw a value of any kind, bytes that aren't text among them, and is told broken with the smallest it drew, as drawn."""
        started = await by.started(counter(), programs=BELL)
        [broken] = await started.checked("counter", "every_byte_is_ascii")
        assert isinstance(broken, Broken)
        [drawn] = broken.drawn
        assert drawn == b"\x80"

    @lup.scenario
    async def an_invariant_with_nowhere_to_read_its_state_fails_to_start(
        self, by: Testing
    ) -> None:
        """An invariant reads its module's state from a part's field typed `State[…]`, or through a door of the module that only reads: a module holding an invariant with neither fails to start, naming it, rather than its invariant going unchecked."""

        class Unread(Counter):
            """A counter whose count is neither held nor read."""

            parts: Parts = Parts.of(CounterPromises)

        with raises(ProjectError) as failed:
            await by.started(
                Project(modules=Modules.default().add(Unread())), programs=BELL
            )
        invariants = [
            "CounterPromises.reading_changes_nothing",
            "CounterPromises.moves_by_what_its_bumped",
            "CounterPromises.never_goes_back",
        ]
        assert any(each in failed.raised().about for each in invariants)

    @lup.scenario
    async def an_invariant_reads_a_state_only_the_operator_may(
        self, by: Testing
    ) -> None:
        """An invariant reads its module's state through a door only the operator may call, as through any door that only reads, so a module's whole state needn't be every agent's to read."""

        class OperatorsCount(CounterPart, project=True):
            """The counter's tools, its count the operator's alone to read."""

            @lup.tool(reads=True)
            async def counted(self, _asking: Asking, by: Operator) -> Count:
                """Read how far the counter has counted."""
                return Count(count=self.tally.count)

        class Guarded(Counter):
            """A counter whose count only the operator reads."""

            parts: Parts = Parts.of(OperatorsCount, CounterPromises)

        started = await by.started(
            Project(modules=Modules.default().add(Guarded())), programs=BELL
        )
        [kept] = await started.checked("counter", "reading_changes_nothing")
        assert isinstance(kept, Kept)

    @lup.scenario
    async def a_stuck_check_fails_and_the_run_goes_on(self, by: Testing) -> None:
        """A check in which nothing runs for the guard's `stalled`, as one stuck on a lock, fails, saying why, and the run goes on to the next check, rather than hanging the gate."""
        stuck, after = gated({"test_stuck.py": STUCK}, {"stalled": 1})
        assert stuck.failed
        assert "lup-halted" in stuck.properties
        assert not after.failed

    @lup.scenario
    async def a_check_past_its_ceiling_fails(self, by: Testing) -> None:
        """A check taking more of the processor's time than the guard's `ceiling` fails as too slow, though it goes on moving."""
        [spinning] = gated(
            {"test_spinning.py": SPINNING.format(seconds=30)},
            {"stalled": 60, "ceiling": 1},
        )
        assert spinning.failed
        assert "lup-halted" in spinning.properties

    @lup.scenario
    async def a_slow_check_passes_marked_to_fix(self, by: Testing) -> None:
        """A check taking more of the processor's time than the guard's `slow`, within its ceiling, passes, marked as slow to fix."""
        [spinning] = gated(
            {"test_spinning.py": SPINNING.format(seconds=0.5)},
            {"stalled": 60, "slow": 0.2},
        )
        assert not spinning.failed
        assert "lup-slow" in spinning.properties

    @lup.scenario
    async def a_promise_failing_then_holding_passes_marked_to_fix(
        self, by: Testing
    ) -> None:
        """A promise that fails, then holds when checked again on the same values, depends on more than its tree: it passes, marked with how it failed, to fix, rather than failing a branch it may have nothing to do with."""
        ran = gated({"lup_project.py": FLAKY}, {})
        [flaky] = [
            each for each in ran if each.name == "FlakyPromises.holds_once_it_failed"
        ]
        assert not flaky.failed
        assert "lup-flaky" in flaky.properties

    @lup.scenario
    async def a_broken_promise_fails_its_check_told_with_what_broke_it(
        self, by: Testing
    ) -> None:
        """A promise a run breaks fails its check in pytest's report, as the gate runs it, whatever checks it inside: told with the smallest value it drew."""
        ran = gated({"lup_project.py": BROKEN}, {})
        [broken] = [
            each
            for each in ran
            if each.name == "BrokenPromises.every_number_is_ten_or_more"
        ]
        assert broken.failed
        assert repr(0) in broken.told
