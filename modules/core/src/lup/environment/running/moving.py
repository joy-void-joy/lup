"""Moving what a part kept where its module was renamed, as lup's machine starts, so it reads what it kept under the name it had.

A part keeps its data under `<module>.<Part>` in the machine's state
(`lup.environment.doors`), so renaming a module, for what the command line
types, would leave behind what its parts kept: the approvals, the secrets, the
projects registered, the inbox, every session started. Each directory kept under a name a part had is
moved to the one it has, where that one isn't there yet, before anything reads
either: the loader as it asks what's approved, and the machine as it starts its
parts.
"""

# lup: defer(issue=27, why="moves what machines that ran before the renames kept, and moves nothing once each has started since")

import shutil
from pathlib import Path

from lup.doors.parts import Parts
from lup.hosting.module import Hosting
from lup.inbox.module import Inbox
from lup.rooms.part import Rooms
from lup.sessions.part import Sessions


def renamed() -> dict[str, str]:
    """Return each directory a part's data was kept under, by the one its module's name keeps it under: the machine's parts, which were `hosting`'s; the inbox's, which was the core's; and the sessions' parts, which were their own module's, `Sessions` then called `Held`."""
    return {
        **{
            f"hosting.{each.__name__}": f"{Hosting.name}.{each.__name__}"
            for each in Hosting().held(Parts)
        },
        "core.Inboxes": f"{Inbox.name}.Inboxes",
        "sessions.Held": f"{Hosting.name}.{Sessions.__name__}",
        "sessions.Rooms": f"{Hosting.name}.{Rooms.__name__}",
    }


def holds(directory: Path) -> bool:
    """Say whether a directory holds any file, however deep: starting a part makes its directories, so one holding none is as good as not there."""
    return any(each.is_file() for each in directory.rglob("*"))


def unmoved(data: Path, names: dict[str, str] | None = None) -> list[str]:
    """Return each name in `names`, by default `renamed()`, whose directory under `data` is still to be moved to the one it names, which holds nothing yet."""
    return [
        before
        for before, kept in (renamed() if names is None else names).items()
        if (data / before).is_dir() and not holds(data / kept)
    ]


def moved(data: Path, names: dict[str, str] | None = None) -> list[str]:
    """Move each directory under `data` still to be moved (`unmoved`) to the one it names, in place of one holding no file there; return the names they're kept under, of those moved. A directory is left where the one it names holds something already, since what each kept may say the same thing differently.

    Nothing may be running on either directory: a machine of the older names
    would make its own again, and what it kept after would be read by none.

    >>> import tempfile
    >>> names = {"hosting.Approvals": "machine.Approvals", "hosting.Secrets": "machine.Secrets"}
    >>> with tempfile.TemporaryDirectory() as made:
    ...     data = Path(made)
    ...     for each in names:
    ...         (data / each / "records").mkdir(parents=True)
    ...         _ = (data / each / "records" / "harmon.json").write_text("older")
    ...     (data / "machine.Approvals" / "records").mkdir(parents=True)
    ...     (data / "machine.Secrets").mkdir()
    ...     _ = (data / "machine.Secrets" / "harmon.json").write_text("kept since")
    ...     unmoved(data, names), moved(data, names), unmoved(data, names)
    ...     sorted(each.name for each in data.iterdir())
    ...     (data / "machine.Approvals" / "records" / "harmon.json").read_text()
    (['hosting.Approvals'], ['machine.Approvals'], [])
    ['hosting.Secrets', 'machine.Approvals', 'machine.Secrets']
    'older'
    """
    every = renamed() if names is None else names
    moving = unmoved(data, every)
    for before in moving:
        kept = data / every[before]
        if kept.exists():
            shutil.rmtree(kept)
        (data / before).rename(kept)
    return [every[before] for before in moving]
