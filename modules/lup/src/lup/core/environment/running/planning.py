"""Planning a declaration: loading it where its code may run, and saying what the program on the operator's machine reads of it.

The plan is each module with its one sentence, each part of each module with
what it holds and the doors it serves, each with what it takes, the tools a
session is told of, the directories the profile its sessions run on lends
their rooms, and the files loading the declaration imported, relative to the
project's root (`lup/core/running/README.md`, *The plan*).
"""

import inspect
import sys
from functools import partial
from itertools import groupby
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ValidationError

from lup.core.command_line.asking import MODULES, Among, offering
from lup.core.declaration.errors import ProjectError
from lup.core.declaration.grammar import Selection
from lup.core.declaration.profiles import named_profile
from lup.core.doors.command import CommandDoor
from lup.core.doors.door import is_model
from lup.core.doors.on import OnDoor
from lup.core.doors.parts import Declared
from lup.core.doors.service import ServiceDoor
from lup.core.doors.tool import ToolDoor
from lup.core.environment.declaration import Resolved, default, layered, resolve
from lup.core.module import Core
from lup.core.running.packages import Packages
from lup.core.running.plan import CORE, Doorway, ModulePlan, PartPlan, Plan
from lup.core.running.secret_files import SecretFiles
from lup.core.shell.view import ViewDoor
from lup.core.types import JsonObject, Model, schema_of

if TYPE_CHECKING:
    from lup.core.declaration.module import Module
    from lup.core.environment.doors import Entry, Serves


def planned(root: Path, declaration: Path, layers: list[Path]) -> Plan:
    """Load the declaration at `declaration`, relative to `root`, with each of `layers` over it in turn, resolve it, and return its plan.

    The layers are the repository's outside its tree, as the machine mounts
    them (`lup.machine.projects`): what the operator sets for this repository
    alone, the profile its sessions run on among it, changes what runs. Raise
    `ProjectError` where a file doesn't load, or the project doesn't resolve.
    """
    resolved = resolve(layered(root / declaration, layers))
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
    cores = [each for each in resolved.modules if isinstance(each, Core)]
    return Plan(
        modules=[
            ModulePlan(
                name=each.name, description=each.sentence(), summary=each.summary()
            )
            for each in resolved.modules
        ],
        parts=[
            part_plan(each, served.get(each.named(), []), root, resolved.modules)
            for each in resolved.doors.served
        ],
        tools=resolved.doors.tools(),
        files=loaded,
        looks=resolved.looks,
        document=next((each.document for each in cores), None),
        lent=[
            lend
            for each in cores
            for lend in named_profile(each.profiles, each.profile).lends()
        ],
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


def part_plan(
    serves: Serves, entries: list[Entry], root: Path | None, modules: list[Module]
) -> PartPlan:
    """Return one part's plan, its methods being `entries`, in a project of `modules`: what it holds, the file it's defined in, each method it serves behind a door a party calls, each event its methods run at, the packages its programs are in, and the operator's directories it's lent."""
    return PartPlan(
        module=serves.module.name,
        part=serves.part.__name__,
        holds=serves.part.holds(),
        source=source_of(serves.part, root),
        doorways=[
            way for entry in entries if (way := doorway(entry, modules)) is not None
        ],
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
        lent=serves.part.borrowed(serves.module, Declared(modules=modules)),
    )


class Listed(Model):
    """An entry a module's field lists, as a question offers it: its name, and what it is."""

    name: str
    description: str = ""


def offered_by(module: Module, modules: list[Module], among: str) -> Among:
    """Return the words a question of a command of `module`, in a project of `modules`, offers where it names `among` (`Asked.among`): the project's modules it may go without, those lup selects by default ticked, for `modules`; else the entries of `module`'s field named so, each by its name and description.

    Raise `ProjectError` where `among` names no field of `module` listing
    entries that each say a name.
    """
    if among == MODULES:
        cores = [each for each in modules if each.name == CORE]
        always = [CORE, *(need.name for each in cores for need in each.requires)]
        defaults = [each.name for each in default()]
        optional = [each for each in modules if each.name not in always]
        return Among(
            choices={each.name: each.summary() for each in optional},
            ticked=[each.name for each in optional if each.name in defaults],
        )
    field = type(module).model_fields.get(among)
    kind = None if field is None else field.annotation
    if not (isinstance(kind, type) and issubclass(kind, Selection)):
        message = (
            f"a question of `{module.name}` offers the words of `{among}`, which "
            f"isn't a field of `{module.name}` listing entries"
        )
        raise ProjectError(message, about=[module.name])
    # lup: ignore("reportUnknownArgumentType", why="a field's selection, read by its name at run time, lists entries of a type only the field knows; each is read by its attributes into `Listed`")
    entries: list[BaseModel] = module.held(kind)
    try:
        listed = [Listed.model_validate(each, from_attributes=True) for each in entries]
    except ValidationError as unnamed:
        message = (
            f"a question of `{module.name}` offers the entries of `{among}`, which "
            f"don't each say a name: {unnamed}"
        )
        raise ProjectError(message, about=[module.name]) from unnamed
    return Among(choices={each.name: each.description for each in listed})


def doorway(entry: Entry, modules: list[Module]) -> Doorway | None:
    """Return how calls to the method behind `entry` are routed, in a project of `modules`, the words each question of what it takes offers filled in (`offered_by`); none behind a door no party calls, a hook's or a promise's.

    Raise `ProjectError` where a question names words nothing offers.
    """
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
        input_schema=worded(schema_of(model), entry.serves.module, modules)
        if is_model(model)
        else {},
        here=here,
        verb=verb,
        alone=alone,
    )


def worded(schema: JsonObject, module: Module, modules: list[Module]) -> JsonObject:
    """Return `schema`, what a command of `module` takes, each question in it given the words it names (`offered_by`).

    Raise `ProjectError` where a question names words nothing offers.
    """
    filled = offering(schema, partial(offered_by, module, modules))
    return filled if isinstance(filled, dict) else schema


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
