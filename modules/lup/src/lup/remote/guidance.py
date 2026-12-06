"""What `remote` tells every dev session at its start: that a push and a fetch go through the operator's credentials, and what the project lets a room ask of a remote, read from its settings."""

from string.templatelib import Template

import lup
from lup.core.declaration.grammar import listed
from lup.core.doors.parts import Part
lazy from lup.remote.module import Refs, Remote


class Guide(Part):
    """What a dev session is told of pushing and fetching."""

    module: Remote

    @lup.guidance
    async def remotes(self) -> Template:
        """Say how a push and a fetch leave the room, and what the declaration allows of them."""
        return told(self.module.allowed(), self.module.held(Refs))


def told(allowed: list[str], protected: list[str]) -> Template:
    """Return the section, a room allowed the actions `allowed` and never updating the refs `protected`."""
    let = joined([doing(each) for each in allowed])
    never = (
        f"{listed(protected)}, the integration branch or the release branch"
        if protected
        else "the integration branch or the release branch"
    )
    return t"""## Pushing and fetching

`git push` and `git fetch` go through the operator's credentials on their machine, since the room holds no key and no login, to the remotes the repository's `config` names. A room can't write `config`, so `git push -u` pushes but records no upstream; a plain `git push` pushes the current branch. This project lets a room {let}, and never update {never}, which move only by the operator. A refusal says why, and allowing more is the operator's call: ask rather than work around it.
"""


def doing(action: str) -> str:
    """Say what a room may do, as the section says it, given the action allowing it.

    >>> doing("delete-landed")
    "delete a branch once it's landed"
    """
    match action:
        case "fetch":
            return "fetch"
        case "push":
            return "push a branch forward"
        case "force-push":
            return "force a push"
        case "delete-landed":
            return "delete a branch once it's landed"
        case "delete-any":
            return "delete any branch"
        case other:
            return f"`{other}`"


def joined(said: list[str]) -> str:
    """Join what's said as a sentence lists it.

    >>> joined(["fetch", "push"]), joined(["fetch"]), joined([])
    ('fetch and push', 'fetch', 'do nothing')
    """
    if not said:
        return "do nothing"
    *first, last = said
    return f"{', '.join(first)} and {last}" if first else last
