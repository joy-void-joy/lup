"""`Placed`: the core's views of what each path is, `lup role` and `lup roles`, read from the declaration where they're typed."""

import lup
from lup.core.doors.parties import Agent, Operator
from lup.core.doors.parts import Declared, Part
from lup.core.roles import Listing, Placing, Roles
from lup.core.shell.blocks import Blocks, Line, Span


class Placed(Part):
    """`lup role` and `lup roles`: what each path of a worktree is, by the roles its project's modules declare."""

    declared: Declared

    @lup.view(here=True)
    async def role(self, placing: Placing, by: Agent | Operator) -> Blocks:
        """Show what each path is, and the pattern saying so.

        Each path, from the worktree's root, a line: its role, the path, then
        the pattern that gives it the role, the last of those matching it in the
        declaration's order, and why. A path no pattern matches is production
        code; a file with a secret's name is protected whatever else matches it.
        """
        del by
        roles = Roles.declared(self.declared)
        return Blocks.of(
            *(
                Line(
                    id=f"path:{each}",
                    spans=[
                        Span(text=placed.role, tone="strong"),
                        Span(text=f"  {each}"),
                        Span(text=f"  {placed.pattern}: {placed.why}", tone="muted"),
                    ],
                )
                for each in placing.paths
                for placed in [roles.placed(each)]
            )
        )

    @lup.view(here=True)
    async def roles(self, listing: Listing, by: Agent | Operator) -> Blocks:
        """Show every role the project's modules declare, in order.

        Each pattern a line: its role, the pattern, and why, in the
        declaration's order, the files with a secret's name last. A path's role
        is the lowest pattern matching it, so a module declared later says more
        than one before it.
        """
        del listing, by
        return Blocks.of(
            *(
                Line(
                    id=f"pattern:{index}",
                    spans=[
                        Span(text=each.role, tone="strong"),
                        Span(text=f"  {each.pattern}"),
                        Span(text=f"  {each.why}", tone="muted"),
                    ],
                )
                for index, each in enumerate(Roles.declared(self.declared).entries)
            )
        )
