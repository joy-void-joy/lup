"""The second lup's items and threads, read whole from the copy of its ledger, each with where it stands.

Their numbers are the second lup's, never this lup's inbox's: its `@12404` and
this lup's are two items. What the operator said on an item, and a
conversation's exchange, are read from the index, which holds every word of
the ledger already (`Index.said_on`, `Index.exchanged`). The ledger is read as
version 2 of its tables keeps it, read from the second lup's code
(`lup_ledger`, `lup_dev/inbox/`) and checked on the operator's own ledger, a
copy read on 2026-12-03:
- **An item** is an `inbox:item` node, its reason saying what it is. Where it
  stands is each edge drawn to it: `inbox:answered`, from the item answering
  it; `inbox:done`; `inbox:withdrawn`, with why; `inbox:decided`, an
  approval's yes or no, with the operator's comment; `inbox:superseded`, from
  the item in its place.
- **A thread** is a `ledger:thread` node: its name, its title, the thread it's
  under and the conversation holding it. Its body is its latest `ledger:body`
  edge's words, and where it stands its latest `ledger:done`, `ledger:parked`,
  `ledger:settled` or `ledger:reopened` edge. An item is in the thread its
  latest `ledger:in` edge, or `ledger:moved` edge moving it whole, names; one a
  part of which was moved to another thread is in that one too.
"""

from contextlib import contextmanager
from typing import Annotated, Literal, get_args
lazy from collections.abc import Generator
lazy from pathlib import Path

from pydantic import AwareDatetime, Field
from sqlalchemy import Connection, create_engine, select

from lup.core.types import Model
from lup.transcripts.ledger import EDGES, NODES, VERSIONS, Item, Party, parsed

type Standing = Literal[
    "answered",
    "done",
    "withdrawn",
    "decided",
    "superseded",
    "parked",
    "settled",
    "reopened",
]
"""What an edge drawn to an item or a thread says of where it stands."""

type ThreadStanding = Literal[
    "ledger:done", "ledger:parked", "ledger:settled", "ledger:reopened"
]
"""The kinds of edge saying where a thread stands, the latest winning."""

type Placing = Literal["ledger:in", "ledger:moved"]
"""The kinds of edge placing an item in a thread."""


class Thread(Model):
    """A thread as the ledger keeps it: its number, name and title, the thread it's under, and the conversation holding it."""

    number: int
    name: str | None = None
    title: str = ""
    parent: int | None = None
    holder: Party | None = None


class State(Model):
    """The state an `inbox:` edge carries, of the fields read here."""

    approved: bool | None = None
    comment: str = ""
    why: str = ""
    answer: int | None = None
    by: int | None = None


class Edge(Model):
    """An edge as the ledger keeps it, of the fields read here."""

    at: AwareDatetime
    by: Party | None = None
    source: int | None = None
    target: int
    text: str = ""
    why: str = ""
    to_try: str = ""
    part: int | None = None
    state: State = Field(default_factory=State)


class Stood(Model):
    """Where an item or a thread stood from a moment: what was said of it, by whom, the item it points at, and the words with it."""

    standing: Standing
    at: AwareDatetime
    by: Party | None = None
    item: int | None = None
    """The item answering it, or taking its place."""
    approved: bool | None = None
    """An approval's answer, where it's one."""
    words: str = ""
    """The operator's comment, why it was withdrawn, parked or reopened, or,
    where it's done, what to try."""


class Whole(Model):
    """An item read whole: the item, the thread it's in, and where it stood, oldest first."""

    item: Item
    thread: Thread | None = None
    stood: list[Stood] = []
    part: int | None = None
    """The part of it moved into the thread it's read in, where a part alone
    was."""


class Drawn(Model):
    """An edge drawn to a node, with its kind."""

    kind: str
    edge: Edge


class Placed(Model):
    """An item in a thread, by its number, and the part of it moved there, where a part alone was."""

    number: int
    part: int | None = None


class Body(Model):
    """A thread's body, as it was last written."""

    at: AwareDatetime
    by: Party | None = None
    text: str


class Numbered(Model):
    """Which of the second lup's items to read whole: by its number there, never this lup's inbox's."""

    number: Annotated[int, Field(ge=1)]


class Threading(Model):
    """Which of the second lup's threads to read: by its name or its number, and how many of its items at most, the latest."""

    thread: str
    """Its name, as `@name` cites it, or its number."""
    limit: Annotated[int, Field(ge=1)] = 30
    """The most items read whole, the latest; how many earlier ones there are
    is said."""


class Threaded(Model):
    """A thread read whole: where it stands, its body, the thread it's under, those under it, and its items, each whole, oldest first, the latest up to a limit."""

    thread: Thread
    parent: Thread | None = None
    body: Body | None = None
    stood: Stood | None = None
    under: list[Thread] = []
    items: list[Whole] = []
    earlier: int = 0
    """How many earlier items are in it, past the limit."""


@contextmanager
def connected(database: Path) -> Generator[Connection]:
    """Connect to the ledger's copy at `database`, closed as it's left."""
    engine = create_engine(f"sqlite:///{database}")
    try:
        with engine.connect() as connection:
            yield connection
    finally:
        engine.dispose()


def item_whole(database: Path, number: int) -> Whole | None:
    """Read the item numbered `number` whole from the ledger's copy at `database`: none where no item has that number."""
    with connected(database) as connection:
        return whole(connection, number)


def threads_named(database: Path, named: str) -> list[Thread]:
    """Return the threads `named` names in the ledger's copy at `database`, by its name, a leading `@` left out, or its number: several where repositories share a name."""
    with connected(database) as connection:
        return named_threads(connection, named)


def thread_whole(database: Path, thread: Thread, limit: int) -> Threaded:
    """Read `thread` whole from the ledger's copy at `database`, its latest `limit` items each whole."""
    with connected(database) as connection:
        body = latest_edge(connection, thread.number, ["ledger:body"])
        stood = latest_edge(
            connection, thread.number, list(get_args(ThreadStanding.__value__))
        )
        placed = items_in(connection, thread.number)
        shown = placed[-limit:]
        return Threaded(
            thread=thread,
            parent=None
            if thread.parent is None
            else thread_of(connection, thread.parent),
            body=None
            if body is None
            else Body(at=body.edge.at, by=body.edge.by, text=body.edge.text),
            stood=None if stood is None else standing(stood),
            under=under(connection, thread.number),
            items=[
                read.model_copy(update={"part": each.part})
                for each in shown
                if (read := whole(connection, each.number)) is not None
            ],
            earlier=len(placed) - len(shown),
        )


def whole(connection: Connection, number: int) -> Whole | None:
    """Read the item numbered `number` whole over `connection`: none where no item has that number."""
    record = node(connection, number, "inbox:item")
    item = None if record is None else parsed(Item, record)
    if item is None:
        return None
    held = holding(connection, number)
    return Whole(
        item=item,
        thread=None if held is None else thread_of(connection, held),
        stood=[
            stood
            for each in drawn(connection, number)
            if (stood := standing(each)) is not None
        ],
    )


def node(connection: Connection, number: int, kind: str) -> str | None:
    """Return the latest record of the node numbered `number`, where it's of `kind`; none where it isn't there."""
    return connection.execute(
        select(VERSIONS.c.record)
        .join(NODES, NODES.c.version == VERSIONS.c.version)
        .where(NODES.c.number == number, NODES.c.kind == kind)
    ).scalar()


def thread_of(connection: Connection, number: int) -> Thread | None:
    """Return the thread numbered `number`; none where no thread has it."""
    record = node(connection, number, "ledger:thread")
    return None if record is None else parsed(Thread, record)


def named_threads(connection: Connection, named: str) -> list[Thread]:
    """Return the threads `named` names, by its name, a leading `@` left out, or its number."""
    name = named.removeprefix("@")
    numbers = connection.execute(
        select(NODES.c.number).where(
            NODES.c.kind == "ledger:thread",
            NODES.c.number == int(name)
            if name.isascii() and name.isdigit()
            else NODES.c.name == name,
        )
    ).scalars()
    return [
        thread
        for each in numbers
        if (thread := thread_of(connection, each)) is not None
    ]


def under(connection: Connection, number: int) -> list[Thread]:
    """Return the threads under the thread numbered `number`, in the order made."""
    records = connection.execute(
        select(VERSIONS.c.record)
        .join(NODES, NODES.c.version == VERSIONS.c.version)
        .where(NODES.c.kind == "ledger:thread")
        .order_by(NODES.c.number)
    ).scalars()
    return [
        thread
        for record in records
        if (thread := parsed(Thread, record)) is not None and thread.parent == number
    ]


def drawn(connection: Connection, target: int) -> list[Drawn]:
    """Return every edge drawn to `target`, with its kind, in the order drawn, but one not read as an edge."""
    rows = connection.execute(
        select(EDGES.c.kind, EDGES.c.record)
        .where(EDGES.c.target == target)
        .order_by(EDGES.c.drawn)
    ).all()
    return [
        Drawn(kind=kind, edge=edge)
        for kind, record in rows
        if (edge := parsed(Edge, record)) is not None
    ]


def latest_edge(connection: Connection, target: int, kinds: list[str]) -> Drawn | None:
    """Return the latest edge of one of `kinds` drawn to `target`; none where none was."""
    found = [each for each in drawn(connection, target) if each.kind in kinds]
    return found[-1] if found else None


def placements(connection: Connection) -> list[Edge]:
    """Return every edge placing an item in a thread, in the order drawn: each `ledger:in`, and each `ledger:moved`, its part where it moved a part alone."""
    rows = connection.execute(
        select(EDGES.c.record)
        .where(EDGES.c.kind.in_(get_args(Placing.__value__)))
        .order_by(EDGES.c.drawn)
    ).scalars()
    return [edge for record in rows if (edge := parsed(Edge, record)) is not None]


def holding(connection: Connection, number: int) -> int | None:
    """Return the thread the item numbered `number` is in: the one its latest edge placing it whole names; none where none does."""
    placed = connection.execute(
        select(EDGES.c.record)
        .where(EDGES.c.kind.in_(get_args(Placing.__value__)), EDGES.c.source == number)
        .order_by(EDGES.c.drawn)
    ).scalars()
    wholly = [
        edge
        for record in placed
        if (edge := parsed(Edge, record)) is not None and edge.part is None
    ]
    return wholly[-1].target if wholly else None


def items_in(connection: Connection, thread: int) -> list[Placed]:
    """Return each item in the thread numbered `thread`, oldest first: those its latest edge placing them whole puts there, and those a part of which was moved there, with the part."""
    edges = placements(connection)
    latest = {each.source: each.target for each in edges if each.part is None}
    parts = {
        each.source: each.part
        for each in edges
        if each.part is not None and each.target == thread
    }
    placed = {
        **{each: part for each, part in parts.items() if each is not None},
        **{
            each: None
            for each, target in latest.items()
            if each is not None and target == thread
        },
    }
    return [Placed(number=each, part=placed[each]) for each in sorted(placed)]


def standing(drawn: Drawn) -> Stood | None:
    """Return what an edge says of where what it's drawn to stands; none where it says nothing of it."""
    edge, state = drawn.edge, drawn.edge.state
    match drawn.kind:
        case "inbox:answered":
            item = state.answer or edge.source
            return Stood(standing="answered", at=edge.at, by=edge.by, item=item)
        case "inbox:superseded":
            item = state.by or edge.source
            return Stood(standing="superseded", at=edge.at, by=edge.by, item=item)
        case "inbox:decided":
            return Stood(
                standing="decided",
                at=edge.at,
                by=edge.by,
                approved=state.approved,
                words=state.comment,
            )
        case "inbox:withdrawn":
            why = state.why or edge.why
            return Stood(standing="withdrawn", at=edge.at, by=edge.by, words=why)
        case "inbox:done":
            return Stood(standing="done", at=edge.at, by=edge.by)
        case "ledger:done":
            return Stood(standing="done", at=edge.at, by=edge.by, words=edge.to_try)
        case "ledger:parked":
            return Stood(standing="parked", at=edge.at, by=edge.by, words=edge.why)
        case "ledger:settled":
            return Stood(standing="settled", at=edge.at, by=edge.by, words=edge.why)
        case "ledger:reopened":
            return Stood(standing="reopened", at=edge.at, by=edge.by, words=edge.why)
        case _:
            return None
