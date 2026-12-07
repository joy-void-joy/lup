"""The kinds a module declares for what its views show: its tones, its fold kinds and its mark kinds, beside the shell's own.

A block names a kind by its name, and the kind says how it's drawn and how it
behaves, so every module's views read in one palette and fold by one mechanism:
whether a fold starts open, and what `zr` and `zm` reach, is its kind's rule,
never one view's (`README.md` here, *Kinds*). A module declares each as a field,
a selection a project's or the operator's layer changes as any field; the core
declares the shell's own (`SHELL_TONES`, `SHELL_FOLDS`).
"""

from typing import TYPE_CHECKING, Literal, override

from lup.core.declaration.grammar import Named
from lup.core.doors.command import CommandDoor
from lup.core.doors.door import DoorError, is_model
from lup.core.doors.parties import Party
from lup.core.types import Model

if TYPE_CHECKING:
    from lup.core.doors.door import Method

type Colour = Literal[
    "fg", "muted", "link", "ok", "err", "warn", "info", "purple", "cyan", "orange"
]
"""A colour of the shell's palette: each reads at 7:1 or more on the black it's
drawn on, so a module picks among them rather than giving a value of its own."""


class Tone(Model):
    """How a span is drawn: its name, and the look it takes from another tone or its own colour, bolder or dimmer, slanted or not."""

    name: str
    like: str | None = None
    """A tone whose look it takes: one of the shell's, or another its module declares."""
    colour: Colour | None = None
    """Its own colour, where it takes none from `like`; none, the colour of
    what it's drawn in: a fold's summary its kind's, a line how it stands."""
    weight: Literal["bold", "dim"] | None = None
    """Bolder or dimmer than the look it takes; none keeps it."""
    slanted: bool | None = None
    """Slanted, in italics, or upright; none keeps the look it takes."""


class Tones(Named[Tone]):
    """The tones a module's spans may name, beside the shell's, each by its name."""

    @override
    def named(self, entry: Tone) -> str:
        return entry.name


SHELL_TONES = [
    Tone(name="plain"),
    Tone(name="muted", colour="muted"),
    Tone(name="strong", weight="bold"),
    Tone(name="operator", colour="info"),
]
"""The tones every module's spans may name: plain text, text set back, text set
forward, and the operator's own words. Plain and set forward take the colour of
what they're drawn in, so a party's name reads in its kind's colour and a line
waiting on the operator in the colour of waiting."""


class FoldKind(Model):
    """A kind of fold: its name, the letter the fold keys take it by, what it's called, the level `zr` and `zm` open and close it at, whether its folds start open, and its colour.

    Every fold of a kind behaves as its kind says, whichever view laid it out:
    `zf` and its letter opens or closes the nearest fold of the kind, `Space f`
    and it selects that fold, `Space F` and it every fold of the kind in the
    selection. Context, a run of unchanged lines or an earlier exchange, is a
    kind like any other, at a level `zr` opens last.
    """

    name: str
    letter: str
    """The key the fold keys take it by: `f` for a file."""
    called: str
    """What the line of keys and the outline call it: `file`."""
    level: int = 1
    """The level `zr` opens it at and `zm` closes it at, counted from the
    outermost: a party's section 0, a context fold high, opening last."""
    starts_open: bool = False
    """Whether its folds start open, before the operator opens or closes one."""
    colour: Colour = "muted"
    """The colour its summary's marker and its bar are drawn in."""
    outlined: bool = False
    """Whether its folds show in the outline beside the document, each under
    its summary: what's worth finding from there, as a party, a concern or an
    item, and not what's fine-grained, as a function's body or a call."""
    ruled: bool = False
    """Whether each of its folds is set apart from what's before it by a rule
    over its summary and a little room, as the second lup headed an item, so
    one reads where the last ended."""


class Folds(Named[FoldKind]):
    """The fold kinds a module's views may name, beside the shell's, each by its name."""

    @override
    def named(self, entry: FoldKind) -> str:
        return entry.name


SHELL_FOLDS = [
    FoldKind(
        name="party",
        letter="a",
        called="party",
        level=0,
        starts_open=True,
        colour="cyan",
        outlined=True,
    ),
    FoldKind(
        name="file",
        letter="f",
        called="file",
        level=2,
        starts_open=True,
        colour="link",
        outlined=True,
        ruled=True,
    ),
    FoldKind(
        name="body",
        letter="b",
        called="body",
        level=3,
        starts_open=True,
        colour="muted",
    ),
    FoldKind(name="lines", letter="l", called="unchanged lines", level=4),
    FoldKind(
        name="sent-to",
        letter="t",
        called="where parts go",
        level=1,
        starts_open=True,
        colour="warn",
    ),
]
"""The fold kinds every view may name: a party's section of the document, which
holds what's shown of an agent or a pile; a file a `Code` or a `Diff` shows; a
function's or a class's body in it; a run of a file's unchanged lines, the
context around a change, which `zr` opens last; and, in the review of the
draft, each place its parts go."""


class Verb(Model):
    """A verb: what the operator does to a thing, by one word on the command line and one key on the dashboard, whatever module's thing it is.

    A block offers a command under a verb (`@lup.command(verb=…)`), and the
    verb's key on that block, or `lup <verb> <thing>` naming it, runs what it
    offers: one verb, done to a concern, clears it, to a landing, puts it on
    trial. A module declares a verb of its own as it declares a fold kind.
    """

    name: str
    """Its word: what's typed, `lup done @12`, and what a command names it by."""
    letter: str | None = None
    """The key the dashboard takes it by, after Space: `d` for done; none for
    a verb no key runs, as being seen runs `seen`."""
    says: str
    """What it does, in a line, as help lists it: `do what's done with it`."""


class Verbs(Named[Verb]):
    """The verbs a module's commands may be offered under, beside the core's, each by its name."""

    @override
    def named(self, entry: Verb) -> str:
        return entry.name


class Offering(Model):
    """A command a module offers on a party another module's block shows, as stopping an agent's session is offered on the inbox's block of the agent: the party's class, the command, the field of its model the party is given in, and its verb.

    The module declares it in a field of `Offerings`, the command taking a model
    with one field typed as a party (`agent: lup.Agent`), which says what it's
    offered on. The block showing a party of that class offers it under its
    verb, given the party, until the party has ended, so its key, or `lup
    <verb> @agent`, runs it (`lup/core/command_line/README.md`, *Verbs*).
    """

    party: str
    """The party's class, by its name, as a plan names parties: `Agent`."""
    command: str
    """The command, by its method's name, of the module declaring it."""
    field: str
    """The field of the model it takes that the party is given in."""
    verb: str
    says: str

    @classmethod
    def of(cls, command: Method, *, says: str | None = None) -> Offering:
        """Return `command`, a command read through its class, offered on the party its model takes under its own verb, saying what its door says or `says`.

        Raise `DoorError` where it isn't a command given a verb, or its model
        doesn't take one party, in one field.
        """
        name = command.taken.qualified
        match command.door:
            case CommandDoor(verb=str() as verb, says=str() as said):
                pass
            case _:
                message = (
                    f"`{name}` is offered on a party another module's block shows, "
                    "and isn't a command given the verb its key and `lup <verb>` reach"
                )
                raise DoorError(message)
        model = command.taken.one()
        parties = (
            []
            if not is_model(model)
            else [
                (field, kind)
                for field, info in model.model_fields.items()
                if isinstance(kind := info.annotation, type) and issubclass(kind, Party)
            ]
        )
        match parties:
            case [(field, kind)]:
                return cls(
                    party=kind.__name__,
                    command=command.taken.name,
                    field=field,
                    verb=verb,
                    says=said if says is None else says,
                )
            case _:
                message = (
                    f"`{name}` is offered on a party another module's block shows, "
                    f"and its model takes {len(parties)} fields typed as a party: it "
                    "takes one, which says what it's offered on"
                )
                raise DoorError(message)


class Offerings(Named[Offering]):
    """What a module offers on parties other modules' blocks show, each by the party's class and the command."""

    @override
    def named(self, entry: Offering) -> str:
        return f"{entry.party}:{entry.command}"


SHELL_VERBS = [
    Verb(name="show", says="Show it: what its block opens."),
    Verb(name="done", letter="d", says="Do what's done with it: clear it, approve it."),
    Verb(name="decline", letter="x", says="Decline it: nothing more is done with it."),
    Verb(name="toggle", letter="t", says="Toggle it: put it in, or take it out."),
    Verb(name="tell", letter="c", says="Say something to it, or on it."),
    Verb(name="seen", says="Say it's been on your screen."),
    Verb(name="stop", says="Stop it, or, with nothing cited, lup's machine."),
]
"""The verbs every module's commands may be offered under: what's done with a
thing, declining it, toggling it, telling it something, and saying it's been
seen; and `show`, which runs no command but shows what a thing's block opens,
as following it does on the dashboard."""


class MarkKind(Model):
    """A kind of mark on a file's lines: its name, its colour, and what a line of it says it is, as a judge's `held`."""

    name: str
    colour: Colour = "warn"
    """The colour its lines are barred and tinted in."""
    says: str
    """What its marked line says it is, before what the mark itself says:
    `held`, then `adds an ignore`."""


class Marks(Named[MarkKind]):
    """The mark kinds a module's views may name, each by its name."""

    @override
    def named(self, entry: MarkKind) -> str:
        return entry.name
