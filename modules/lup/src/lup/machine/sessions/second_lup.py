"""Which sessions the second lup still runs, read from its state as it keeps it: what a session taken over from it is refused on, so two processes don't write one conversation.

Claude Code lets a second process write a session another runs, and the one
record branches, a later resume following the branch written last (2.1.319,
measured 2026-11-06 to 08; the second lup's `docs/field-notes.md`, *A session
held with no terminal*). So the second lup holds a lock on each session one of
its launches writes while the launch's room runs: a held one's always, one an
agent spawned among them, and a terminal's where it resumed the session by its
id (its `docs/launch.md`, *One writer*). A terminal launch it started with no id
holds none, so a session one of those runs is told apart by the operator alone.
"""

import fcntl
import os
from pathlib import Path


def writing(state: Path, runtime: str, session: str) -> str | None:
    """Return the second lup's launch writing `runtime`'s session `session`, as its state at `state` says, by the launch's id, or `?` where it doesn't say which; none where no launch of its holds the lock on it.

    The lock is tried as the second lup tries it (`Writing.held_by`), at once
    and let go, never waited on; one that isn't there, or can't be opened, is
    held by none.

    >>> writing(Path("/nowhere"), "claude", "0b0c5f0e-1d1e-4c5a-9f31-6a0c3b2d9e11") is None
    True
    """
    lock = state / "writers" / runtime / f"{session}.lock"
    try:
        descriptor = os.open(lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return launch(lock.with_suffix(".launch"))
    finally:
        os.close(descriptor)
    return None


def launch(holder: Path) -> str:
    """Return the launch the file `holder` names, the one holding a writer's lock beside it, or `?` where it names none."""
    try:
        with holder.open("rb") as named:
            text = named.read(64).decode(errors="replace").strip()
    except OSError:
        return "?"
    return text or "?"
