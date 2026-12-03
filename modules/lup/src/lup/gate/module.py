"""`Gate`: the module running every module's steps on a worktree's files, among lup's default modules."""

from typing import ClassVar

from lup.core.declaration.module import Module, Side
from lup.core.doors.parts import Parts
from lup.core.shell.kinds import Verb, Verbs
from lup.gate.checking import Gating
from lup.gate.guidance import Guide
from lup.gate.promises import GatePromises
from lup.gate.steps import Step, Steps

FORMAT = Step(
    name="format",
    command=["ruff", "format", "--check"],
    fix=["ruff", "format"],
    together=True,
)
"""Every Python file laid out as ruff's formatter lays it out, which its fix does."""
PROMISES = Step(name="promises", command=["pytest"], together=True)
"""The promises of the modules the declaration resolves to, and the examples in
docstrings, as the project's pytest settings collect them (`lup/core/testing/README.md`)."""
IMPORTS = Step(name="imports", command=["lint-imports"], together=True)
"""The project's import contracts, as its import-linter settings declare them."""
DECLARATION = Step(
    name="declaration",
    command=["python", "-m", "lup.core.environment.weighing"],
    together=True,
)
"""Loading the declaration, which every hook does, imports nothing beyond the
standard library, lup and what it needs, and the project's own code
(`lup.core.environment.weighing`)."""


class Gate(Module):
    """Every module's checks, run on a worktree."""

    name = "gate"
    side: ClassVar[Side] = "dev"
    """The gate checks the code a dev session writes."""
    verbs: Verbs = Verbs.of(Verb(name="check", says="Run the gate on this worktree."))
    """The verb its check is typed by: `lup check`, done to the worktree it's
    typed in."""
    steps: Steps = Steps.of(FORMAT, PROMISES, IMPORTS, DECLARATION)
    """Its own steps, checking what every project lup sets up has: its layout
    (`format`), its promises and docstring examples (`promises`), its import
    contracts (`imports`), and what loading its declaration imports
    (`declaration`)."""
    parts: Parts = Parts.of(Gating, Guide, GatePromises)
