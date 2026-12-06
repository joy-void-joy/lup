"""`Lifecycle`: the core's commands starting, stopping and restarting lup's machine, and its view of what runs.

They act on the operator's machine itself: what starts the machine can't run
on it, and nothing answers through it while it's stopped. So `lup` answers them
in the process they're typed in, by lup's own program (the loader), before any
declaration is read, as it answers `lup init` and `lup new`
(`lup.core.environment.lifecycle`). They're declared here, the core's, so the
command line offers them, lists them and prints their answers as it does every
command's; a call reaching this part, anywhere else, is refused, saying where
they're answered.
"""

from typing import ClassVar, NoReturn

import lup
from lup.core.doors.done import Done
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Operator
from lup.core.doors.parts import Part
from lup.core.shell.blocks import Blocks
from lup.core.types import Model


class Nothing(Model):
    """Nothing: what starting, stopping, restarting and reading lup's machine take."""


class MachineStarted(Done):
    """lup's machine started, and answering."""

    line: ClassVar[str] = "lup's machine is up, at {at}, in {took}"
    at: str
    """The commit it runs, or `the installed lup`."""
    took: str
    """How long it took to answer, as said: `41 s`."""


class MachineRunning(Done):
    """lup's machine was running already: nothing was started."""

    line: ClassVar[str] = "lup's machine is running already, at {at}"
    at: str


class MachineStopped(Done):
    """lup's machine stopped, and every container it ran with it."""

    line: ClassVar[str] = "stopped lup's machine, at {at}"
    at: str


class MachineDown(Done):
    """lup's machine wasn't running: nothing was stopped."""

    line: ClassVar[str] = "lup's machine wasn't running"


def elsewhere(command: str) -> NoReturn:
    """Refuse `command` reaching this part: it's `lup`'s own, answered where it's typed."""
    message = (
        f"`lup {command}` acts on lup's machine itself, so `lup` answers it where "
        "it's typed, on the operator's machine"
    )
    raise RefusedError(message, about=[command])


class Lifecycle(Part, project=True):
    """lup's machine started, stopped, restarted and read, by `lup` where it's typed."""

    @lup.command
    async def start(
        self, nothing: Nothing, by: Operator
    ) -> MachineStarted | MachineRunning:
        """Start lup's machine, at the commit you approved.

        It says each step as it goes, the machine's own log relayed under it,
        and answers once the machine does; where it's running already, it says
        so and starts nothing.
        """
        del nothing, by
        elsewhere("start")

    @lup.command(verb="stop", says="stop lup's machine", alone=True)
    async def stop(
        self, nothing: Nothing, by: Operator
    ) -> MachineStopped | MachineDown:
        """Stop lup's machine, and every container it runs.

        `lup stop` with nothing cited: it asks the machine to end, and waits
        until it has, its parts stopping each project's containers. Where the
        machine answers but no process of it is recorded, it refuses rather
        than guess which to stop.
        """
        del nothing, by
        elsewhere("stop")

    @lup.command
    async def restart(
        self, nothing: Nothing, by: Operator
    ) -> MachineStarted | MachineRunning:
        """Stop lup's machine, then start it again.

        As `lup stop` then `lup start`, at the commit you approved last.
        """
        del nothing, by
        elsewhere("restart")

    @lup.view
    async def status(self, nothing: Nothing, by: Operator) -> Blocks:
        """Show what lup's machine runs, a line each.

        Whether it's running, the commit it runs and since when; then each
        project and container, as the machine says them.
        """
        del nothing, by
        elsewhere("status")
