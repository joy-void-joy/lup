"""Planning a declaration: loading it where its code may run, and saying what the program on the operator's machine reads of it.

The plan is each module with its one sentence, each part of each module with
what it holds and the doors it serves, each with what it takes, the tools a
session is told of, and the files loading the declaration imported, relative
to the project's root (`lup/core/running/README.md`, *The plan*).
"""

import inspect
import sys
from itertools import groupby
from pathlib import Path
from typing import TYPE_CHECKING

from lup.core.doors.command import CommandDoor
from lup.core.doors.door import is_model
from lup.core.doors.on import OnDoor
from lup.core.doors.service import ServiceDoor
from lup.core.doors.tool import ToolDoor
from lup.core.environment.declaration import Resolved, load, resolve
from lup.core.module import Core
from lup.core.running.packages import Packages
from lup.core.running.plan import Doorway, ModulePlan, PartPlan, Plan
from lup.core.running.secret_files import SecretFiles
from lup.core.shell.view import ViewDoor
from lup.core.types import schema_of

if TYPE_CHECKING:
    from lup.core.environment.doors import Entry, Serves


def planned(root: Path, declaration: Path) -> Plan:
    """Load the declaration at `declaration`, relative to `root`, resolve it, and return its plan.

    Raise `ProjectError` where it doesn't load or resolve.
    """
    resolved = resolve(load(root / declaration))
    loaded = dict.fromkeys([str(declaration), *files(root)])
    return plan_of(resolved, sorted(loaded), root)


def plan_of(resolved: Resolved, loaded: list[str], root: Path | None = None) -> Plan:
    """Return the plan of a declaration resolved, which loading imported `loaded`, each part's source read relative to `root`, where one is given."""
    entries = resolved.doors.entries()

    def named(entry: Entry) -> str:
        return entry.serves.named()

    served = {
        name: list(each)
        for name, each in groupby(sorted(entries, key=named), key=named)
    }
    return Plan(
        modules=[
            ModulePlan(
                name=each.name, description=each.sentence(), summary=each.summary()
            )
            for each in resolved.modules
        ],
        parts=[
            part_plan(each, served.get(each.named(), []), root)
            for each in resolved.doors.served
        ],
        tools=resolved.doors.tools(),
        files=loaded,
        looks=resolved.looks,
        document=next(
            (each.document for each in resolved.modules if isinstance(each, Core)),
            None,
        ),
        packages=[
            package for each in resolved.modules for package in each.held(Packages)
        ],
        caches=resolved.caches,
        secret_files=[
            secret for each in resolved.modules for secret in each.held(SecretFiles)
        ],
        rooms=resolved.rooms,
    )


def source_of(part: type, root: Path | None) -> str | None:
    """Return the file `part` is defined in, relative to `root`; none where it's outside it, or it's defined where no file is, as in a declaration read from its text."""
    try:
        found = inspect.getsourcefile(part)
    except TypeError:
        return None
    if found is None or root is None:
        return None
    path = Path(found).resolve()
    base = root.resolve()
    return path.relative_to(base).as_posix() if path.is_relative_to(base) else None


def part_plan(serves: Serves, entries: list[Entry], root: Path | None) -> PartPlan:
    """Return one part's plan, its methods being `entries`: what it holds, the file it's defined in, each method it serves behind a door a party calls, each event its methods run at, and the packages its programs are in."""
    return PartPlan(
        module=serves.module.name,
        part=serves.part.__name__,
        holds=serves.part.holds(),
        source=source_of(serves.part, root),
        doorways=[way for entry in entries if (way := doorway(entry)) is not None],
        hears=list(
            dict.fromkeys(
                entry.method.door.event.__name__
                for entry in entries
                if isinstance(entry.method.door, OnDoor)
            )
        ),
        packages=list(
            dict.fromkeys(
                program.package
                for program in serves.part.programs().values()
                if program.package is not None
            )
        ),
    )


def doorway(entry: Entry) -> Doorway | None:
    """Return how calls to the method behind `entry` are routed; none behind a door no party calls, a hook's or a promise's."""
    here = False
    verb: str | None = None
    alone = False
    match entry.method.door:
        case ToolDoor():
            door = "tool"
        case ServiceDoor():
            door = "service"
        case CommandDoor(here=typed_here, verb=offered, alone=standing):
            door = "command"
            here = typed_here
            verb = offered
            alone = standing
        case ViewDoor(here=typed_here):
            door = "view"
            here = typed_here
        case _:
            return None
    taken = entry.method.taken
    model = taken.one()
    return Doorway(
        door=door,
        name=entry.name,
        parties=[each.__name__ for each in entry.method.parties()],
        description=taken.description,
        input_schema=schema_of(model) if is_model(model) else {},
        here=here,
        verb=verb,
        alone=alone,
    )


def files(root: Path) -> list[str]:
    """Return each file under `root` that's imported in this process, relative to it, in order."""
    base = root.resolve()
    imported = [
        Path(origin).resolve()
        for module in list(sys.modules.values())
        if (origin := getattr(module, "__file__", None)) is not None
    ]
    return sorted(
        dict.fromkeys(
            str(each.relative_to(base))
            for each in imported
            if each.is_relative_to(base)
        )
    )
