"""The store: the records every module keeps its state as, the kinds they're read as, the database keeping them, and the door every module's code keeps and reads them through.

A module's code keeps and reads its records here (`lup.store.kept`,
`lup.store.nodes` and the rest, `door.py`), wherever it runs; a module's
promises reach the database and its kinds here too (`Database`, `Kinds`). Each
is loaded only once it's read, so importing lup loads no database. Its reasons
are in `README.md` here.
"""

lazy from lup.core.store.database import Database
lazy from lup.core.store.door import (
    drawn,
    drawn_from,
    drawn_to,
    found,
    kept,
    named,
    nodes,
    versions,
)
lazy from lup.core.store.records import Kinds

__all__ = [
    "Database",
    "Kinds",
    "drawn",
    "drawn_from",
    "drawn_to",
    "found",
    "kept",
    "named",
    "nodes",
    "versions",
]
