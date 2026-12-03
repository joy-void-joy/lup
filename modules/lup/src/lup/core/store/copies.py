"""Another program's SQLite database, copied whole to be read in its place.

A database another program writes in write-ahead mode keeps what it wrote
last in a log beside it (`<name>-wal`) until it checkpoints, and a reader
opening it needs to write the shared memory beside it (`<name>-shm`), which a
directory lent read-only can't hold. So it's read from a copy of both files,
taken where the reader writes, which SQLite opens as any database, folding
the log into the copy (SQLite's write-ahead logging, <https://sqlite.org/wal.html>).
"""

import shutil
lazy from pathlib import Path


def whole(database: Path, into: Path) -> Path:
    """Copy the SQLite database at `database`, with its write-ahead log where there's one, into the directory `into`, and return the copy, read from then on in its place.

    A log an earlier copy kept is dropped where the database has no log, so
    the copy never reads one that isn't the database's.
    """
    into.mkdir(parents=True, exist_ok=True)
    copy = into / database.name
    shutil.copyfile(database, copy)
    log = database.with_name(f"{database.name}-wal")
    kept = copy.with_name(f"{copy.name}-wal")
    kept.unlink(missing_ok=True)
    if log.is_file():
        shutil.copyfile(log, kept)
    return copy
