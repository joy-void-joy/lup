"""The lifecycle's promises: what the operator, and an agent, can count on of `lup start`, `lup stop`, `lup restart` and `lup status`.

What starting and stopping do is the loader's, in the process they're typed in,
which no promise reaches; these hold who's offered them and that nowhere else
answers them.
"""

import lup
from lup import Agent, Modules, Operator, Part, Project
from lup.core.testing import Refused, Testing


class LifecyclePromises(Part):
    """What the operator and an agent can count on of the machine's lifecycle on the command line."""

    @lup.scenario
    async def the_lifecycle_is_the_operators_alone(self, by: Testing) -> None:
        """The operator's help lists `start`, `restart` and `status` at `lup`'s top level, beside the `stop` verb; an agent's lists none of them, since they act on the operator's machine."""
        started = await by.started(Project(modules=Modules.default()))
        theirs = await started.typed(["--help"], Operator())
        agents = await started.typed(["--help"], by.any(Agent))
        assert theirs.listed is not None
        assert agents.listed is not None
        assert all(each in theirs.listed for each in ["start", "restart", "status"])
        assert "stop" in theirs.listed
        assert all(each not in agents.listed for each in ["start", "restart", "status"])

    @lup.scenario
    async def the_lifecycle_is_answered_where_its_typed(self, by: Testing) -> None:
        """A lifecycle command reaching the core's part, anywhere but `lup` where it's typed, is refused, naming it: nothing starts or stops a machine from a container."""
        started = await by.started(Project(modules=Modules.default()))
        command = by.any(bool)
        refused = (
            await started.run("core", "start", {}, Operator())
            if command
            else await started.view("core", "status", {}, Operator())
        )
        assert isinstance(refused, Refused)
        assert ("start" if command else "status") in refused.rejection.about
