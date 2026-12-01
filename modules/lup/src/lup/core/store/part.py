"""The store's part: the door every module's code keeps its records through and reads them by, for its own repository, wherever it runs (`lup.store`).

It holds the store's database, so it runs in the store's own process, with
every other part holding it (`README.md` here, *The door*). What crosses is a
record as JSON: the store keeps a kind no class of its own declares, as a
project's own is, as the nearest kind it derives from, every field kept, and
the door's library side (`lup.core.store.door`) reads it back as the caller's
own class.
"""

from datetime import UTC, datetime
from typing import Literal

from pydantic import Field

import lup
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Agent, Codebase, Machine
from lup.core.doors.parts import Declared, Part, Parts
from lup.core.store.database import Database, Drawn
from lup.core.store.errors import StoreError
from lup.core.store.records import Edge, Node, Record, Recorded
from lup.core.types import JsonObject, Model
from lup.inbox.inbox import Inbox


class Lineage(Model, extra="ignore"):
    """What a record crossing the door says of its kind, read alone before it's read as a class: its kind, and the kinds it derives from."""

    kind: str
    ancestry: list[str] = []

    def of(self, kind: str | None) -> bool:
        """Say whether it's of `kind`, or derives from it; any kind for none."""
        return kind is None or kind == self.kind or kind in self.ancestry


class Recording(Model):
    """What a module's code keeps through the store's door: a node, or a version of one, with the edges drawn from it; or edges alone.

    Each record is its fields as JSON. Its repository, who wrote it and when
    are the store's to say, from who calls, whatever it holds.
    """

    node: JsonObject | None = None
    """The node: a new one where its key is 0, else a version of the node of
    its key."""
    numbered: bool = False
    """Whether the node's kind is cited by a number, as its class says: the
    store, holding no class of a project's own kind, reads it from here."""
    edges: list[JsonObject] = []
    """The edges to draw: from the node where one is kept, its key filling
    each one's source, else as each says."""
    by: Agent | None = None
    """The agent it's written by, one of the calling project's, whose call
    the module's code answers; none for the module's own record."""
    repository: str | None = None
    """The repository it's of, which the machine's own parts name; a project's
    code keeps its own alone, and names none or its own."""


class Kept(Model):
    """What the store kept: the node as kept, its key and number given, and each edge as drawn."""

    node: JsonObject | None = None
    edges: list[JsonObject] = []


class ByKey(Model):
    """The node of a key, as it stands, or every version of it."""

    looks: Literal["key"] = "key"
    key: int
    versions: bool = False
    """Every version, oldest first, rather than the latest alone."""


class ByName(Model):
    """The node of a name, as it stands."""

    looks: Literal["name"] = "name"
    name: str


class OfKind(Model):
    """Every node of the kind, as it stands, in the order first kept."""

    looks: Literal["kind"] = "kind"


class DrawnTo(Model):
    """The edges drawn to a node, in the order drawn."""

    looks: Literal["to"] = "to"
    target: int
    current: bool = False
    """With every edge drawn after each from the same node, for the caller
    to leave out those a later one replaced (`Edge.replaces`), which its own
    classes say."""


class DrawnFrom(Model):
    """The edges drawn from a node, in the order drawn."""

    looks: Literal["from"] = "from"
    source: int
    current: bool = False
    """With every edge drawn from the node, for the caller to leave out those
    a later one replaced."""


class Looking(Model):
    """What a module's code reads of the store through its door, of its own repository alone."""

    kind: str | None = None
    """The kind read, records of kinds deriving from it among them; none for
    any."""
    at: ByKey | ByName | OfKind | DrawnTo | DrawnFrom = Field(discriminator="looks")
    repository: str | None = None
    """The repository read, which the machine's own parts name; a project's
    code reads its own alone, and names none or its own."""


class Placed(Model):
    """An edge, and its place in the order drawn."""

    place: int
    edge: JsonObject


class Looked(Model):
    """What the store holds of what was asked, each record as JSON."""

    nodes: list[JsonObject] = []
    edges: list[Placed] = []
    later: list[Placed] = []
    """Each edge drawn from the nodes the edges asked for are drawn from, of
    any kind, where `current` asked: what the caller reads replacing by."""


class Store(Part):
    """The store's door, what every module's code keeps and reads its records through: holding the database, in the store's own process, one for the machine."""

    database: Database
    """The store's database."""
    declared: Declared
    """Every module of the project lup runs on the machine, for those keeping
    their records on the database directly, whose kinds only they keep."""

    def sealed(self) -> list[str]:
        """Return the kinds the door never keeps: those of every module with a part holding the store's database, which keeps them itself, the inbox's among them, and the operator's acts with them."""
        return [
            kind
            for module in self.declared.modules
            if any(each.holds().store for each in module.held(Parts))
            for each in module.held(Recorded)
            if (kind := each.declared()) is not None
        ]

    def repository(self, by: Codebase | Machine, named: str | None) -> str:
        """Return the repository a call reads or writes: a project's code's own, which it may name; the one the machine names.

        Raise `RefusedError` where a project's code names another, or the
        machine names none.
        """
        match by:
            case Codebase(repository=own) if named is None or named == own:
                return own
            case Codebase(repository=own):
                message = (
                    f"{own}'s code keeps and reads its own records alone, not {named}'s"
                )
                raise RefusedError(message, about=[str(named)])
            case Machine() if named is not None:
                return named
            case Machine():
                message = (
                    "the machine names the repository it keeps or reads records of"
                )
                raise RefusedError(message)

    def lineage(self, record: JsonObject) -> Lineage:
        """Return what `record` says of its kind, refusing one the door never keeps, nor one deriving from it (`sealed`)."""
        lineage = Lineage.model_validate(record)
        sealed = [
            each for each in [lineage.kind, *lineage.ancestry] if each in self.sealed()
        ]
        if sealed:
            message = (
                f"a `{lineage.kind}` is kept by the module keeping "
                f"{', '.join(f'`{each}`' for each in sealed)} alone, never "
                "through the store's door"
            )
            raise RefusedError(message, about=[lineage.kind])
        return lineage

    def drawn(self, record: JsonObject, stamps: JsonObject, repository: str) -> Edge:
        """Draw the edge `record` says, with the store's `stamps` over it, its ends `repository`'s, and return it as drawn."""
        lineage = self.lineage(record)
        reading = self.database.kinds.edge(lineage.kind, lineage.ancestry)
        edge = reading.model_validate({**record, **stamps})
        self.end(edge.source, repository)
        self.end(edge.target, repository)
        return self.database.drawn(edge)

    def end(self, key: int | None, repository: str) -> None:
        """Refuse an edge's end that isn't one of `repository`'s nodes."""
        if key is None:
            return
        found = self.database.found(key)
        if found is None or found.repository != repository:
            message = f"{repository} holds no node of key {key}"
            raise RefusedError(message, about=[str(key)])

    @lup.service
    async def record(self, recording: Recording, by: Codebase | Machine) -> Kept:
        """Keep a node and the edges drawn from it, or edges alone, of the caller's repository, in one transaction, and return them as kept.

        Their repository, who wrote them and when are the store's to say: the
        caller's repository, the agent it names, and the time it keeps them. Raise `RefusedError`
        where a record is of a kind only its own module keeps, an edge's end is
        another repository's, or the store can't keep it (a version before the
        last, a name another node holds, its kind refusing it).
        """
        repository = self.repository(by, recording.repository)
        stamps: JsonObject = {
            "repository": repository,
            "by": None
            if recording.by is None
            else Inbox(database=self.database, repository=repository)
            .agent(recording.by)
            .key,
            "at": datetime.now(UTC).isoformat(),
        }
        try:
            with self.database.writing():
                node = None
                if recording.node is not None:
                    lineage = self.lineage(recording.node)
                    reading = self.database.kinds.node(lineage.kind, lineage.ancestry)
                    node = self.database.kept(
                        reading.model_validate({**recording.node, **stamps}),
                        numbered=recording.numbered,
                    )
                ends: JsonObject = {} if node is None else {"source": node.key}
                edges = [
                    self.drawn(each, {**stamps, **ends}, repository)
                    for each in recording.edges
                ]
        except StoreError as refused:
            raise RefusedError(str(refused), about=refused.about) from refused
        return Kept(
            node=None if node is None else node.model_dump(mode="json"),
            edges=[each.model_dump(mode="json") for each in edges],
        )

    @lup.service
    async def records(self, looking: Looking, by: Codebase | Machine) -> Looked:
        """Read what's asked of the caller's repository: a node by its key or its name, or every version of one, every node of a kind, or the edges drawn to or from a node, each of the kind asked or one deriving from it.

        Nothing of another repository is read: a node of it reads as none, and
        an edge of it isn't among those drawn.
        """
        repository = self.repository(by, looking.repository)
        with self.database.together():
            match looking.at:
                case ByKey(key=key, versions=versions):
                    found = self.database.found(key)
                    nodes = (
                        []
                        if found is None
                        or found.repository != repository
                        or not self.of(found, looking.kind)
                        else self.database.versions(key)
                        if versions
                        else [found]
                    )
                    return Looked(
                        nodes=[each.model_dump(mode="json") for each in nodes]
                    )
                case ByName(name=name):
                    found = self.database.named(repository, name)
                    nodes = (
                        []
                        if found is None or not self.of(found, looking.kind)
                        else [found]
                    )
                    return Looked(
                        nodes=[each.model_dump(mode="json") for each in nodes]
                    )
                case OfKind():
                    return Looked(
                        nodes=[
                            each.model_dump(mode="json")
                            for each in self.database.nodes(repository, Node)
                            if self.of(each, looking.kind)
                        ]
                    )
                case DrawnTo(target=target, current=current):
                    drawn = self.own(self.database.to(target), repository)
                    sources = [] if not current else self.sources(drawn, looking.kind)
                    return self.looked(drawn, looking.kind, sources, repository)
                case DrawnFrom(source=source, current=current):
                    drawn = self.own(self.database.later(source, 0), repository)
                    return self.looked(
                        drawn, looking.kind, [source] if current else [], repository
                    )

    def of(self, record: Record, kind: str | None) -> bool:
        """Say whether `record` is of `kind`, or of a kind deriving from it; of any kind for none."""
        return kind is None or record.kind == kind or kind in record.ancestry

    def own(self, drawn: list[Drawn], repository: str) -> list[Drawn]:
        """Return the edges of `drawn` of `repository`, in their order."""
        return [each for each in drawn if each.edge.repository == repository]

    def sources(self, drawn: list[Drawn], kind: str | None) -> list[int]:
        """Return the nodes the edges of `drawn` of `kind` are drawn from, each once, in their order."""
        return list(
            dict.fromkeys(
                each.edge.source
                for each in drawn
                if each.edge.source is not None and self.of(each.edge, kind)
            )
        )

    def looked(
        self, drawn: list[Drawn], kind: str | None, sources: list[int], repository: str
    ) -> Looked:
        """Return the edges of `drawn` of `kind`, each with its place, and every edge of `repository` drawn from each of `sources`, for the caller to read what replaced what."""
        return Looked(
            edges=[
                Placed(place=each.place, edge=each.edge.model_dump(mode="json"))
                for each in drawn
                if self.of(each.edge, kind)
            ],
            later=[
                Placed(place=each.place, edge=each.edge.model_dump(mode="json"))
                for source in sources
                for each in self.own(self.database.later(source, 0), repository)
            ],
        )
