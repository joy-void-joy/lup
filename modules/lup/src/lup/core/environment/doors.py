"""Serving a module's methods, and calling them through their doors: the doors' environment side.

Resolving a declaration lists every part each module serves (`Doors.of`),
refusing a part that can't be made with the module listing it, a method that
can't be behind its door, what two methods would share: a name across the
project's modules where their door names them so, as a tool's or a service's
(`Door.named_across`), else within one module; a part saying it calls a part
nothing serves; and a part in each session's room that can't be reached
there, as one the operator may call (`roomed`).

Starting what's served (`Doors.started`) makes each part once, with its module
and what it holds, runs what each runs at `Starting`, and carries a service's
call made in it to the part serving it (`Running`). Calling through a door
(`Running.call`, `.serve`, `.run`) finds the method, checks who calls,
reads what it's given as the model it takes, and runs it on its part, answering
`Accepted` or `Refused`: what the harness and the containers call. Stopping
(`Running.stopped`) runs what each runs at `Stopping`, then cancels what it
started.
"""

import asyncio
from abc import ABC, abstractmethod
from contextlib import contextmanager
from contextvars import ContextVar
from functools import cached_property
from typing import override
lazy from collections.abc import Generator
lazy from pathlib import Path

from pydantic import BaseModel, Field, JsonValue, PydanticUserError, ValidationError

from lup.core.declaration.errors import ProjectError
from lup.core.declaration.grammar import listed
from lup.core.declaration.module import Module
from lup.core.doors.command import CommandDoor
from lup.core.doors.door import (
    Accepted,
    Answer,
    Door,
    DoorError,
    Method,
    Refused,
    RefusedError,
    Rejection,
    served,
)
from lup.core.doors.events import Event, Heeded, Starting, Stopping, Unheard
from lup.core.doors.on import OnDoor
from lup.core.doors.parties import (
    Agent,
    Codebase,
    Machine,
    Machinewide,
    Operator,
    Party,
    said,
)
from lup.core.doors.parts import Declared, Given, Part, Parts, Runs, SshAgent
from lup.core.doors.service import (
    CARRYING,
    DOORWAY,
    WITHIN,
    Carrier,
    ServiceDoor,
    UnreachedError,
)
from lup.core.doors.tool import ToolDoor, ToolSpec
from lup.core.shell.view import ViewDoor
from lup.core.store import layout
from lup.core.store.database import Database
from lup.core.store.records import Edge, Kinds, Node, Recorded
from lup.core.types import Model, MutableModel


def refused(given: JsonValue, reason: str, about: list[str]) -> Refused:
    """Return a call refused, with what was sent, why, and what it's about by name."""
    return Refused(rejection=Rejection(submitted=given, reason=reason, about=about))


class Serves(Model):
    """One part of a module, with the module listing it."""

    module: Module
    part: type[Part]

    def said(self) -> str:
        """Name the part and its module, as a refusal does."""
        return f"`{self.part.__name__}` of `{self.module.name}`"

    def named(self) -> str:
        """Name the part as a plan does: `module.Part`."""
        return f"{self.module.name}.{self.part.__name__}"


class Entry(Model, arbitrary_types_allowed=True):
    """One method a module serves behind a door: its class, with the module, and its name."""

    serves: Serves
    name: str
    method: Method


class Keyed(Model):
    """A name a method is reached by, where it's shared: a tool's or a service's across modules, a command's within its module."""

    name: str
    scope: str = ""
    """The module whose names it shares, by its name; none where it's every
    module's."""
    entry: Entry


def distinct(what: str, keyed: list[Keyed]) -> None:
    """Raise `ProjectError` where two methods are reached by one name, naming both."""
    pairs = [
        (one, other)
        for at, one in enumerate(keyed)
        for other in keyed[at + 1 :]
        if one.scope == other.scope and one.name == other.name
    ]
    if pairs:
        clashes = [
            f"`{one.name}` by {one.entry.serves.said()} and {other.entry.serves.said()}"
            for one, other in pairs
        ]
        message = (
            f"{what} is one method's, and {'; '.join(clashes)} share one: drop or "
            "rename one"
        )
        about = [each.entry.serves.module.name for pair in pairs for each in pair]
        raise ProjectError(message, about=list(dict.fromkeys(about)))


def made_with(serves: Serves) -> None:
    """Raise `ProjectError` where the class can't be made with the module listing it: the `module` it declares is typed as another module's class, or names a class that isn't defined."""
    try:
        admitted = serves.part.admits(serves.module)
    except PydanticUserError as undefined:
        message = (
            f"{serves.said()} names a class that isn't defined where it's made: "
            f"{undefined}"
        )
        raise ProjectError(message, about=[serves.module.name]) from undefined
    if not admitted:
        message = (
            f"{serves.said()} types its `module` as another module's class, so it "
            "can't be made with the module listing it"
        )
        raise ProjectError(message, about=[serves.module.name])


def called_served(serves: Serves, served: list[Serves]) -> None:
    """Raise `ProjectError` where the class says it calls a part the declaration doesn't serve, nor the machine runs: its call would be refused wherever it's made."""
    parts = [each.part for each in served]
    missing = [
        called.__name__
        for called in serves.part.calls
        if not any(issubclass(part, called) for part in parts)
        and not (called.machine or called.shared)
    ]
    if missing:
        message = (
            f"{serves.said()} says it calls {listed(missing)}, which no module "
            "of this project serves: the project needs the module serving it, "
            "or `calls` doesn't name it"
        )
        raise ProjectError(message, about=[serves.module.name, *missing])


def lent_machinewide(serves: Serves, modules: list[Module]) -> None:
    """Raise `ProjectError` where the class says it's lent the operator's directories (`Part.borrowed`) and isn't one for the whole machine that doesn't hold it: the machine lends them to such a part's container alone, so they'd never reach it."""
    holds = serves.part.holds()
    if holds.shared and not holds.machine:
        return
    if not serves.part.borrowed(serves.module, Declared(modules=modules)):
        return
    message = (
        f"{serves.said()} says it's lent the operator's directories, which the "
        "machine lends only to a part one for the whole machine that doesn't "
        "hold it, from the home repository's approved commit: say "
        "`shared=True` in its header"
    )
    raise ProjectError(message, about=[serves.module.name])


def roomed(entry: Entry) -> None:
    """Raise `ProjectError` where the method's part runs in each session's own room and the method can't be reached there: the operator may call it, it's a command offered under a verb, or it hears an event a part fires; each is the project's own part's, from approved code (`project=True`).

    A command or a view answered where `lup` is typed (`here=True`) runs in
    that process, wherever its part would run, so it's left alone.
    """

    def unreached(door: Door) -> str | None:
        if isinstance(door, CommandDoor | ViewDoor) and door.here:
            return None
        if isinstance(door, OnDoor) and door.event.fired:
            return (
                f"hears `{door.event.__name__}`, an event a part fires, which "
                "never reaches a session's room"
            )
        if isinstance(door, CommandDoor) and door.verb is not None:
            return (
                f"is offered under `{door.verb}`, on blocks the operator's "
                "dashboard shows, which never reaches a session's room"
            )
        if Operator in entry.method.parties():
            return "may be called by the operator, whom a session's room never answers"
        return None

    if not entry.serves.part.holds().room:
        return
    why = unreached(entry.method.door)
    if why is None:
        return
    message = (
        f"`{entry.method.taken.qualified}` of {entry.serves.said()} {why}: a part "
        "holding nothing runs in each session's own room, for its agent alone, "
        "so say `project=True` in its header to run it once for the project, "
        "from approved code"
    )
    raise ProjectError(message, about=[entry.serves.module.name])


class Doors(Model):
    """Every part a project's modules serve, each with its module: what's started, and called through their doors."""

    served: list[Serves] = []
    modules: list[Module] = []
    """The project's modules, every layer applied, in order: what a part's
    field typed `Declared` holds."""

    @classmethod
    def of(cls, modules: list[Module]) -> Doors:
        """Return what `modules` serve, each class with the module listing it.

        Raise `ProjectError` where a class can't be made with the module listing
        it, where a method can't be behind its door once every class its
        annotations name is defined, where two methods are reached by one
        name: a tool's or a service's across modules, a command's
        within a module; where a class says it calls a part nothing here
        serves, or says it's lent the operator's directories and isn't one for
        the whole machine (`lent_machinewide`); or where a method of a part run
        in each session's room can't be reached there (`roomed`).
        """
        doors = cls(
            served=[
                Serves(module=module, part=part)
                for module in modules
                for part in module.held(Parts)
            ],
            modules=modules,
        )
        for each in doors.served:
            made_with(each)
            called_served(each, doors.served)
            lent_machinewide(each, modules)
        try:
            for entry in doors.entries():
                entry.method.checked()
        except DoorError as wrong:
            raise ProjectError(str(wrong), about=wrong.about) from wrong
        for entry in doors.entries():
            roomed(entry)
        kinds: list[type[Door]] = [type(entry.method.door) for entry in doors.entries()]
        for door in dict.fromkeys(kinds):
            within = "" if door.named_across else " in its module"
            distinct(
                f"{door.called}'s name{within}".capitalize(),
                doors.keyed(door, scoped=not door.named_across),
            )
        return doors

    @cached_property
    def listed(self) -> list[Entry]:
        """Every method each class serves behind a door, in the order of their modules: read once, since what's served doesn't change once resolved."""
        return [
            Entry(serves=each, name=name, method=method)
            for each in self.served
            for name, method in served(each.part).items()
        ]

    @cached_property
    def serving(self) -> dict[Method, Entry]:
        """Each method served behind a door, to its entry, the first where two classes share it (read last to first, so it's the one kept): how a service's call made in a module's code finds what serves it, at every call, read once as `listed` is."""
        return {entry.method: entry for entry in reversed(self.listed)}

    def entries(self) -> list[Entry]:
        """List every method each class serves behind a door, in the order of their modules."""
        return list(self.listed)

    def through(self, door: type[Door]) -> list[Entry]:
        """List every method behind a door of `door`'s class."""
        return [entry for entry in self.listed if isinstance(entry.method.door, door)]

    def keyed(self, door: type[Door], *, scoped: bool = False) -> list[Keyed]:
        """List every method behind a door of `door`'s class by its name, within its module where `scoped`."""
        return [
            Keyed(
                name=entry.name,
                scope=entry.serves.module.name if scoped else "",
                entry=entry,
            )
            for entry in self.through(door)
        ]

    def tools(self) -> list[ToolSpec]:
        """Return what a session is told of each tool the modules serve."""
        return [
            entry.method.door.spec(entry.method.taken)
            for entry in self.listed
            if isinstance(entry.method.door, ToolDoor)
        ]

    async def started(
        self,
        repository: str,
        secrets: dict[str, str],
        *,
        only: list[str] | None = None,
        beyond: Carrier | None = None,
        data: Path | None = None,
        runtime: Path | None = None,
        runs: Runs | None = None,
        machine: bool = False,
        room: str | None = None,
        git: Path | None = None,
        ssh: SshAgent | None = None,
        witness: Witness | None = None,
    ) -> Running:
        """Make each part once, with its module and the value of each secret it holds, run what each runs at `Starting`, and return them running, as the project of `repository`'s code, or, in a session's room, as its agent's.

        `secrets` holds the value of each secret by its name, as the operator
        stored it for the project. `only` names the parts made here, each
        `module.Part`, where the others run elsewhere, a call to one of their
        services carried by `beyond`; left out, every part is made here. Raise
        `ProjectError` where a part made here holds a secret not given. A part
        keeping data is given a directory under `data`, named `module.Part`, one
        keeping what lasts while it runs one under `runtime`, named so too, and
        a program a part declares is run by `runs`. Where `machine`, these are
        the machine's own parts, and a service their code calls is by `Machine`;
        where `room` names a session, they're run in its room, and a service
        their code calls is by the agent whose call they're answering, else by
        the session's own; but a service a part one for the whole machine that
        doesn't hold it calls is by `Machinewide`, wherever it's made, and one
        a part not run in rooms calls, made here as the harness makes every
        part, is by `repository`'s code, as in its own container
        (`Running.speaking`).
        A part holding the project's git directory is given `git`, and one
        holding the operator's SSH agent `ssh`; their GitHub login is among
        `secrets`, under its field's name. Where a part made here holds the
        store's database, it's opened once, in the store's directory under
        `data`, its records read as every module here declares them, and each
        such part is given it, so they share it; it's closed as they stop.
        Each event a part's code tells is shown to `witness`, where it's given.

        Where `runs` is given, each program a part declares is checked first
        (`Program.checked`): one that isn't there, or isn't at a version the
        part takes, keeps its part from being made where it's optional, said in
        `Running.unrun`, and refuses the start with `ProjectError` where it
        isn't.
        """
        wanted = [each for each in self.served if only is None or each.named() in only]
        checks = {
            each.named(): [
                await program.model_copy(update={"runs": runs}).checked()
                for program in each.part.programs().values()
            ]
            for each in wanted
            if runs is not None
        }
        unfit = {
            name: [check for check in found if not check.fits]
            for name, found in checks.items()
        }
        required = [
            check
            for each in wanted
            for check, program in zip(
                checks.get(each.named(), []),
                each.part.programs().values(),
                strict=True,
            )
            if not check.fits and not program.optional
        ]
        if required:
            message = "; ".join(check.why for check in required)
            raise ProjectError(message, about=[check.name for check in required])
        holding = any(each.part.holds().store for each in wanted)
        database = None if not holding or data is None else self.store(data)
        running = Running(
            doors=self,
            caller=(
                Machine()
                if machine
                else Codebase(repository=repository)
                if room is None
                else Agent.of(room)
            ),
            project=Codebase(repository=repository),
            made=[
                Made(
                    serves=each,
                    made=each.part.made(
                        each.module,
                        Given(
                            secrets=secrets,
                            data=None if data is None else data / each.named(),
                            runtime=None if runtime is None else runtime / each.named(),
                            runs=runs,
                            modules=self.modules,
                            git=git,
                            ssh=ssh,
                            database=database,
                        ),
                    ),
                )
                for each in wanted
                if not unfit.get(each.named())
            ],
            beyond=beyond,
            database=database,
            witness=witness,
            unrun=[
                Unrun(
                    part=name,
                    why="; ".join(check.why for check in found),
                    about=[check.name for check in found],
                )
                for name, found in unfit.items()
                if found
            ],
        )
        await running.at(Starting(), apart=True)
        return running

    def store(self, data: Path) -> Database:
        """Open the store's database, kept in its directory under `data`, made where it isn't there, its records read as the modules declare them."""
        directory = data / layout.DIRECTORY
        directory.mkdir(parents=True, exist_ok=True)
        recorded = Declared(modules=self.modules).held(Recorded)
        return Database.opened(
            directory / layout.DATABASE,
            Kinds(
                nodes=[each for each in recorded if issubclass(each, Node)],
                edges=[each for each in recorded if issubclass(each, Edge)],
            ),
        )


class Unrun(Model):
    """A part not made where it would run, and why: a program it declares, optional, isn't there or isn't at a version it takes."""

    part: str
    """The part, `module.Part`."""
    why: str
    about: list[str] = []
    """The programs it lacks, by name, which a call to it refused names."""


class Witness(ABC):
    """What sees each event a part's code tells (`lup.heeded`) where it's told, with what the parts hearing it answered: the harness's, so an invariant reads it beside the programs a call ran; none where lup runs for real."""

    @abstractmethod
    def witnessed(self, event: Event, heeded: Heeded) -> None:
        """See `event` told, and answered `heeded`."""


class Made(Model, arbitrary_types_allowed=True):
    """One part of a module, made once where it runs."""

    serves: Serves
    made: Part


CALLER = ContextVar[Party | None]("caller", default=None)
"""Whose code runs here, where it's a module's: the party a service it calls is
called by."""

ACTING = ContextVar[type[Part] | None]("acting", default=None)
"""The part whose method runs here, where one does: whose header says which
parts' services its code may call (`Part.calls`)."""


class Running(MutableModel, Carrier, arbitrary_types_allowed=True):
    """What a project's modules serve, each class made once and running: its doors called, and the services its code calls carried to their class.

    A service's call made in the code it runs is carried to the class serving
    it, here, as the project's own code (`caller`); a call from elsewhere comes
    through `serve`, with whoever carries it vouching for its caller.
    """

    doors: Doors
    caller: Codebase | Machine | Agent
    """Whose code this is: the project's, the machine's, or, in a session's
    room, the session's agent's, who a service's call made here is by where
    it answers no agent's call of that session, and its part isn't one for
    the whole machine (`speaking`)."""
    project: Codebase | None = None
    """The project's own code, which a part made here that isn't run in rooms
    speaks as where `caller` is a session's agent, as it does in its own
    container: a room makes its own parts alone, but the harness, standing for
    one, makes every part of the project (`speaking`)."""
    made: list[Made] = Field(frozen=True)
    """Each part made here, once: never replaced, since `parts` reads it once."""
    beyond: Carrier | None = None
    """What carries a call to a service of a part made elsewhere; none where
    every part is made here."""
    started: list[asyncio.Task[None]] = []
    """What each class runs at `Starting`, going on as long as it runs."""
    unrun: list[Unrun] = []
    """Each part not made here for a program it declares that isn't there, or
    isn't at a version it takes, the program being optional."""
    database: Database | None = None
    """The store's database, where a part made here holds it: closed once
    they've stopped."""
    witness: Witness | None = None
    """What sees each event a part's code tells here: the harness's; none
    where lup runs for real."""

    @cached_property
    def parts(self) -> dict[str, Part]:
        """Each part made here by its name in the plan, `module.Part`, the first where two share one (read last to first, so it's the one kept).

        Read once from `made`, which is never replaced: a run finds a part for
        every method at every event, and comparing the modules whole each time,
        or every part's name, would be most of a scenario's time.
        """
        return {each.serves.named(): each.made for each in reversed(self.made)}

    def instance(self, entry: Entry) -> Part | None:
        """Return the part `entry` belongs to, as it was made here, by its name in `parts`; none where it runs elsewhere."""
        return self.parts.get(entry.serves.named())

    def part(self, entry: Entry) -> Part:
        """Return the part `entry` belongs to, made here.

        Raise `DoorError` where it runs elsewhere.
        """
        instance = self.instance(entry)
        if instance is None:
            message = f"{entry.serves.said()} runs elsewhere, not here"
            raise DoorError(message, about=[entry.serves.named()])
        return instance

    def here(self) -> list[Entry]:
        """List every method of a part made here."""
        return [entry for entry in self.doors.entries() if self.instance(entry)]

    def tools(self) -> list[ToolSpec]:
        """Return what a session is told of each tool the modules serve."""
        return self.doors.tools()

    async def at(self, event: Event, *, apart: bool = False) -> None:
        """Run every method run at `event`'s class, each on its class: one after another, or, `apart`, each as a task that goes on as long as the class runs."""
        for entry in self.here():
            door = entry.method.door
            if not (isinstance(door, OnDoor) and isinstance(event, door.event)):
                continue
            hook = self.hooked(entry, event)
            if apart:
                self.started.append(asyncio.create_task(hook))
            else:
                await hook

    def hearers(self, event: Event) -> list[Entry]:
        """List every method run at `event`'s class, of every part the modules serve, wherever each runs, in the order of their modules."""
        return [
            entry
            for entry in self.doors.entries()
            if isinstance(door := entry.method.door, OnDoor)
            and isinstance(event, door.event)
        ]

    async def heard(self, event: Event) -> Heeded:
        """Run every method run at `event`'s class made here, one after another, each as its part's code (`acting`), and return what they answered: each one's words, the parts that heard it, and the first refusal, after which none runs.

        Where it's an event a part fires (`Event.fired`), a part hearing it
        that would run here and doesn't (`unrun`) refuses it before any
        method runs, and a method failing as it hears it refuses it there,
        each said in `Heeded.unheard`, since a check that didn't run, or
        failed, lets nothing through: a failure is a bug's, its type and words
        kept for the operator (`Unheard.detail`), rather than raised through
        the part that fired it. At any other event, what a method raises goes
        up as raised.
        """
        fired = type(event).fired
        hearing = self.hearers(event)
        names = [entry.serves.named() for entry in hearing]
        unrun = [
            Unheard(part=each.part, why=f"isn't running: {each.why}")
            for each in self.unrun
            if fired and each.part in names
        ]
        if unrun:
            return Heeded.missing(unrun)
        told: list[str] = []
        heard: list[str] = []
        for entry in hearing:
            instance = self.instance(entry)
            if instance is None:
                continue
            name = entry.serves.named()
            try:
                with self.acting(type(instance), self.caller):
                    said = await entry.method.function(instance, event)
            except RefusedError as refusing:
                heard = list(dict.fromkeys([*heard, name]))
                return Heeded(told=told, refused=str(refusing), heard=heard)
            except Exception as failed:
                if not fired:
                    raise
                failing = Unheard(
                    part=name,
                    why="failed as it heard it, a bug of its code's",
                    detail=f"{type(failed).__name__}: {failed}",
                )
                kept = [each for each in heard if each != name]
                return Heeded(told=told, heard=kept).then(Heeded.missing([failing]))
            if isinstance(said, str) and said.strip():
                told = [*told, said]
            heard = list(dict.fromkeys([*heard, name]))
        return Heeded(told=told, heard=heard)

    async def hooked(self, entry: Entry, event: Event) -> None:
        """Run the method behind `entry` at `event`, on its part: nobody calls it, so it's handed no caller."""
        instance = self.instance(entry)
        if instance is not None:
            await self.ran(entry.method, instance, event, self.caller)

    async def stopped(self) -> None:
        """Run every method run at `Stopping`, one after another, then cancel what each class runs since `Starting`, and wait for it to end."""
        await self.at(Stopping())
        for task in self.started:
            task.cancel()
        await asyncio.gather(*self.started, return_exceptions=True)
        self.started = []
        if self.database is not None:
            self.database.close()
            self.database = None

    async def ran(
        self,
        method: Method,
        instance: Part,
        value: BaseModel | list[BaseModel],
        by: Party,
    ) -> Answer:
        """Run `method` of `instance` on `value`, handed `by`, as its part's code (`acting`): a service it calls is carried here."""
        with self.acting(type(instance), by):
            return await method.called(instance, value, by)

    @contextmanager
    def acting(self, part: type[Part], by: Party) -> Generator[None]:
        """Run what's inside as `part`'s code, answering `by`: a service it calls is carried here, by whom `speaking` says, and only to a part its header says it calls."""
        carrying = CARRYING.set(self)
        calling = CALLER.set(self.speaking(by, part))
        acting = ACTING.set(part)
        through = DOORWAY.set(False)
        try:
            yield
        finally:
            DOORWAY.reset(through)
            ACTING.reset(acting)
            CALLER.reset(calling)
            CARRYING.reset(carrying)

    def speaking(self, by: Party, part: type[Part] | None = None) -> Party:
        """Return who a service's call made while answering `by`, as `part`'s code, is by: a part one for the whole machine that doesn't hold it, `Machinewide`, wherever it runs, as its container is vouched for, so what it may call never hangs on where it runs; in a session's room, the agent of that session answering, the subagent where one called, since the room's code is theirs, but the project's own code for a part not run in rooms, as in its own container (`project`); anywhere else, whose code this is.

        >>> running = Running(doors=Doors(), caller=Agent.of("s1"), made=[])
        >>> running.speaking(Agent.of("s1", "a7")).id, running.speaking(Agent.of("s2")).id
        ('s1/a7', 's1')
        """
        holds = None if part is None else part.holds()
        if holds is not None and holds.shared and not holds.machine:
            return Machinewide()
        if (
            isinstance(self.caller, Agent)
            and self.project is not None
            and holds is not None
            and not holds.room
        ):
            return self.project
        if (
            isinstance(self.caller, Agent)
            and isinstance(by, Agent)
            and by.session == self.caller.session
        ):
            return by
        return self.caller

    async def answered(
        self, entry: Entry, given: JsonValue, by: Party
    ) -> Accepted | Refused:
        """Run the method behind `entry` on `given`, called by `by`, and say what came of it.

        Refused where `by` isn't who it's for, where `given` isn't what it
        takes, and where the method refuses (`RefusedError`); whatever else it
        raises goes up as raised.
        """
        method = entry.method
        named = [method.taken.qualified]
        if not method.admits(by):
            reason = (
                f"`{method.taken.qualified}` of `{entry.serves.module.name}` is "
                f"called by {said(method.parties())}, never by `{type(by).__name__}`"
            )
            return refused(given, reason, named)
        try:
            value = method.validated(given)
        except ValidationError as wrong:
            reason = f"`{entry.name}` doesn't take what it was given: {wrong}"
            return refused(given, reason, named)
        instance = self.instance(entry)
        unrun = next(
            (each for each in self.unrun if each.part == entry.serves.named()), None
        )
        if instance is None and unrun is not None:
            reason = (
                f"`{method.taken.qualified}` of `{entry.serves.module.name}` isn't "
                f"running: {unrun.why}"
            )
            return refused(given, reason, [*named, *unrun.about])
        if instance is None:
            reason = (
                f"`{method.taken.qualified}` of `{entry.serves.module.name}` runs "
                "elsewhere, not where it was called"
            )
            return refused(given, reason, named)
        try:
            output = await self.ran(method, instance, value, by)
        except RefusedError as refusal:
            return refused(given, str(refusal), refusal.about)
        return Accepted(value=value, output=output)

    async def call(
        self, tool: str, arguments: JsonValue, by: Party
    ) -> Accepted | Refused:
        """Call the tool named `tool` with `arguments`, called by `by`, and say what came of it."""
        found = [entry for entry in self.doors.through(ToolDoor) if entry.name == tool]
        if not found:
            return refused(arguments, f"no module serves a tool `{tool}`", [tool])
        return await self.answered(found[0], arguments, by)

    async def serve(
        self, service: str, given: JsonValue, by: Party
    ) -> Accepted | Refused:
        """Call the service named `service` on `given`, called by `by`, and say what came of it."""
        found = [
            entry for entry in self.doors.through(ServiceDoor) if entry.name == service
        ]
        if not found:
            return refused(given, f"no module serves a service `{service}`", [service])
        return await self.answered(found[0], given, by)

    async def run(
        self, module: str, command: str, arguments: JsonValue, by: Party
    ) -> Accepted | Refused:
        """Run the command `command` of the module named `module` with `arguments`, called by `by`, and say what came of it.

        A command takes everything as arguments: one it needs and isn't given
        is refused at once, naming it, never asked for. One taking every mark of
        a send, as the dashboard gives it, is given what the command line sends
        as one mark.
        """
        within = self.doors.through(CommandDoor)
        gathers = any(
            entry.serves.module.name == module
            and entry.name == command
            and entry.method.taken.gathers()
            for entry in within
        )
        one: list[JsonValue] = [arguments]
        given: JsonValue = (
            one if gathers and not isinstance(arguments, list) else arguments
        )
        return await self.reached(CommandDoor, module, command, given, by)

    async def reached(
        self, door: type[Door], module: str, name: str, given: JsonValue, by: Party
    ) -> Accepted | Refused:
        """Run the method named `name` behind a door of `door`'s class of the module named `module` on `given`, called by `by`."""
        within = [
            entry
            for entry in self.doors.through(door)
            if entry.serves.module.name == module
        ]
        found = [entry for entry in within if entry.name == name]
        if not found:
            names = [entry.name for entry in within]
            reason = (
                f"`{name}` isn't {door.called} of `{module}`, whose are {listed(names)}"
            )
            return refused(given, reason, [name])
        return await self.answered(found[0], given, by)

    @override
    async def heeded(self, event: Event) -> Heeded:
        """Tell `event` to every part hearing it made here, then, where none refused, to those made elsewhere, through `beyond`, and return what they answered (`told`), shown to `witness` where there's one.

        Raise `RefusedError` in a session's room: no part run there hears an
        event a part fires, and the room's code tells the project's parts
        nothing but through their services.
        """
        if isinstance(self.caller, Agent):
            kind = type(event).__name__
            message = (
                f"`{kind}` is fired in a session's room, where no part hears it: a "
                "room's code tells the project's parts through their services"
            )
            raise RefusedError(message, about=[kind])
        answered = await self.told(event)
        if self.witness is not None:
            self.witness.witnessed(event, answered)
        return answered

    async def told(self, event: Event) -> Heeded:
        """Tell `event`, which a part fired, to every part hearing it made here, then, where none refused, to those made elsewhere, through `beyond`, and return what they answered, every part hearing it accounted for.

        A part made elsewhere that what carries the event there doesn't say
        heard it, or where nothing carries it from here, refuses it
        (`Heeded.unheard`), since a check that didn't run lets nothing through:
        so does one `beyond` tells nobody, as the machine's own parts' event
        tells no project's part. What carries it there that doesn't say who
        heard it (`Heeded.heard`) is taken at its refusal alone.
        """
        here = await self.heard(event)
        if here.refused is not None:
            return here
        unrun = [each.part for each in self.unrun]
        elsewhere = list(
            dict.fromkeys(
                entry.serves.named()
                for entry in self.hearers(event)
                if self.instance(entry) is None and entry.serves.named() not in unrun
            )
        )
        if not elsewhere:
            return here
        if self.beyond is None:
            unreached = [
                Unheard(part=each, why="runs elsewhere, which nothing here reaches")
                for each in elsewhere
            ]
            return here.then(Heeded.missing(unreached))
        beyond = await self.beyond.heeded(event)
        there = here.then(beyond)
        if there.refused is not None or beyond.heard is None:
            return there
        accounted = [*beyond.heard, *(each.part for each in beyond.unheard)]
        untold = [
            Unheard(
                part=each,
                why="wasn't told it: what carries it from here said nothing of it",
            )
            for each in elsewhere
            if each not in accounted
        ]
        return there.then(Heeded.missing(untold)) if untold else there

    @override
    async def carried(self, method: Method, value: BaseModel) -> Answer | JsonValue:
        """Carry a service's call made in this project's code to the class serving it, here, as the project's code.

        A class that would be made here, but isn't for an optional program it
        lacks (`unrun`), refuses here, saying why, rather than the call being
        carried beyond, where nothing serves it, as for one of the machine's
        own parts calling another. Raise `RefusedError` where it's refused, and
        `UnreachedError` where its class runs elsewhere and nothing here
        carries the call there (`beyond`), as for `lup` typed with no socket to
        the operator's machine.
        """
        name = method.taken.qualified
        project = WITHIN.get()
        caller = CALLER.get() or self.caller
        if project is not None and not isinstance(caller, Machine):
            message = (
                f"`{name}` was called within {project}, which only the machine's "
                "own parts may name: a project's code calls its own project's parts"
            )
            raise RefusedError(message, about=[name])
        acting = ACTING.get()
        if acting is not None and not DOORWAY.get() and not acting.reaches(method):
            message = (
                f"`{acting.__name__}` calls `{name}`, of a part its header doesn't "
                f"say it calls: name that part in `{acting.__name__}`'s `calls=[…]`"
            )
            raise RefusedError(message, about=[name])
        found = self.doors.serving.get(method)
        elsewhere = found is None or self.instance(found) is None
        if elsewhere and project is not None and self.beyond is not None:
            return await self.beyond.carried(method, value)
        if found is None:
            message = f"`{name}` isn't served by any module of this project"
            raise RefusedError(message, about=[name])
        unrun = any(each.part == found.serves.named() for each in self.unrun)
        if elsewhere and not unrun:
            if self.beyond is None:
                message = (
                    f"`{name}` of `{found.serves.module.name}` runs elsewhere, "
                    "which nothing where it was called reaches"
                )
                raise UnreachedError(message, about=[name])
            return await self.beyond.carried(method, value)
        answered = await self.answered(found, value.model_dump(mode="json"), caller)
        match answered:
            case Refused(rejection=rejection):
                raise RefusedError(rejection.reason, about=[method.taken.qualified])
            case Accepted(output=output):
                return output
