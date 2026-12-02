"""The dashboard as the machine serves it, beside the machine's socket, from the commit the operator approved.

`hosted()` starts it once its parts run, before the operator's socket listens,
so `lup` alone, once the machine answers, finds its address. Its calls go
through the operator's socket, as a terminal's do, so `Carrying` routes them and
vouches they're the operator's: the server itself can't run in a container,
since only that socket, which no container mounts, says a call is theirs. Its
page is built by `Pages` in the background, the server saying why there's none
until it's there. Whether it serves and on which port is the core's
(`Core.dashboard`), read from the home repository's declaration with the
machine's layer over it; its token and draft are kept in the machine's state
across restarts, so an open page reconnects, and its address while it serves
in the machine's runtime place, each readable by the operator alone.

The server is the `dashboard` extra of lup's distribution (`lup-agents`), which the command line never
imports: where it isn't installed, the machine runs without a dashboard, its
log saying so.
"""

import asyncio
import importlib.util
import logging
import secrets
import socket
import urllib.parse
import webbrowser
from datetime import timedelta
from typing import override
lazy from pathlib import Path

from tenacity import AsyncRetrying, RetryCallState, retry_if_result, wait_exponential

from lup.core.declaration.grammar import applied, set_fields
from lup.core.doors.door import Accepted, Refused, RefusedError
from lup.core.doors.parties import Machine
from lup.core.environment.declaration import Resolved, load, resolve
from lup.core.environment.running.calling import Calling
from lup.core.environment.shell.layout import DashboardPlaces, ShellLayout
from lup.core.module import Core
from lup.core.shell.blocks import Viewing
from lup.core.shell.pages import BuiltPage, PageSource
from lup.core.types import MutableModel
from lup.inbox.module import Inbox
from lup.inbox.said import PartiesOf
lazy from lup.core.declaration.layout import MachineLayout
lazy from lup.core.environment.doors import Running
lazy from lup.core.environment.shell.server import (
    Dashboard,
    Keeping,
    Others,
    Serving,
    described,
    serve,
)
lazy from lup.core.environment.shell.server import (
    Served as Project,
)
lazy from lup.core.running.wire import Host
lazy from lup.inbox.part import Inboxes
lazy from lup.machine.projects import Listed, Statusing

log = logging.getLogger(__name__)


class Served(MutableModel, arbitrary_types_allowed=True):
    """The dashboard as the machine serves it: the task serving it, what stops it, and its page's build."""

    serving: asyncio.Task[None]
    stopping: asyncio.Event
    building: asyncio.Task[None]
    places: DashboardPlaces

    async def stopped(self) -> None:
        """Take its address away, stop its page's build where it's still running, and stop serving.

        Raise what the build raised, where it failed rather than refused.
        """
        self.places.address().unlink(missing_ok=True)
        self.building.cancel()
        self.stopping.set()
        await self.serving
        await asyncio.wait([self.building])
        if not self.building.cancelled():
            failed = self.building.exception()
            if failed is not None:
                raise failed


def kept(path: Path, text: str) -> None:
    """Write `text` to `path`, readable and writable by the operator alone, its directory made first, theirs alone too."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.touch(mode=0o600)
    path.chmod(0o600)
    path.write_text(text)


def token_at(path: Path) -> str:
    """Return the token kept at `path`, a new one kept there first where there's none."""
    if not path.is_file():
        kept(path, secrets.token_urlsafe(32))
    return path.read_text()


def declared(host: Host, machine: MachineLayout) -> Resolved:
    """Return the home repository's declaration at the commit `host` runs, resolved, with the machine's layer over it where there's one."""
    project = load(host.root / host.declaration)
    if machine.layer.is_file():
        layer = load(machine.layer)
        project = applied(layer, project, set_fields(layer))
    return resolve(project)


async def built(
    running: Running,
    serving: Serving,
    *,
    first: timedelta = timedelta(seconds=30),
    longest: timedelta = timedelta(minutes=30),
) -> None:
    """Have `Pages` build the page from the source of the commit the machine runs, and serve it once it's there.

    Where it isn't built, the server says why in its place, and it's asked
    again after a while, since what a build fetches, the archive's packages
    and the page's, may be out of reach for a time: `first` after the first
    failure, twice as long after each one since, `longest` at most. Where the
    machine runs from no page's source, as the installed `lup` ships none,
    nothing is asked, and the server says so.
    """
    source = ShellLayout().source
    if not (source / "package.json").is_file():
        serving.building = False
        serving.why = (
            "the lup the machine runs ships no page's source: the machine builds "
            "the page when it runs from a home repository (`Core.home`)"
        )
        return
    asked = PageSource(source=source, described=described())

    def told(state: RetryCallState) -> None:
        refused = state.outcome.result() if state.outcome is not None else None
        reason = (
            refused.rejection.reason if isinstance(refused, Refused) else "it failed"
        )
        waiting = timedelta(seconds=round(state.upcoming_sleep))
        serving.why = f"{reason} (trying again in {waiting})"
        log.warning("lup's dashboard has no page: %s", serving.why)

    retrying = AsyncRetrying(
        wait=wait_exponential(
            multiplier=first.total_seconds(), max=longest.total_seconds()
        ),
        retry=retry_if_result(lambda answer: not isinstance(answer, Accepted)),
        before_sleep=told,
    )
    answer: Accepted | Refused = await retrying(
        running.serve, "page", asked.model_dump(mode="json"), Machine()
    )
    serving.building = False
    if isinstance(answer, Accepted):
        serving.page = BuiltPage.model_validate(answer.output).path
        serving.why = ""


def machined(running: Running, calling: Path, home: str) -> Others:
    """Return the projects the machine runs beside the home repository's `home`, as its dashboard serves them: listed by the machine, each one's views and commands carried through the operator's socket at `calling`, as a terminal's are."""

    class Machined(Others):
        @override
        async def served(self) -> list[Project]:
            """Return each project the machine runs but the home repository, with its plan's kinds, layouts and document; one whose plan can't be read is left out, the machine's log saying why.

            Raise `RefusedError` where the machine can't say what it runs.
            """
            answer = await running.serve(
                "projects_open", Statusing().model_dump(), Machine()
            )
            if not isinstance(answer, Accepted):
                raise RefusedError(answer.rejection.reason)
            listed = Listed.model_validate(answer.output)
            found = [await of(each) for each in listed.repositories if each != home]
            return [each for each in found if each is not None]

    async def of(repository: str) -> Project | None:
        """Return the project of `repository`, as its plan says it; none where the plan can't be read."""
        through = Calling(socket=calling, repository=repository)
        try:
            plan = (await through.offered()).plan
        except RefusedError as lost:
            log.warning("the dashboard can't serve %s: %s", repository, lost)
            return None
        root = plan.document or Viewing.of(
            Inboxes.parties, PartiesOf(repository=repository), module=Inbox.name
        )
        return Project(
            repository=repository, answerer=through, looks=plan.looks, root=root
        )

    return Machined()


async def started(
    host: Host, running: Running, calling: Path, machine: MachineLayout
) -> Served | None:
    """Start serving the dashboard of the machine `host` says, its calls through the operator's socket at `calling`, and its page's build.

    None where the core says not to serve it, its server isn't installed, or
    its port can't be listened on, the machine's log saying which.
    """
    resolved = declared(host, machine)
    core = next(each for each in resolved.modules if isinstance(each, Core))
    if not core.dashboard.serve:
        return None
    if importlib.util.find_spec("uvicorn") is None:
        log.warning(
            "lup's dashboard isn't served: its server, `lup-agents`'s `dashboard` "
            "extra, isn't installed"
        )
        return None
    port = core.dashboard.port
    listening = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listening.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        listening.bind(("127.0.0.1", port))
    except OSError as taken:
        listening.close()
        log.warning("lup's dashboard can't listen on port %d: %s", port, taken)
        return None
    places = DashboardPlaces.of(host.state, host.runtime)
    places.state.mkdir(mode=0o700, parents=True, exist_ok=True)
    serving = Serving(page=None, why="it's being built", building=True)
    dashboard = Dashboard(
        answerer=Calling(socket=calling, repository=host.repository),
        looks=resolved.looks,
        root=core.document
        or Viewing.of(
            Inboxes.parties, PartiesOf(repository=host.repository), module=Inbox.name
        ),
        kept=Keeping.at(places.draft()),
        token=token_at(places.token()),
        serving=serving,
        repository=host.repository,
        others=machined(running, calling, host.repository),
    )
    stopping = asyncio.Event()
    loop = asyncio.get_running_loop()
    serves = loop.create_task(serve(dashboard, listening, stopping))
    kept(places.address(), f"http://127.0.0.1:{port}/#{dashboard.token}")
    building = loop.create_task(built(running, serving))
    return Served(serving=serves, stopping=stopping, building=building, places=places)


def opened(places: DashboardPlaces, path: str | None = None) -> str | None:
    """Open the dashboard the machine serves in the operator's browser, at `path` where it's given, as a project's layout's (`/thesis/papers`), and say what to tell them, its address with its token whole, which they may open in another browser than the one it opened in; none where it serves none.

    Said in their terminal alone, the token reaches no room.
    """
    address = places.address()
    if not address.is_file():
        return None
    served = urllib.parse.urlsplit(address.read_text())
    told = urllib.parse.urlunsplit(
        served if path is None else served._replace(path=path)
    )
    if webbrowser.open(told):
        return f"the dashboard is open in your browser, at {told}"
    return f"open the dashboard at {told}"
