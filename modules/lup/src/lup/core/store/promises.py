"""The store's promises: what a module keeping records can count on.

Each is checked through the harness, as lup's start resolves a declaration
(`README.md` here).
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Literal, override

import lup
from lup import (
    Agent,
    Codebase,
    Edge,
    JsonObject,
    LupError,
    Model,
    Module,
    Modules,
    Node,
    Operator,
    Part,
    Parts,
    Project,
    ProjectError,
    Recorded,
)
from lup.core.store import Database, Kinds
from lup.core.testing import Accepted, Refused, Testing, raises


class Note(Node):
    """A note an example module keeps."""

    kind: str = "example:note"
    text: str = ""


class Remark(Note):
    """A remark: a note of a kind only the code writing it knows, as a project's own kind is to a store running lup's code alone."""

    kind: str = "example:remark"
    said: str = ""


class About(Edge):
    """A note drawn to what it's about."""

    kind: str = "example:about"


class Pointing(About):
    """A note pointing at what it's about: an edge of a kind only the code drawing it knows."""

    kind: str = "example:pointing"


class Notes(Module):
    """Keeping notes: an example module declaring a kind of record."""

    name = "notes"
    kinds: Recorded = Recorded.of(Note)


class Jottings(Module):
    """Jottings, declaring the same kind as `Notes`.

    Keeping jottings, as notes: an example module declaring the same kind as `Notes`.
    """

    name = "jottings"
    kinds: Recorded = Recorded.of(Note)


class Page(Node):
    """A page jots are on: a kind no module declares, as a project's own kind is to the store, which runs lup's code alone."""

    kind: str = "example:page"


class Jot(Node):
    """A jot on a page, of a kind no module declares."""

    kind: str = "example:jot"
    text: str = ""
    count: int = 0


class On(Edge):
    """A jot, drawn to the page it's on."""

    kind: str = "example:on"


class Pin(Edge):
    """A jot pinned to a page: a later pin of a jot replaces the one before."""

    kind: str = "example:pin"

    @override
    def replaces(self, earlier: Edge) -> bool:
        """Replace an earlier pin of the same jot."""
        return isinstance(earlier, Pin)


class Margin(Node):
    """A note in the margin of a page, which refuses to be in the margin of nothing."""

    kind: str = "example:margin"
    page: int

    @override
    def refused(self, found: Callable[[int], Node | None]) -> str | None:
        """Refuse a margin of no page the store holds."""
        return (
            None if isinstance(found(self.page), Page) else "it's in no page's margin"
        )


class Jotting(Model):
    """What to jot."""

    text: str
    count: int


class Jotted(Model):
    """A jot as kept, and the page it's on."""

    jot: int
    page: int


class Looking(Model):
    """A jot to read, and a page to pin it to."""

    jot: int
    page: int


class Jots(Model):
    """What reads back of a jot through the store's door."""

    found: Jot | None
    versions: list[Jot]
    every: list[Jot]
    on: list[On]
    writer: str | None
    """The kind of the node of who wrote it."""


class Pins(Model):
    """The pins of a jot, every one and those standing."""

    every: list[Pin]
    current: list[Pin]


class Jotter(Part, project=True):
    """Jotting on pages through the store's door, as a project's own module keeps its records: the project's own part, which an agent's tools hand what they made to."""

    @lup.tool
    async def jot(self, jotting: Jotting, by: Agent) -> Jotted:
        """Jot something down on a new page."""
        page = await lup.store.kept(Page())
        jot = await lup.store.kept(
            Jot(text=jotting.text, count=jotting.count),
            by=by,
            drawn=[On(target=page.key)],
        )
        changed = jot.model_copy(update={"count": jotting.count + 1})
        await lup.store.kept(changed, by=by)
        return Jotted(jot=jot.key, page=page.key)

    @lup.tool
    async def jots(self, looking: Looking, by: Agent) -> Jots:
        """Read a jot back."""
        del by
        found = await lup.store.found(looking.jot, Jot)
        writer = (
            None
            if found is None or found.by is None
            else await lup.store.found(found.by)
        )
        return Jots(
            found=found,
            versions=await lup.store.versions(looking.jot, Jot),
            every=await lup.store.nodes(Jot),
            on=await lup.store.drawn_from(looking.jot, On),
            writer=None if writer is None else writer.kind,
        )

    @lup.tool
    async def pin(self, looking: Looking, by: Agent) -> Pins:
        """Pin a jot to a page, twice."""
        for _ in range(2):
            await lup.store.drawn(Pin(source=looking.jot, target=looking.page), by=by)
        return Pins(
            every=await lup.store.drawn_to(looking.page, Pin),
            current=await lup.store.drawn_to(looking.page, Pin, current=True),
        )

    @lup.tool
    async def margin(self, looking: Looking, by: Agent) -> str:
        """Note in a page's margin."""
        kept = await lup.store.kept(Margin(page=looking.page), by=by)
        return str(kept.key)


class Jotters(Module):
    """Jotting on pages, through the store's door.

    An example module keeping kinds of its own through the store's door, none
    of which it declares, as the store runs no project's code.
    """

    name = "jotters"
    parts: Parts = Parts.of(Jotter)


class Scribbler(Part):
    """Scribbling on a page from a session's room, the agent's own code, which keeps no record."""

    @lup.tool
    async def scribble(self, jotting: Jotting, by: Agent) -> Jotted:
        """Scribble something on a new page."""
        del by
        page = await lup.store.kept(Page())
        jot = await lup.store.kept(Jot(text=jotting.text), drawn=[On(target=page.key)])
        return Jotted(jot=jot.key, page=page.key)


class Scribbling(Module):
    """Scribbling on pages, from a session's room."""

    name = "scribbling"
    parts: Parts = Parts.of(Scribbler)


class Read(Model, extra="ignore"):
    """What the store's door answers a read, as its JSON."""

    nodes: list[JsonObject] = []


class Sealed(Model):
    """A kind of the inbox's, which keeps its records on the database directly, and another repository than the one a promise starts."""

    kind: Literal["inbox:concern", "inbox:cleared", "inbox:answer", "inbox:item"]
    repository: Literal["elsewhere", "harness"]


class UndoneError(LupError):
    """What a promise raises in a transaction, to roll it back."""


class StorePromises(Part):
    """What a module keeping records in the store can count on."""

    @lup.scenario
    async def a_kind_of_record_is_one_modules(self, by: Testing) -> None:
        """A kind of record two modules declare fails the load, naming both, rather than one module reading the other's records as its own."""
        await by.started(Project(modules=Modules.default().add(Notes())))
        with raises(ProjectError) as refused:
            await by.started(
                Project(modules=Modules.default().add(Notes(), Jottings()))
            )
        about = refused.raised().about
        assert "notes" in about
        assert "jottings" in about

    @lup.scenario
    async def a_write_rolled_back_is_never_read(self, by: Testing) -> None:
        """What a transaction wrote, then rolled back, reads as never written, even where it was read before the rollback."""
        database = Database.opened(":memory:", Kinds(nodes=[Note]))
        written = Note(
            repository="notes",
            by=None,
            at=datetime(2026, 1, 1, tzinfo=UTC),
            text=by.any(str),
        )
        with raises(UndoneError), database.writing():
            kept = database.kept(written)
            assert database.nodes("notes", Note) == [kept]
            message = "rolled back"
            raise UndoneError(message)
        assert database.nodes("notes", Note) == []
        database.close()

    @lup.scenario
    async def a_kind_unknown_reads_as_what_it_derives_from(self, by: Testing) -> None:
        """A record of a kind no class the store reads declares, as a project's own is to the store, reads as the nearest kind it derives from that one does, every field it was kept with kept, and a read of that kind finds it among its own."""
        database = Database.opened(":memory:", Kinds(nodes=[Note], edges=[About]))
        at = datetime(2026, 1, 1, tzinfo=UTC)
        remark = Remark(repository="notes", at=at, text=by.any(str), said=by.any(str))
        kept = database.kept(remark)
        noted = database.kept(Note(repository="notes", at=at))
        database.drawn(
            Pointing(repository="notes", at=at, source=kept.key, target=noted.key)
        )
        found = database.found(kept.key)
        assert isinstance(found, Note)
        assert Remark.model_validate(found.model_dump()) == kept
        assert kept.key in [each.key for each in database.every(Note)]
        assert [each.kind for each in database.drawn_of(About)] == [Pointing.declared()]
        database.close()

    @lup.scenario
    async def a_record_kept_through_the_door_reads_back_as_kept(
        self, by: Testing
    ) -> None:
        """A module's record kept through the store's door, of a kind the store has no class for, reads back through it as the module's own class, as its latest version kept, every version in order, among its kind's nodes and with the edges drawn from it, written by the agent whose call the module's code answered."""
        started = await by.started(Project(modules=Modules.default().add(Jotters())))
        jotting = by.any(Jotting)
        agent = by.any(Agent)
        jotted = await started.call("jot", jotting, agent)
        assert isinstance(jotted, Accepted)
        assert isinstance(jotted.output, Jotted)
        read = await started.call(
            "jots", Looking(jot=jotted.output.jot, page=jotted.output.page), agent
        )
        assert isinstance(read, Accepted)
        assert isinstance(read.output, Jots)
        jots = read.output
        assert jots.found is not None
        assert (jots.found.text, jots.found.count) == (jotting.text, jotting.count + 1)
        first, latest = jots.versions
        assert (first.count, latest.count) == (jotting.count, jotting.count + 1)
        assert jotted.output.jot in [each.key for each in jots.every]
        assert jotted.output.page in [each.target for each in jots.on]
        assert jots.writer == "inbox:agent"

    @lup.scenario
    async def a_kinds_own_rules_hold_through_the_door(self, by: Testing) -> None:
        """A kind's own rules hold through the store's door, where the store has no class for it: what it refuses is never kept, and what a later edge replaces isn't current."""
        started = await by.started(Project(modules=Modules.default().add(Jotters())))
        agent = by.any(Agent)
        jotted = await started.call("jot", by.any(Jotting), agent)
        assert isinstance(jotted, Accepted)
        assert isinstance(jotted.output, Jotted)
        page, jot = jotted.output.page, jotted.output.jot
        pinned = await started.call("pin", Looking(jot=jot, page=page), agent)
        assert isinstance(pinned, Accepted)
        assert isinstance(pinned.output, Pins)
        assert len(pinned.output.every) == 2
        assert len(pinned.output.current) == 1
        noted = await started.call("margin", Looking(jot=jot, page=page), agent)
        assert isinstance(noted, Accepted)
        nowhere = await started.call("margin", Looking(jot=jot, page=jot), agent)
        assert isinstance(nowhere, Refused)
        assert "example:margin" in nowhere.rejection.about

    @lup.scenario
    async def a_project_reads_and_writes_its_own_records_alone(
        self, by: Testing
    ) -> None:
        """A project's code reads and writes its own repository's records alone through the store's door: another's node reads as none, an edge to it is refused, and naming another repository is refused."""
        started = await by.started(
            Project(modules=Modules.default().add(Jotters())), repository="jotting"
        )
        jotted = await started.call("jot", by.any(Jotting), by.any(Agent))
        assert isinstance(jotted, Accepted)
        assert isinstance(jotted.output, Jotted)
        jot = jotted.output.jot
        other = Codebase(repository=by.any(Sealed).repository)
        read = await started.serve(
            "records", {"at": {"looks": "key", "key": jot}}, other
        )
        assert isinstance(read, Accepted)
        assert Read.model_validate_json(read.answer()).nodes == []
        named = await started.serve(
            "records",
            {"at": {"looks": "key", "key": jot}, "repository": "jotting"},
            other,
        )
        assert isinstance(named, Refused)
        drawn = await started.serve(
            "record", {"edges": [{"kind": "example:on", "target": jot}]}, other
        )
        assert isinstance(drawn, Refused)

    @lup.scenario
    async def the_door_keeps_no_kind_its_module_keeps_itself(self, by: Testing) -> None:
        """The store's door never keeps a record of a kind a module keeping its records on the database directly declares, the inbox's and so the operator's acts among them, nor one of a kind deriving from one, nor a record it says is by the operator."""
        started = await by.started(Project(modules=Modules.default()))
        code = Codebase(repository="harness")
        sealed = by.any(Sealed).kind
        kept = await started.serve("record", {"node": {"kind": sealed}}, code)
        assert isinstance(kept, Refused)
        assert sealed in kept.rejection.about
        derived = await started.serve(
            "record",
            {"node": {"kind": "example:sly", "ancestry": [sealed]}},
            code,
        )
        assert isinstance(derived, Refused)
        drawn = await started.serve(
            "record", {"edges": [{"kind": sealed, "target": 1}]}, code
        )
        assert isinstance(drawn, Refused)
        operator = await started.serve(
            "record",
            {"node": {"kind": "example:page"}, "by": Operator().model_dump()},
            code,
        )
        assert isinstance(operator, Refused)

    @lup.scenario
    async def a_room_keeps_no_record_through_the_door(self, by: Testing) -> None:
        """A part in a session's room, the agent's own code, which nobody approved, keeps no record and reads none through the store's door: an agent's records are kept by the project's own code their tools call."""
        session = by.any(str)
        started = await by.started(
            Project(modules=Modules.default().add(Scribbling())), room=session
        )
        scribbled = await started.call("scribble", by.any(Jotting), Agent.of(session))
        assert isinstance(scribbled, Refused)
