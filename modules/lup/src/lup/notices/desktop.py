"""The parts running the desktop's programs on the operator's machine: `Desktop`, raising a notice through `notify-send`, and `Clicks`, asking the notification server what a notice offers and opening the dashboard where one's clicked.

Each holds the programs it runs, each optional, so a machine lacking one runs
without that part, the machine saying once as it starts why (`Running.unrun`):
without `notify-send` there are no notices, and without `busctl` or `xdg-open`
a notice opens nothing as it's clicked. Both are the machine's own (`machine=True`),
since the desktop's session bus is reached from there alone, and their services
are the machine's alone (`by: Machine`), so nothing a container runs raises a
notice on the operator's desktop.
"""

from pydantic import ValidationError

import lup
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Machine
from lup.core.doors.parts import Declared, Part, Program, UnrunError
from lup.core.module import Core
from lup.core.shell.pages import Dashboarding
from lup.notices.said import Capabilities, Nothing, Offered, Raised, Raising
lazy from lup.notices.module import Notices


class Desktop(Part, machine=True, shared=True):
    """The machine's part raising a notice on the operator's desktop, through `notify-send`, and hearing it clicked."""

    module: Notices
    notify_send: Program = Program(
        name="notify-send",
        optional=True,
        why="raises a notice on your desktop when something comes to wait on you",
        install="your system's libnotify (`libnotify` on Arch, `libnotify-bin` on Debian)",
    )
    application: str = "lup"
    """The application the desktop says a notice is from."""

    @lup.service
    async def notifying(self, nothing: Nothing, by: Machine) -> Nothing:
        """Answer, saying a notice can be raised here: a call is refused, as to a part not running, where `notify-send` isn't there."""
        del by
        return nothing

    @lup.service
    async def notified(self, raising: Raising, by: Machine) -> Raised:
        """Raise a notice on the operator's desktop, saying `raising`'s summary over its body, and say what came of it; where it opens the dashboard as it's clicked, answer once it's clicked, closed, or held past `Notices.clickable`, unclicked.

        Its words follow `--`, so a line an agent wrote that starts as an
        option would (`-u critical`) is said, never read as one: libnotify
        0.8.9's `notify-send -- --help x` took `--help` as the summary
        (2026-12-03), and says why it failed on its standard error. A click is
        the `default` action, which the freedesktop specification has a server
        invoke as the notice is clicked; `notify-send` waits for an action
        once it offers one, and prints the name of the one invoked (libnotify
        0.8.9's `--help`, 2026-12-03), so a notice offering a click holds it
        until then.
        """
        del by
        offering = ["--action=default=Open the dashboard"] if raising.opens else []
        try:
            finished = await self.notify_send.ran(
                f"--app-name={self.application}",
                *offering,
                "--",
                raising.summary,
                raising.body,
                within=self.module.clickable if raising.opens else None,
            )
        except UnrunError as unrun:
            if raising.opens:
                return Raised()
            return Raised(failed=str(unrun))
        if finished.status != 0:
            said = finished.said() or f"it ended with status {finished.status}"
            return Raised(failed=f"`notify-send` failed: {said}")
        clicked = raising.opens and finished.text().strip() == "default"
        return Raised(clicked=clicked)


DESTINATION = "org.freedesktop.Notifications"
"""The notification server's name on the session bus, as the freedesktop
specification names it."""

OBJECT = "/org/freedesktop/Notifications"
"""The notification server's object, as the specification names it."""


class Clicks(Part, machine=True, shared=True):
    """The machine's part saying what the desktop's notification server offers a notice, and opening the dashboard where one's clicked."""

    declared: Declared
    """The home repository's modules: the core's says whether the machine
    serves the dashboard, and on which port."""
    busctl: Program = Program(
        name="busctl",
        optional=True,
        why="asks your desktop's notification server whether a notice can be clicked",
        install="systemd",
    )
    xdg_open: Program = Program(
        name="xdg-open",
        optional=True,
        why="opens the dashboard in your browser as you click a notice",
        install="xdg-utils",
    )

    @lup.service
    async def clicking(self, nothing: Nothing, by: Machine) -> Nothing:
        """Answer, saying a click on a notice can open the dashboard here: a call is refused, as to a part not running, where `busctl` or `xdg-open` isn't there."""
        del by
        return nothing

    @lup.service
    async def clickable(self, nothing: Nothing, by: Machine) -> Offered:
        """Say what the desktop's notification server offers a notice: a click, where the machine serves the dashboard too, and markup in its body.

        Asked with `busctl`, whose `--json=short` prints the server's
        capabilities as one array of strings (systemd 262, 2026-12-03):
        notify-osd 1.0, the operator's desktop's server then, listed no
        `actions` among them, so no notice offers a click there. Where it
        can't be asked, no click is offered and markup is taken (`Offered`).
        """
        del nothing, by
        finished = await self.busctl.ran(
            "--user",
            "--json=short",
            "call",
            DESTINATION,
            OBJECT,
            DESTINATION,
            "GetCapabilities",
        )
        if finished.status != 0:
            return Offered()
        try:
            told = Capabilities.model_validate_json(finished.output)
        except ValidationError:
            return Offered()
        capabilities = [each for listed in told.data for each in listed]
        return Offered(
            actions="actions" in capabilities and self.served() is not None,
            markup="body-markup" in capabilities,
        )

    @lup.service
    async def dashboard_opened(self, nothing: Nothing, by: Machine) -> Nothing:
        """Open the dashboard in the operator's browser, at its address on localhost, where the machine serves it (`lup.core.environment.shell.hosted`).

        Its address is opened without its token, which the browser keeps for
        it once it's opened the dashboard (`lup/core/shell/README.md`, *The
        server*), so the token is never on a command line. Raise
        `RefusedError` where the machine serves no dashboard, or `xdg-open`
        fails.
        """
        del by
        served = self.served()
        if served is None:
            message = "the machine serves no dashboard (`Core.dashboard`)"
            raise RefusedError(message, about=["dashboard"])
        finished = await self.xdg_open.ran(f"http://127.0.0.1:{served.port}/")
        if finished.status != 0:
            message = f"`xdg-open` couldn't open the dashboard: {finished.said()}"
            raise RefusedError(message, about=["xdg-open"])
        return nothing

    def served(self) -> Dashboarding | None:
        """Return where the machine serves the dashboard, as the core says it; none where it serves none."""
        cores = [each for each in self.declared.modules if isinstance(each, Core)]
        return next((each.dashboard for each in cores if each.dashboard.serve), None)
