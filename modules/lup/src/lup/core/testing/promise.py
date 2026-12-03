"""`@lup.invariant` and `@lup.scenario`: what someone can count on, its docstring saying it, and its body checking it.

Both are promises: methods behind a door, in a class a module lists in its
`parts`, which the gate checks.
- **An invariant**, `@lup.invariant`, is about every moment: a predicate over
  one step, `def name(self, step: Step[State]) -> bool`, which the harness
  checks after every slice of every run; or over lup at rest,
  `def name(self, settled: Settled[State]) -> bool`, checked whenever nothing
  is ready to run. A plain `Step` or `Settled` reads no state, for what a call
  does rather than what a module holds (`README.md` here, *Invariants*).
- **A scenario**, `@lup.scenario`, is a story through the harness,
  `async def name(self, by: Testing) -> None`, asserting where it ends, with
  what it explores drawn from the harness (`by.any(Kind)`).
"""

import inspect
from typing import TYPE_CHECKING, ClassVar, Concatenate, overload, override

from pydantic import BaseModel

from lup.core.doors.door import (
    Door,
    DoorError,
    Function,
    Served,
    Taken,
    shaped,
    spelled,
    taking,
)
from lup.core.doors.parties import Party
from lup.core.testing.harness import Settled, Step, Testing
from lup.core.types import Model

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from lup.core.doors.door import Annotation


class Reads(Model, arbitrary_types_allowed=True):
    """What an invariant reads, as what it takes says: the module's state, none where it reads none, and whether it's checked at rest rather than after every slice."""

    state: type[BaseModel] | None = None
    settled: bool = False


def reads(annotation: Annotation) -> Reads | None:
    """Return what an invariant taking `annotation` reads: `Step[State]` or `Settled[State]`, the state named, a plain one none; none where it's neither.

    >>> from lup.core.types import Model
    >>> class Count(Model):
    ...     count: int
    >>> reads(Step[Count]).state is Count, reads(Step).state, reads(Settled[Count]).settled
    (True, None, True)
    >>> reads(Count) is None
    True
    """
    if not (isinstance(annotation, type) and issubclass(annotation, Step | Settled)):
        return None
    settled = issubclass(annotation, Settled)
    state = annotation.model_fields["state" if settled else "before"].annotation
    return Reads(
        state=state
        if isinstance(state, type) and issubclass(state, BaseModel)
        else None,
        settled=settled,
    )


class PromiseDoor(Door):
    """A promise's door: the harness checks the method, an invariant over every step or at rest, or a scenario through the harness.

    No party but the harness calls either: an invariant is called as a
    predicate, a scenario is handed the harness as `by`.
    """

    called: ClassVar[str] = "a promise"
    default: ClassVar[list[type[Party]]] = [Testing]


class InvariantDoor(PromiseDoor):
    """An invariant's door, `@lup.invariant`: a predicate over one step, or over lup at rest, which the harness checks over every run."""

    @override
    def shaped(self, function: Function) -> None:
        """Raise `DoorError` where `function` can't be an invariant: it isn't async, and takes one step alone, so it can't drive lup."""
        name = function.__qualname__
        taken = list(inspect.signature(function).parameters)[1:]
        if inspect.iscoroutinefunction(function):
            message = (
                f"the invariant `{name}` is async: an invariant is a predicate over "
                "a step, which can't drive lup; a story through the harness is a "
                "scenario, `@lup.scenario`"
            )
            raise DoorError(message)
        taking(function)
        if len(taken) != 1:
            message = (
                f"the invariant `{name}` takes {', '.join(taken)}: an invariant takes "
                "one step alone, `step: Step[State]` or `settled: Settled[State]`"
            )
            raise DoorError(message)

    def contract(self, taken: Taken) -> None:
        """Raise `DoorError` where `taken` isn't an invariant's: a step in, or lup at rest, and a verdict out."""
        if taken.model is None or reads(taken.model.annotation) is None:
            spelled_model = "nothing" if taken.model is None else taken.spelled_model()
            message = (
                f"the invariant `{taken.qualified}` takes {spelled_model}: an "
                "invariant takes a step, `Step[State]`, checked after every slice, "
                "or lup at rest, `Settled[State]`; `State` a model a part of its "
                "module holds in a field typed `State[State]`, and a plain `Step` "
                "or `Settled` reading none"
            )
            raise DoorError(message)
        if taken.returned is not bool:
            message = (
                f"the invariant `{taken.qualified}` returns "
                f"{spelled(taken.returned)}: an invariant returns whether it holds, "
                "`bool`"
            )
            raise DoorError(message)

    def reads(self, taken: Taken) -> Reads:
        """Return what the invariant taking what `taken` says reads.

        Raise `DoorError` where it takes no step, as `contract` says.
        """
        self.contract(taken)
        if taken.model is None:
            message = f"the invariant `{taken.qualified}` takes no step"
            raise DoorError(message)
        found = reads(taken.model.annotation)
        if found is None:
            message = f"the invariant `{taken.qualified}` takes no step"
            raise DoorError(message)
        return found

    @overload
    def __call__[S, V: BaseModel | None, **P](
        self, method: Callable[Concatenate[S, Step[V], P], bool], /
    ) -> Served[S, Concatenate[Step[V], P], bool]: ...
    @overload
    def __call__[S, V: BaseModel | None, **P](
        self, method: Callable[Concatenate[S, Settled[V], P], bool], /
    ) -> Served[S, Concatenate[Settled[V], P], bool]: ...
    def __call__[S, **P](
        self, method: Callable[Concatenate[S, P], bool], /
    ) -> Served[S, P, bool]:
        """Return `method` behind this door."""
        return Served(method, self)


class ScenarioDoor(PromiseDoor):
    """A scenario's door, `@lup.scenario`: a story through the harness, which asserts where it ends."""

    every_project: bool = False
    """Whether it's about whichever project's gate checks it, over that
    project's declaration (`Testing.project`), so every project selecting its
    module checks it, rather than the gate of the module's own repository
    alone."""

    @override
    def shaped(self, function: Function) -> None:
        """Raise `DoorError` where `function` can't be a scenario: it's async, and takes the harness alone."""
        name = function.__qualname__
        taken = list(inspect.signature(function).parameters)[1:]
        if not inspect.iscoroutinefunction(function):
            message = (
                f"the scenario `{name}` isn't async: a scenario is a story through "
                "the harness; a predicate over every step is an invariant, "
                "`@lup.invariant`"
            )
            raise DoorError(message)
        shaped(function, by_alone=True)
        if taken != ["by"]:
            message = (
                f"the scenario `{name}` takes {', '.join(taken)}: a scenario takes "
                "the harness, `by: Testing`, alone, and draws what it explores from it"
            )
            raise DoorError(message)

    def contract(self, taken: Taken) -> None:
        """Raise `DoorError` where `taken` isn't a scenario's: the harness in, as `by`, nothing out."""
        annotation = None if taken.by is None else taken.by.annotation
        if annotation is not Testing:
            message = (
                f"the scenario `{taken.qualified}` takes `by` typed "
                f"{spelled(annotation)}: a promise is checked by the harness, "
                "`by: Testing`"
            )
            raise DoorError(message)
        if taken.returned is not None:
            message = (
                f"the scenario `{taken.qualified}` returns "
                f"{spelled(taken.returned)}: a scenario asserts what it promises, "
                "and returns nothing"
            )
            raise DoorError(message)

    def __call__[S, **P](
        self, method: Callable[Concatenate[S, Testing, P], Awaitable[None]], /
    ) -> Served[S, Concatenate[Testing, P], Awaitable[None]]:
        """Return `method` behind this door."""
        return Served(method, self)


@overload
def invariant[S, V: BaseModel | None, **P](
    method: Callable[Concatenate[S, Step[V], P], bool], /
) -> Served[S, Concatenate[Step[V], P], bool]: ...
@overload
def invariant[S, V: BaseModel | None, **P](
    method: Callable[Concatenate[S, Settled[V], P], bool], /
) -> Served[S, Concatenate[Settled[V], P], bool]: ...
def invariant[S, **P](
    method: Callable[Concatenate[S, P], bool], /
) -> Served[S, P, bool]:
    """Make a method an invariant: its docstring says what always holds, or never happens, and its body says whether it holds.

    Over `step: Step[State]` it's checked after every slice of every call,
    reading the module's state before and after, the call, who made it, what it
    answered, and what it ran (`step.ran("podman", "run")`). Over
    `settled: Settled[State]` it's checked whenever nothing is ready to run, for
    what holds once lup settles. A plain `Step` or `Settled` reads no state.
    It's checked over the calls the harness makes through every door of its
    module, and over every call of every scenario starting its module, a run
    breaking it shrunk to the smallest that does.
    """
    return Served(method, InvariantDoor())


@overload
def scenario[S, **P](
    method: Callable[Concatenate[S, Testing, P], Awaitable[None]], /
) -> Served[S, Concatenate[Testing, P], Awaitable[None]]: ...
@overload
def scenario(*, every_project: bool) -> ScenarioDoor: ...
def scenario[S, **P](
    method: Callable[Concatenate[S, Testing, P], Awaitable[None]] | None = None,
    /,
    *,
    every_project: bool = False,
) -> Served[S, Concatenate[Testing, P], Awaitable[None]] | ScenarioDoor:
    """Make a method a scenario: its docstring says what someone can count on, and its body tells a story through the harness, asserting it; given no method, the door, to put on one.

    It draws what it explores from the harness (`by.any(Kind)`), a run
    breaking it shrunk to the smallest values that do; every invariant of every
    module it starts is checked over each call it makes. `every_project` makes
    it about whichever project's gate checks it (`by.project()`), so every
    project selecting its module checks it.
    """
    door = ScenarioDoor(every_project=every_project)
    return door if method is None else door(method)
