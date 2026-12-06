"""A project's plan: what the program on the operator's machine reads of a declaration, never running it.

A declaration is code, so it's loaded in a container, where running a branch's
code is harmless, and what comes out is this: each part of each module, what it
holds, the file it's defined in, and the doors it serves, with the tools a
session is told of and the files the declaration loaded. The program starts
containers from it and routes calls by it; a part holding something runs apart,
in a container of its own (`README.md` here, *The plan*).
"""

import pydoc
from collections import Counter
from pathlib import Path
from typing import Annotated, Literal, get_args

from pydantic import Field, StringConstraints

from lup.core.declaration.grammar import listed
from lup.core.declaration.profiles import Lend
from lup.core.doors.parts import Holds
from lup.core.doors.tool import ToolSpec
from lup.core.running.caches import Cache
from lup.core.running.packages import Package
from lup.core.running.secret_files import SecretFile, standard
from lup.core.shell.blocks import Viewing
from lup.core.shell.looks import Looks
from lup.core.types import JsonObject, Model

DEV = "dev"
"""The dev side's room, which every project has: where sessions work on the
project's code (`lup.core.declaration.rooms`)."""

CORE = "core"
"""The core's name: the module every project holds, whose tools, commands and
views `lup` types at its top level (`lup init`), since the core is lup itself,
where every other module's go under its name (`lup machine open`)."""

type Offerable = Literal["tool", "command", "view"]
"""The doors the command line offers a method behind: a service is code's."""


def typed(name: str) -> str:
    """Return a method's or a module's name as the command line types it: each `_` a `-`, lowered, typer's way.

    >>> typed("concern_view"), typed("machine")
    ('concern-view', 'machine')
    """
    # lup: ignore("string-replace", why="typer's own rule for a command's name (`typer.main.get_command_name`), said once here for the plan, the declaration's check and the command line, so a name the core takes and a module's are compared as both are typed")
    return name.lower().replace("_", "-")


type Name = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")]
"""A name the machine makes a directory's or a container's name from: a
repository's, a module's, a part's. ASCII letters, digits, `-`, `_` and `.`,
starting with a letter or a digit, so a name a project chose never reaches a
path or podman's command line as anything but one name: never `../operator`,
`.hidden` or `-rm`."""


class Doorway(Model):
    """One method a part serves behind a door, as calls to it are routed and the command line offers it: its door, its name, who may call it, and what it takes."""

    door: Literal["tool", "service", "command", "view"]
    name: str
    parties: list[str]
    """Who may call it, by each party's class name: `Agent`, `Codebase`."""
    description: str = ""
    """Its docstring, which describes it: a command's help."""
    input_schema: JsonObject = {}
    """The JSON Schema of the model it takes, or of each where it takes a list
    of it: what the command line reads its arguments and options from."""
    here: bool = False
    """Whether it's a command or a view `lup` answers where it's typed, over
    the declaration of the worktree it's typed in, never carried to where the
    project runs (`@lup.command(here=True)`, `@lup.view(here=True)`)."""
    verb: str | None = None
    """The verb a command is reached by, on what offers it, rather than by
    its name; none for one typed by its name, and for a tool, a service or a
    view."""
    alone: bool = False
    """Whether it's a command its verb runs with nothing cited
    (`@lup.command(alone=True)`)."""

    def typed(self) -> str:
        """Name it as the command line types it (`typed`)."""
        return typed(self.name)

    def summary(self) -> str:
        r"""Return what help lists it by: its docstring's first line, standing alone, which its door holds to a length; the whole first line where it runs on.

        >>> Doorway(door="command", name="keep", parties=[], description="Keep a secret.\n\nOne of a project's.").summary()
        'Keep a secret.'
        """
        line, _ = pydoc.splitdoc(self.description)
        return line or next(iter(self.description.splitlines()), "")

    def said(self, module: str) -> str:
        """Name it as a refusal does, with its module where its name is the module's alone: a tool's or a service's name is the project's, a command's or a view's its module's.

        >>> Doorway(door="command", name="keep", parties=[]).said("machine")
        'the command `keep` of `machine`'
        """
        match self.door:
            case "tool" | "service":
                return f"the {self.door} `{self.name}`"
            case "command" | "view":
                return f"the {self.door} `{self.name}` of `{module}`"


class ModulePlan(Model):
    """One of the project's modules, as the command line names it: its name, its summary, and its one sentence."""

    name: str
    description: str = ""
    summary: str = ""
    """Its docstring's first line, standing alone: what help lists it by."""


class RoomPlan(Model):
    """One of the project's rooms, as the machine starts a session in it: its name, its side, and the modules its sessions get, by name, in the project's order (`lup.core.declaration.rooms`)."""

    name: Name
    side: Literal["dev", "project"]
    modules: list[str]


class PartPlan(Model):
    """One part of a module, as the program runs it: where it runs follows from what it holds."""

    module: Name
    """Its module's name."""
    part: Name
    """Its class's name, which names it among its module's parts."""
    holds: Holds
    source: str | None = None
    """The file its class is defined in, relative to the project's root: what
    an approval calls out where it changes; none where it's outside the root,
    as a part lup ships is."""
    doorways: list[Doorway] = []
    hears: list[str] = []
    """The events its methods run at, each by its class's name, which the
    machine carries a session's to it."""
    packages: list[str] = []
    """The packages its programs are in, which the image of the container
    running it installs (`Program.package`)."""
    lent: list[Path] = []
    """The operator's directories it reads where they are, each from their
    home with a leading `~`, or absolute (`Part.borrowed`): lent read-only to the
    container of a part one for the whole machine in the home repository's
    plan, and to no other."""

    def apart(self) -> bool:
        """Say whether it runs apart: in a container of its own, from approved code, or on the operator's machine."""
        return self.holds.anything()

    def named(self) -> str:
        """Name it as a refusal or an approval does: `harmon.Bot`."""
        return f"{self.module}.{self.part}"


class Plan(Model):
    """A project's declaration, as the program on the operator's machine reads it: its parts, what each holds and serves, and the files it loaded."""

    format: int = 1
    """The version of the plan's shape, which a program reading another
    refuses in words, saying how to update (`Versioned`)."""
    modules: list[ModulePlan] = []
    """The project's modules, in order."""
    parts: list[PartPlan] = []
    tools: list[ToolSpec] = []
    """What a session is told of each tool the project's modules serve."""
    packages: list[Package] = []
    """What its modules add to the standard machine in its sessions' rooms
    (`lup.machine.rooms`)."""
    caches: list[Cache] = []
    """The caches its modules declare, which every room of the project shares
    (`lup.machine.rooms`)."""
    secret_files: list[SecretFile] = Field(default_factory=standard)
    """The files its modules keep secrets in, which its sessions' rooms hide
    (`lup.machine.rooms`): lup's own names in a plan that says none, as one made
    before plans said them, never none."""
    files: list[str] = []
    """The files of the project loading the declaration imported, relative to
    its root: what an approval may point at, never what it approves, which is
    the commit whole."""
    looks: Looks = Looks()
    """Every tone, fold kind and mark kind its modules declare: what the
    command line draws a view's spans and folds in, as the page does."""
    rooms: list[RoomPlan] = []
    """The project's rooms, each with the modules its sessions get
    (`lup.core.declaration.rooms`): none in a plan made before plans said
    them, whose every module is the dev side's (`room`)."""
    document: Viewing | None = None
    """The view its dashboard's document is (`Core.document`); none for the
    inbox's parties of its repository."""
    lent: list[Lend] = []
    """The directories the profile its sessions run on lends each of their
    rooms (`Core.profile`, `Profile.lent`), its layers applied: none in a plan
    made before plans said them."""

    def together(self) -> list[PartPlan]:
        """Return the parts the project's own container runs: those holding nothing but being the project's own, from approved code, never those run in each session's own room."""
        return [each for each in self.parts if not each.apart() and not each.holds.room]

    def room(self, name: str) -> RoomPlan | None:
        """Return the project's room called `name`; none where it has none so called.

        A plan made before plans named rooms holds every module in `dev`, its
        one room, those it lists and those its parts name, as every session of
        it ran with every module.

        >>> Plan(modules=[ModulePlan(name="core")]).room("dev")
        RoomPlan(name='dev', side='dev', modules=['core'])
        """
        if not self.rooms:
            every = dict.fromkeys(
                [
                    *(each.name for each in self.modules),
                    *(each.module for each in self.parts),
                ]
            )
            held = list(every)
            return RoomPlan(name=DEV, side="dev", modules=held) if name == DEV else None
        return next((each for each in self.rooms if each.name == name), None)

    def unfurnished(self, name: str) -> str:
        """Say the project has no room called `name`, naming those it has, for a refusal.

        >>> Plan(rooms=[RoomPlan(name="dev", side="dev", modules=[])]).unfurnished("runs")
        'the project has no room `runs`; it has `dev`'
        """
        there = [each.name for each in self.rooms] or [DEV]
        return f"the project has no room `{name}`; it has {listed(there)}"

    def served_in(self, room: RoomPlan) -> list[PartPlan]:
        """Return the parts run in the room's sessions' own rooms: those of its modules run in a session's room."""
        return [
            each
            for each in self.parts
            if each.holds.room and each.module in room.modules
        ]

    def told_in(self, room: RoomPlan) -> list[ToolSpec]:
        """Return what a session in `room` is told of each tool: the tools its modules serve."""
        mine = [
            way.name
            for each in self.parts
            if each.module in room.modules
            for way in each.doorways
            if way.door == "tool"
        ]
        return [each for each in self.tools if each.name in mine]

    def tools_for(self, party: str) -> list[ToolSpec]:
        """Return what a session is told of each tool a party of the class named `party` may call: those whose doorway names it, as the command line offers them.

        >>> spec = ToolSpec(name="ask", description="Ask.", input_schema={})
        >>> way = Doorway(door="tool", name="ask", parties=["Agent"])
        >>> part = PartPlan(module="m", part="P", holds=Holds(), doorways=[way])
        >>> plan = Plan(parts=[part], tools=[spec])
        >>> [each.name for each in plan.tools_for("Agent")], plan.tools_for("Operator")
        (['ask'], [])
        """
        theirs = [
            way.name
            for each in self.parts
            for way in each.doorways
            if way.door == "tool" and party in way.parties
        ]
        return [each for each in self.tools if each.name in theirs]

    def reaches(self, room: str, part: PartPlan, door: str) -> bool:
        """Say whether a session in the room called `room` reaches a method behind `door` on `part`: a tool of a module the room doesn't hold is never offered there, nor called from there, and a room the plan doesn't name reaches no tool; any other door is its `by`'s to limit.

        >>> landing = PartPlan(module="landing", part="Landers", holds=Holds())
        >>> plan = Plan(rooms=[RoomPlan(name="runs", side="project", modules=["core"])])
        >>> plan.reaches("runs", landing, "tool"), plan.reaches("runs", landing, "command")
        (False, True)
        """
        if door != "tool":
            return True
        furnished = self.room(room)
        return furnished is not None and part.module in furnished.modules

    def roomed(self) -> list[Package]:
        """Return the packages its sessions' rooms hold, every room of the project alike: what its modules add, then the package of each program a part run in a room runs, which is where it runs it.

        >>> writing = PartPlan(
        ...     module="papers",
        ...     part="Writing",
        ...     holds=Holds(room=True),
        ...     packages=["tectonic"],
        ... )
        >>> papers = PartPlan(
        ...     module="papers", part="Papers", holds=Holds(project=True), packages=["lean"]
        ... )
        >>> [each.name for each in Plan(parts=[writing, papers]).roomed()]
        ['tectonic']
        """
        named = [each.name for each in self.packages]
        added = [
            Package(name=package, why=f"`{part.named()}` runs it, in the room")
            for part in self.parts
            if part.holds.room
            for package in part.packages
            if package not in named
        ]
        return [*self.packages, *{each.name: each for each in added}.values()]

    def apart(self) -> list[PartPlan]:
        """Return the parts holding something, each run apart from approved code."""
        return [each for each in self.parts if each.apart()]

    def ties(self) -> list[str]:
        """Name each method two parts serve under the same name: a tool's or a service's across the project, a command's or an action's within its module.

        The machine refuses a plan with one, rather than routing a call to
        whichever part comes first, since the plan comes from the code it
        plans.
        """
        served = Counter(
            way.said(each.module) for each in self.parts for way in each.doorways
        )
        return [said for said, count in served.items() if count > 1]

    def shadowed(self) -> list[str]:
        """Name each module whose name, as it's typed, one of the core's tools, commands or views takes: `lup` types those at its top level and every other module's under its name, so both would be typed alike.

        The machine refuses a plan with one, as one with a tie; resolving the
        declaration refuses it first.

        >>> core = PartPlan(
        ...     module=CORE,
        ...     part="Inboxes",
        ...     holds=Holds(),
        ...     doorways=[Doorway(door="command", name="clear", parties=["Operator"])],
        ... )
        >>> Plan(modules=[ModulePlan(name="clear")], parts=[core]).shadowed()
        ['clear']
        """
        top = {
            way.typed(): way
            for each in self.parts
            if each.module == CORE
            for way in each.doorways
            if way.door in get_args(Offerable.__value__)
        }
        return [
            each.name
            for each in self.modules
            if each.name != CORE and typed(each.name) in top
        ]

    def only(self, modules: list[str]) -> Plan:
        """Return the plan of the modules named in `modules` alone: what a project's own command offers, of the modules it's given.

        >>> Plan(modules=[ModulePlan(name="core"), ModulePlan(name="harmon")]).only(
        ...     ["harmon"]
        ... ).modules
        [ModulePlan(name='harmon', description='', summary='')]
        """
        return self.model_copy(
            update={
                "modules": [each for each in self.modules if each.name in modules],
                "parts": [each for each in self.parts if each.module in modules],
            }
        )

    def serving(
        self, door: str, name: str, module: str | None = None
    ) -> PartPlan | None:
        """Return the part serving the method named `name` behind `door`, of the module named `module` where its name is the module's alone; none where no part does."""
        return next(
            (
                each
                for each in self.parts
                if (module is None or each.module == module)
                and any(way.door == door and way.name == name for way in each.doorways)
            ),
            None,
        )
