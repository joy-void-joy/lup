"""`Landing`: the module an agent finishing a piece lands it through, and the operator puts it on trial and accepts it, among lup's default modules."""

from datetime import timedelta
from typing import ClassVar

from lup.core.declaration.module import Module, Side
from lup.core.doors.parts import Parts
from lup.core.shell.blocks import Viewing
from lup.core.shell.kinds import FoldKind, Folds
from lup.core.shell.layouts import LUP, Placing, Placings, Viewed
from lup.core.store.records import Recorded
from lup.gate.module import Gate
from lup.landing.guidance import Guide
from lup.landing.landers import Landers
from lup.landing.landings import Landings, WaitsOnReview, WantsMerge
from lup.landing.promises import LandingPromises
from lup.review.module import Review


class Landing(Module):
    """A branch's review, its trial, and accepting it.

    The agent who wrote a branch puts it before the operator, whose yes puts it
    on trial in what their lup runs, and who accepts it onto the integration
    branch once they've lived with it. A branch lands once it holds the integration branch's tip and the gate
    passed on its files, so it needs the gate.

    The operator does both where they already look. A landing's item, in its
    agent's conversation, offers what can be done with it next, as what came
    of it lays it out again (`Landings.settled`): `lup done @12`, or Space d
    on it, says yes to it, and the same again accepts it once it's on trial.
    What runs and what's on trial shows under lup's own document (`panes`),
    each landing offering the same under the same keys.
    """

    name = "landing"
    side: ClassVar[Side] = "dev"
    """A dev session lands what it built for the operator's review."""
    requires: ClassVar[list[type[Module]]] = [Gate, Review]
    integration: str = "dev"
    """The branch work starts from and accepted work lands on, which only the
    operator's accept moves."""
    remote: str = "origin"
    """The remote the integration branch is read from and pushed to, by its
    name in the repository's configuration."""
    attempts: int = 15
    """How many times the queue tries a branch where what refused it isn't the
    branch's, as the project not open yet as the machine starts, before it
    says lup couldn't accept it: about ten minutes, as `pausing` spaces them."""
    pausing: timedelta = timedelta(minutes=1)
    """The longest the queue waits between two tries of one branch."""
    released: str = "main"
    """The branch a release lands on, which only the operator merges into: no
    branch of that name lands."""
    folds: Folds = Folds.of(
        FoldKind(
            name="landing",
            letter="g",
            called="landing",
            level=1,
            colour="orange",
            outlined=True,
        )
    )
    """A landing in what's on trial, its review under it."""
    panes: Placings = Placings.of(
        Placing(
            layout=LUP,
            column=1,
            pane=Viewed(name="trial", shows=Viewing.shown(Landings.trial)),
        )
    )
    """What runs and what's on trial, under lup's own document, where the
    operator sees it without looking for it: each landing waiting on them or
    on trial, offering its yes, its accept, its toggle and taking it off, of
    the project whose dashboard it's on."""
    kinds: Recorded = Recorded.of(WaitsOnReview, WantsMerge)
    """A landing's item, waiting on the operator in the agent's conversation."""
    parts: Parts = Parts.of(Landings, Landers, Guide, LandingPromises)
