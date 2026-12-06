"""`Inbox`: the module of parties, concerns and piles, and what's said between them, which the core requires."""

from typing import ClassVar

from lup.core.declaration.module import Module, Side
from lup.core.doors.parts import Parts
from lup.core.shell.kinds import FoldKind, Folds, Tone, Tones
from lup.core.store.records import Recorded
from lup.inbox.guidance import Guide
from lup.inbox.part import Inboxes, Speaking
from lup.inbox.promises import InboxPromises
from lup.inbox.records import EDGES, NODES


class Inbox(Module):
    """Parties, concerns and piles, and what's said between them.

    The inbox's store, an agent's tools for saying something, and the
    operator's views and commands, typed `lup inbox …`: a module of its own,
    which the core requires, so a project edits or replaces it as any module
    but can't drop it (`README.md` here).
    """

    name = "inbox"
    side: ClassVar[Side] = "both"
    """Every session reaches the operator through it, on either side."""
    parts: Parts = Parts.of(Inboxes, Speaking, Guide, InboxPromises)
    folds: Folds = Folds.of(
        FoldKind(
            name="concern",
            letter="c",
            called="concern",
            level=1,
            colour="cyan",
            outlined=True,
        ),
        FoldKind(
            name="friction",
            letter="r",
            called="friction",
            level=1,
            colour="purple",
            outlined=True,
        ),
        FoldKind(
            name="item",
            letter="i",
            called="item",
            level=2,
            starts_open=True,
            colour="info",
            outlined=True,
            ruled=True,
        ),
        FoldKind(name="cleared", letter="d", called="cleared", level=5),
    )
    """A concern, and a friction, a concern opened by what got in an agent's
    way, its letter and colour in the margin saying which it is; an item, its
    words under its number and kind, open, so the outline lists it and the
    header says which one the cursor is in; and what's been cleared in a buffer or a
    concern, set aside at its end, closed."""
    tones: Tones = Tones.of(
        Tone(name="concern", like="strong", slanted=True),
        Tone(name="agent-running", colour="ok"),
        Tone(name="agent-waiting", colour="orange", weight="bold"),
        Tone(name="agent-idle", like="muted"),
        Tone(name="agent-ended", like="muted", weight="dim"),
    )
    """A concern's title, set forward and slanted, as the second lup's were, so
    a concern never reads as a party's name; and how an agent stands, as their
    line says it: at work, waiting on the operator, idle, ended; each the
    state's name after `agent-`."""
    kinds: Recorded = Recorded.of(*NODES, *EDGES)
    """The kinds of record the inbox keeps in the store."""
