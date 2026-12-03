"""What the gate tells every dev session at its start: how to run it, and when work is finished."""

from string.templatelib import Template

import lup
from lup.core.doors.parts import Part


class Guide(Part):
    """What a dev session is told of the gate."""

    @lup.guidance
    async def gate(self) -> Template:
        """Say how the gate is run, what a pass is recorded for, and that work is finished once it passes."""
        return told()


def told() -> Template:
    """Return the gate's section."""
    return t"""## The gate

`lup check`, typed in your worktree, runs the gate: every step the project's modules declare, from the worktree's root, every one even after one fails, so one run shows every failure. Work is finished when it passes. `--fix` runs each step's fix first, the formatter's among them. A pass is recorded for the files it passed on, as git would commit them, so checking or landing the same files again, in any worktree, runs nothing; `--again` runs it anyway.
"""
