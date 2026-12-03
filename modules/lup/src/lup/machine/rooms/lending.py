"""What a session's room is lent beside its repository: the directories the profile its session runs on lends, each found on the machine as the room starts.

A profile lends a directory by its path (`Profile.lent`), and the project's plan
carries those of the profile its sessions run on, its layers applied
(`Plan.lent`), so a repository the operator relates to one of theirs is lent
from their own layer for it, outside every room. Each is mounted in the room at
its own path, resolved, read-only unless the lend says the room may write it,
its files with a secret's name, its directories lup can't look in and each
worktree's environment hidden as the room's own repository's are (`hiding.py`).
Its decisions:
- **A lend that can't be mounted refuses the room,** naming it and why: a path
  neither absolute nor from the operator's home, one that isn't there or isn't
  a directory, and one holding or inside what the room mounts of its own, its
  repository among it, where mounted it would sit over or under what the room
  holds. Started without it, the room would leave its session looking for
  what it's told is there; refused, the operator is told what to mend.
- **Its git directory is found from its own entries,** never from what a `.git`
  file says, which a room of its own project may write: a bare repository's own
  directory (`HEAD`, `objects/` and `refs/` at its root), or a clone's `.git`
  directory. The store found is what its files with a secret's name are checked
  against; with none, every one is hidden.
- **A writable one that's a repository is held as the room's own is:** its git
  directory a mount of its own, its `config` and `hooks/` read-only after it,
  since the operator's own git runs what's written there.
"""

from pathlib import Path

from lup.core.declaration.profiles import Lend
from lup.core.doors.door import RefusedError
from lup.core.types import Model
from lup.machine.containers import Bind


def placed(path: Path, home: Path) -> Path | None:
    """Return where `path`, as a profile lends it, is on the machine: as it's written where it's absolute, from `home` where it starts with `~`; none otherwise.

    >>> placed(Path("~/notes"), Path("/home/op")), placed(Path("notes"), Path("/home/op"))
    (PosixPath('/home/op/notes'), None)
    """
    if path.is_absolute():
        return path
    if path.parts and path.parts[0] == "~":
        return home.joinpath(*path.parts[1:])
    return None


def git_directory(path: Path) -> bool:
    """Say whether `path` is a git directory, by its own entries, never following a link: a `HEAD` file, and `objects/` and `refs/` directories."""
    return (
        (path / "HEAD").is_file(follow_symlinks=False)
        and (path / "objects").is_dir(follow_symlinks=False)
        and (path / "refs").is_dir(follow_symlinks=False)
    )


def common_of(directory: Path) -> Path | None:
    """Return the git directory `directory` holds at its root: itself, where it's a bare repository's, or its `.git` directory, where that's one; none otherwise, a `.git` file among it, which names a git directory elsewhere."""
    if git_directory(directory):
        return directory
    dot = directory / ".git"
    if dot.is_dir(follow_symlinks=False) and git_directory(dot):
        return dot
    return None


class Loan(Model):
    """A directory lent to a room, as the machine found it as the room starts: where it is, whether the room may write it, and its git directory, where it's a repository."""

    lent: Path
    """Its path as the profile lends it, which a refusal names."""
    path: Path
    """Where it is on the machine, absolute and resolved: where the room mounts
    it."""
    writable: bool = False
    common: Path | None = None
    """Its git directory: itself, for a bare repository's, or its `.git`
    directory, for a clone's; none where it's neither."""

    def binds(self) -> list[Bind]:
        """Return what mounts it in a room: itself, read-only unless it's writable; where it's writable and a repository, its git directory a mount of its own, then its `config` and `hooks/` read-only."""
        if not self.writable or self.common is None:
            return [Bind(source=self.path, read_only=not self.writable)]
        return [
            Bind(source=self.path, read_only=False),
            *(
                [Bind(source=self.common, read_only=False)]
                if self.common != self.path
                else []
            ),
            Bind(source=self.common / "config"),
            Bind(source=self.common / "hooks"),
        ]


def loaned(lend: Lend, home: Path) -> Loan:
    """Return the directory `lend` lends, as a room is lent it, `~` read as `home`; a writable repository's `hooks/` made where it's missing, so the room can't make it.

    Raise `RefusedError` naming it where it's neither absolute nor from
    `home`, isn't there, or isn't a directory.
    """
    about = [str(lend.path)]
    where = placed(lend.path, home)
    if where is None:
        message = (
            f"the profile lends `{lend.path}`, which is neither absolute nor from "
            "your home (`~/…`): a directory is lent at its path on the machine"
        )
        raise RefusedError(message, about=about)
    path = where.resolve()
    if not path.exists():
        message = (
            f"the profile lends {where}, which isn't there: make it, or drop it "
            "from the profile's `lent`"
        )
        raise RefusedError(message, about=about)
    if not path.is_dir():
        message = f"the profile lends {where}, which isn't a directory"
        raise RefusedError(message, about=about)
    common = common_of(path)
    if lend.writable and common is not None:
        (common / "hooks").mkdir(exist_ok=True)
    return Loan(lent=lend.path, path=path, writable=lend.writable, common=common)


def apart(loan: Loan, own: list[Bind]) -> None:
    """Refuse `loan` where it holds or is inside one of `own`, what the room mounts of its own: mounted, it would sit over or under what the room holds.

    Raise `RefusedError` naming the first it overlaps.
    """
    overlapping = [
        each.destination()
        for each in own
        if loan.path.is_relative_to(each.destination())
        or each.destination().is_relative_to(loan.path)
    ]
    if overlapping:
        message = (
            f"the profile lends {loan.path}, which overlaps the room's own "
            f"{overlapping[0]}: a lent directory is mounted beside what the room "
            "holds, never over or under it"
        )
        raise RefusedError(message, about=[str(loan.lent)])
