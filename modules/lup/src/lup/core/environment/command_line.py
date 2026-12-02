"""The command line, its environment side: its calls answered in this process, `lup`'s own script, and a project's.

`InProcess` answers the command line's calls over a project's parts started in
this process at the first call, each as their container answers it
(`lup.core.environment.running.container.answered`), by the party whoever made it
names. It starts the parts that hold nothing and those whose every secret is
given; a call to another is refused, saying which secret it needs or that it
runs apart, on the operator's machine. A service a part started here calls on
one that isn't goes through `beyond`, where it's given: `lup`'s commands run
where they're typed carry it to lup's program on the operator's machine,
through the socket `lup` calls it on, as a container's do (`Outward`).

`main` is `lup`, over the declaration of the worktree it runs in, with its
layers. `command_line(name, *modules)` makes a project's own command: its
modules, run by whoever runs it, its parts' secrets read from the environment
and `.env` files; in development, the declaration of the worktree its code is
tracked in, with its layers (`lup/core/command_line/README.md`).
"""

import asyncio
import inspect
import shutil
import sys
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn

from pydantic import TypeAdapter
from pydantic_settings import DotEnvSettingsSource, EnvSettingsSource

from lup.core.command_line.answering import Answerer, Here, Offered
from lup.core.command_line.asking import Questioning
from lup.core.command_line.filled import TypedIn
from lup.core.command_line.names import typed_methods
from lup.core.command_line.printing import Saying, draw, note, refuse
from lup.core.declaration.errors import ProjectError
from lup.core.declaration.grammar import listed
from lup.core.declaration.layout import MachineLayout, RepositoryLayout
from lup.core.declaration.module import Modules
from lup.core.declaration.project import Project
from lup.core.doors.command import CommandDoor
from lup.core.doors.door import Rejection, served
from lup.core.doors.parties import Operator
from lup.core.doors.parts import Runs, variable
from lup.core.doors.service import Carrier
from lup.core.environment.declaration import Resolved, read, resolve
from lup.core.environment.doors import Running
from lup.core.environment.running.calling import Calling
from lup.core.environment.running.container import REPLIES, Outward, answered
from lup.core.environment.running.loader import Loader, LoaderError, Places
from lup.core.environment.running.planning import plan_of
from lup.core.environment.running.programs import Local
from lup.core.environment.settings import LupSettings
from lup.core.environment.shell.hosted import opened
from lup.core.environment.shell.layout import DashboardPlaces
from lup.core.lifecycle.part import Lifecycle
from lup.core.programs import ProgramFailedError
from lup.core.programs.git import Git, GitError, Worktree
from lup.core.running.plan import CORE, typed
from lup.core.running.wire import (
    Call,
    Caller,
    CommandCalled,
    Declined,
    Reply,
    ServiceCalled,
    ToolCalled,
    ViewCalled,
)
from lup.core.running.wire import (
    read as read_reply,
)
from lup.core.setup.part import Setup
from lup.core.types import MutableModel, Settings
from lup.machine.module import Hosting
lazy from lup.core.command_line import line
lazy from lup.core.environment.lifecycle import Lifecycling
lazy from lup.core.environment.setup import SettingUp

if TYPE_CHECKING:
    from collections.abc import Callable

    from lup.core.declaration.module import Module
    from lup.core.doors.parts import Holds
    from lup.core.errors import LupError
    from lup.core.running.plan import PartPlan

CALLS = TypeAdapter[Call](Call)


class InProcess(MutableModel, Answerer, arbitrary_types_allowed=True):
    """The command line's calls answered in this process: a project's parts started here at the first call, and each call answered as their container answers it, by the party whoever made this names."""

    by: Caller
    """Who every call is by: whoever runs the command line, as whoever made
    this vouches."""
    resolved: Resolved
    """The project's declaration, resolved."""
    repository: str
    """The repository whose code runs: who a service its code calls is called
    by."""
    secrets: dict[str, str] = {}
    """The value of each secret a part holds, by its name, as given."""
    command: str | None = None
    """The project's command, whose name the environment variable holding a
    secret starts with (`variable`); none where secrets aren't read from the
    environment, so a part holding one runs apart."""
    running: Running | None = None
    """The parts started here, once a call has come."""
    runs: Runs | None = None
    """What runs the programs the parts started here declare; none where
    nothing does, and a part's program is refused."""
    offering: list[str] | None = None
    """The modules whose methods it offers, by name: those a project's own
    command is given, never the core's, which are lup's development side; none
    for every module the project resolves to, as `lup` offers them."""
    beyond: Carrier | None = None
    """What carries a service's call, made by a part started here, to a part
    that isn't: lup's program on the operator's machine, through the socket
    `lup` calls it on, which says who the call is by, as it does for a
    container's (`Outward`); none where `lup` reaches no such program, and the
    call is refused."""

    async def offered(self) -> Offered:
        """Return who the calls are by, and the project's plan, of the modules it offers alone."""
        plan = plan_of(self.resolved, [])
        offering = self.offering
        return Offered(
            by=self.by, plan=plan if offering is None else plan.only(offering)
        )

    def startable(self) -> list[str]:
        """Name each part started here, `module.Part`: those holding nothing beyond secrets, every one of which is given."""
        return [
            each.named()
            for each in self.resolved.doors.served
            if self.here(each.part.holds())
        ]

    def here(self, holds: Holds) -> bool:
        """Say whether a part holding `holds` is started here: it holds nothing but secrets, each given, whether it's the project's own or one run in each session's room, since this process runs the worktree's code already, as `uv run` would."""
        apart = holds.beyond_secrets()
        return not apart and all(each in self.secrets for each in holds.secrets)

    def elsewhere(self, part: PartPlan) -> str:
        """Say why a call to `part`, which isn't started here, can't be answered here: the secrets it needs, or that it runs apart."""
        missing = [each for each in part.holds.secrets if each not in self.secrets]
        apart = part.holds.beyond_secrets()
        if missing and not apart and self.command is not None:
            named = [variable(self.command, each) for each in missing]
            return (
                f"`{part.named()}` holds {listed(missing)}, given here by the "
                f"environment variable {listed(named)}, or a line of `.env` or "
                "`.env.local` setting it, which isn't set"
            )
        return (
            f"`{part.named()}` runs apart, from the commit the operator approved, "
            "through lup's program on their machine, which this command line "
            "doesn't reach"
        )

    def serving(self, call: Call) -> PartPlan | None:
        """Return the part `call` reaches, as the plan routes it; none where no part serves it."""
        plan = plan_of(self.resolved, [])
        match call:
            case ToolCalled(tool=name):
                return plan.serving("tool", name)
            case ServiceCalled(service=name):
                return plan.serving("service", name)
            case CommandCalled(module=module, command=name):
                return plan.serving("command", name, module)
            case ViewCalled(module=module, view=name):
                return plan.serving("view", name, module)

    async def answered(self, call: Call) -> Reply:
        """Answer `call` over the parts started here, starting them at the first, as their container answers it, by the party this names; refused where its part isn't started here, saying why."""
        part = self.serving(call)
        if part is not None and part.named() not in self.startable():
            rejection = Rejection(submitted=call.given, reason=self.elsewhere(part))
            return Declined(rejection=rejection)
        if self.running is None:
            self.running = await self.resolved.doors.started(
                self.repository,
                self.secrets,
                only=self.startable(),
                beyond=self.beyond,
                runs=self.runs,
            )
        made = call.model_copy(update={"by": self.by})
        text = await answered(
            self.running, CALLS.dump_json(made), looks=self.resolved.looks
        )
        return read_reply(text, REPLIES)

    async def stopped(self) -> None:
        """Stop the parts started here, if a call started them."""
        if self.running is not None:
            await self.running.stopped()
            self.running = None


def ran(
    answerer: Answerer,
    name: str,
    words: list[str],
    top: str | None,
    typed_in: TypedIn,
    saying: Saying | None = None,
) -> NoReturn:
    """Run the command line called `name` on `words` over `answerer`, the methods of the module named `top` typed at its top level, printing what it prints, what's said as its call is answered said through `saying`, or on standard error where it's none, stop what it started in this process, and end with its status.

    It's typed where `typed_in` says, which fills each field marked so that's
    left out (`lup.core.command_line.filled`). Where it's at a terminal, both ways,
    a field marked to be asked that's left out is asked there
    (`lup.core.command_line.asking`); where standard input is piped, a hidden one is
    read from it.
    """
    terminal = sys.stdin.isatty() and sys.stdout.isatty()
    typing = typed_in.model_copy(update={"piped": not sys.stdin.isatty()})

    async def running() -> int:
        try:
            done = await line.typed(
                words,
                answerer,
                name,
                sys.stdout,
                sys.stderr,
                typed_in=typing,
                top=top,
                asker=Questioning() if terminal else None,
                saying=saying,
            )
        finally:
            await answerer.stopped()
        return done.status

    raise SystemExit(asyncio.run(running()))


def refused(name: str, failure: LupError) -> NoReturn:
    """End the command line called `name`, saying why it can't run: its declaration doesn't load, or it isn't in a repository."""
    refuse(name, str(failure), sys.stderr)
    raise SystemExit(1)


def machine() -> MachineLayout:
    """Return where this machine keeps the layer every repository on it reads."""
    return MachineLayout(configuration=LupSettings().xdg_config_home)


def setting_up(words: list[str]) -> bool:
    """Say whether `words` name one of lup's own commands setting a repository up, `lup init` or `lup new`.

    >>> setting_up(["init"]), setting_up(["new", "--help"]), setting_up(["machine"])
    (True, True, False)
    """
    match line.reached(words):
        case [first, *_]:
            return first in [typed(name) for name in served(Setup)]
        case _:
            return False


def lifecycling(words: list[str]) -> bool:
    """Say whether `words` name one of lup's own commands on its machine: `lup start`, `lup restart`, `lup status`, or `lup stop` with nothing cited.

    >>> lifecycling(["start"]), lifecycling(["stop"]), lifecycling(["stop", "--json"])
    (True, True, True)
    >>> lifecycling(["stop", "@reader"]), lifecycling(["machine", "status"])
    (False, False)
    """
    alone = [
        typed(name)
        for name, method in served(Lifecycle).items()
        if isinstance(method.door, CommandDoor) and method.door.alone
    ]
    match line.reached(words):
        case [first] if first in alone:
            return True
        case [first, *_]:
            return first in [
                typed(name) for name in served(Lifecycle) if typed(name) not in alone
            ]
        case _:
            return False


def main() -> None:
    """Run `lup` on the words it's given, through lup's program on the operator's machine, which says who calls: over the socket `LUP_CALLING` names, as in a room, else over the machine's own, the machine started first where nothing answers there.

    Through the program, nothing of the project's code runs here: the command
    line lists and parses the plan the program offers. A command that plan
    marks to run where it's typed (`@lup.command(here=True)`) is the one
    exception: it's answered here, by the party the program names, over this
    worktree's declaration, read only then (`Here`). Where podman isn't
    there, as in a room no lup started, no machine is started: `lup` answers
    in this process, as the operator, over the declaration of the worktree it
    runs in, and says so.

    `lup init` and `lup new` come first: they're lup's own program acting on
    the operator's machine, writing their files and running their git and uv,
    never a project's code, so they're answered here, as the operator, over
    every module lup ships, before any declaration is read, then register
    the repository with the machine (`SettingUp`, `lup/core/setup/README.md`). So
    do `lup start`, `lup stop`, `lup restart` and `lup status` at the
    operator's own terminal, which act on the machine itself (`Lifecycling`,
    `lup/core/lifecycle/README.md`); in a room they go through the machine, which
    offers them to the operator alone.
    """
    words = sys.argv[1:]
    if setting_up(words):
        lups = SettingUp(
            by=Operator(),
            resolved=resolve(Project(modules=Modules.all())),
            repository="lup",
            runs=Local(),
        )
        ran(lups, "lup", words, CORE, TypedIn(directory=Path.cwd()))
    calling = LupSettings().lup_calling
    if calling is None and lifecycling(words):
        saying = Saying(out=sys.stderr)
        lifecycles = Lifecycling(
            by=Operator(),
            resolved=resolve(Project(modules=Modules.default().add(Hosting()))),
            repository="lup",
            runs=Local(),
            loader=Loader(
                places=Places.found(),
                machine=machine(),
                interactive=sys.stdin.isatty(),
                saying=saying,
            ),
        )
        ran(lifecycles, "lup", words, CORE, TypedIn(directory=Path.cwd()), saying)

    def here() -> Worktree:
        found = asyncio.run(Git.located(Path.cwd()))
        if found is None:
            message = (
                f"{Path.cwd()} is in no git worktree, so lup has no declaration to read"
            )
            raise GitError(message)
        return found

    try:
        worktree = here()
        layout = RepositoryLayout.of(worktree)
        typed_in = TypedIn(
            directory=Path.cwd(),
            repository=worktree.main.name,
            common=worktree.common,
            declaration=layout.declaration.relative_to(layout.root),
        )
        if calling is None and shutil.which("podman") is not None:
            places = Places.found()
            loader = Loader(
                places=places,
                machine=machine(),
                interactive=sys.stdin.isatty(),
                saying=Saying(out=sys.stderr),
            )
            calling = asyncio.run(loader.ensured())
            loader.saying.finished()
            said = asyncio.run(loader.reviewed(calling, layout))
            if said is not None:
                note("lup", said, sys.stderr)
            if not words:
                shown = opened(DashboardPlaces.of(places.state, places.runtime))
                if shown is not None:
                    note("lup", shown, sys.stderr)
                    sys.exit(0)
                refuse(
                    "lup",
                    f"the machine serves no dashboard; what it said is in {places.log()}",
                    sys.stderr,
                )
        if calling is not None:
            found = layout

            def worktreed(by: Caller) -> Answerer:
                return InProcess(
                    by=by,
                    resolved=resolve(read(found, machine()).project),
                    repository=found.main.name,
                    runs=Local(),
                    beyond=Outward(calling=calling),
                )

            ran(
                Here(
                    through=Calling(socket=calling, repository=layout.main.name),
                    here=worktreed,
                ),
                "lup",
                words,
                CORE,
                typed_in,
            )
        resolved = resolve(read(layout, machine()).project)
    except (ProgramFailedError, GitError, ProjectError, LoaderError) as failure:
        refused("lup", failure)
    answerer = InProcess(
        by=Operator(),
        resolved=resolved,
        repository=layout.main.name,
        runs=Local(),
    )
    ran(answerer, "lup", words, CORE, typed_in)


async def developed(modules: list[Module]) -> Project | None:
    """Return the declaration, with its layers, of the worktree tracking the code of one of `modules`, where it holds one: a project's command in development; none where none does, as installed.

    Where the code lives says it, not where the command runs, so an installed
    command run inside another project's worktree never reads that project's
    declaration.
    """
    layout = await developing(modules)
    return None if layout is None else read(layout, machine()).project


async def developing(modules: list[Module]) -> RepositoryLayout | None:
    """Return the worktree tracking the code of one of `modules` and holding a declaration, as `developed` finds it; none where none does, as installed."""
    for module in modules:
        source = Path(inspect.getfile(type(module)))
        worktree = await Git.located(source.parent)
        if worktree is None or not await worktree.tracks(source):
            continue
        layout = RepositoryLayout.of(worktree)
        if layout.declaration.is_file():
            return layout
    return None


def begins(words: list[str], offered: list[str]) -> bool:
    """Say whether a project's own command typed with `words` starts a session on its project side, rather than running what it offers, by the names `offered`: typed alone, with words naming none of them and no option, or after `--`.

    >>> begins([], ["run"]), begins(["Rédei's theorem"], ["run"]), begins(["--", "run"], ["run"])
    (True, True, True)
    >>> begins(["run", "x"], ["run"]), begins(["--help"], ["run"])
    (False, False)
    """
    match words:
        case [] | ["--", *_]:
            return True
        case [first, *_]:
            return not first.startswith("-") and first not in offered
        case _:
            return False


async def begun(
    name: str, words: list[str], layout: RepositoryLayout, resolved: Resolved
) -> int:
    """Start a session on the project side of the project in `layout`, its first turn `words`, through lup's program on the operator's machine, started first where nothing answers, then open the project's dashboard at its own layout, and return the status to end with.

    The layout is the first one the project's own modules declare, else the
    core's first. Refuse where podman isn't there, so no machine runs, or
    where the machine refuses the session.
    """
    calling = LupSettings().lup_calling
    places = Places.found()
    if calling is None:
        if shutil.which("podman") is None:
            refuse(
                name,
                "podman isn't here, so no machine of lup's runs to start a session",
                sys.stderr,
            )
            return 1
        loader = Loader(
            places=places,
            machine=machine(),
            interactive=sys.stdin.isatty(),
            saying=Saying(out=sys.stderr),
        )
        calling = await loader.ensured()
        loader.saying.finished()
    repository = layout.main.name
    match words:
        case ["--", *rest]:
            prompt = " ".join(rest)
        case _:
            prompt = " ".join(words)
    reply = await Calling(socket=calling, repository=repository).answered(
        CommandCalled(
            module=Hosting.name,
            command="begin",
            given={"repository": repository, "prompt": prompt},
        )
    )
    match reply:
        case Declined(rejection=rejection):
            refuse(name, rejection.reason, sys.stderr)
            return 1
        case _:
            if reply.shown is not None:
                draw(reply.shown, resolved.looks, sys.stdout)
    own = [each for each in resolved.looks.layouts if each.module != CORE]
    laid = next(iter(own or resolved.looks.layouts), None)
    dashboard = DashboardPlaces.of(places.state, places.runtime)
    shown = opened(
        dashboard, None if laid is None else f"/{repository}/{laid.kind.name}"
    )
    if shown is not None:
        note(name, shown, sys.stderr)
    return 0


class Secrets(Settings):
    """Where a project's command reads the secrets its parts hold: the environment, and `.env` files, as pydantic's settings read them."""


def secrets_of(name: str, held: list[str]) -> dict[str, str]:
    """Return the value of each secret in `held` that's set: by the environment variable named after the command `name` and it (`HARMON_TOKEN`), or a line of `.env` or `.env.local` in the current directory setting it, the environment first, then `.env.local`, then `.env`.

    Variables are read as pydantic's settings read them, whatever their case.
    """
    environment = EnvSettingsSource(Secrets).env_vars
    files = DotEnvSettingsSource(Secrets, env_file=[".env", ".env.local"]).env_vars
    keys = {each: variable(name, each).lower() for each in held}
    found = {each: environment.get(key) or files.get(key) for each, key in keys.items()}
    return {each: value for each, value in found.items() if value is not None}


def command_line(name: str, *modules: Module) -> Callable[[], None]:
    """Return a project's own command, called `name`: the command line over lup's default modules and `modules`, run in this process by whoever runs it, for a project's `[project.scripts]` to name.

    It offers the methods of `modules` alone, the first's at its top level and
    the others' under their names, never the core's, which are lup's
    development side: `harmon` isn't `lup`. Typed alone, or with words naming
    none of them, it's the project side's door: it starts a session in the
    project's room `project`, the words its first turn, through lup's program
    on the operator's machine, and opens the project's dashboard (`begun`).
    In development, where one of
    `modules` is code a worktree tracks and that worktree holds a declaration,
    the declaration, with its layers, says the modules and their settings
    instead (`developed`). Each secret a part holds is read from the
    environment (`secrets_of`).
    """

    def main() -> None:
        try:
            project = asyncio.run(developed(list(modules))) or Project(
                modules=Modules.default().add(*modules)
            )
            resolved = resolve(project)
        except ProjectError as failure:
            refused(name, failure)
        words = sys.argv[1:]
        offered = [
            *(typed_methods(modules[0]) if modules else {}),
            *(typed(each.name) for each in modules[1:]),
        ]
        if begins(words, offered):
            layout = asyncio.run(developing(list(modules)))
            if layout is None:
                message = (
                    f"`{name}` starts a session on the project side of the project "
                    "it's developed in, and its code is in no worktree holding a "
                    "declaration"
                )
                refuse(name, message, sys.stderr)
                raise SystemExit(1)
            raise SystemExit(asyncio.run(begun(name, words, layout, resolved)))
        held = [
            secret
            for each in resolved.doors.served
            for secret in each.part.holds().secrets
        ]
        answerer = InProcess(
            by=Operator(),
            resolved=resolved,
            repository=name,
            secrets=secrets_of(name, list(dict.fromkeys(held))),
            command=name,
            runs=Local(),
            offering=[each.name for each in modules],
        )
        ran(
            answerer,
            name,
            words,
            modules[0].name if modules else None,
            TypedIn(directory=Path.cwd(), repository=name),
        )

    return main


if __name__ == "__main__":
    main()
