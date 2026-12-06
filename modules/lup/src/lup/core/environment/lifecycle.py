"""lup's machine's lifecycle, its environment side: `lup start`, `lup stop`, `lup restart` and `lup status` answered where they're typed, through the loader.

`Lifecycling` answers them in this process, as `InProcess` answers a command,
over lup's default modules and the machine's, so the command line lists and
draws them as it does every module's: starting, stopping and reading the
machine can't wait on the machine. Each step is said as it goes (`Saying`);
what the machine says of what it runs comes from its own `status` view, through
its socket, where it's running.
"""

import asyncio
from typing import TYPE_CHECKING

from lup.core.doors.door import Rejection, served
from lup.core.environment.command_line import InProcess
from lup.core.environment.running.calling import Calling
from lup.core.environment.running.loader import Loader, LoaderError
from lup.core.lifecycle.part import (
    Lifecycle,
    MachineDown,
    MachineRunning,
    MachineStarted,
    MachineStopped,
)
from lup.core.running.plan import CORE
from lup.core.running.wire import (
    Answered,
    Call,
    CommandCalled,
    Declined,
    Reply,
    ViewCalled,
)
from lup.core.shell.blocks import Blocks, Line, Span, When
from lup.machine.module import Hosting

if TYPE_CHECKING:
    from lup.core.doors.done import Done
    from lup.core.environment.running.loader import Came


def said(done: Done) -> Answered:
    """Return what a command answered as it crosses: its data, and the line said of it."""
    return Answered(output=done.model_dump(mode="json"), shown=done.shown())


def took(seconds: float) -> str:
    """Say how long something took, to the second.

    >>> took(41.3), took(125.0)
    ('41 s', '2 min 5 s')
    """
    whole = round(seconds)
    minutes, rest = divmod(whole, 60)
    return f"{minutes} min {rest} s" if minutes else f"{rest} s"


def machine_line(came: Came | None) -> Line:
    """Return the status view's line for the machine: running, at what and since when, or not running."""
    if came is None:
        return Line(
            id="machine",
            spans=[
                Span(text="lup's machine", tone="strong"),
                Span(text="not running", tone="muted", apart=True),
            ],
        )
    return Line(
        id="machine",
        spans=[
            Span(text="lup's machine", tone="strong"),
            Span(text="running", apart=True),
            Span(text=f"at {came.at()}", apart=True),
            *(
                []
                if came.since is None
                else [
                    Span.at(
                        When(at=came.since, says="moment", before="since "),
                        apart=True,
                    )
                ]
            ),
            Span(text=f"pid {came.pid}", apart=True),
        ],
    )


class Lifecycling(InProcess):
    """`lup start`, `lup stop`, `lup restart` and `lup status` answered in this process, through the loader; any other call as `InProcess` answers it."""

    loader: Loader

    async def answered(self, call: Call) -> Reply:
        """Answer `call` through the loader where it's one of the lifecycle's, else as `InProcess` does; refused, saying why, where the loader can't."""
        try:
            match call:
                case CommandCalled(module=module, command=command) if (
                    module == CORE and command in served(Lifecycle)
                ):
                    return said(await self.commanded(command))
                case ViewCalled(module=module, view="status") if module == CORE:
                    return Answered(
                        output=(await self.status()).model_dump(mode="json")
                    )
                case _:
                    return await super().answered(call)
        except LoaderError as unable:
            return Declined(
                rejection=Rejection(submitted=call.given, reason=str(unable))
            )
        finally:
            self.loader.saying.finished()

    async def commanded(self, command: str) -> Done:
        """Run the lifecycle's command named `command` through the loader, and say what it did.

        Raise `LoaderError` where the machine can't be started or stopped.
        """
        match command:
            case "stop":
                stopped = await self.loader.stopped()
                return (
                    MachineDown()
                    if stopped is None
                    else MachineStopped(at=stopped.at())
                )
            case "restart":
                await self.loader.stopped()
                return await self.started()
            case _:
                return await self.started()

    async def started(self) -> MachineStarted | MachineRunning:
        """Start the machine where it isn't running, and say so; where it is, say that.

        Raise `LoaderError` where it doesn't come up.
        """
        came = await self.loader.running()
        if came is not None:
            return MachineRunning(at=came.at())
        loop = asyncio.get_running_loop()
        began = loop.time()
        await self.loader.ensured()
        up = await self.loader.running()
        if up is None:
            message = "lup's machine came up, then stopped answering"
            raise LoaderError(message)
        return MachineStarted(at=up.at(), took=took(loop.time() - began))

    async def status(self) -> Blocks:
        """Return what the machine runs: its own line, then what its `status` view says, where it's running."""
        came = await self.loader.running()
        line = machine_line(came)
        if came is None:
            return Blocks.of(line)
        reply = await Calling(socket=self.loader.places.socket()).answered(
            ViewCalled(module=Hosting.name, view="status", given={})
        )
        match reply:
            case Answered(output=output):
                return Blocks.of(line, *Blocks.model_validate(output).blocks)
            case Declined(rejection=rejection):
                why = Line(
                    id="machine-status",
                    spans=[
                        Span(
                            text=f"  it didn't say what it runs: {rejection.reason}",
                            tone="muted",
                        )
                    ],
                )
                return Blocks.of(line, why)
