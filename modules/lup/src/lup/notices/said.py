"""What the notices keep and say: each wait noticed, a notice to raise, what came of it, and what the desktop's notification server offers."""

from typing import Annotated

from annotated_types import Ge, Lt

from lup.core.types import Model
from lup.inbox.said import Waiting

type Key = Annotated[int, Ge(0), Lt(2**63)]
"""A number the store keeps: a key, or a count."""


class Nothing(Model):
    """Nothing: what a call taking nothing takes, and answers."""


class Wait(Model):
    """One wait on the operator: what makes something waiting on them the one it is, its number and the store's key it came to wait at (`lup.inbox.Waiting.since`)."""

    number: Key
    since: Key

    @classmethod
    def of(cls, waiting: Waiting) -> Wait:
        """Return the wait `waiting` is."""
        return cls(number=waiting.number, since=waiting.since)


class NoticedWait(Model):
    """A wait a notice told the operator of, and which notice, by its count."""

    wait: Wait
    notice: Key


class Noticed(Model):
    """What the notices have told the operator: each wait noticed that still waits, how many notices were raised, and why there are none, or no clicks, where that's so."""

    waits: list[NoticedWait] = []
    """Each wait noticed, while it still waits: one that's stopped waiting is
    dropped, since its answer, its withdrawal or its clearing stands for good."""
    notices: Key = 0
    """How many notices were raised, ever: each wait names the one it was in."""
    last: list[Wait] = []
    """What the last notice told of, whether it still waits or not."""
    off: str = ""
    """Why no notice is raised, as the machine said it: `notify-send` isn't
    there, where that's so; empty where notices are raised."""
    unclickable: str = ""
    """Why clicking a notice opens nothing, as the machine said it: `busctl` or
    `xdg-open` isn't there, where that's so; empty where a click can open the
    dashboard, as far as the notification server offers one."""


class Raising(Model):
    """A notice to raise on the operator's desktop: its summary, its body, and whether clicking it opens the dashboard."""

    summary: str
    body: str = ""
    opens: bool = False
    """Whether clicking it opens the dashboard: offered only where the
    notification server takes a click (`Offered.actions`)."""


class Raised(Model):
    """What came of a notice: whether the operator clicked it, and why it failed, where it did."""

    clicked: bool = False
    failed: str = ""


class Offered(Model):
    """What the desktop's notification server offers a notice: a click, which lup takes to open the dashboard, and markup in its body.

    Where it can't be asked, neither a click nor markup's absence is known: no
    click is offered, and the body is written as markup, as most servers read
    it, one that doesn't showing an escaped `&` as `&amp;`, which still reads.
    """

    actions: bool = False
    markup: bool = True


class Capabilities(Model):
    """What `busctl --json=short` prints of the notification server's capabilities: one array of strings, each a capability, as the freedesktop specification names them (`actions`, `body-markup`)."""

    data: list[list[str]] = []
