"""The program a container runs: a project's parts started, calls through their doors answered on a socket, and a call to a part running elsewhere carried out through the program on the operator's machine.

Each connection is one call: a JSON message, answered with one, every message
carrying the version of its shape, read first (`lup.core.running.wire`), and
before the answer, where the call asks to be heard, what's said as it's
answered (`lup.saying`), a line each. Who calls is the program's word, from
the socket the call came in on, never the caller's.
A service the parts' code calls is answered here where its part runs here, and
otherwise sent to the program, which carries it to the part's container
(`lup/core/running/README.md`, *A container*).
"""

import asyncio
import signal
from contextvars import ContextVar
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, override
lazy from collections.abc import Awaitable, Callable, Coroutine

from pydantic import BaseModel, JsonValue, SkipValidation, TypeAdapter, ValidationError

from lup.core.declaration.errors import ProjectError
from lup.core.doors.door import Answer, Method, Refused, RefusedError, Rejection
from lup.core.doors.events import Event, Heeded
from lup.core.doors.on import OnDoor
from lup.core.doors.parties import Codebase
from lup.core.doors.saying import Hears, Said, heard_by, hearing, saying
from lup.core.doors.service import Carrier
from lup.core.environment.declaration import Resolved, load, resolve
from lup.core.environment.running.programs import Local
from lup.core.environment.shell.viewing import viewed
from lup.core.errors import LupError
from lup.core.running.wire import (
    Answered,
    Caller,
    CommandCalled,
    Crossed,
    Declined,
    EventCalled,
    EventSent,
    FormatError,
    Reply,
    ServiceCalled,
    Start,
    ToolCalled,
    ViewCalled,
    asks_hearing,
    read,
    replied,
    said_in,
)
from lup.core.shell.blocks import BlockError
from lup.core.types import Model, MutableModel

if TYPE_CHECKING:
    from lup.core.environment.doors import Running
    from lup.core.shell.looks import Looks

CALLS = TypeAdapter[Crossed](Crossed)
REPLIES = TypeAdapter[Reply](Reply)

CONVERSATION = ContextVar[str | None]("conversation", default=None)
"""The conversation of the session's agent a call answered here was made by,
where the machine carried one into a session's room: a service the room's code
calls while answering it says so, and the machine vouches for that agent of
the room's own session."""


async def heeded(
    running: Running, named: str, given: JsonValue, by: Caller | None
) -> bytes:
    """Run the methods made here run at the event of the class named `named`, `given` as its facts, and answer what they answered (`Heeded`): for one a part fired, the parts that heard it, and those that would hear it here and didn't (`Running.heard`). Refused where no part of the project hears an event of that name, `given` isn't one, or a project's code fired one only lup tells (`Event.fired`)."""
    kinds = [
        entry.method.door.event
        for entry in running.doors.entries()
        if isinstance(entry.method.door, OnDoor)
        and entry.method.door.event.__name__ == named
    ]
    if not kinds:
        return declined(f"no part of this project hears an event named `{named}`")
    if isinstance(by, Codebase) and not kinds[0].fired:
        return declined(
            f"`{named}` is an event only lup tells: a part's code doesn't fire it"
        )
    try:
        event = kinds[0].model_validate(given)
    except ValidationError as wrong:
        return declined(f"what crossed isn't a `{named}`: {wrong}")
    heard = await running.heard(event)
    return REPLIES.dump_json(Answered(output=heard.model_dump(mode="json")))


async def answered(
    running: Running, text: bytes, *, looks: Looks | None = None
) -> bytes:
    """Answer one message that crossed to a container running `running`: the call it carries, through its door, or why it's refused.

    A message of another version of its shape, or none, is refused in words,
    as is a call no one vouched for, which carries no `by`: only the program on
    the operator's machine sends one here. A view is answered where `looks`,
    the kinds its project declares, is given, and refused where what it
    answers names a kind nobody declares, the view's fault said to whoever read
    it. Nothing sent makes this raise.
    """
    try:
        call = read(text, CALLS)
    except FormatError as other:
        return declined(str(other))
    except ValidationError as wrong:
        return declined(f"a message that crossed isn't a call through a door: {wrong}")
    if call.by is None:
        return declined(
            "a call reaches a part only as the program on the operator's machine "
            "vouched for it, saying who it's by: this one says no one"
        )
    speaking = CONVERSATION.set(call.conversation)
    try:
        return await dispatched(running, call, call.by, looks)
    finally:
        CONVERSATION.reset(speaking)


async def dispatched(
    running: Running, call: Crossed, by: Caller, looks: Looks | None
) -> bytes:
    """Answer `call`, which the machine vouched is by `by`, through its door on `running`, or say why it's refused."""
    match call:
        case EventCalled(event=named, given=given):
            return await heeded(running, named, given, by)
        case ToolCalled(tool=tool, given=given):
            outcome = await running.call(tool, given, by)
        case ServiceCalled(service=service, given=given):
            outcome = await running.serve(service, given, by)
        case CommandCalled(module=module, command=command, given=given):
            outcome = await running.run(module, command, given, by)
        case ViewCalled(module=module, view=view, given=given) if looks is not None:
            try:
                outcome = await viewed(running, looks, module, view, given, by)
            except BlockError as drawn:
                reason = f"the view `{view}` of `{module}` can't be drawn: {drawn}"
                outcome = Refused(rejection=Rejection(submitted=given, reason=reason))
        case ViewCalled():
            return declined("a view isn't answered where nothing declares its kinds")
    return REPLIES.dump_json(replied(outcome))


def declined(reason: str) -> bytes:
    """Return a refusal of a message as it crosses, saying why."""
    reply: Reply = Declined(rejection=Rejection(submitted=None, reason=reason))
    return REPLIES.dump_json(reply)


class Frames(MutableModel, Hears, arbitrary_types_allowed=True):
    """The connection a call came in on, as what's said while it's answered crosses back on it: each `Said` a line, before the reply, until the reply's written or the caller hangs up."""

    writer: SkipValidation[asyncio.StreamWriter]
    open: bool = True
    """Whether what's said is still written: not once the reply is, nor once
    the caller has hung up, the work going on, said to nobody."""

    @override
    async def heard(self, said: Said) -> None:
        """Write `said` on the connection, a line, where it's open; where the caller has hung up, close it to what's said from then on."""
        if not self.open:
            return
        try:
            self.writer.write(said.model_dump_json().encode() + b"\n")
            await self.writer.drain()
        except ConnectionError:
            self.open = False


async def answering(
    text: bytes, answer: Callable[[bytes], Awaitable[bytes]], hears: Hears
) -> bytes:
    """Answer the message `text` with `answer`, what's said meanwhile heard by `hears` where the message asks to be heard (`asks_hearing`), and by nobody where it doesn't."""
    with heard_by(hears if asks_hearing(text) else None):
        return await answer(text)


async def hung_up(reader: asyncio.StreamReader) -> None:
    """Return once the caller on `reader` has hung up, its end of the connection closed or reset: a call is one message, so whatever it sends after it is read and set aside meanwhile.

    A caller keeps its end open until it's read the reply, as `asked` does:
    closing it, even for writing alone, is hanging up.
    """
    try:
        while await reader.read(2**16):
            continue
    except ConnectionError:
        return


async def heard_out(
    answer: Coroutine[None, None, bytes], reader: asyncio.StreamReader
) -> bytes | None:
    """Return what `answer` answers, or none where the caller on `reader` hangs up first: `answer` is cut then, at once, so what it holds is let go as its caller goes, rather than held until it would have answered, a week at most for a wait on the operator.

    A caller hangs up as the session making the call stops, or a hop
    carrying it is cut, which closes its own connection onward (`asked`), so
    a hang-up reaches the last hop. Cut itself, as a stop cuts what it's
    answering (`Calls.cut`), it cuts `answer` and waits for it to end before
    it's cut in turn.
    """
    reply = asyncio.ensure_future(answer)
    gone = asyncio.ensure_future(hung_up(reader))
    try:
        await asyncio.wait([reply, gone], return_when=asyncio.FIRST_COMPLETED)
    finally:
        gone.cancel()
        reply.cancel()
        await asyncio.wait([reply, gone])
    return None if reply.cancelled() else reply.result()


async def call_on(
    reader: asyncio.StreamReader,
    answer: Callable[[bytes], Awaitable[bytes]],
    hears: Hears,
    *,
    limit: int,
) -> bytes | None:
    """Read the one message a caller sends on `reader` and return what `answer` answers it, what's said meanwhile heard by `hears` where it asks to be heard: a message past `limit` bytes refused rather than read; none where the caller hangs up before it's answered, what answers it cut then (`heard_out`)."""
    try:
        text = await reader.readline()
    except ValueError:
        return declined(f"a message past {limit} bytes isn't read")
    except ConnectionError:
        return None
    return await heard_out(answering(text, answer, hears), reader)


async def written(writer: asyncio.StreamWriter, reply: bytes) -> None:
    """Write `reply` on the connection, a line: where its caller hangs up as it's written, it reaches nobody, and nothing's left to do."""
    try:
        writer.write(reply + b"\n")
        await writer.drain()
    except ConnectionError:
        return


CUT = (
    "what answers it stopped before it could answer, as a container does as its "
    "project opens again at a newer commit, or as lup's machine stops: what it did "
    "before stands, so call it again only where that's what's needed"
)
"""Why a call held as what answers it stops is refused: said to whoever made
it, rather than leaving them an empty answer."""


class Calls(MutableModel, arbitrary_types_allowed=True):
    """The calls a socket is answering, each its connection's task, kept while it's answered, so a stop lets them finish a while and cuts the rest with a refusal saying why (`CUT`).

    A call held however long, as a wait on the operator is, carried through a
    hop as the machine carries one to a container, comes back refused in words
    where what answers it is stopped, never as an empty answer:

    >>> import tempfile
    >>> async def held() -> bool:
    ...     with tempfile.TemporaryDirectory() as scratch:
    ...         inner, outer = Path(scratch) / "in.sock", Path(scratch) / "out.sock"
    ...         calls, began = Calls(), asyncio.Event()
    ...         async def waits(text: bytes) -> bytes:
    ...             began.set()
    ...             await asyncio.Event().wait()
    ...             return text
    ...         async def carries(text: bytes) -> bytes:
    ...             return await asked(inner, text)
    ...         answering = await listening(inner, waits, limit=2**16, calls=calls)
    ...         carrying = await listening(outer, carries, limit=2**16)
    ...         call = asyncio.ensure_future(asked(outer, b"{}"))
    ...         await began.wait()
    ...         answering.close()
    ...         await calls.cut(timedelta())
    ...         reply = read(await call, REPLIES)
    ...         carrying.close()
    ...         return isinstance(reply, Declined) and reply.rejection.reason == CUT
    >>> asyncio.run(held())
    True
    """

    answering: list[SkipValidation[asyncio.Task[None]]] = []

    def began(self, task: asyncio.Task[None]) -> None:
        """Keep `task` as answering a call."""
        self.answering = [*self.answering, task]

    def ended(self, task: asyncio.Task[None]) -> None:
        """Forget `task`, its call answered or cut."""
        self.answering = [each for each in self.answering if each is not task]

    async def cut(self, within: timedelta) -> None:
        """Let each call being answered finish, for `within` at most, then cut each still held, its caller told why (`CUT`), and wait for them to end."""
        held = list(self.answering)
        if not held:
            return
        _, left = await asyncio.wait(held, timeout=within.total_seconds())
        for each in left:
            each.cancel()
        await asyncio.gather(*left, return_exceptions=True)


async def listening(
    socket: Path,
    answer: Callable[[bytes], Awaitable[bytes]],
    *,
    limit: int,
    calls: Calls | None = None,
) -> asyncio.Server:
    """Answer each connection on `socket`, a file, a stale one replaced: one message each way, what's said as it's answered before the reply where it asks to be heard, a message past `limit` bytes refused rather than read.

    Each call being answered is kept in `calls`, where given, for a stop to
    cut (`Calls.cut`): one cut is answered with a refusal saying why, never
    with nothing. One whose caller hangs up first is cut at once, and
    answered to nobody (`call_on`).

    >>> import tempfile
    >>> async def hanging_up() -> bool:
    ...     with tempfile.TemporaryDirectory() as scratch:
    ...         inner, outer = Path(scratch) / "in.sock", Path(scratch) / "out.sock"
    ...         began, let_go = asyncio.Event(), asyncio.Event()
    ...         async def holds(text: bytes) -> bytes:
    ...             began.set()
    ...             try:
    ...                 await asyncio.Event().wait()
    ...             finally:
    ...                 let_go.set()
    ...             return text
    ...         async def carries(text: bytes) -> bytes:
    ...             return await asked(inner, text)
    ...         answering = await listening(inner, holds, limit=2**16)
    ...         carrying = await listening(outer, carries, limit=2**16)
    ...         call = asyncio.ensure_future(asked(outer, b"{}"))
    ...         await began.wait()
    ...         call.cancel()
    ...         async with asyncio.timeout(10):
    ...             await let_go.wait()
    ...         answering.close()
    ...         carrying.close()
    ...         return let_go.is_set()
    >>> asyncio.run(hanging_up())
    True
    """

    async def connected(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        frames = Frames(writer=writer)
        task = asyncio.current_task()
        if calls is not None and task is not None:
            calls.began(task)
        try:
            try:
                reply = await call_on(reader, answer, frames, limit=limit)
            except asyncio.CancelledError:
                frames.open = False
                await written(writer, declined(CUT))
                raise
            frames.open = False
            if reply is not None:
                await written(writer, reply)
        finally:
            if calls is not None and task is not None:
                calls.ended(task)
            writer.close()

    await asyncio.to_thread(socket.unlink, missing_ok=True)
    return await asyncio.start_unix_server(connected, path=socket, limit=limit)


async def asked(socket: Path, text: bytes, *, limit: int = 16 * 2**20) -> bytes:
    """Send one message on `socket` and return the answer it gets: one connection, one message each way, an answer past `limit` bytes raising `ValueError`.

    What's said as it's answered, crossing first where it asked to be heard,
    is said here in turn (`lup.saying`), to whoever hears this, so it reaches
    whoever made the call that crossed. Raise `FormatError` where what's said
    is of another version of its shape, and `ConnectionError` where the
    connection ends before an answer: what answers there stopped without
    replying, which no hop passes on as an empty answer.

    >>> import tempfile
    >>> async def dropped() -> str:
    ...     with tempfile.TemporaryDirectory() as scratch:
    ...         socket = Path(scratch) / "dropped.sock"
    ...         async def drop(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    ...             await reader.readline()
    ...             writer.close()
    ...         server = await asyncio.start_unix_server(drop, path=socket)
    ...         try:
    ...             await asked(socket, b"{}")
    ...         except ConnectionError:
    ...             return "refused"
    ...         finally:
    ...             server.close()
    ...         return "answered"
    >>> asyncio.run(dropped())
    'refused'
    """
    reader, writer = await asyncio.open_unix_connection(socket, limit=limit)
    try:
        writer.write(text + b"\n")
        await writer.drain()
        while True:
            line = await reader.readline()
            if not line:
                message = (
                    f"{socket} closed the connection without answering: what "
                    "answers there stopped before it replied"
                )
                raise ConnectionError(message)
            said = said_in(line)
            if said is None:
                return line
            await saying(said.text, relayed=said.relayed)
    finally:
        writer.close()
        await writer.wait_closed()


class Outward(Model, Carrier):
    """What carries a service's call from a container to a part running elsewhere: the program on the operator's machine, through its socket."""

    calling: Path
    """The program's socket, which this container calls out through: the
    program says who the call is by, from the socket, so it's sent without."""

    @override
    async def heeded(self, event: Event) -> Heeded:
        """Send `event` to the program, which tells it to the parts of the project hearing it in its other containers, and return what they answered.

        Raise `RefusedError` where it's refused there, or can't be sent.
        """
        kind = type(event).__name__
        sent = EventSent(event=kind, given=event.model_dump(mode="json"))
        try:
            text = await asked(self.calling, sent.model_dump_json().encode())
            reply = read(text, REPLIES)
            match reply:
                case Answered(output=output):
                    return Heeded.model_validate(output)
                case Declined(rejection=rejection):
                    raise RefusedError(rejection.reason, about=[kind])
        except (OSError, ValueError, LupError, ValidationError) as lost:
            message = f"`{kind}` couldn't be told to the parts hearing it: {lost}"
            raise RefusedError(message, about=[kind]) from lost

    @override
    async def carried(self, method: Method, value: BaseModel) -> Answer | JsonValue:
        """Send the call to the program, which carries it to the part serving it, and return what it answered as JSON: from a session's room, saying which of its conversations it's made for, where the call being answered named one.

        Raise `RefusedError` where it's refused there, or can't be sent.
        """
        call = ServiceCalled(
            service=method.taken.name,
            given=value.model_dump(mode="json"),
            conversation=CONVERSATION.get(),
            hearing=hearing(),
        )
        name = method.taken.qualified
        try:
            text = await asked(self.calling, call.model_dump_json().encode())
            reply = read(text, REPLIES)
        except (OSError, ValueError, LupError, ValidationError) as lost:
            message = f"`{name}` couldn't be carried to where its part runs: {lost}"
            raise RefusedError(message, about=[name]) from lost
        match reply:
            case Answered(output=output):
                return output
            case Declined(rejection=rejection):
                raise RefusedError(rejection.reason, about=[name])


def secrets_in(directory: Path | None) -> dict[str, str]:
    """Return each secret a file in `directory` holds, by the file's name, each file removed once read, and the directory with them, so a secret is handed over once; none where there's no directory."""
    if directory is None:
        return {}
    files = [each for each in directory.iterdir() if each.is_file()]
    secrets = {each.name: each.read_text() for each in files}
    for each in files:
        each.unlink()
    directory.rmdir()
    return secrets


async def started(start: Start, resolved: Resolved) -> Running:
    """Start the parts `start` names of the project `resolved` from its declaration, a call to a service of another part carried out through the program.

    Raise `ProjectError` where a part named isn't the project's, or holds a
    secret not given.
    """
    named = [each.named() for each in resolved.doors.served]
    wanted = (
        start.parts
        if start.parts is not None
        else [
            each.named()
            for each in resolved.doors.served
            if not each.part.holds().anything() and not each.part.holds().room
        ]
    )
    missing = [each for each in wanted if each not in named]
    if missing:
        message = (
            f"the project has no part {', '.join(f'`{each}`' for each in missing)}"
        )
        raise ProjectError(message, about=missing)
    return await resolved.doors.started(
        start.repository,
        secrets_in(start.secrets),
        only=wanted,
        beyond=Outward(calling=start.calling),
        data=start.data,
        runtime=start.runtime,
        runs=Local(),
        room=start.session,
        git=start.git,
        ssh=start.ssh,
    )


async def served(
    start: Start,
    *,
    limit: int = 16 * 2**20,
    letting: timedelta = timedelta(seconds=5),
) -> None:
    """Load the project's declaration from its tree, start the parts `start` names, and answer each call that comes in on its socket until the container is stopped, a message past `limit` bytes refused.

    Stopped (podman sends `SIGTERM`), it takes no new call, lets each it's
    answering finish for `letting`, then cuts each still held, its caller
    told why rather than left with nothing (`Calls.cut`), then runs the parts'
    `Stopping` before it ends. The machine starts a project's next containers
    and routes calls to them before stopping these, each only once it answers
    no call (`Projects.retire`), so a restart cuts no call, however long it's
    held: what's cut is a call still held as the machine itself stops, or past
    a week. `letting` is under the ten seconds podman gives it before it kills
    it (`Containers.stopped`), so the refusal is written first.
    """
    resolved = resolve(load(start.root / start.declaration))
    running = await started(start, resolved)

    async def answer(text: bytes) -> bytes:
        return await answered(running, text, looks=resolved.looks)

    calls = Calls()
    server = await listening(start.listening, answer, limit=limit, calls=calls)
    stopping = asyncio.Event()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stopping.set)
    try:
        await stopping.wait()
        server.close()
        await calls.cut(letting)
        await server.wait_closed()
    finally:
        await running.stopped()
