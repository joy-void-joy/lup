"""The harness as the gate runs it: lup started in this process, its doors called through `Doors`, every invariant checked over each slice of each call, and values drawn by hypothesis.

An invariant reads its module's state from a part's field typed `State[…]`,
copied as it's read; or, for a state too big to copy at each slice, through a
door of the module that only reads: a tool marked `reads=True` answering the
state its step names, taking nothing it must be given, read as the party its
`by` names where one is made with nothing given, the operator above all
(`lup/core/testing/README.md`, *Invariants*).
"""

import asyncio
import copy
import tempfile
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar, copy_context
from functools import cache
from pathlib import Path
from types import NoneType
from typing import Annotated, TypeAliasType, get_args, get_origin, override
lazy from datetime import timedelta

from hypothesis import strategies as st
from pydantic import (
    BaseModel,
    JsonValue,
    StringConstraints,
    TypeAdapter,
    ValidationError,
)
from pydantic.fields import FieldInfo

from lup.core.declaration.errors import ProjectError
from lup.core.declaration.layout import MachineLayout, RepositoryLayout
from lup.core.declaration.module import Module
from lup.core.declaration.project import Project
from lup.core.doors.door import Accepted, DoorError, Method, Refused
from lup.core.doors.events import Event, Heeded
from lup.core.doors.on import OnDoor
from lup.core.doors.parties import Agent, Codebase, Party
from lup.core.doors.parts import (
    Finished,
    Parts,
    Program,
    Runs,
    SshAgent,
    State,
    UnrunError,
)
from lup.core.doors.saying import Hears, Said, saying
from lup.core.doors.tool import ToolDoor, ToolSpec
from lup.core.environment.declaration import Resolved, read, resolve
from lup.core.environment.doors import Doors, Entry, Running, Serves, Witness
from lup.core.environment.running.container import answered, call_on
from lup.core.environment.running.planning import plan_of
from lup.core.environment.shell import viewed
from lup.core.environment.shell.server import Dashboard, Over, Session, Socket
from lup.core.environment.told import rendered
from lup.core.module import Core
from lup.core.running.plan import Name, Plan
from lup.core.shell.looks import Looks
from lup.core.shell.wire import Sent as Frame
from lup.core.shell.wire import Told
from lup.core.testing.harness import (
    Acting,
    Broken,
    BrokenInvariantError,
    Call,
    Crossing,
    Effects,
    EventTold,
    Happening,
    Heard,
    Kept,
    Opening,
    Page,
    Planning,
    ProgramRun,
    Ran,
    Reaching,
    Repository,
    Responding,
    Scripted,
    Served,
    Settled,
    Started,
    Step,
    Telling,
    Testing,
    ToolCall,
    Viewed,
)
from lup.core.testing.promise import InvariantDoor, PromiseDoor
from lup.core.types import Model, MutableModel
lazy from lup.core.shell.blocks import Viewing
lazy from lup.core.told.guidance import Guidance

JSON = st.recursive(
    st.none()
    | st.booleans()
    | st.integers()
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text(),
    lambda inner: st.lists(inner) | st.dictionaries(st.text(), inner),
)
"""Every JSON value, as a run draws one where a door or a promise takes pydantic's `JsonValue`: hypothesis can't draw that type itself, which names its own members by a string it doesn't resolve."""

# lup: ignore("reportArgumentType", why="pydantic types `JsonValue` as a union for a type checker, and makes it the type alias hypothesis registers at run time")
st.register_type_strategy(JsonValue, JSON)

NAMES = st.from_regex(
    next(
        each.pattern
        for each in get_args(Name.__value__)
        if isinstance(each, StringConstraints) and each.pattern is not None
    ),
    fullmatch=True,
)
"""Every name the machine makes a directory's or a container's name from, as a run draws one where a door or a promise takes `Name`, a repository's among them: hypothesis reads none of pydantic's constraints on a string, so it would draw names lup refuses. Drawn from the pattern `Name` itself holds, so the two can't disagree."""

st.register_type_strategy(Name, NAMES)
st.register_type_strategy(Path, st.just(Path()))
"""A path a run draws is `.`: a door writing where it's told writes where the run works, never at a path drawn elsewhere on the machine."""
st.register_type_strategy(Codebase, st.builds(Codebase, repository=NAMES))
"""A project's code calls under its repository's name, as lup names it and vouches for it: a run's calls by a project's code are by one so named."""


def pattern_of(field: FieldInfo) -> str | None:
    """Return the pattern pydantic holds a string field to, `Field(pattern=…)` or `StringConstraints`'s; none where it holds it to none.

    >>> from pydantic import BaseModel, Field
    >>> class Pinned(BaseModel):
    ...     base: str = Field(pattern=r"@sha256:[0-9a-f]{64}$")
    >>> pattern_of(Pinned.model_fields["base"])
    '@sha256:[0-9a-f]{64}$'
    """
    patterns = [getattr(each, "pattern", None) for each in field.metadata]
    return next((each for each in patterns if isinstance(each, str)), None)


def field_drawn(field: FieldInfo) -> st.SearchStrategy[BaseModel | JsonValue]:
    """Return how a run draws a value of `field`: a string matching the pattern pydantic holds it to, else what hypothesis draws of its type and the bounds it reads; none too where it may be none, the bounds kept off it, as pydantic keeps them."""
    pattern = pattern_of(field)
    optional = NoneType in get_args(field.annotation)
    if pattern is not None:
        matching = st.from_regex(pattern, fullmatch=True)
        return matching | st.none() if optional else matching
    if not field.metadata:
        # lup: ignore("reportArgumentType", why="hypothesis types `from_type` as taking a class, and draws any type form, which is what's passed")
        # lup: ignore("reportUnknownVariableType", why="what hypothesis draws of a field's type form is a value of the field's type, which pydantic types only at run time")
        return st.from_type(field.annotation)
    present = (
        [each for each in get_args(field.annotation) if each is not NoneType]
        if optional
        else [field.annotation]
    )
    drawn = st.one_of(
        # lup: ignore("reportUnknownArgumentType", why="what hypothesis draws of an `Annotated` form is a value of the field's type, which pydantic types only at run time")
        # lup: ignore("reportArgumentType", why="hypothesis types `from_type` as taking a class, and draws an `Annotated` form within the bounds its metadata says, which is what's passed")
        *(st.from_type(Annotated[each, *field.metadata]) for each in present)
    )
    return drawn | st.none() if optional else drawn


def field_by_field[M: BaseModel](kind: type[M]) -> st.SearchStrategy[M]:
    """Return how a run draws a model of `kind` field by field, each as `field_drawn` says, by the name it's validated under: hypothesis asks it as a draw needs it, so a model of fields no run draws, as a database connection, is constrained along with the rest without failing."""
    return st.builds(
        kind,
        **{
            validated_as(name, field): field_drawn(field)
            for name, field in kind.model_fields.items()
        },
    )


def named_in(field: FieldInfo) -> Iterator[type | TypeAliasType]:
    """Yield each class and type alias `field`'s type names, at any depth of its generics, unions and aliases: `Image` for `list[Image] | None`."""
    pending = [field.annotation]
    while pending:
        each = pending.pop()
        if isinstance(each, type | TypeAliasType):
            yield each
        pending.extend(
            [each.__value__] if isinstance(each, TypeAliasType) else get_args(each)
        )


def aliased_pattern(alias: TypeAliasType) -> str | None:
    """Return the pattern a type alias of a string holds it to, as `Pinned` holds an image to its digest; none where it holds it to none.

    >>> aliased_pattern(Name)
    '^[A-Za-z0-9][A-Za-z0-9_.-]*$'
    """
    value = alias.__value__
    if get_origin(value) is not Annotated:
        return None
    patterns = [getattr(each, "pattern", None) for each in get_args(value)[1:]]
    return next((each for each in patterns if isinstance(each, str)), None)


@cache
def constrained(kind: type | TypeAliasType) -> None:
    """Have hypothesis draw `kind`, and each model and string alias its fields name and theirs, as pydantic constrains them: hypothesis reads annotated-types' bounds but no string's pattern, so it would draw values a model refuses, as an image's base not named by its digest; and it takes a field's default factory for its default, which pydantic refuses.

    A string alias holding a pattern is drawn matching it, and a model holding
    a field with a pattern, a default factory, or bounds on a type that may be
    none (which hypothesis checks against none too) is drawn field by field,
    each as `field_drawn` says, by the name it's validated under, from then on;
    the others hypothesis draws as it does.
    """
    reached: list[type | TypeAliasType] = []

    def walked(each: type | TypeAliasType) -> None:
        if each in reached:
            return
        reached.append(each)
        if isinstance(each, TypeAliasType):
            pattern = aliased_pattern(each)
            if pattern is not None:
                st.register_type_strategy(each, st.from_regex(pattern, fullmatch=True))
            return
        if get_origin(each) is not None or not issubclass(each, BaseModel):
            return
        fields = each.model_fields
        for field in fields.values():
            for named in named_in(field):
                walked(named)
        if any(
            pattern_of(field) is not None
            or field.default_factory is not None
            or (field.metadata and NoneType in get_args(field.annotation))
            for field in fields.values()
        ):
            st.register_type_strategy(each, field_by_field)

    walked(kind)


def constrain_every_model() -> None:
    """Have hypothesis draw every model defined so far as pydantic constrains it (`constrained`), before any check draws: a model drawn field by field draws otherwise than hypothesis's own way, so which way can't depend on which checks ran before in the process."""

    def every(base: type[BaseModel]) -> Iterator[type[BaseModel]]:
        for each in base.__subclasses__():
            yield each
            yield from every(each)

    for each in every(BaseModel):
        constrained(each)


def validated_as(name: str, field: FieldInfo) -> str:
    """Return the name `field`, named `name`, is validated under: its alias where it has one, as `anyOf` for `any_of`."""
    for each in [field.validation_alias, field.alias]:
        if isinstance(each, str):
            return each
    return name


class Stating(ABC):
    """Where an invariant reads its module's state: a part's field typed `State[…]`, or a door of the module that only reads."""

    @abstractmethod
    def read(self, running: Running) -> BaseModel | None:
        """Return the state as it stands on lup as it runs, at once: it's read between two slices, where nothing else may run."""

    @abstractmethod
    def where(self) -> str:
        """Name where it's read, alike for every invariant reading it there, so it's read once a slice however many do."""

    @abstractmethod
    def here(self, running: Running) -> bool:
        """Say whether it's read on lup as it runs: nowhere, or on a part made there."""


class Held(Model, Stating, arbitrary_types_allowed=True):
    """A part's field typed `State[…]`, read as the part made here holds it, a copy, so what a slice changes in place leaves the state read before it as it was."""

    serves: Serves
    name: str

    @override
    def read(self, running: Running) -> BaseModel:
        """Return a copy of the field's value, on the part made here.

        Raise `DoorError` where the part runs elsewhere, or holds no model.
        """
        named = self.serves.named()
        made = running.parts.get(named)
        if made is None:
            message = f"{self.serves.said()} runs elsewhere, not here"
            raise DoorError(message, about=[named])
        value = getattr(made, self.name)
        if not isinstance(value, BaseModel):
            message = f"`{named}.{self.name}` holds no model"
            raise DoorError(message, about=[named])
        return copy.deepcopy(value)

    @override
    def where(self) -> str:
        """Name the field: `counter.CounterPart.tally`."""
        return f"{self.serves.named()}.{self.name}"

    @override
    def here(self, running: Running) -> bool:
        """Say whether the part holding the field is made on lup as it runs."""
        return self.serves.named() in running.parts


class Answered(Model, Stating, arbitrary_types_allowed=True):
    """A door of the module that only reads, answering its state: for a state too big to copy at each slice, as a whole database."""

    entry: Entry

    @override
    def read(self, running: Running) -> BaseModel:
        """Return what the door answers, as the party it names that's made with nothing given, or no one where it names none.

        Raise `DoorError` where the door waits on something rather than
        answering, or answers no model.
        """
        state = self.entry.method
        reading = state.called(
            running.part(self.entry), state.validated({}), reader(state) or Reader()
        )
        try:
            reading.send(None)
        except StopIteration as read:
            answered = read.value
        else:
            reading.close()
            message = (
                f"`{state.taken.qualified}`, which an invariant reads its state "
                "through, waits rather than answering at once"
            )
            raise DoorError(message)
        if not isinstance(answered, BaseModel):
            message = f"`{state.taken.qualified}` answers no state"
            raise DoorError(message)
        return answered

    @override
    def where(self) -> str:
        """Name the door: `inbox.InboxPart.everywhere`."""
        return f"{self.entry.serves.named()}.{self.entry.name}"

    @override
    def here(self, running: Running) -> bool:
        """Say whether the part behind the door is made on lup as it runs."""
        return running.instance(self.entry) is not None


class Stateless(Model, Stating):
    """Nowhere: an invariant over a plain `Step` or `Settled` reads no state, only what calls do."""

    @override
    def read(self, running: Running) -> None:
        """Return no state."""
        del running

    @override
    def where(self) -> str:
        """Name nowhere, every stateless invariant's."""
        return ""

    @override
    def here(self, running: Running) -> bool:
        """Say it's read wherever lup runs, as it reads nothing."""
        del running
        return True


class Invariant(Model, arbitrary_types_allowed=True):
    """An invariant a module holds, with where its state is read, and whether it's checked at rest rather than after every slice."""

    entry: Entry
    state: Stating
    settled: bool = False

    @property
    def method(self) -> Method:
        """The invariant's method."""
        return self.entry.method

    def said(self) -> str:
        """Name the invariant, as a broken one is named: `CounterPromises.never_goes_back`."""
        return self.method.taken.qualified

    def here(self, running: Running) -> bool:
        """Say whether it can be checked on lup as it runs: its own part made there, and the state it reads read there, as a run making only the parts holding nothing (`alone`) may not."""
        return running.instance(self.entry) is not None and self.state.here(running)

    def holds(
        self,
        running: Running,
        step: Step[BaseModel | None] | Settled[BaseModel | None],
    ) -> bool:
        """Say whether the invariant holds over `step`, a slice's or lup at rest, on lup as it runs."""
        verdict = self.method.function(running.part(self.entry), step)
        if not isinstance(verdict, bool):
            message = f"the invariant `{self.said()}` answers no verdict"
            raise DoorError(message)
        return verdict


def read_states(
    invariants: list[Invariant], running: Running
) -> list[BaseModel | None]:
    """Return each invariant's state as it stands, each place read once however many invariants read it there: the inbox's invariants share one read of every inbox."""
    places = {each.state.where(): each.state for each in invariants}
    found = {where: state.read(running) for where, state in places.items()}
    return [found[each.state.where()] for each in invariants]


class Settling(MutableModel, arbitrary_types_allowed=True):
    """A started lup's invariants checked at rest, with what its parts ran since it last settled."""

    running: Running
    invariants: list[Invariant]
    heard: Heard
    """Each program its parts ran, as the harness's stand-in heard it, and
    each event their code told."""
    mark: int = 0
    """How many runs it had heard when lup last settled."""
    told_mark: int = 0
    """How many events it had heard told when lup last settled."""

    def settled(self) -> None:
        """Check each invariant over lup at rest: its state as it stands, and what ran and was told since it last settled.

        Raise `BrokenInvariantError` where one doesn't hold.
        """
        effects = since(self.heard, self.mark, self.told_mark)
        self.mark = len(self.heard.runs)
        self.told_mark = len(self.heard.told)
        for each, state in zip(
            self.invariants, read_states(self.invariants, self.running), strict=True
        ):
            settled = Settled[BaseModel | None](
                state=state, programs=effects.programs, told=effects.told
            )
            if not each.holds(self.running, settled):
                raise BrokenInvariantError(each.said(), settled)


def since(heard: Heard, mark: int, told_mark: int) -> Effects:
    """Return what `heard` heard after it had heard `mark` runs and `told_mark` events told: each event where it was told among those runs."""
    return Effects(
        programs=heard.runs[mark:],
        told=[
            each.model_copy(update={"ran": each.ran - mark})
            for each in heard.told[told_mark:]
        ],
    )


class Run(MutableModel, arbitrary_types_allowed=True):
    """What one run of a promise did: the values it drew, the calls it made and the order their slices ran in, kept to say what broke it."""

    # lup: ignore("bare-object", why="a value drawn is of whatever kind its promise asked the harness for, bytes and sets among them, which no one type holds")
    drawn: list[object] = []
    error: Exception | None = None
    """What broke the promise in this run; none where it held."""
    calls: list[Call] = []
    slices: list[Call] = []
    checking: Callable[[Project, Module, str | None], list[Kept | Broken]] | None = None
    """How the run checks another module's promises, where a promise asks
    (`Started.checked`): the gate's own checking, which this module can't
    import."""
    started: list[Running] = []
    """What the run started, stopped once the promise ends."""
    settling: list[Settling] = []
    """Each lup the run started, with its invariants checked at rest."""
    kept: list[tempfile.TemporaryDirectory[str]] = []
    """Where what the run started keeps its data and what lasts while it runs, removed once it's stopped."""

    def rested(self) -> None:
        """Check every invariant checked at rest, of each lup the run started: nothing's ready to run.

        Raise `BrokenInvariantError` where one doesn't hold.
        """
        for each in self.settling:
            each.settled()

    async def stopped(self) -> None:
        """Stop what the run started, the last first, and remove where it kept its data."""
        for running in reversed(self.started):
            await running.stopped()
        self.started = []
        for each in self.kept:
            each.cleanup()
        self.kept = []


class Calling(MutableModel, arbitrary_types_allowed=True):
    """A call in flight: what it is, the invariants checked over each of its slices, and what came of it so far."""

    call: Call
    invariants: list[Invariant]
    running: Running
    run: Run
    heard: Heard
    """Each program the started lup's parts ran, as the harness's stand-in heard it, and each event their code told: what a slice ran and told is what it heard during it."""
    states: list[BaseModel | None] = []
    """Each invariant's state, read before the slice that's running."""
    mark: int = 0
    """How many runs it had heard before the slice that's running."""
    told_mark: int = 0
    """How many events it had heard told before the slice that's running."""
    so_far: Effects = Effects()
    """What the call ran and told in its slices so far, each event's `ran`
    counting the call's programs."""
    answered: Accepted | Refused | None = None
    """What the call answered, once it has."""
    broken: BrokenInvariantError | None = None
    """The first invariant a slice of it broke, raised from the call when it ends."""

    def before(self) -> None:
        """Read each invariant's state, and mark what's been run, before a slice of the call runs."""
        self.run.slices.append(self.call)
        self.states = read_states(self.invariants, self.running)
        self.mark = len(self.heard.runs)
        self.told_mark = len(self.heard.told)

    def after(self) -> None:
        """Check each invariant over the slice that just ran, keeping the first it broke."""
        effects = since(self.heard, self.mark, self.told_mark)
        counted = len(self.so_far.programs)
        if effects.programs or effects.told:
            self.so_far = Effects(
                programs=[*self.so_far.programs, *effects.programs],
                told=[
                    *self.so_far.told,
                    *(
                        each.model_copy(update={"ran": each.ran + counted})
                        for each in effects.told
                    ),
                ],
            )
        steps = [
            (
                each,
                Step[BaseModel | None](
                    before=before,
                    call=self.call,
                    answered=self.answered,
                    after=after,
                    programs=effects.programs,
                    told=effects.told,
                    so_far=self.so_far,
                ),
            )
            for each, before, after in zip(
                self.invariants,
                self.states,
                read_states(self.invariants, self.running),
                strict=True,
            )
        ]
        broken = next(
            (
                BrokenInvariantError(each.said(), step)
                for each, step in steps
                if not each.holds(self.running, step)
            ),
            None,
        )
        self.broken = self.broken or broken


CALLING = ContextVar[Calling | None]("calling", default=None)
"""The call a task runs, which each of its slices belongs to, and the tasks it
starts too."""


def watched(handle: asyncio.Handle) -> Callable[[], None] | None:
    """Read the state before a slice of a call runs, and return what checks its invariants after it; none for a slice of no call."""
    calling = handle.get_context().get(CALLING)
    if calling is None:
        return None
    calling.before()
    return calling.after


class Reader(Party):
    """The harness reading a module's state, through a door that takes no `by`, so no method sees it."""


def invariants(doors: Doors) -> list[Invariant]:
    """Return every invariant the modules `doors` serve hold, each with where its state is read.

    Raise `ProjectError` where a module holding an invariant has nowhere its
    state is read (`stating`).
    """
    return [
        Invariant(
            entry=entry,
            state=stating(entry, doors, read.state),
            settled=read.settled,
        )
        for entry in doors.entries()
        if isinstance(door := entry.method.door, InvariantDoor)
        and (read := door.reads(entry.method.taken))
    ]


def stating(entry: Entry, doors: Doors, state: type[BaseModel] | None) -> Stating:
    """Return where the invariant behind `entry` reads `state`, its module's: a part's field typed `State[…]` of it, else a door of the module that only reads it; nowhere where it reads none.

    Raise `ProjectError` where its module has neither.
    """
    if state is None:
        return Stateless()
    module = entry.serves.module.name
    held: list[Stating] = [
        Held(serves=serves, name=name)
        for serves in doors.served
        if serves.module.name == module
        for name, info in serves.part.model_fields.items()
        if stated(info) is state
    ]
    answered: list[Stating] = [
        Answered(entry=each)
        for each in doors.through(ToolDoor)
        if each.serves.module.name == module and reads(each, state)
    ]
    found = [*held, *answered]
    if not found:
        message = (
            f"the invariant `{entry.method.taken.qualified}` reads "
            f"`{state.__name__}`, which no part of `{module}` holds as a field "
            f"typed `State[{state.__name__}]`, and no door of it that only reads "
            "answers"
        )
        raise ProjectError(message, about=[entry.method.taken.qualified])
    return found[0]


def stated(field: FieldInfo) -> type | None:
    """Return the state a part's field says it holds, `Tally` for one typed `State[Tally]`; none where it's no `State`."""
    if get_origin(field.annotation) is not State:
        return None
    [state] = get_args(field.annotation)
    return state if isinstance(state, type) else None


def reader(method: Method) -> Party | None:
    """Return the party the harness reads an invariant's state through `method` as: the first its `by` names that's made with nothing given, as `Operator` is; none where it takes no `by`, or names no such party."""
    if method.taken.by is None:
        return None
    made = (made_alone(party) for party in method.parties())
    return next((each for each in made if each is not None), None)


def made_alone(party: type[Party]) -> Party | None:
    """Return `party` made with nothing given; none where it needs something."""
    try:
        return party()
    except ValidationError:
        return None


def reads(entry: Entry, state: type[BaseModel]) -> bool:
    """Say whether `entry` reads `state` as an invariant needs: a tool marked `reads=True` answering it, needing nothing given, by no one or by a party made with nothing given."""
    door = entry.method.door
    taken = entry.method.taken
    if not (isinstance(door, ToolDoor) and door.reads and taken.returned is state):
        return False
    if taken.by is not None and reader(entry.method) is None:
        return False
    try:
        entry.method.validated({})
    except ValueError:
        return False
    return True


class Reached(Model, Reaching, arbitrary_types_allowed=True):
    """A started lup's doors, called through `Doors`, every invariant its modules hold checked over each call."""

    project: Project
    modules: list[Module]
    running: Running
    looks: Looks
    invariants: list[Invariant]
    """The invariants checked after every slice of each call."""
    settling: Settling
    """The invariants checked at rest, the run checking them whenever nothing's ready."""
    heard: Heard
    """Each program the parts ran, as the harness's stand-in heard it."""
    run: Run

    def only(self, method: Method, module: str) -> Reached:
        """Return these doors with the invariant behind `method` of the module named `module` alone checked, at rest as after every slice: an invariant's own runs check it alone, so a break is told as its own."""
        mine = [
            each
            for each in [*self.invariants, *self.settling.invariants]
            if each.method is method and each.entry.serves.module.name == module
        ]
        self.settling.invariants = [each for each in mine if each.settled]
        return self.model_copy(
            update={"invariants": [each for each in mine if not each.settled]}
        )

    @property
    def doors(self) -> Doors:
        """What the modules serve."""
        return self.running.doors

    def tools(self) -> list[ToolSpec]:
        """Return what a session is told of each tool the modules serve."""
        return self.running.tools()

    async def answered(self, call: Call) -> Accepted | Refused:
        """Make `call` through its door, as a task of its own, every invariant checked over each slice of it.

        Raise `BrokenInvariantError` where an invariant doesn't hold over a slice of it,
        once it's ended.
        """
        calling = Calling(
            call=call,
            invariants=self.invariants,
            running=self.running,
            run=self.run,
            heard=self.heard,
        )
        context = copy_context()
        context.run(CALLING.set, calling)
        self.run.calls.append(call)
        task = asyncio.get_running_loop().create_task(
            self.ran(calling), context=context
        )
        answered = await task
        if calling.broken is not None:
            raise calling.broken
        return answered

    async def ran(self, calling: Calling) -> Accepted | Refused:
        """Make the call, keeping what it answered for the invariants checked over its last slice."""
        answered = await self.reached(calling.call)
        calling.answered = answered
        return answered

    async def reached(self, call: Call) -> Accepted | Refused:
        """Make `call` through its door, and say what came of it."""
        match call:
            case ToolCall(tool=tool, arguments=arguments, by=by):
                return await self.running.call(tool, arguments, by)
            case Ran(module=module, command=command, arguments=arguments, by=by):
                return await self.running.run(module, command, arguments, by)
            case Served(service=service, given=given, by=by):
                return await self.running.serve(service, given, by)
            case Viewed(module=module, view=view, given=given, by=by):
                return await viewed(self.running, self.looks, module, view, given, by)

    async def stopped(self) -> None:
        """Stop the lup this harness started, rather than once the promise ends."""
        await self.running.stopped()
        self.run.started = [
            each for each in self.run.started if each is not self.running
        ]

    async def checked(self, module: str, promise: str | None) -> list[Kept | Broken]:
        """Check the promise named `promise` of the module named `module`, or every one where none is named, as the gate does, and say how each fared.

        The check runs in a thread of its own, this run waiting on it: asyncio
        runs one task at a time in a thread, and the check's runs are tasks of
        their own loop.
        """
        checking = self.run.checking
        if checking is None:
            message = "this run checks no other module's promises"
            raise DoorError(message)
        [held] = [each for each in self.modules if each.name == module]
        with ThreadPoolExecutor(max_workers=1) as apart:
            return apart.submit(checking, self.project, held, promise).result()


class StandIn(Model, Runs, arbitrary_types_allowed=True):
    """The programs a started lup's parts run, stood in for as a promise scripts them: each run heard, and answered by the first answer whose `when` its arguments start with, or by the code the promise wrote for it."""

    scripts: dict[str, Scripted | Responding | Acting] = {}
    heard: Heard
    otherwise: Scripted | None = None
    """How a program no script names answers, as one that's there; none where
    such a program isn't there. An invariant's own runs stand in every program
    as doing nothing, since they explore the module's doors, and a program's
    real answers are a scenario's to script."""

    async def ran(
        self,
        program: Program,
        arguments: list[str],
        given: bytes | None,
        env: dict[str, str],
        cwd: Path | None,
        *,
        within: timedelta | None,
        relayed: bool,
    ) -> Finished:
        """Hear the run, and answer it as its program's script says, whatever time it's given: what stands in for a program ends as it answers, each line it prints said, `relayed`, as one run for real is (`lup.saying`).

        Raise `UnrunError` where no answer of its script fits, as for a
        program that isn't there.
        """
        del within
        self.heard.runs.append(
            ProgramRun(
                program=program.name,
                arguments=arguments,
                given=given,
                env=env,
                cwd=cwd,
            )
        )
        match self.scripts.get(program.name, self.otherwise or Scripted()):
            case Scripted(answers=answers):
                answer = next(
                    (
                        each
                        for each in answers
                        if arguments[: len(each.when)] == each.when
                    ),
                    None,
                )
            case Responding() as responding:
                answer = responding.answered(arguments, given)
            case Acting() as acting:
                answer = acting.ran(arguments, given, env, cwd)
        if answer is None:
            message = (
                f"`{program.name} {' '.join(arguments)}` has no answer in the "
                "promise's script, so it's run as a program that isn't there"
            )
            raise UnrunError(message, about=[program.name])
        finished = Finished(
            status=answer.status,
            output=bytes_of(answer.output),
            error=bytes_of(answer.error),
        )
        if relayed:
            printed = (finished.output + finished.error).decode(errors="replace")
            for line in printed.splitlines():
                if line.strip():
                    await saying(line, relayed=True)
        return finished

    async def found(self, program: Program) -> bool:
        """Say whether the promise stands `program` in: a program it scripts is there, any other only where every other is stood in for."""
        return program.name in self.scripts or self.otherwise is not None


class Witnessing(Model, Witness, arbitrary_types_allowed=True):
    """The harness seeing each event a started lup's parts' code tells, kept with the runs its stand-in hears, each where it was told among them, with every part of the project hearing it."""

    doors: Doors
    """What the project's modules serve, every part whether it's made or
    not."""
    heard: Heard

    @override
    def witnessed(self, event: Event, heeded: Heeded) -> None:
        """Keep `event` told, answered `heeded`, after the runs heard so far, with every part of the project hearing it."""
        hearers = [
            entry.serves.named()
            for entry in self.doors.entries()
            if isinstance(door := entry.method.door, OnDoor)
            and isinstance(event, door.event)
        ]
        self.heard.told.append(
            EventTold(
                event=event,
                hearers=list(dict.fromkeys(hearers)),
                answered=heeded,
                ran=len(self.heard.runs),
            )
        )


def bytes_of(written: bytes | str) -> bytes:
    """Return what a program stood in for writes, as bytes, text as UTF-8."""
    return written.encode() if isinstance(written, str) else written


class Crosser(Model, Crossing, arbitrary_types_allowed=True):
    """A started lup's parts, a message crossing to them answered as their container answers it."""

    running: Running
    looks: Looks
    """The kinds the parts' modules declare, which their views may name."""

    limit: int = 16 * 2**20
    """The longest message read, in bytes, as a container reads one (`served`)."""

    async def crossed(self, text: bytes, hung_up: asyncio.Event | None = None) -> bytes:
        """Answer one message as the container running these parts would, read off its connection, and return what it writes on it: what's said as it's answered, where the message asks to be heard, a line each, then the reply; where `hung_up` is given, the caller hangs up once it's set, what answers it cut then and no reply written."""
        listened = Listened()
        connection = asyncio.StreamReader(limit=self.limit)
        connection.feed_data(text + b"\n")

        async def answer(text: bytes) -> bytes:
            return await answered(self.running, text, looks=self.looks)

        async def hanging_up(hung_up: asyncio.Event) -> None:
            await hung_up.wait()
            connection.feed_eof()

        hanging = (
            None if hung_up is None else asyncio.ensure_future(hanging_up(hung_up))
        )
        try:
            reply = await call_on(connection, answer, listened, limit=self.limit)
        finally:
            if hanging is not None:
                hanging.cancel()
        return b"".join(
            [
                *(each.model_dump_json().encode() + b"\n" for each in listened.said),
                *([] if reply is None else [reply]),
            ]
        )


class Listened(MutableModel, Hears):
    """What's said as a call is answered, kept in order, as a connection carries it."""

    said: list[Said] = []

    async def heard(self, said: Said) -> None:
        """Keep `said`."""
        self.said = [*self.said, said]


class Teller(Model, Telling, arbitrary_types_allowed=True):
    """A started lup's guidance, rendered on its parts as made in this process."""

    running: Running
    planner: Planner
    """The started lup's plan, which says each room's modules."""

    async def guidance(self, by: Agent, room: str | None = None) -> Guidance:
        """Render what the session `by` is told at its start of the modules started here, those of the room called `room` alone where it's given.

        Raise `ProjectError` where the project has no room so called.
        """
        if room is None:
            return await rendered(self.running, by)
        plan = self.planner.plan()
        found = plan.room(room)
        if found is None:
            raise ProjectError(plan.unfurnished(room), about=[room])
        return await rendered(self.running, by, found.modules)


class Happen(Model, Happening, arbitrary_types_allowed=True):
    """A started lup's methods run at an event, run on its parts as made in this process, a session's room's among them."""

    running: Running

    async def happened(self, event: Event) -> Heeded:
        """Run every method run at `event` of the parts started, and say what they answered."""
        return await self.running.heard(event)


class Planner(MutableModel, Planning, arbitrary_types_allowed=True):
    """A started lup's plan, made once, where it's first asked for."""

    project: Project
    made: Plan | None = None

    @override
    def plan(self) -> Plan:
        """Return the project's plan, making it the first time."""
        if self.made is None:
            self.made = plan_of(resolve(self.project), [])
        return self.made


class Dashboards(MutableModel, Opening, arbitrary_types_allowed=True):
    """A started lup's one dashboard, as the harness opens its pages: made as the first opens, every page on the same draft."""

    running: Running
    looks: Looks
    planner: Planner
    root: Viewing | None
    """The document's root view, as the core module names it."""
    repository: str
    made: Dashboard | None = None

    def dashboard(self) -> Dashboard:
        """Return the dashboard, making it the first time."""
        if self.made is None:
            self.made = Dashboard(
                answerer=Over(
                    running=self.running, looks=self.looks, plan=self.planner.plan()
                ),
                looks=self.looks,
                root=self.root,
                repository=self.repository,
            )
        return self.made

    @override
    async def page(self) -> Page:
        """Open a page of the dashboard, its socket in memory, served as the server serves one."""
        dashboard = self.dashboard()
        inbound: asyncio.Queue[str | None] = asyncio.Queue()
        outbound: asyncio.Queue[str | None] = asyncio.Queue()
        socket = Queued(inbound=inbound, outbound=outbound)
        session = Session(dashboard=dashboard, socket=socket)
        serving = asyncio.get_running_loop().create_task(session.run())
        return Paged(
            token=dashboard.token,
            inbound=inbound,
            outbound=outbound,
            serving=serving,
        )


class Queued(Socket, Model, arbitrary_types_allowed=True):
    """A page's socket in memory: what the page says, and what it's told, each a queue."""

    inbound: asyncio.Queue[str | None]
    outbound: asyncio.Queue[str | None]

    @override
    async def received(self) -> str | None:
        return await self.inbound.get()

    @override
    async def send(self, text: str) -> None:
        await self.outbound.put(text)

    @override
    async def close(self, code: int, reason: str) -> None:
        del code, reason
        await self.outbound.put(None)


class Paged(Page, arbitrary_types_allowed=True):
    """A page of the dashboard as the harness opens it: its socket in memory, served as the server serves one."""

    inbound: asyncio.Queue[str | None]
    outbound: asyncio.Queue[str | None]
    serving: asyncio.Task[None]
    """The server's session reading the page's socket."""

    @override
    async def say(self, frame: Frame | str) -> None:
        await self.inbound.put(
            frame if isinstance(frame, str) else frame.model_dump_json()
        )

    @override
    async def told(self) -> Told | None:
        text = await self.outbound.get()
        return None if text is None else TypeAdapter[Told](Told).validate_json(text)

    @override
    async def leave(self) -> None:
        await self.inbound.put(None)
        await self.serving


class Resolution(Model, arbitrary_types_allowed=True):
    """A declaration resolved once in a check, for its later runs."""

    project: Project
    resolved: Resolved


class Loading(Model, arbitrary_types_allowed=True):
    """A repository's files loaded once in a check, for its later runs."""

    files: Repository
    project: Project


class Resolving(MutableModel, arbitrary_types_allowed=True):
    """What a check's runs resolved and loaded, kept for its later runs: a promise's every run starts lup on the same declaration, and resolving it was most of a run's time.

    Kept per check, never across checks, so what one check resolved can't
    change another's.
    """

    resolutions: list[Resolution] = []
    loadings: list[Loading] = []

    def resolved(self, project: Project) -> Resolved:
        """Return `project` resolved (`resolve`), once a check for a declaration equal to it.

        Raise `ProjectError` where it doesn't resolve, each time.
        """
        found = next(
            (each for each in self.resolutions if each.project == project), None
        )
        if found is not None:
            return found.resolved
        resolved = resolve(project)
        self.resolutions = [
            *self.resolutions,
            Resolution(project=project, resolved=resolved),
        ]
        return resolved

    def loaded(self, files: Repository) -> Project:
        """Return the declaration a repository holding `files` reads as (`loaded`), once a check for the same files.

        Raise `ProjectError` where a file that's there doesn't load, each time.
        """
        found = next((each for each in self.loadings if each.files == files), None)
        if found is not None:
            return found.project
        project = loaded(files)
        self.loadings = [*self.loadings, Loading(files=files, project=project)]
        return project


class Harness(Testing, arbitrary_types_allowed=True):
    """The harness as the gate runs it: lup started in this process, and values drawn by hypothesis."""

    data: st.DataObject
    run: Run
    gated: Project
    """The project whose gate checks the promise, as its gate loads it."""
    resolving: Resolving
    """What the check's runs resolved and loaded so far."""

    def project(self) -> Project:
        """Return the project whose gate checks this promise, as its gate loads it."""
        return self.gated

    async def started(
        self,
        declared: Project | Repository,
        secrets: Mapping[str, str] | None = None,
        repository: str = "harness",
        programs: Mapping[str, Scripted | Responding | Acting] | None = None,
        *,
        machine: bool = False,
        room: str | None = None,
        git: Path | None = None,
        alone: bool = False,
        down: list[str] | None = None,
    ) -> Started:
        """Start lup on a declaration: a `Project`, or a repository's files, read with their layers as lup reads a repository's, each class made once and started, or, where `alone`, each holding nothing, and none `down` names.

        Raise `ProjectError` where it doesn't load or resolve, where a secret a
        class holds isn't given, or where an invariant its modules hold has nowhere to
        read its state through.
        """
        project = (
            declared
            if isinstance(declared, Project)
            else self.resolving.loaded(declared)
        )
        heard = Heard()
        stand = StandIn(scripts=dict(programs or {}), heard=heard)
        reached = await self.reached(
            project,
            secrets,
            repository,
            stand,
            machine=machine,
            room=room,
            git=git,
            alone=alone,
            down=down,
        )
        planner = Planner(project=project)
        return Started(
            repository=repository,
            modules=reached.modules,
            specs=reached.tools(),
            planning=planner,
            doors=reached,
            crossing=Crosser(running=reached.running, looks=reached.looks),
            heard=heard,
            telling=Teller(running=reached.running, planner=planner),
            happening=Happen(running=reached.running),
            dashboards=Dashboards(
                running=reached.running,
                looks=reached.looks,
                planner=planner,
                root=document_of(reached.modules),
                repository=repository,
            ),
        )

    async def reached(
        self,
        project: Project,
        secrets: Mapping[str, str] | None = None,
        repository: str = "harness",
        runs: StandIn | None = None,
        *,
        machine: bool = False,
        room: str | None = None,
        git: Path | None = None,
        alone: bool = False,
        down: list[str] | None = None,
    ) -> Reached:
        """Start lup on `project`, as the code of `repository`, or as the parts of the room of the session `room` names, and return its doors as this harness reaches them, every invariant its modules hold checked over each call.

        Each secret a class holds is `secrets`'s, or drawn where they're left
        out. What the operator's machine lends is given, never drawn, since a
        promise reaches nothing it would open, and a run drawing nothing is
        checked once: the operator's GitHub login, `secrets`' where they give
        it, else a token nothing takes; the project's git directory, `git`, or
        an empty directory where it's left out, as a law's runs give none; and
        the operator's SSH agent, a socket nothing answers on. Where `alone`,
        only the classes holding nothing are made, as `lup` typed with no
        socket to the operator's machine makes them, with nothing carrying a
        call beyond them, and an invariant is checked only where its class and
        its state are made here (`Invariant.here`). The parts `down` names,
        each `module.Part`, aren't made either, as where their container isn't
        running. Each event their code tells is kept with the runs heard
        (`Witnessing`).
        """
        resolved = self.resolving.resolved(project)
        held = [
            name for each in resolved.doors.served for name in each.part.holds().secrets
        ]
        logins = [
            name for each in resolved.doors.served for name in each.part.holds().github
        ]
        given = {
            **dict.fromkeys(logins, "a login nothing takes"),
            **(
                dict(secrets)
                if secrets is not None
                else {name: self.any(str) for name in dict.fromkeys(held)}
            ),
        }
        stand = runs or StandIn(heard=Heard())
        kept = tempfile.TemporaryDirectory(prefix="lup-data-")
        lasting = tempfile.TemporaryDirectory(prefix="lup-run-")
        lent = tempfile.TemporaryDirectory(prefix="lup-lent-")
        self.run.kept.extend([kept, lasting, lent])
        stopped = down or []
        made = [
            each.named()
            for each in resolved.doors.served
            if not (alone and each.part.holds().anything())
            and each.named() not in stopped
        ]
        running = await resolved.doors.started(
            repository,
            given,
            only=made if alone or stopped else None,
            data=Path(kept.name),
            runtime=Path(lasting.name),
            runs=stand,
            machine=machine,
            room=room,
            git=git or Path(lent.name),
            ssh=SshAgent(socket=Path(lent.name) / "agent.sock", home=Path(lent.name)),
            witness=Witnessing(doors=resolved.doors, heard=stand.heard),
        )
        self.run.started.append(running)
        held = [
            each
            for each in invariants(running.doors)
            if not (alone or stopped) or each.here(running)
        ]
        settling = Settling(
            running=running,
            invariants=[each for each in held if each.settled],
            heard=stand.heard,
        )
        self.run.settling.append(settling)
        return Reached(
            project=project,
            modules=resolved.modules,
            running=running,
            looks=resolved.looks,
            invariants=[each for each in held if not each.settled],
            settling=settling,
            heard=stand.heard,
            run=self.run,
        )

    def any[T](self, kind: type[T]) -> T:
        """Return a value of `kind`, drawn by hypothesis as pydantic constrains it (`constrained`), which shrinks one that breaks the promise."""
        constrained(kind)
        value = self.data.draw(st.from_type(kind))
        self.run.drawn.append(copy.deepcopy(value))
        return value


def loaded(files: Repository) -> Project:
    """Read the declaration of a repository holding `files`, with its layers, as lup reads a repository's.

    Raise `ProjectError` where a file that's there doesn't load.
    """
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory) / "repository"
        configuration = Path(directory) / "configuration"
        layout = RepositoryLayout(root=root, main=root)
        machine = MachineLayout(configuration=configuration)
        for path, text in [
            (layout.declaration, files.declaration),
            (machine.local(layout.main.name, layout.declaration), files.local),
            (machine.layer, files.machine),
        ]:
            if text is not None:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
        return read(layout, machine).project


def promises(module: Module) -> list[Entry]:
    """Return every promise `module` serves, in the order declared."""
    served = Doors(
        served=[Serves(module=module, part=each) for each in module.held(Parts)]
    )
    return [
        entry
        for entry in served.entries()
        if isinstance(entry.method.door, PromiseDoor)
    ]


def document_of(modules: list[Module]) -> Viewing | None:
    """Return the document's root view, as the core module among `modules` names it."""
    return next(
        (module.document for module in modules if isinstance(module, Core)), None
    )
