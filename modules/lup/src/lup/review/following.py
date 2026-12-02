"""`Following`: the review's views, read from what the rooms' parts kept, never from a worktree."""

import lup
from lup.core.doors.parties import Agent, Operator
from lup.core.doors.parts import Declared, Part
from lup.core.roles import Roles
from lup.core.shell.blocks import Blocks, Line, Span, Ticking
from lup.core.store import door as store
from lup.review import WritesOf
from lup.review.records import FileWrite, Writes


def theirs(agent: Agent, version: Writes) -> bool:
    """Say whether `version` is a call of `agent`'s, or of a subagent of theirs: a subagent's id is made from their session's (`Agent.of`)."""
    return version.agent is not None and (
        version.agent == agent.id or version.agent.startswith(f"{agent.id}/")
    )


def how(write: FileWrite) -> str:
    """Say what a call did to a file: added it, removed it, or changed it."""
    if write.before is None:
        return "added"
    if write.after is None:
        return "removed"
    return "changed"


class Following(Part, project=True):
    """What an agent wrote, as their room's part kept it, call by call."""

    declared: Declared
    """The project's every module, for the roles they declare, which each file
    is shown with."""

    @lup.view
    async def writes(self, of: WritesOf, by: Agent | Operator) -> Blocks:
        """Show an agent's calls that changed files, newest first.

        Each call a line, its tool and when it finished, then each file it
        added, changed or removed, with the file's role: the agent's own calls
        and their subagents', in every worktree their session worked in, as
        their room's part kept them after each call.
        """
        del by
        roles = Roles.declared(self.declared)
        sessions = [
            each
            for each in await store.nodes(Writes)
            if each.session == of.agent.session
        ]
        versions = [
            version
            for each in sessions
            for version in await store.versions(each.key, Writes)
            if theirs(of.agent, version)
        ]
        newest = sorted(versions, key=lambda each: each.at, reverse=True)
        return Blocks.of(
            *(
                block
                for version in newest
                for block in [
                    Line(
                        id=f"call:{version.call}",
                        spans=[
                            Span(text=version.tool or "a call", tone="strong"),
                            Span(text=f"  {len(version.changed)} files  "),
                            Span(
                                text="",
                                tone="muted",
                                ticking=Ticking(since=version.at, said="{} ago"),
                            ),
                        ],
                    ),
                    *(
                        Line(
                            id=f"write:{version.call}:{write.path}",
                            spans=[
                                Span(text=f"  {how(write)}"),
                                Span(text=f"  {write.path}", tone="strong"),
                                Span(text=f"  {roles.of(write.path)}", tone="muted"),
                            ],
                        )
                        for write in version.changed
                    ),
                ]
            )
        )
