"""What landing tells every dev session at its start: how a finished branch reaches the operator, and what comes of it."""

from string.templatelib import Template

import lup
from lup.core.doors.parts import Part
from lup.landing.landers import Landers
lazy from lup.landing.module import Landing


class Guide(Part):
    """What a dev session is told of landing its work."""

    module: Landing

    @lup.guidance
    async def landing(self) -> Template:
        """Say how a branch lands, what the operator's review does with it, and how one on trial is asked for."""
        return told(self.module.integration)


def told(integration: str) -> Template:
    """Return landing's section, the integration branch named `integration`."""
    return t"""## Landing

Whoever wrote a branch lands it, never the session that handed them the work, so what the operator says on it reaches the one who wrote it. **`{Landers.land}`** puts your finished branch before them, with what its merge will say: what changed and why, how it was tested. The gate has to have passed on its tip, everything committed. It needn't hold `{integration}`'s tip: lup merges it in and runs the gate on the merge itself, so you merge only where git can't, or where the merge fails the gate, and it says which. It returns once their review waits: their yes puts the branch on trial, running in their lup, and their comment reaches you, after which you land it again. Accepting it onto `{integration}` is theirs, later; where its merge fails then, you're told. A branch on trial isn't on `{integration}` yet, so one you start doesn't hold it: **`{Landers.want}`** asks for one you need, saying why.
"""
