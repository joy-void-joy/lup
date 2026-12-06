"""Checking a module's promises, as the gate does: a scenario run on hypothesis's draws, an invariant over runs of calls through every door of its module, and the smallest run that breaks either kept to say so.

The gate's check is repeatable: each promise draws from a seed its own source
fixes, so a tree gets the same values, and the same verdict, every time. An
exploring check draws from a random seed, many more values, to find what the
gate's doesn't; what it finds is written into a scenario by whoever fixes it
(`lup/core/testing/README.md`, *Checking*).
"""

import asyncio
import hashlib
import inspect
import tempfile
from contextlib import chdir
from functools import partial
from typing import TYPE_CHECKING

from hypothesis import HealthCheck, Phase, given, reject, seed, settings
from hypothesis import strategies as st
from pydantic import BaseModel, ValidationError

from lup.core.declaration.project import Project
from lup.core.doors.command import CommandDoor
from lup.core.doors.door import DoorError
from lup.core.doors.parts import Given
from lup.core.doors.service import ServiceDoor
from lup.core.doors.tool import ToolDoor
from lup.core.environment.doors import Entry
from lup.core.environment.testing.guarding import Guard, HaltedError
from lup.core.environment.testing.harness import (
    Harness,
    Resolving,
    Run,
    StandIn,
    constrained,
    promises,
    watched,
)
from lup.core.environment.testing.simulation import Simulation
from lup.core.errors import LupError
from lup.core.testing.harness import (
    Answering,
    Broken,
    Heard,
    Kept,
    Ran,
    Scripted,
    Sent,
    Served,
    ToolCall,
    sent,
)
from lup.core.testing.promise import InvariantDoor
from lup.core.types import Model

if TYPE_CHECKING:
    from collections.abc import Callable

    from hypothesis.strategies import SearchStrategy

    from lup.core.declaration.module import Module
    from lup.core.doors.parties import Party
    from lup.core.environment.doors import Doors
    from lup.core.testing.harness import Call


class Exploring(Model):
    """How a check explores: how many runs it makes of each promise, and whether their values follow from its source."""

    runs: int = 100
    """How many runs it makes of a promise that draws; one that draws nothing
    runs once."""
    seeded: bool = True
    """Whether each promise draws from a seed its source fixes, as the gate's
    check does, rather than a random one, as an exploring check does."""


class Check(Model, arbitrary_types_allowed=True):
    """One promise to check, with the project whose doors an invariant's runs call."""

    entry: Entry
    project: Project
    guard: Guard | None = None
    """What guards the check against being stuck or too slow, told of each
    slice it runs; none where nothing guards it."""

    def said(self) -> str:
        """Name the promise: `CounterPromises.never_goes_back`."""
        return self.entry.method.taken.qualified

    def checked(self, exploring: Exploring) -> Kept | Broken:
        """Check the promise over as many runs as `exploring` says, and say how it fared: kept, or broken by the smallest run hypothesis found.

        Hypothesis's explain phase is left out: a broken promise is told by its
        own run, its calls and their slices, and explaining which of its values
        matter runs it again hundreds of times, tracing every line, after which
        the run it replays last, which the report names, isn't the shrunk one.

        Shown here as well as promised, since a promise checking this runs
        under the very check it's about, which couldn't tell it fails no more:

        >>> from lup.core.testing.promises import Counter, counter
        >>> [small] = [each for each in promises(Counter()) if each.name == "every_number_is_small"]
        >>> broken = Check(entry=small, project=counter()).checked(Exploring())
        >>> type(broken).__name__, broken.drawn
        ('Broken', [Small(number=10)])
        """
        runs: list[Run] = []
        resolving = Resolving()

        def once(data: st.DataObject) -> None:
            run = Run(checking=partial(checked, guard=self.guard))
            runs.append(run)
            loop = Simulation(
                choose=chooser(data), watch=watching(self.guard), rest=run.rested
            )
            try:
                loop.run_until_complete(
                    self.ran(
                        Harness(
                            data=data, run=run, gated=self.project, resolving=resolving
                        )
                    )
                )
            except Exception as error:
                run.error = error
                raise

        test = given(st.data())(once)
        if exploring.seeded:
            test = seed(self.seed())(test)
        test = settings(
            database=None,
            deadline=None,
            max_examples=exploring.runs,
            phases=[each for each in Phase if each is not Phase.explain],
            report_multiple_bugs=False,
            suppress_health_check=[HealthCheck.too_slow, HealthCheck.nested_given],
        )(test)
        try:
            test()
        except HaltedError as halted:
            broke = next((each for each in reversed(runs) if each.error), None)
            if broke is None or broke.error is None:
                raise
            return self.broken(broke, broke.error, halted.why)
        except Exception as error:
            return self.broken(runs[-1], error)
        return Kept(promise=self.said())

    def broken(self, run: Run, error: BaseException, halted: str = "") -> Broken:
        """Say the promise is broken by `run`, the smallest found, or the smallest found before the guard halted the check, saying why."""
        return Broken(
            promise=self.said(),
            drawn=run.drawn,
            calls=run.calls,
            slices=run.slices,
            error=error,
            halted=halted,
        )

    async def ran(self, harness: Harness) -> None:
        """Run the promise once, then stop what it started: a scenario's story, or a run of calls through every door of its module, the invariant checked after each."""
        try:
            await self.told(harness)
        finally:
            await harness.run.stopped()

    async def told(self, harness: Harness) -> None:
        """Run the promise once: a scenario's story on its class made for it, or a run of calls through every door of its module, the invariant checked after each.

        The calls are made from a directory of their own, removed after: a door
        writing where it's told, as `lup new` does, writes there rather than in
        the repository the gate checks.
        """
        method = self.entry.method
        if not isinstance(method.door, InvariantDoor):
            serves = self.entry.serves
            made = serves.part.made(serves.module, Given())
            told = method.function(made, by=harness)
            if isinstance(told, bool):
                message = f"the scenario `{self.said()}` answers a verdict"
                raise DoorError(message)
            await told
            return
        module = self.entry.serves.module.name
        reached = await harness.reached(
            self.project,
            runs=StandIn(heard=Heard(), otherwise=Scripted(answers=[Answering()])),
        )
        mine = reached.only(method, module)
        drawn = harness.data.draw(st.lists(calls(reached.doors, module)))
        with tempfile.TemporaryDirectory(prefix="lup-calls-") as apart, chdir(apart):
            await asyncio.gather(*(mine.answered(each) for each in drawn))

    def seed(self) -> int:
        """Return the seed the promise's own source fixes, its name and its body, so its values change only as it does."""
        function = self.entry.method.function
        try:
            source = inspect.getsource(function)
        except OSError:
            source = ""
        hashed = hashlib.blake2b(f"{self.said()}\n{source}".encode(), digest_size=8)
        return int.from_bytes(hashed.digest())


def chooser(data: st.DataObject) -> Callable[[int], int]:
    """Return how a run's loop chooses what runs next among so many: as hypothesis draws, its first choice asyncio's own."""

    def choose(choices: int) -> int:
        return data.draw(st.integers(min_value=0, max_value=choices - 1))

    return choose


def watching(
    guard: Guard | None,
) -> Callable[[asyncio.Handle], Callable[[], None] | None]:
    """Return how a run's loop watches each slice: told to `guard`, where there's one, as the check going on, and each invariant checked over it."""

    def watch(handle: asyncio.Handle) -> Callable[[], None] | None:
        if guard is not None:
            guard.beat()
        return watched(handle)

    return watch


def checked(
    project: Project, module: Module, promise: str | None, guard: Guard | None = None
) -> list[Kept | Broken]:
    """Check the promise named `promise` of `module`, in `project`, or every one where none is named, as the gate does, guarded by `guard`, and say how each fared."""
    return [
        Check(entry=entry, project=project, guard=guard).checked(Exploring())
        for entry in promises(module)
        if promise is None or promise == entry.name
    ]


def calls(doors: Doors, module: str) -> SearchStrategy[Call]:
    """Return every call a party could make through the doors `doors` serve of the module named `module`: each tool, command and service, given a value of what it takes, by a party of any its doors name.

    An invariant's runs call its own module's doors alone: only they change the state
    it reads, its services among them, which code in another module calls; the
    rest of a project's doors, the core's growing with each submodule, would
    only dilute the search. A scenario checks every invariant of every module it
    starts, over every call it makes.
    """
    entries = [
        entry
        for entry in doors.entries()
        if entry.serves.module.name == module
        and isinstance(entry.method.door, ToolDoor | CommandDoor | ServiceDoor)
    ]
    if not entries:
        return st.nothing()
    parties: list[type[Party]] = list(
        dict.fromkeys(party for entry in entries for party in entry.method.parties())
    )
    by = st.sampled_from(parties).flatmap(st.from_type)
    return st.one_of(*(call(entry, by) for entry in entries))


def call(entry: Entry, by: SearchStrategy[Party]) -> SearchStrategy[Call]:
    """Return a call through `entry`'s door, given a value of what it takes, by a party drawn from `by`."""
    module = entry.serves.module.name
    door = entry.method.door

    def made(value: Sent, party: Party) -> Call:
        match door:
            case ToolDoor():
                return ToolCall(tool=entry.name, arguments=sent(value), by=party)
            case ServiceDoor():
                return Served(service=entry.name, given=sent(value), by=party)
            case _:
                return Ran(
                    module=module, command=entry.name, arguments=sent(value), by=party
                )

    given = entry.method.taken.given().annotation
    if isinstance(given, type) and issubclass(given, BaseModel):
        return st.builds(made, sendable(given), by)
    return st.builds(made, st.from_type(entry.method.taken.given().annotation), by)


def sendable[T](kind: type[T]) -> SearchStrategy[T]:
    """Return how a run draws a value of `kind` a party sends through a door: as pydantic constrains it (`constrained`), a draw `kind` refuses as it's made, as a tool's spec with no summary, left out, since the door would refuse it before its method saw it."""
    constrained(kind)

    @st.composite
    def drawn(draw: st.DrawFn) -> T:
        try:
            return draw(st.from_type(kind))
        except ValidationError, LupError:
            return reject()

    return drawn()
