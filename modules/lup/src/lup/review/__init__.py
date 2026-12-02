"""The review: what agents change while they work, recorded call by call in their own rooms, for the operator to follow, mark and hold.

`Review` is a module of its own among lup's default modules; its reasons are in
`README.md` here. What its views are given is here, for whoever reads them.
"""

from lup.core.doors.parties import Agent
from lup.core.types import Model


class WritesOf(Model):
    """Whose writes to show: an agent, with the subagents of theirs."""

    agent: Agent


__all__ = ["WritesOf"]
