"""The caches a project's rooms share: directories kept for good, one each per project, for what's too large or too slow to fetch at every session's start.

A room's home goes when its session ends, so a toolchain fetched there is
fetched again by the next. A module declares a cache instead, a `Caches` field,
as it declares its rooms' packages: `Caches.of(Cache(name="elan",
variable="ELAN_HOME", programs="bin", why="Lean's toolchains, 3.3 GB each"))`.
Every room of the project holds every cache its modules declare, beside uv's,
in the directory the project's rooms share, and each room is told where with
the cache's variable, its programs first on the room's `PATH`
(`lup/machine/rooms/README.md`, *Caches*).

Every room of the project writes it, as every room writes the repository, so
the module's own code fills it, and locks what it fills: two sessions may start
at once. Nothing on the operator's machine runs what's in it.
"""

from pathlib import PurePosixPath
from typing import Annotated, Self, override

from pydantic import StringConstraints, model_validator

from lup.core.declaration.grammar import Named
from lup.core.declaration.profiles import DirectoryName
from lup.core.types import Model

type Variable = Annotated[str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")]
"""An environment variable's name: letters, digits and `_`, not starting with a
digit, as a shell takes one."""


class Cache(Model, extra="forbid"):
    """A directory every room of a project shares and keeps, by its name, and why."""

    name: DirectoryName
    """Its directory's name among the project's caches, which two modules
    declaring the same name share."""
    why: str
    variable: Variable | None = None
    """The environment variable a room is told where it is in, which the tools
    filling and reading it look for: `ELAN_HOME`. None tells no room."""
    programs: str | None = None
    """A directory within it, as a relative path, whose programs a room's `PATH`
    finds before the image's: `bin`. None adds nothing."""

    @model_validator(mode="after")
    def within(self) -> Self:
        """Refuse a directory of programs outside the cache: absolute, or climbing out of it."""
        if self.programs is None:
            return self
        path = PurePosixPath(self.programs)
        if path.is_absolute() or ".." in path.parts:
            message = (
                f"the cache `{self.name}` puts `{self.programs}` on the `PATH`, "
                "which isn't a directory within it: name one relative to it, "
                "such as `bin`"
            )
            raise ValueError(message)
        return self


class Caches(Named[Cache]):
    """The caches a module's rooms share, each by its name."""

    @override
    def named(self, entry: Cache) -> str:
        return entry.name
