"""`Project`: what a project declares, its modules above all, and its rooms.

Every part lives in a module, so reading one module says what it does; `Project`
holds the modules a project is made of, and the rooms saying which of them
reach which of its sessions (`README.md` here, *A project*, *Rooms*).
"""

from lup.core.declaration.module import Modules
from lup.core.declaration.rooms import Rooms
from lup.core.types import Model


class Project(Model, extra="forbid"):
    """A project's declaration: the modules it's made of, and its rooms.

    >>> Project() == Project(modules=Modules.default(), rooms=Rooms.default())
    True
    """

    modules: Modules = Modules.default()
    """The modules it's made of: lup's default ones, unless it says otherwise."""
    rooms: Rooms = Rooms.default()
    """Its rooms, each holding the modules its sessions get: `dev` and
    `project`, unless it says otherwise (`lup.core.declaration.rooms`)."""
