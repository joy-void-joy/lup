"""Moving what a part kept where its module was renamed, or where what it kept became another's, as lup's machine starts, so it reads what it kept under the name it had.

A part keeps its data under `<module>.<Part>` in the machine's state
(`lup.core.environment.doors`), so renaming a module, for what the command line
types, would leave behind what its parts kept: the approvals, the secrets, the
projects registered, the inbox, every session started. The store's database,
which the inbox's part kept in its own directory, is the store's since, in a
directory of its own. Each directory kept under a name a part had is moved to
the one it has, where that one holds nothing yet, before anything reads
either: the loader as it asks what's
approved, and the machine as it starts its parts. What a start moved is
recorded until it comes up, so where it doesn't, the loader moves it back
before falling back to code that may read the earlier names (`Moving`).
"""

# lup: defer(issue=27, why="moves what machines that ran before the renames kept, and moves nothing once each has started since")

import shutil
from pathlib import Path

from lup.core.doors.parts import Parts
from lup.core.store import layout
from lup.core.types import Model
from lup.inbox.module import Inbox
from lup.machine.module import Hosting
from lup.machine.rooms.part import Rooms
from lup.machine.sessions.part import Sessions


def renamed() -> dict[str, str]:
    """Return each directory a part's data was kept under, by the one it's kept under: the machine's parts, which were `hosting`'s; the inbox's, which was the core's; the sessions' parts, which were their own module's, `Sessions` then called `Held`; and the store's database, which was in the inbox's part's own directory."""
    return {
        **{
            f"hosting.{each.__name__}": f"{Hosting.name}.{each.__name__}"
            for each in Hosting().held(Parts)
        },
        "core.Inboxes": f"{Inbox.name}.Inboxes",
        "sessions.Held": f"{Hosting.name}.{Sessions.__name__}",
        "sessions.Rooms": f"{Hosting.name}.{Rooms.__name__}",
        f"{Inbox.name}.Inboxes/data": str(layout.DIRECTORY),
    }


def holds(directory: Path) -> bool:
    """Say whether a directory holds any file, however deep: starting a part makes its directories, so one holding none is as good as not there."""
    return any(each.is_file() for each in directory.rglob("*"))


class Moves(Model):
    """What a start moved, each directory by the name it had, to the one it was moved to."""

    renamed: dict[str, str] = {}


class Moving(Model):
    """Where lup's machine keeps its parts' data, a directory each, and what the start under way moved there.

    Each rename is recorded as it's made (`moved`), and the record cleared once
    a start comes up (`settled`). Where one doesn't, the loader renames back
    what it moved before starting the last commit that came up (`undone`), so
    that commit, which may read the names before a rename, finds its data where
    it looks; the commit that moved it moves it again the next time it starts.
    """

    state: Path
    """Where the machine keeps its parts' data and what the loader keeps:
    `$XDG_STATE_HOME/lup`."""

    @property
    def data(self) -> Path:
        """The parts' data, a directory each, `<module>.<Part>`."""
        return self.state / "data"

    @property
    def record(self) -> Path:
        """What the start under way moved, until it comes up."""
        return self.state / "moved.json"

    def kept(self) -> Moves:
        """Return what the start under way moved: nothing where no record is."""
        if not self.record.is_file():
            return Moves()
        return Moves.model_validate_json(self.record.read_bytes())

    def unmoved(self, names: dict[str, str] | None = None) -> list[str]:
        """Return each name in `names`, by default `renamed()`, whose directory is still to be moved to the one it names, which holds nothing yet."""
        return [
            before
            for before, kept in (renamed() if names is None else names).items()
            if (self.data / before).is_dir() and not holds(self.data / kept)
        ]

    def moved(self, names: dict[str, str] | None = None) -> list[str]:
        """Move each directory still to be moved (`unmoved`) to the one it names, in place of one holding no file there, recording each; return the names they're kept under, of those moved. A directory is left where the one it names holds something already, since what each kept may say the same thing differently.

        Nothing may be running on either directory: a machine of the older names
        would make its own again, and what it kept after would be read by none.

        >>> import tempfile
        >>> names = {"hosting.Approvals": "machine.Approvals", "hosting.Secrets": "machine.Secrets"}
        >>> with tempfile.TemporaryDirectory() as made:
        ...     moving = Moving(state=Path(made))
        ...     for each in names:
        ...         (moving.data / each / "records").mkdir(parents=True)
        ...         _ = (moving.data / each / "records" / "harmon.json").write_text("older")
        ...     (moving.data / "machine.Approvals" / "records").mkdir(parents=True)
        ...     (moving.data / "machine.Secrets").mkdir()
        ...     _ = (moving.data / "machine.Secrets" / "harmon.json").write_text("kept since")
        ...     moving.unmoved(names), moving.moved(names), moving.unmoved(names)
        ...     sorted(each.name for each in moving.data.iterdir())
        ...     (moving.data / "machine.Approvals" / "records" / "harmon.json").read_text()
        ...     moving.kept().renamed
        (['hosting.Approvals'], ['machine.Approvals'], [])
        ['hosting.Secrets', 'machine.Approvals', 'machine.Secrets']
        'older'
        {'hosting.Approvals': 'machine.Approvals'}
        """
        every = renamed() if names is None else names
        moving = self.unmoved(every)
        for before in moving:
            kept = self.data / every[before]
            if kept.exists():
                shutil.rmtree(kept)
            (self.data / before).rename(kept)
            recorded = {**self.kept().renamed, before: every[before]}
            self.record.write_text(Moves(renamed=recorded).model_dump_json())
        return [every[before] for before in moving]

    def settled(self) -> None:
        """Forget what the start under way moved: it came up, and runs on it."""
        self.record.unlink(missing_ok=True)

    def undone(self) -> list[str]:
        """Rename back each directory the start under way moved, wherever its earlier name holds nothing, then forget the record; return the earlier names of those renamed back. Nothing may be running on them: the loader ends the start that didn't come up first.

        >>> import tempfile
        >>> names = {"hosting.Approvals": "machine.Approvals", "core.Inboxes": "inbox.Inboxes"}
        >>> with tempfile.TemporaryDirectory() as made:
        ...     moving = Moving(state=Path(made))
        ...     for each in names:
        ...         (moving.data / each).mkdir(parents=True)
        ...         _ = (moving.data / each / "kept.json").write_text("older")
        ...     _ = moving.moved(names)
        ...     (moving.data / "core.Inboxes").mkdir()
        ...     _ = (moving.data / "core.Inboxes" / "made.json").write_text("since")
        ...     moving.undone(), moving.record.exists()
        ...     sorted(each.name for each in moving.data.iterdir())
        (['hosting.Approvals'], False)
        ['core.Inboxes', 'hosting.Approvals', 'inbox.Inboxes']
        """
        back = [
            before
            for before, after in self.kept().renamed.items()
            if (self.data / after).is_dir() and not holds(self.data / before)
        ]
        for before in back:
            earlier = self.data / before
            if earlier.exists():
                shutil.rmtree(earlier)
            (self.data / self.kept().renamed[before]).rename(earlier)
        self.settled()
        return back
