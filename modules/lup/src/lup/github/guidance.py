"""What `github` tells every dev session at its start: that GitHub is reached through lup's tools, and which they are.

Every tool is named, whatever the declaration allows: a call the declaration
doesn't allow is refused, saying so, and a section naming fewer would have to
spell each action's tools a second time.
"""

from string.templatelib import Template

import lup
from lup.core.doors.parts import Part
from lup.github.forge import Forge


class Guide(Part):
    """What a dev session is told of GitHub."""

    @lup.guidance
    async def github(self) -> Template:
        """Say that GitHub is reached through lup's tools, in the operator's name, and name each."""
        return told()


def told() -> Template:
    """Return the section."""
    return t"""## GitHub

GitHub is reached through lup's tools, with the operator's login, so whatever you post is in their name; the room has no `gh`. `{Forge.read_issue}` and `{Forge.find_issues}` read and search the issues and pull requests of any repository their login reads. On this repository they also `{Forge.file_issue}`, `{Forge.edit_issue}`, `{Forge.close_issue}` and `{Forge.reopen_issue}`, `{Forge.comment}` and `{Forge.edit_comment}`, and open a `{Forge.pull_request}` from a pushed branch, a draft marked ready with `{Forge.ready_pull_request}`. Nothing merges or approves: either would put their name on a decision they didn't make.
"""
