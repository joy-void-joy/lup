"""The dashboard's socket: what the page sends the server, and what it's told.

The page says the token it was handed first (`Hello`), and which project the
socket is for, one socket for each project the dashboard serves; the server
then tells it that project's document's root view, kinds and layouts, and
every other project's layouts (`Opened`) and the draft as it
stands (`Drafted`), and answers each view the page watches (`Watch`) with its
blocks, or why it can't (`Answered`, `Unanswered`), and again once what it shows
changes. The page writes each comment and mark into the draft as it changes
(`Write`, `Mark`, `Erase`), and sends it (`Send`), told what went and what
stayed (`Delivered`), every page told the draft as it changes. The page's types are generated
from these, so the two can't disagree (`README.md` here, *The server*).
"""

from typing import Annotated, Literal

from pydantic import Field

from lup.core.shell.blocks import Blocks, Viewing
from lup.core.shell.draft import Comment, Draft, Marked
from lup.core.shell.layouts import Layout
from lup.core.shell.looks import Looks, Owned
from lup.core.types import Model


class Hello(Model):
    """The page's first frame: the token it was handed, and the project the socket is for."""

    kind: Literal["hello"] = "hello"
    token: str
    repository: str | None = None
    """The project whose views the socket reads and whose commands it runs, by
    its repository's name; none for the dashboard's home repository's."""


class Elsewhere(Model):
    """Another project the dashboard serves: its repository, and the layouts its modules declare, a tab each."""

    repository: str
    layouts: list[Owned[Layout]]


class Watch(Model):
    """Read a view, and again each time what it shows changes, under a number the page picks."""

    kind: Literal["watch"] = "watch"
    watch: int
    viewing: Viewing


class Unwatch(Model):
    """Stop reading the view watched under a number."""

    kind: Literal["unwatch"] = "unwatch"
    watch: int


class Write(Model):
    """Put a comment in the draft, in place of the one of its id where there's one: each edit of it, as it's made."""

    kind: Literal["write"] = "write"
    comment: Comment


class Mark(Model):
    """Put a verb marked on a block in the draft, in place of the mark of its id where there's one."""

    kind: Literal["mark"] = "mark"
    marked: Marked


class Erase(Model):
    """Take the comment or mark of an id out of the draft."""

    kind: Literal["erase"] = "erase"
    id: str


class Send(Model):
    """Send the draft: each comment and mark on its own."""

    kind: Literal["send"] = "send"


class Seen(Model):
    """Say a block of a view has been on the operator's screen: the server runs what being seen does, as the block offers it when the server reads the view (`Shown.sighted`)."""

    kind: Literal["seen"] = "seen"
    viewing: Viewing
    block: str
    """The block's id."""


type Sent = Annotated[
    Hello | Watch | Unwatch | Write | Mark | Erase | Send | Seen,
    Field(discriminator="kind"),
]
"""What the page sends the server."""


class Opened(Model):
    """What the page is told once its token is read: the document's root view, the kinds and layouts a project's modules declare, and the project's repository, which a layout's address names."""

    kind: Literal["opened"] = "opened"
    root: Viewing | None
    looks: Looks
    repository: str | None = None
    """The project's repository, by its name: a layout's address on the
    dashboard is its name after the repository's (`/lup-next/papers`); none
    where the dashboard serves no repository's, as a promise's."""
    elsewhere: list[Elsewhere] = []
    """Every other project the dashboard serves, with its layouts, told to the
    home repository's socket: the tabs beside the home repository's."""


class Answered(Model):
    """What a view watched answers."""

    kind: Literal["answered"] = "answered"
    watch: int
    blocks: Blocks


class Unanswered(Model):
    """Why a frame the page sent isn't answered: a view it can't read, or a frame the server can't."""

    kind: Literal["unanswered"] = "unanswered"
    watch: int | None
    """The watch it's about, where it's about one."""
    reason: str


class Drafted(Model):
    """The draft as it stands, told every page at its opening, every other page whenever one changes it, and every page after a send, so each shows the same."""

    kind: Literal["drafted"] = "drafted"
    draft: Draft


class Delivered(Model):
    """What came of a send: the parts that went, which leave the draft, and those that stayed in it, each saying why in the draft."""

    kind: Literal["delivered"] = "delivered"
    went: list[str]
    """The ids of the comments and marks that went."""
    stayed: list[str]
    """The ids of those that stayed in the draft."""
    held: list[str] = []
    """The ids of those the operator holds back, which the send left as they are."""


class Reviewed(Model):
    """What the next send would do with the draft, as the review in the page's window shows it, told every page at its opening and whenever the draft changes, the page that changed it among them."""

    kind: Literal["reviewed"] = "reviewed"
    review: Blocks
    """Where each part goes, and those held back: none where the draft holds
    nothing (`lup.core.environment.shell.review`)."""


type Told = Annotated[
    Opened | Answered | Unanswered | Drafted | Delivered | Reviewed,
    Field(discriminator="kind"),
]
"""What the server tells the page."""


class Read(Model):
    """What the page reads from the core and sends it: a view's answer, the kinds a project's modules declare, and every frame the socket carries, the page's types generated from its description (`described`)."""

    blocks: Blocks
    looks: Looks
    sent: Sent
    told: Told
