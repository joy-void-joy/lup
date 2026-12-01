"""The store's promises: what a module keeping records can count on.

Each is checked through the harness, as lup's start resolves a declaration
(`README.md` here).
"""

from datetime import UTC, datetime

import lup
from lup import (
    Edge,
    LupError,
    Module,
    Modules,
    Node,
    Part,
    Project,
    ProjectError,
    Recorded,
)
from lup.core.store import Database, Kinds
from lup.core.testing import Testing, raises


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


class UndoneError(LupError):
    """What a promise raises in a transaction, to roll it back."""


class StorePromises(Part):
    """What a module keeping records in the store can count on."""

    @lup.promise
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

    @lup.promise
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

    @lup.promise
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
