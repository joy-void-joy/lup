"""Presets: the sets of lup's modules `lup new` and `lup init` offer a project's declaration to select, each by its name with a line saying what it is, and `custom` after them, picking each.

A preset names the modules it selects beyond those every project holds, the
core and what it requires; or none, for lup's defaults as they change
(`Modules.default()`). `Core.presets` lists those offered, in the order offered,
which a layer changes as any field (`README.md` here, *Modules*).
"""

from typing import override

from lup.core.declaration.grammar import Named
from lup.core.setup.skeleton import ProjectName
from lup.core.setup.templates import Described
from lup.core.types import Model

CUSTOM = "custom"
"""The word offered after the presets: picking each module, among those lup
ships."""


class Preset(Model):
    """A set of lup's modules a project's declaration selects: offered by its name and a line saying what it is, naming the modules beyond those every project holds, or none for lup's defaults."""

    name: ProjectName
    """Its name, as `--modules` takes it: lowercase words joined by `-`."""
    description: Described
    """What it is, as the question offering it says."""
    modules: list[str] | None = None
    """The modules it selects, by name, beside the core and those it requires,
    which every project holds; none for lup's defaults, as they change."""


class Presets(Named[Preset]):
    """The presets `lup new` and `lup init` offer, each by its name, in the order offered."""

    @override
    def named(self, entry: Preset) -> str:
        return entry.name


LEAN = Preset(
    name="lean",
    description="the core and the inbox: agents and you, nothing more",
    modules=[],
)
"""The fewest: the core and what it requires, which every project holds."""

DEFAULTS = Preset(
    name="default", description="lup's defaults: the gate, landing, GitHub and more"
)
"""lup's default modules, as they change: what a project selects unless another
is picked."""
