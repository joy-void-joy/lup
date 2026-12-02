"""A project's rooms: which of its modules reach which of its sessions, on its dev side and its project side.

Every project has two sides. On the dev side, sessions work on the project's
code; on the project side, the project is used: a paper written, a bot's
conversation held. A module says which it serves (`Module.side`), and each room
holds the modules serving its side: `dev`, the dev side's, and `project`, the
project side's, both there from the start. A project declares more rooms, each
on the project side, or changes which modules a room holds by name, in its
`Project.rooms` (`README.md` here, *Rooms*):

```python
project = Project(
    modules=Modules.default().add(Papers(), Refereeing()),
    rooms=Rooms()
    .edit(Room(name="project", modules=Selected().drop("refereeing")))
    .add(Room(name="referees", modules=Selected.only("refereeing"))),
)
```

What a room's modules decide is what reaches its sessions: their guidance, their
tools, their hooks on a session's events and the parts run in its room. What a
module does for the whole project (its shared parts, services, views and
commands, its packages and caches) doesn't depend on rooms.
"""

from typing import Literal, Self, override

from lup.core.declaration.errors import ProjectError
from lup.core.declaration.grammar import Drop, Edit, Layer, Named, Placed, listed
from lup.core.declaration.module import Module, Side
from lup.core.running.plan import CORE, DEV, Name, RoomPlan

PROJECT = "project"
"""The project side's room every project has: where the project is used."""


class Selected(Named[str]):
    """The modules a room holds, by their names, among the project's.

    `Selected.default()` is the modules serving the room's side, or both;
    `Selected.all()` every module of the project; `Selected.only(…)` those named.
    """


class Room(Layer, extra="forbid"):
    """A room of the project's: its name, and which of the project's modules its sessions get.

    `dev` is the dev side's; every other room is on the project side
    (`side`). A layer on the room of its name where one is below
    (`Rooms.edit`), as a profile's is.

    >>> Room(name="runs").side(), Room(name="dev").side()
    ('project', 'dev')
    """

    name: Name
    """How `Rooms`' verbs, `lup spawn --room` and a session's start name it."""
    modules: Selected = Selected.default()
    """The modules its sessions get, by name: those serving its side, unless it
    says otherwise. The core, and what it requires, are in every room."""

    def side(self) -> Literal["dev", "project"]:
        """Say which side of the project it's on: `dev` is the dev side's, every other room the project side's."""
        return "dev" if self.name == DEV else "project"


class Rooms(Named[Room]):
    """A project's rooms, each named by its name: `dev` and `project`, and those its declaration adds.

    `.add(Room(…))` adds one; `.edit(Room(name="dev", …))` changes the one of
    that name, field by field.
    """

    @override
    def named(self, entry: Room) -> str:
        return entry.name

    def edit(self, room: Room, why: str | None = None) -> Self:
        """Put `room` as a layer on the room of its name, which must be there."""
        return self.then(Edit(entry=room, why=why))

    @override
    def edited(self, below: Placed[Room], layer: Placed[Room]) -> Placed[Room]:
        """Return the room `below` with `layer`'s room on it, where it was."""
        return below.model_copy(update={"entry": layer.entry.over(below.entry)})


def standard() -> list[Room]:
    """Return the rooms every project has: `dev`, for its dev side, and `project`, for its project side."""
    return [Room(name=DEV), Room(name=PROJECT)]


def serves(side: Side, room: Literal["dev", "project"]) -> bool:
    """Say whether a module serving `side` serves a room on the side `room`.

    >>> serves("both", "dev"), serves("project", "dev"), serves("dev", "dev")
    (True, False, True)
    """
    return side == room or side == "both"


def furnished(rooms: Rooms, modules: list[Module]) -> list[RoomPlan]:
    """Resolve `rooms` over the rooms every project has, each room's modules among `modules`, the project's in its order.

    A room holds the modules serving its side unless its selection says
    otherwise, and always the core and the modules the core requires,
    transitively. Raise `ProjectError` where `dev` or `project` is dropped,
    where a room's selection names a module the project doesn't hold, drops
    the core or what it requires, or holds a module without one it requires.
    """
    placed = rooms.over(Rooms.default()).resolve(standard(), standard())
    resolved = rooms.ordered(placed)
    names = [each.name for each in resolved]
    gone = [each for each in [DEV, PROJECT] if each not in names]
    if gone:
        message = (
            f"every project has the rooms `{DEV}` and `{PROJECT}`, which its "
            f"rooms leave out {listed(gone)} of: `.edit` changes which modules "
            "one holds"
        )
        raise ProjectError(message, about=gone)
    return [room_of(each, modules) for each in resolved]


def room_of(room: Room, modules: list[Module]) -> RoomPlan:
    """Resolve `room`'s modules among `modules`, as `furnished` says."""
    side = room.side()
    known = [each.name for each in modules]
    defaults = [each.name for each in modules if serves(type(each).side, side)]
    chosen = room.modules.ordered(room.modules.resolve(defaults, known))
    by_name = {each.name: each for each in modules}
    always = [CORE, *closure(by_name.get(CORE), by_name)] if CORE in by_name else []
    dropped = [
        name
        for operation in room.modules.operations
        if isinstance(operation, Drop)
        for name in operation.names
        if name in always
    ]
    if dropped:
        message = (
            f"the room `{room.name}` drops {listed(dropped)}, which every room "
            "holds: the core, and what it requires"
        )
        raise ProjectError(message, about=[room.name, *dropped])
    held = list(dict.fromkeys([*always, *chosen]))
    unmet = [
        f"`{each}` requires `{required.name}`"
        for each in held
        for required in type(by_name[each]).requires
        if required.name not in held
    ]
    if unmet:
        message = (
            f"in the room `{room.name}`, {'; '.join(sorted(unmet))}, which it "
            "doesn't hold: add each to the room, or leave out what requires it"
        )
        raise ProjectError(message, about=[room.name])
    return RoomPlan(
        name=room.name,
        side=side,
        modules=[each for each in known if each in held],
    )


def closure(module: Module | None, by_name: dict[str, Module]) -> list[str]:
    """Name every module `module` requires, and what each of those requires, among `by_name`, which holds no cycle of requirements (`resolve` refuses one first)."""
    if module is None:
        return []
    direct = [each.name for each in type(module).requires if each.name in by_name]
    return list(
        dict.fromkeys(
            found
            for name in direct
            for found in [name, *closure(by_name[name], by_name)]
        )
    )
