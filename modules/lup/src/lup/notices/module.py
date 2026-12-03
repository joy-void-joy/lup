"""`Notices`: the module of the desktop's notices of what comes to wait on the operator, which the home repository's declaration selects beside `Hosting`."""

from datetime import timedelta
from typing import ClassVar

from lup.core.declaration.module import Module, Side
from lup.core.doors.parts import Parts
from lup.notices.desktop import Clicks, Desktop
from lup.notices.noticing import Noticing
from lup.notices.promises import NoticesPromises


class Notices(Module):
    """A notice on your desktop when something waits on you.

    In any repository the machine runs: who and what, in a line, what comes
    together in one notice. Its parts run on your machine, as `Hosting`'s
    do, so the home repository's declaration selects it beside `Hosting`; a
    project's doesn't.
    """

    name = "notices"
    side: ClassVar[Side] = "both"
    """What waits on you comes from either side of every project."""
    parts: Parts = Parts.of(Noticing, Desktop, Clicks, NoticesPromises)
    sweeping: timedelta = timedelta(seconds=2)
    """How often the machine reads what waits on you: what came to wait is
    noticed at the first read after it."""
    gathering: timedelta = timedelta(seconds=3)
    """How long what comes to wait gathers before its notice is raised, so what
    comes together, as several subagents ending at once, is one notice."""
    spacing: timedelta = timedelta(minutes=1)
    """The least time from one notice to the next: what comes meanwhile waits
    for the next, which says it all, so a steady stream is one notice a while
    rather than one each."""
    listed: int = 5
    """How many a notice of several says, a line each: the rest it counts, and
    every one is in the dashboard."""
    clickable: timedelta = timedelta(hours=1)
    """How long a notice offering a click still opens the dashboard as it's
    clicked: `notify-send` waits for the click that long, then is ended."""
