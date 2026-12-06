"""The machine's own parts, hosted: started on the operator's machine from the home repository's approved commit, with the sockets every call comes in on.

The parts decide (`lup.machine`): `Carrying` where each call goes and who it's
by, from the directory it came in on. This is the glue they can't be, since it
binds sockets: one in the operator's directory, which no container mounts, and
one in each container's directory as `Carrying` makes it, each a file, never an
abstract socket. A call is read, routed, and answered by the machine's own
parts or forwarded to the container whose part answers it, its `by` the one
`Carrying` vouched for (`lup/machine/README.md`, *Carrying*).
"""

import asyncio
import logging
import shutil
import signal
import sys
from datetime import timedelta
from pathlib import Path
from typing import override

from pydantic import BaseModel, JsonValue, TypeAdapter, ValidationError

from lup.core.declaration.errors import ProjectError
from lup.core.declaration.grammar import applied, set_fields
from lup.core.declaration.layout import MachineLayout
from lup.core.declaration.project import Project
from lup.core.doors.door import Accepted, Answer, Method, RefusedError
from lup.core.doors.events import Event, Heeded
from lup.core.doors.parties import Machine
from lup.core.doors.saying import hearing
from lup.core.doors.service import WITHIN, Carrier
from lup.core.environment.declaration import load, resolve
from lup.core.environment.running.container import (
    REPLIES,
    Calls,
    answered,
    asked,
    declined,
    listening,
)
from lup.core.environment.running.moving import Moving
from lup.core.environment.running.planning import plan_of
from lup.core.environment.settings import LupSettings
from lup.core.environment.shell.hosted import Served, started
from lup.core.errors import LupError
from lup.core.running.wire import (
    Answered,
    Asking,
    Declined,
    EventSent,
    FormatError,
    Host,
    Offer,
    Offering,
    ServiceCalled,
    read,
)
from lup.core.types import Model, MutableModel
from lup.machine.carrying import (
    Aiming,
    Arrival,
    Carrying,
    Delivered,
    Forwards,
    Listens,
    Route,
    Telling,
    Visiting,
)
from lup.machine.containers import Clearing, ContainerError, imported
from lup.machine.projects import Resumed, Resuming, Shared, Sharing
lazy from lup.core.doors.parts import Runs
lazy from lup.core.environment.doors import Running
lazy from lup.core.shell.looks import Looks

ASKED = TypeAdapter[Asking](Asking)

log = logging.getLogger(__name__)
"""What the machine says of what it couldn't do, in its log."""


async def carried(
    running: Running, directory: Path, text: bytes, looks: Looks
) -> bytes:
    """Answer one message come in on a socket in `directory`: a call, routed and answered here or forwarded to the container whose part answers it, a question of what the caller may call, or a part's own event, carried to the parts of its project hearing it; nothing sent makes this raise.

    A view the machine's own parts answer is drawn with `looks`, the kinds the
    home repository's modules declare, as a container draws its project's.
    """
    try:
        message = read(text, ASKED)
    except (FormatError, ValidationError) as wrong:
        return declined(str(wrong))
    match message:
        case Offering(repository=repository):
            visiting = Visiting(directory=directory, repository=repository)
            offering = await running.serve(
                "offered", visiting.model_dump(mode="json"), Machine()
            )
            if not isinstance(offering, Accepted):
                return declined(offering.rejection.reason)
            return Offer.model_validate(offering.output).model_dump_json().encode()
        case EventSent(event=event, given=given):
            telling = Telling(directory=directory, event=event, given=given)
            fired = await running.serve(
                "fired", telling.model_dump(mode="json"), Machine()
            )
            if not isinstance(fired, Accepted):
                return declined(fired.rejection.reason)
            heeded = Heeded.model_validate(fired.output)
            return REPLIES.dump_json(Answered(output=heeded.model_dump(mode="json")))
        case _:
            pass
    arrival = Arrival(directory=directory, call=message)
    routing = await running.serve("routed", arrival.model_dump(mode="json"), Machine())
    if not isinstance(routing, Accepted):
        return declined(routing.rejection.reason)
    route = Route.model_validate(routing.output)
    vouched = route.call.model_dump_json().encode()
    if route.to is None:
        return await answered(running, vouched, looks=looks)
    try:
        return await forwarded(route.to, vouched)
    finally:
        if route.container is not None:
            await delivering(running, route.container)


async def delivering(running: Running, container: str) -> None:
    """Say a call carried to `container` was answered, or cut, so a replaced container answering none is stopped; where saying it is refused, log why, the reply going on to its caller."""
    said = await running.serve(
        "delivered", Delivered(container=container).model_dump(mode="json"), Machine()
    )
    if not isinstance(said, Accepted):
        log.error("couldn't say a call to %s was delivered: %s", container, said)


async def forwarded(to: Path, vouched: bytes) -> bytes:
    """Carry `vouched` to the container answering on `to`, and return its answer, or a refusal saying why it gave none."""
    try:
        return await asked(to, vouched)
    except (OSError, ValueError) as lost:
        return declined(
            f"the container answering it doesn't answer ({lost}): it may still be "
            "starting, or have ended; `lup machine status` says which, and where "
            "what it printed is"
        )


class Forwarder(Model, Forwards):
    """What carries a message from the machine to a container's socket, a message past `limit` bytes refused."""

    limit: int

    @override
    async def forwarded(self, socket: Path, text: bytes) -> bytes:
        """Send `text` on `socket`, a container's, and return its answer."""
        return await asked(socket, text, limit=self.limit)


class Binder(MutableModel, Listens, arbitrary_types_allowed=True):
    """What listens on each directory's calling socket on the operator's machine, carrying what comes in as `Carrying` routes it."""

    running: Running
    looks: Looks
    """The kinds the home repository's modules declare, which the views of
    the machine's own parts are drawn with."""
    limit: int
    """The longest message read, in bytes."""
    servers: dict[Path, asyncio.Server] = {}
    """Each socket listened on, by its directory."""
    calls: Calls = Calls()
    """The calls being carried, on every socket, which a stop cuts with a
    refusal saying why once they've had `letting`."""
    letting: timedelta = timedelta(seconds=5)
    """How long a call being carried may go on as the machine stops, before
    it's cut."""

    @override
    async def listened(self, directory: Path) -> None:
        """Listen on `directory`'s calling socket from now on, where nothing does yet."""
        if directory in self.servers:
            return

        async def answer(text: bytes) -> bytes:
            return await carried(self.running, directory, text, self.looks)

        server = await listening(
            directory / "calling.sock", answer, limit=self.limit, calls=self.calls
        )
        self.servers = {**self.servers, directory: server}

    async def closed(self) -> None:
        """Stop listening on every socket, letting each call being carried finish for `letting`, then cutting each still held, its caller told why."""
        for each in self.servers.values():
            each.close()
        await self.calls.cut(self.letting)


class Inward(MutableModel, Carrier, arbitrary_types_allowed=True):
    """What carries a service's call the machine's own parts make to a part that doesn't run on the machine, as `Carrying` aims it: a part one for the whole machine, or one project's part, as `lup.within` names it; as the machine's, the one call that crosses saying so."""

    carrying: Carrying | None = None
    """What knows where each part runs: set once the machine's parts have
    started."""
    limit: int = 16 * 2**20
    """The longest answer read, in bytes."""

    @override
    async def heeded(self, event: Event) -> Heeded:
        """Tell nobody beyond the machine: an event the machine's own parts fire is heard by its own parts alone, which `Running` told already; saying nobody here heard it, a project's part hearing it, which isn't told, is unheard, and `Running` refuses it."""
        del event
        return Heeded(heard=[])

    @override
    async def carried(self, method: Method, value: BaseModel) -> Answer | JsonValue:
        """Send the call to the container of the part serving it, as the machine's, and return what it answered as JSON.

        Raise `RefusedError` where no container runs that part, as the call
        names it, or its container refuses or can't be reached.
        """
        name = method.taken.qualified
        if self.carrying is None:
            message = f"`{name}` isn't run on the machine, and nothing carries it yet"
            raise RefusedError(message, about=[name])
        try:
            aiming = Aiming(service=method.taken.name, project=WITHIN.get())
        except ValidationError as wrong:
            message = f"`{name}` names no project lup runs: {wrong}"
            raise RefusedError(message, about=[name]) from wrong
        aimed = await self.carrying.aimed(aiming, Machine())
        call = ServiceCalled(
            service=method.taken.name,
            given=value.model_dump(mode="json"),
            by=Machine(),
            hearing=hearing(),
        )
        try:
            text = await asked(
                aimed.to, call.model_dump_json().encode(), limit=self.limit
            )
            reply = read(text, REPLIES)
        except (OSError, ValueError, LupError, ValidationError) as lost:
            message = f"`{name}` couldn't be carried to its container: {lost}"
            raise RefusedError(message, about=[name]) from lost
        match reply:
            case Answered(output=output):
                return output
            case Declined(rejection=rejection):
                raise RefusedError(rejection.reason, about=[name])


def homed(host: Host) -> Project:
    """Return the home repository's declaration with the machine's layer over it, as the operator's own settings say it (`~/.config/lup/lup_project.local.py`): what `Private.values` among them, which no room mounts, sets for every project.

    The home repository's own local layer isn't read: the machine's layer is
    the operator's word on what the machine runs.
    """
    project = load(host.root / host.declaration)
    layer = MachineLayout(configuration=LupSettings().xdg_config_home).layer
    if not layer.is_file():
        return project
    layered = load(layer)
    return applied(layered, project, set_fields(layered))


async def hosted_parts(
    host: Host, runs: Runs | None, inward: Inward, *, contained: bool
) -> Running:
    """Start the home repository's parts holding the machine, as the machine's own, the machine's layer over its declaration (`homed`), their data under `host.state`, their programs run by `runs`, a service of a part one for the whole machine in a container of its own carried by `inward`.

    Where nothing runs in a container (`contained` false: podman isn't
    there), the parts one for the whole machine run here too: no project's
    code runs anywhere, and the inbox still answers.
    """
    resolved = resolve(homed(host))
    machine = [
        each.named()
        for each in resolved.doors.served
        if each.part.holds().machine or (each.part.holds().shared and not contained)
    ]
    return await resolved.doors.started(
        host.repository,
        {},
        only=machine,
        beyond=inward,
        data=host.state / "data",
        runtime=host.runtime,
        runs=runs,
        machine=True,
    )


async def hosted(host: Host, runs: Runs | None, *, limit: int = 16 * 2**20) -> None:
    """Host the machine's own parts, and carry every call coming in on a socket of theirs until stopped: the operator's, and each container's as `Carrying` makes its directory, a message past `limit` bytes refused.

    A part that doesn't run for an optional program it lacks, as the desktop's
    notices without `notify-send` (`Running.unrun`), is said once in its log
    as the parts start, with why, which the loader relays as it starts the
    machine. The dashboard is served beside the operator's socket, before it listens
    (`lup.core.environment.shell.hosted`). Each project the machine's parts ran
    before they last stopped is opened again, every container they left stopped first, since nothing routes
    calls to it any more. Stopped (`SIGTERM`, as `lup stop` sends it), it
    stops listening, cuts each call it's still carrying after a while with a
    refusal saying why (`Binder.closed`), and runs its parts' `Stopping`, which
    stop the projects' containers. Raise `ProjectError` where the home repository's
    declaration doesn't select `Hosting`, which carries calls, and
    `ContainerError` where podman can't stop those left.
    """
    inward = Inward(limit=limit)
    contained = shutil.which("podman") is not None
    Moving(state=host.state).moved()
    running = await hosted_parts(host, runs, inward, contained=contained)
    for unrun in running.unrun:
        log.warning("lup's %s doesn't run: %s", unrun.part, unrun.why)
    carrying = next(
        (each.made for each in running.made if isinstance(each.made, Carrying)), None
    )
    if carrying is None:
        await running.stopped()
        message = (
            f"{host.repository}'s declaration doesn't select `Hosting`, whose "
            "`Carrying` carries every call: the home repository's must"
        )
        raise ProjectError(message)
    inward.carrying = carrying
    resolved = resolve(homed(host))
    binder = Binder(running=running, looks=resolved.looks, limit=limit)
    carrying.listens = binder
    carrying.forwards = Forwarder(limit=limit)
    hosting = plan_of(resolved, [], host.root)
    unrun = [each.part for each in running.unrun]
    machine = [
        each
        for each in hosting.parts
        if (each.holds.machine or each.holds.shared) and each.named() not in unrun
    ]
    carrying.hosted = hosting.model_copy(update={"parts": machine})
    dashboard: Served | None = None
    try:
        dashboard = await started(
            host,
            running,
            carrying.operator() / "calling.sock",
            MachineLayout(configuration=LupSettings().xdg_config_home),
        )
        await binder.listened(carrying.operator())
        cleared = (
            await running.serve(
                "cleared", Clearing().model_dump(mode="json"), Machine()
            )
            if contained
            else None
        )
        if cleared is not None and not isinstance(cleared, Accepted):
            raise ContainerError(cleared.rejection.reason)
        sharing = Sharing(
            repository=host.repository,
            root=host.root,
            declaration=host.declaration,
            environment=Path(sys.prefix),
            paths=imported(),
            data=host.state / "data",
            plan=hosting,
        )
        shared = (
            await running.serve(
                "machinewide", sharing.model_dump(mode="json"), Machine()
            )
            if contained
            else None
        )
        if shared is not None and not isinstance(shared, Accepted):
            log.warning(
                "lup couldn't start the parts one for the whole machine: %s",
                shared.rejection.reason,
            )
        if isinstance(shared, Accepted):
            for part, why in Shared.model_validate(shared.output).failed.items():
                log.warning("lup's %s didn't come up: %s", part, why)
        resumed = await running.serve(
            "resumed", Resuming().model_dump(mode="json"), Machine()
        )
        if not isinstance(resumed, Accepted):
            raise ContainerError(resumed.rejection.reason)
        for repository, why in Resumed.model_validate(resumed.output).refused.items():
            log.warning("lup couldn't open %s again: %s", repository, why)
        stopping = asyncio.Event()
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stopping.set)
        await stopping.wait()
    finally:
        if dashboard is not None:
            await dashboard.stopped()
        await binder.closed()
        try:
            await running.stopped()
        except LupError as unstopped:
            log.warning(
                "lup's machine stopped, leaving something running: %s", unstopped
            )
