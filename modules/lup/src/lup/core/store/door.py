"""The store's door, as a module's code calls it: keeping its records and reading them, typed as its own classes, wherever it runs (`lup.store`).

Each function is a call of the store's part (`Store.record`, `Store.records`),
carried to the store's own process, where the database is: called by a
project's code, of its own repository alone; by the machine's own parts, of the
repository each names. The names are the database's own (`kept`, `drawn`,
`found`, `named`, `nodes`, `versions`, `drawn_to`, `drawn_from`), which a part
holding the database calls on it directly, so what a module keeps reads alike
either way.

The store keeps a record of a kind it has no class for, as a project's own,
as the nearest kind it derives from, every field kept. So a kind's own code
runs here, where its class is: what a node can't be (`Node.refused`) and an
edge can't join (`Edge.refused`) is said before it's sent, and which edges a
later one replaced (`Edge.replaces`) is read as they come back. Each record is
read back as the class among the one asked for and those deriving from it that
declares its kind, else the nearest kind it derives from.
"""

from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Agent
from lup.core.doors.service import doorway
from lup.core.store.database import Drawn
from lup.core.store.part import (
    ByKey,
    ByName,
    DrawnFrom,
    DrawnTo,
    Lineage,
    Looked,
    Looking,
    OfKind,
    Placed,
    Recording,
    Store,
)
from lup.core.store.records import Edge, Node, Record
from lup.core.types import JsonObject, MutableModel


def known[R: Record](kind: type[R]) -> list[type[R]]:
    """Return `kind` and every class deriving from it loaded here, nearest first."""
    return [kind, *(each for base in kind.__subclasses__() for each in known(base))]


def read[R: Record](kind: type[R], record: JsonObject) -> R:
    """Read `record`, of `kind` or a kind deriving from it, as the class among those loaded here that declares its kind, else the nearest kind it derives from, else `kind`."""
    lineage = Lineage.model_validate(record)
    classes = known(kind)
    reading = next(
        (
            each
            for name in [lineage.kind, *lineage.ancestry]
            for each in classes
            if each.declared() == name
        ),
        kind,
    )
    return reading.model_validate(record)


async def looked(looking: Looking) -> Looked:
    """Return what the store holds of what `looking` asks."""
    with doorway():
        return await Store.records(looking)


async def kept[N: Node](
    node: N,
    *,
    by: Agent | None = None,
    drawn: list[Edge] | None = None,
    repository: str | None = None,
) -> N:
    """Keep `node`, as a new node where its key is 0, else as the latest version of its key, with the edges `drawn` from it, in one transaction, and return it as kept, its key and number given.

    Its repository, who wrote it and when are the store's to say: the
    caller's repository, or the one the machine's own parts name in
    `repository`; the agent `by` names, of the caller's project, whose call
    its code answers, or none for the module's own record; and when it's
    kept. Each edge in `drawn` is drawn from it, whatever its source says.
    Raise `RefusedError` where its kind refuses it (`Node.refused`), an edge
    refuses its ends, or the store refuses it: a kind only its own module
    keeps, an end of another repository, a version before the last, a name
    another node holds.
    """
    refusal = await refused(node)
    if refusal is not None:
        message = f"the store can't keep this `{node.kind}`: {refusal}"
        raise RefusedError(message, about=[node.kind])
    with doorway():
        answered = await Store.record(
            Recording(
                node=node.model_dump(mode="json"),
                numbered=type(node).numbered,
                edges=[each.model_dump(mode="json") for each in drawn or []],
                by=by,
                repository=repository,
            )
        )
    if answered.node is None:
        message = f"the store kept no `{node.kind}` where it was asked to"
        raise RefusedError(message, about=[node.kind])
    return type(node).model_validate(answered.node)


async def drawn[E: Edge](
    edge: E, *, by: Agent | None = None, repository: str | None = None
) -> E:
    """Draw `edge`, after every edge drawn before it, and return it as drawn.

    Who drew it, where and when are the store's to say, as for `kept`. Its
    ends are of the caller's repository. Raise `RefusedError` where its kind
    refuses its ends (`Edge.refused`), or the store refuses it.
    """
    target = await found(edge.target, repository=repository)
    if target is None:
        message = (
            f"the store holds no node of key {edge.target} to draw a `{edge.kind}` to"
        )
        raise RefusedError(message, about=[edge.kind])
    source = (
        None if edge.source is None else await found(edge.source, repository=repository)
    )
    refusal = edge.refused(source, target)
    if refusal is not None:
        message = f"the store can't draw a `{edge.kind}`: {refusal}"
        raise RefusedError(message, about=[edge.kind])
    with doorway():
        answered = await Store.record(
            Recording(
                edges=[edge.model_dump(mode="json")], by=by, repository=repository
            )
        )
    return type(edge).model_validate(answered.edges[0])


async def refused(node: Node) -> str | None:
    """Say why `node` can't be kept, as its kind says (`Node.refused`), reading what it names through the store's door; none where it can.

    A kind's refusal reads the store as a plain call, so it's run over what's
    been read so far, each node it asks for and isn't read yet read through
    the door, and run again, until it asks for nothing new: a refusal says
    the same of the same nodes.
    """
    if type(node).refused is Node.refused:
        return None
    read: dict[int, Node | None] = {}
    while True:
        asked = Asked(read=read)
        refusal = node.refused(asked.found)
        if not asked.missing:
            return refusal
        read = {
            **read,
            **{
                key: await found(key, repository=node.repository or None)
                for key in asked.missing
            },
        }


class Asked(MutableModel):
    """What a kind's refusal reads of the store: the nodes read so far, and those it asked for that aren't."""

    read: dict[int, Node | None]
    missing: list[int] = []

    def found(self, key: int) -> Node | None:
        """Return node `key` as read; none, noting it's missing, where it isn't read yet."""
        if key not in self.read:
            self.missing = [*self.missing, key]
            return None
        return self.read[key]


async def found[N: Node](
    key: int, kind: type[N] = Node, *, repository: str | None = None
) -> N | None:
    """Return the node of `key`, of `kind` or a kind deriving from it, as it stands; none where the caller's repository holds none.

    `Node` reads one of any kind, as the class loaded here declaring its kind.
    """
    answered = await looked(
        Looking(kind=kind.declared(), at=ByKey(key=key), repository=repository)
    )
    return next((read(kind, each) for each in answered.nodes), None)


async def named[N: Node](
    name: str, kind: type[N] = Node, *, repository: str | None = None
) -> N | None:
    """Return the node named `name`, of `kind` or a kind deriving from it, as it stands; none where the caller's repository holds none."""
    answered = await looked(
        Looking(kind=kind.declared(), at=ByName(name=name), repository=repository)
    )
    return next((read(kind, each) for each in answered.nodes), None)


async def nodes[N: Node](kind: type[N], *, repository: str | None = None) -> list[N]:
    """Return each node of `kind`, or of a kind deriving from it, as it stands, in the order first kept: every node of the caller's repository for `Node`."""
    answered = await looked(
        Looking(kind=kind.declared(), at=OfKind(), repository=repository)
    )
    return [read(kind, each) for each in answered.nodes]


async def versions[N: Node](
    key: int, kind: type[N] = Node, *, repository: str | None = None
) -> list[N]:
    """Return every version of the node of `key`, of `kind` or a kind deriving from it, oldest first; none where the caller's repository holds none."""
    answered = await looked(
        Looking(
            kind=kind.declared(),
            at=ByKey(key=key, versions=True),
            repository=repository,
        )
    )
    return [read(kind, each) for each in answered.nodes]


async def drawn_to[E: Edge](
    target: int,
    kind: type[E] = Edge,
    *,
    current: bool = False,
    repository: str | None = None,
) -> list[E]:
    """Return the edges of `kind`, or of a kind deriving from it, drawn to node `target`, in the order drawn: every edge for `Edge`.

    With `current`, those a later edge from the same node replaced
    (`Edge.replaces`) are left out, as the classes loaded here say.
    """
    answered = await looked(
        Looking(
            kind=kind.declared(),
            at=DrawnTo(target=target, current=current),
            repository=repository,
        )
    )
    return held(kind, answered, current=current)


async def drawn_from[E: Edge](
    source: int,
    kind: type[E] = Edge,
    *,
    current: bool = False,
    repository: str | None = None,
) -> list[E]:
    """Return the edges of `kind`, or of a kind deriving from it, drawn from node `source`, in the order drawn: every edge for `Edge`.

    With `current`, those a later one replaced (`Edge.replaces`) are left out,
    as the classes loaded here say.
    """
    answered = await looked(
        Looking(
            kind=kind.declared(),
            at=DrawnFrom(source=source, current=current),
            repository=repository,
        )
    )
    return held(kind, answered, current=current)


def held[E: Edge](kind: type[E], answered: Looked, *, current: bool) -> list[E]:
    """Return the edges `answered` holds, read as `kind`, but, where `current`, those an edge drawn later from the same node replaced."""
    later = [placed(Edge, each) for each in answered.later]

    def holds(drawn: Drawn) -> bool:
        return not any(
            each.place > drawn.place
            and each.edge.source == drawn.edge.source
            and each.edge.replaces(drawn.edge)
            for each in later
        )

    edges = [placed(kind, each) for each in answered.edges]
    return [
        edge
        for each in edges
        if (not current or holds(each)) and isinstance(edge := each.edge, kind)
    ]


def placed(kind: type[Edge], answered: Placed) -> Drawn:
    """Return the edge `answered` holds, read as `kind` or a class deriving from it, with its place."""
    return Drawn(place=answered.place, edge=read(kind, answered.edge))
