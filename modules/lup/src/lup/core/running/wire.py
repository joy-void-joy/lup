"""What crosses between a container running a project's parts and the program on the operator's machine: a call through a door, its answer, and how a container is started.

Each message is one JSON object, carrying the version of its shape (`format`),
read first (`read`): a reader meeting another version refuses in words, naming
both and how to update, never with a validation error about a field it doesn't
know. Who calls (`by`) is one of the core's parties, which only the program
names, from the socket a call came in on: a call is sent without one, and a
container's program refuses one that comes without it. A session's room may
say which of its session's conversations a call is from (`conversation`), and
nothing more. `Machine` never crosses: it's only ever a call made where the
machine's own parts run. A call whose maker listens asks to be heard
(`hearing`): what's said as it's answered (`lup.saying`) crosses back first, a
`Said` a line, then its reply.
"""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field, JsonValue, TypeAdapter, ValidationError

from lup.core.doors.done import Done
from lup.core.doors.door import Accepted, Refused, Rejection
from lup.core.doors.parties import Agent, Codebase, Machine, Machinewide, Operator
from lup.core.doors.parts import SshAgent
from lup.core.doors.saying import Said
from lup.core.errors import LupError
from lup.core.running.plan import DEV, Plan
from lup.core.shell.blocks import Blocks
from lup.core.types import Model

type Caller = Annotated[
    Agent | Operator | Codebase | Machine | Machinewide, Field(discriminator="party")
]
"""Who calls, as a call across containers names them: one of the core's
parties, which the program on the operator's machine vouches for. `Machine`
only on a call the machine's own parts send into a container: a call coming in
to the machine is named from the socket it came in on, whatever it says, a
container of a part one for the whole machine's as `Machinewide`."""


class FormatError(LupError):
    """A message of another version of its shape than its reader reads: a newer lup wrote it, or an older one."""


class Versioned(Model):
    """The version of a message's shape, read before the rest of it."""

    format: int


class Hearing(Model):
    """Whether a message asks that what's said as it's answered be heard, read before the rest of it, as its version is: a call's `hearing`."""

    hearing: bool = False


class Kind(Model):
    """What a message is, read before the rest of it: a `Said` crossing before a reply is told from the reply by it."""

    kind: str | None = None


class ToolCalled(Model):
    """An agent's call to a tool, by its name."""

    format: int = 1
    kind: Literal["tool"] = "tool"
    tool: str
    given: JsonValue
    by: Caller | None = None
    """Who it's by, as the program on the operator's machine vouches from the
    socket it came in on: none as it's sent."""
    conversation: str | None = None
    """The conversation making it, the runtime's own id for a subagent, as a
    session's room sends it: the room's word, which the program folds into the
    agent it vouches for, within the room's own session, and refuses from any
    other caller. None for the session's own conversation."""
    hearing: bool = False
    """Whether whoever makes it hears what's said as it's answered
    (`lup.saying`), each `Said` crossing back before the reply: set where they
    listen, as the command line does, never by an agent's tools."""


class ServiceCalled(Model):
    """A codebase's call to a service, by its name."""

    format: int = 1
    kind: Literal["service"] = "service"
    service: str
    given: JsonValue
    by: Caller | None = None
    """Who it's by, as the program on the operator's machine vouches from the
    socket it came in on: none as it's sent."""
    conversation: str | None = None
    """The conversation making it, the runtime's own id for a subagent, as a
    session's room sends it: the room's word, which the program folds into the
    agent it vouches for, within the room's own session, and refuses from any
    other caller. None for the session's own conversation."""
    hearing: bool = False
    """Whether whoever makes it hears what's said as it's answered
    (`lup.saying`), each `Said` crossing back before the reply: set where they
    listen, as the command line does, never by an agent's tools."""


class CommandCalled(Model):
    """A command run, by its module's name and its own."""

    format: int = 1
    kind: Literal["command"] = "command"
    module: str
    command: str
    given: JsonValue
    by: Caller | None = None
    """Who it's by, as the program on the operator's machine vouches from the
    socket it came in on: none as it's sent."""
    conversation: str | None = None
    """The conversation making it, the runtime's own id for a subagent, as a
    session's room sends it: the room's word, which the program folds into the
    agent it vouches for, within the room's own session, and refuses from any
    other caller. None for the session's own conversation."""
    hearing: bool = False
    """Whether whoever makes it hears what's said as it's answered
    (`lup.saying`), each `Said` crossing back before the reply: set where they
    listen, as the command line does, never by an agent's tools."""


class ViewCalled(Model):
    """A view read, by its module's name and its own."""

    format: int = 1
    kind: Literal["view"] = "view"
    module: str
    view: str
    given: JsonValue
    by: Caller | None = None
    """Who it's by, as the program on the operator's machine vouches from the
    socket it came in on: none as it's sent."""
    conversation: str | None = None
    """The conversation making it, the runtime's own id for a subagent, as a
    session's room sends it: the room's word, which the program folds into the
    agent it vouches for, within the room's own session, and refuses from any
    other caller. None for the session's own conversation."""
    hearing: bool = False
    """Whether whoever makes it hears what's said as it's answered
    (`lup.saying`), each `Said` crossing back before the reply: set where they
    listen, as the command line does, never by an agent's tools."""


class EventCalled(Model):
    """An event the methods run at it are run at where a project's parts run: its class, by its name, and its facts, as the machine carries a session's to every part hearing it."""

    format: int = 1
    kind: Literal["event"] = "event"
    event: str
    """The event's class, by its name."""
    given: JsonValue
    """The event, as JSON."""
    by: Caller | None = None
    """Who the event is about, as the machine vouches: the agent of the
    session it's of."""
    conversation: str | None = None


type Call = Annotated[
    ToolCalled | ServiceCalled | CommandCalled | ViewCalled,
    Field(discriminator="kind"),
]
"""A call through any door, as it crosses: the one of each kind it is."""

type Crossed = Annotated[
    ToolCalled | ServiceCalled | CommandCalled | ViewCalled | EventCalled,
    Field(discriminator="kind"),
]
"""What crosses to a container from the machine: a call through a door, or an
event its parts' methods run at."""


class Offering(Model):
    """Asking the program on the operator's machine what the caller may call: who they are, as the socket the question came in on says, and their project's plan."""

    format: int = 1
    kind: Literal["offering"] = "offering"
    repository: str | None = None
    """The project the operator asks about, where it's theirs: the one whose
    repository their `lup` runs in. A container's project is its own,
    whatever this says."""


class EventSent(Model):
    """A part's own event, sent from its container for every part of its project hearing it in another: its class, by its name, and its facts (`lup.heeded`)."""

    format: int = 1
    kind: Literal["event-sent"] = "event-sent"
    event: str
    given: JsonValue


type Asking = Annotated[Call | Offering | EventSent, Field(discriminator="kind")]
"""What comes in on a socket of the program on the operator's machine: a call
through a door, a question of what the caller may call, or a part's own
event."""


class Offer(Model):
    """What the program on the operator's machine says a caller may call: who they are, from the socket they asked on, and the plan of their project, the machine's own parts' beside it."""

    format: int = 1
    kind: Literal["offer"] = "offer"
    by: Caller
    plan: Plan


class Answered(Model):
    """A call the method ran: what it answered, as JSON, and, for a command, the line said of what it did, which the command line prints."""

    format: int = 1
    kind: Literal["answered"] = "answered"
    output: JsonValue = None
    shown: Blocks | None = None
    """What the command line prints of a command's answer, a `Done`: its line,
    and those of the `Done`s it holds (`Done.shown`), made where the call is
    answered, which has the class; none for any other call."""


class Declined(Model):
    """A call refused, before the method ran or by it: what was sent, and why."""

    format: int = 1
    kind: Literal["refused"] = "refused"
    rejection: Rejection


type Reply = Annotated[Answered | Declined, Field(discriminator="kind")]
"""A call's answer, as it crosses: answered or refused."""


def replied(answered: Accepted | Refused) -> Reply:
    """Return a call's answer as it crosses: what the method answered, as JSON, or the refusal."""
    match answered:
        case Accepted(output=Done() as done):
            return Answered(output=done.model_dump(mode="json"), shown=done.shown())
        case Accepted(output=BaseModel() as model):
            return Answered(output=model.model_dump(mode="json"))
        case Accepted(output=str() as words):
            return Answered(output=words)
        case Accepted():
            return Answered()
        case Refused(rejection=rejection):
            return Declined(rejection=rejection)


class Planning(Model):
    """How a container's program is asked for a declaration's plan, which it prints and ends."""

    format: int = 1
    kind: Literal["plan"] = "plan"
    root: Path
    """The project's tree, at the commit planned, as mounted in the container."""
    declaration: Path
    """Its declaration, relative to the root."""
    layers: list[Path] = []
    """Its layers outside the tree, each over what's before it, as mounted in
    the container: the repository's own, where it's there, never the
    machine's (`lup.machine.projects`)."""


class Rendering(Model):
    """How a container's program is asked for what a session is told at its start, which it prints and ends: the declaration's guidance rendered for the session's agent."""

    format: int = 1
    kind: Literal["render"] = "render"
    root: Path
    """The project's tree, at the commit the session's guidance is of, as
    mounted in the container."""
    declaration: Path
    """Its declaration, relative to the root."""
    agent: Agent
    """The session's own agent, whom what's rendered is told to."""
    room: str = DEV
    """The project's room the session is in, whose modules' sections alone
    it's told: `dev` where a machine from before rooms asks."""


class Start(Model):
    """How a container's program is started: which project, which of its parts, and where it listens and calls out."""

    format: int = 1
    kind: Literal["start"] = "start"
    root: Path
    """The project's tree, at the commit the container runs, as mounted in it."""
    declaration: Path
    """Its declaration, relative to the root."""
    repository: str
    """The repository whose code it runs, as lup names it: who a service its
    code calls is called by, but in a session's room."""
    session: str | None = None
    """lup's id for the session whose room it runs in, where it's a room's:
    a service its parts' code calls is by that session's agent, the
    conversation whose call it's answering where it answers one; none in a
    container of the project's."""
    parts: list[str] | None = None
    """The parts it runs, each named `module.Part`; none for the project's own
    parts holding nothing, as the project's own container runs them."""
    listening: Path
    """The socket it answers calls on."""
    calling: Path
    """The program's socket, through which it calls a service of a part
    running elsewhere."""
    secrets: Path | None = None
    """The directory in memory holding each secret its parts hold, a file
    named for each, which the program reads and removes before any part
    starts; none where they hold none."""
    data: Path | None = None
    """The directory each part keeping data keeps it under, a directory named
    `module.Part` each; none where none keeps any."""
    runtime: Path | None = None
    """The directory in memory each part keeping what lasts while it runs
    keeps it under, a directory named `module.Part` each; none where none
    keeps any."""
    git: Path | None = None
    """The project's common git directory, as mounted in it, where its part
    holds it (`GitDirectory`); none otherwise."""
    ssh: SshAgent | None = None
    """The operator's SSH agent, its socket and their home as mounted in it,
    where its part holds it (`SshAgent`); none otherwise."""


class Host(Model):
    """How the machine's own parts are started, on the operator's machine, from the home repository's approved commit: its tree, its declaration, and where lup keeps its state."""

    format: int = 1
    kind: Literal["host"] = "host"
    root: Path
    """The home repository's tree, at the commit the operator approved."""
    declaration: Path
    """Its declaration, relative to the root."""
    repository: str
    """The home repository, as lup names it."""
    state: Path
    """Where the machine's parts keep their data, a directory each."""
    runtime: Path
    """Where the machine's parts keep what lasts while it runs, in memory:
    `$XDG_RUNTIME_DIR/lup`, a short path, since a socket's is limited to
    108 bytes."""


type Asked = Annotated[Planning | Rendering | Start | Host, Field(discriminator="kind")]
"""What the program is given to do: plan, render a session's guidance, start a
container's parts, or host the machine's."""


SAID = TypeAdapter[Said](Said)


def asks_hearing(text: bytes) -> bool:
    """Say whether the message `text` asks that what's said as it's answered be heard; not where it isn't a message at all, which its reply refuses.

    >>> asks_hearing(b'{"format": 1, "kind": "command", "hearing": true}'), asks_hearing(b"no")
    (True, False)
    """
    try:
        return Hearing.model_validate_json(text).hearing
    except ValidationError:
        return False


def said_in(line: bytes) -> Said | None:
    """Return what `line` says, where it's a `Said` crossing before a call's reply; none where it's anything else, the reply among it.

    Raise `FormatError` where it's a `Said` of another version of its shape,
    and pydantic's `ValidationError` where it says it's one and isn't.

    >>> said_in(b'{"format": 1, "kind": "said", "text": "building"}').text
    'building'
    """
    try:
        kind = Kind.model_validate_json(line).kind
    except ValidationError:
        return None
    return read(line, SAID) if kind == "said" else None


def read[M](text: bytes | str, kind: TypeAdapter[M], reads: int = 1) -> M:
    """Read a message of `kind` from `text`, its shape's version checked first: `read(line, TypeAdapter(Call))`.

    Raise `FormatError` where it's of another version than `reads`, saying
    which, and pydantic's `ValidationError` where it isn't a `kind` at all.
    """
    try:
        version = Versioned.model_validate_json(text).format
    except ValidationError as unread:
        message = (
            f"a message carries no version of its shape, so it isn't lup's: {unread}"
        )
        raise FormatError(message) from unread
    if version != reads:
        newer = "a newer lup wrote it" if version > reads else "an older lup wrote it"
        message = (
            f"a message is of version {version} of its shape, where this lup reads "
            f"{reads}: {newer}. Update lup to the same commit on both sides, with "
            "`lup update` on the operator's machine"
        )
        raise FormatError(message)
    return kind.validate_json(text)
