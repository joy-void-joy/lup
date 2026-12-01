"""`@lup.command`, `@lup.command(verb=…, says=…)` or `@lup.command(here=True)`: what someone does, which the command line runs by name and, given a verb, the dashboard offers under its key.

One door for what's done, wherever it's offered: the command line runs every
command of a module by its name, the fields of the model it takes its arguments
and options, and a command given a `verb` is also what that key does on what a
view offers it, `says` being what the line of keys says it does. Who may run it
is its `by`, checked before every run, wherever it's run from: a command for the
operator alone refuses an agent running it from their room. A command takes
everything it needs as arguments: run without one it needs, it's refused at
once, naming it, rather than waiting on input that may never come, so an agent
or a test running it fails rather than hangs.

A command the dashboard offers may take a list of its model, every mark of one
send at once, so two boxes ticked are one change rather than two; run from the
command line, it's given one. It answers a `lup.Done`, the data of what it did
and the one line said of it (`lup.core.doors.done`), or a union of them where what it
did differs; and refuses by raising `RefusedError`, saying why. Its docstring
opens with its summary, one line standing alone, 60 characters at most, which
help lists it by.

A command that acts on the worktree it's typed in, as the gate runs a branch's
own checks, says `here=True`: `lup` answers it in its own process, over that
worktree's declaration, rather than carrying it to where the project runs, which
runs the commit the operator approved and never sees the worktree. It's the
command line's alone, so it's offered under no key.
"""

from typing import TYPE_CHECKING, ClassVar, Concatenate, Self, overload

from pydantic import BaseModel, model_validator

from lup.core.doors.done import Done, is_done
from lup.core.doors.door import Door, DoorError, Served, Taken, is_model, spelled
from lup.core.doors.tool import summary_of

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable


class CommandDoor(Door):
    """A command's door: the command line runs the method by name, its model's fields its arguments and options; given a verb, the dashboard offers it under that key on what a view gives it.

    `@lup.command` and `@lup.command(verb="done", says="merge it")` are this
    door, put on the method they decorate. It has no default callers, so each
    command says who may run it: `by: Operator`, `by: Agent`, or both.
    """

    called: ClassVar[str] = "a command"
    verb: str | None = None
    """The verb whose key reaches it in the dashboard, by its name; none for a
    command the command line alone runs."""
    says: str | None = None
    """What it does, as the dashboard's line of keys says it after its key: `merge
    it onto dev`; given with `verb`, and only with it."""
    here: bool = False
    """Whether it runs where it's typed: `lup` answers it in its own process,
    over the declaration of the worktree it's typed in, never carrying it to
    where the project runs."""
    alone: bool = False
    """Whether it's what `lup <verb>` runs with nothing cited, done to where
    it's typed or to lup's machine rather than to a thing a block shows, as the
    gate's check is `lup check`: at most one command of a project for each
    verb, refused as the declaration resolves."""
    longest: int = 60
    """The most characters its summary, its docstring's first line, may take:
    what the command line's help lists it by, beside its name, in 80 columns."""

    @model_validator(mode="after")
    def keyed(self) -> Self:
        """Refuse a verb without what it says, what it says without a verb, or a command run with nothing cited that names no verb."""
        if (self.verb is None) != (self.says is None):
            message = (
                "a command the dashboard offers names its `verb` and what it "
                "`says`, both, and one the command line alone runs names neither"
            )
            raise DoorError(message)
        if self.alone and self.verb is None:
            message = (
                "a command run with nothing cited (`alone=True`) is what its verb "
                "does with nothing cited, so it names its `verb`"
            )
            raise DoorError(message)
        return self

    def contract(self, taken: Taken) -> None:
        """Raise `DoorError` where `taken` isn't a command's: one model in, or a list of it where the dashboard offers it, and a model, `str` or nothing out; or where it runs where it's typed and names a verb, which the dashboard, typed in no worktree, can't run."""
        if self.here and self.verb is not None and not self.alone:
            message = (
                f"the command `{taken.qualified}` runs where it's typed "
                "(`here=True`), which is the command line's alone, and names a "
                "`verb` a block may offer it under: the dashboard has no worktree "
                "it's typed in. Run with nothing cited (`alone=True`), its verb "
                "reaches it on the command line alone"
            )
            raise DoorError(message)
        if not is_model(taken.one()):
            message = (
                f"the command `{taken.qualified}` takes {taken.spelled_model()}: a "
                "command takes one pydantic model, whose fields are its arguments "
                "and options"
            )
            raise DoorError(message)
        if taken.gathers() and self.verb is None:
            message = (
                f"the command `{taken.qualified}` takes a list, every mark of one "
                "send, which only the dashboard gives: a command taking one names "
                "the `verb` whose key reaches it"
            )
            raise DoorError(message)
        if not is_done(taken.returned):
            message = (
                f"the command `{taken.qualified}` returns {spelled(taken.returned)}: "
                "a command returns a `lup.Done`, the data of what it did, or a union "
                "of them, whose line the command line prints"
            )
            raise DoorError(message)
        summary_of(taken.qualified, taken.description, self.longest, "command")

    @overload
    def __call__[S, I: BaseModel, O: Done, **P](
        self, method: Callable[Concatenate[S, I, P], Awaitable[O]], /
    ) -> Served[S, Concatenate[I, P], Awaitable[O]]: ...
    @overload
    def __call__[S, I: BaseModel, O: Done, **P](
        self, method: Callable[Concatenate[S, list[I], P], Awaitable[O]], /
    ) -> Served[S, Concatenate[list[I], P], Awaitable[O]]: ...
    def __call__[S, O: Done, **P](
        self, method: Callable[Concatenate[S, P], Awaitable[O]], /
    ) -> Served[S, P, Awaitable[O]]:
        """Return `method` behind this door."""
        return Served(method, self)


@overload
def command[S, I: BaseModel, O: Done, **P](
    method: Callable[Concatenate[S, I, P], Awaitable[O]], /
) -> Served[S, Concatenate[I, P], Awaitable[O]]: ...
@overload
def command(
    *, verb: str, says: str, alone: bool = False, here: bool = False
) -> CommandDoor: ...
@overload
def command(*, here: bool) -> CommandDoor: ...
def command[S, I: BaseModel, O: Done, **P](
    method: Callable[Concatenate[S, I, P], Awaitable[O]] | None = None,
    /,
    *,
    verb: str | None = None,
    says: str | None = None,
    alone: bool = False,
    here: bool = False,
) -> Served[S, Concatenate[I, P], Awaitable[O]] | CommandDoor:
    """Make a method a command, run by its name under its module's on the command line; given a verb and what it says, one reached by that verb on what offers it, `lup <verb> <thing>` or its key in the dashboard, or, `alone`, by `lup <verb>` with nothing cited; given `here`, one `lup` answers where it's typed, over that worktree's declaration.

    The fields of the model it takes are its arguments and options, its
    docstring its help. It says who may run it, `by: Operator`, `by: Agent` or
    both: on the operator's machine a command carries their authority, in an
    agent's room the agent's. It answers a `lup.Done`, or a union of them, and
    raises `RefusedError` to refuse, saying why.
    """
    door = CommandDoor(verb=verb, says=says, here=here, alone=alone)
    return door if method is None else door(method)
