"""What a project's rooms keep across sessions, read and emptied on the operator's machine: uv's cache, the sessions' environments, and each cache a module declares (`lup.core.running.caches`).

Every room of the project writes these directories, so the machine reads them
the way it reads the repository it hides files in (`hiding.py`): through
directory descriptors, never following a link a room could have swapped in to
aim it elsewhere, and removes a cache the same way (`shutil.rmtree` given a
descriptor, which never follows one either).
"""

import errno
import os
import shutil
import stat
from pathlib import Path
from typing import ClassVar

from lup.core.doors.done import Done
from lup.core.types import Model


class CacheSized(Done):
    """A directory a project's rooms keep, and how much it holds on disk."""

    line: ClassVar[str] = "{name}: {megabytes:,.0f} MB, at {path}"
    name: str
    path: Path
    bytes: int
    """What its files take on disk, each file's blocks counted once however
    many links it has."""
    megabytes: float
    """The same, in megabytes, as its line says it."""

    @classmethod
    def of(cls, name: str, path: Path, size: int) -> CacheSized:
        """Return what `path`, called `name`, holds: `size` bytes."""
        return cls(name=name, path=path, bytes=size, megabytes=size / 1_000_000)


class CachesSized(Done):
    """What a project's rooms keep across sessions: uv's cache and the sessions' environments, and each cache its modules declare, each under the line."""

    line: ClassVar[str] = "{repository}'s rooms keep {megabytes:,.0f} MB"
    repository: str
    megabytes: float
    kept: list[CacheSized] = []
    """uv's cache and the sessions' environments, which lup keeps itself."""
    caches: list[CacheSized] = []
    """Each cache a module declares, as its rooms filled it."""


class CacheEmptied(Done):
    """A cache of a project's rooms emptied: the next session to need what it held fetches it again."""

    line: ClassVar[str] = "emptied {repository}'s cache {name}, {megabytes:,.0f} MB"
    repository: str
    name: str
    megabytes: float


class RoomsKept(Model):
    """The directory a project's rooms keep what they share in, on the operator's machine: uv's cache in `cache`, each session's environments in `environments`, each module's cache in `caches/<name>`."""

    directory: Path
    """The project's own, which the machine made, and every room of the
    project mounts read-write: a room writes what's in it, never it."""
    flags: int = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    """How a directory a room writes is opened: as a directory, never through
    a link."""
    gone: list[int] = [errno.ENOENT, errno.ENOTDIR, errno.ELOOP]
    """What opening a directory fails with where it isn't there, isn't a
    directory, or is a link a room left in its place: none to read there."""

    def sized(self, repository: str) -> CachesSized:
        """Say what `repository`'s rooms keep, each directory with how much it holds, read without following a link."""
        kept = [
            CacheSized.of(name, self.directory / name, self.size(name))
            for name in ["cache", "environments"]
        ]
        caches = [
            CacheSized.of(
                name, self.directory / "caches" / name, self.size("caches", name)
            )
            for name in self.caches()
        ]
        total = sum(each.bytes for each in [*kept, *caches])
        return CachesSized(
            repository=repository,
            megabytes=total / 1_000_000,
            kept=kept,
            caches=caches,
        )

    def caches(self) -> list[str]:
        """Name each module's cache the rooms filled, in order: none where there's no `caches` directory, or a room left a link in its place."""
        held = self.opened("caches")
        if held is None:
            return []
        try:
            # lup: ignore("os-file-ops", why="listed through the directory's descriptor, opened without following a link, since a room writes it; pathlib lists by path, which a link a room swaps in would aim elsewhere")
            with os.scandir(held) as listing:
                return sorted(
                    each.name for each in listing if each.is_dir(follow_symlinks=False)
                )
        finally:
            os.close(held)

    def size(self, *names: str) -> int:
        """Return what the directory `names` lead to takes on disk, each file's blocks counted once: 0 where it isn't there, or a room left a link in its place."""
        top = self.opened(*names)
        if top is None:
            return 0
        try:
            blocks = {
                f"{found.st_dev}:{found.st_ino}": found.st_blocks
                for _, _, files, descriptor in os.fwalk(
                    ".", dir_fd=top, follow_symlinks=False
                )
                for found in [
                    # lup: ignore("os-file-ops", why="each file read through its directory's descriptor, never following a link, since a room writes the tree; pathlib reads by path")
                    os.stat(each, dir_fd=descriptor, follow_symlinks=False)
                    for each in files
                ]
                if stat.S_ISREG(found.st_mode)
            }
        finally:
            os.close(top)
        return sum(blocks.values()) * 512

    def opened(self, *names: str) -> int | None:
        """Return a descriptor of the directory `names` lead to below `directory`, each opened through the one above without following a link; none where one isn't there, isn't a directory, or is a link a room left.

        Raise `OSError` where it can't be opened otherwise.
        """
        try:
            current = os.open(self.directory, self.flags)
        except OSError as failed:
            if failed.errno in self.gone:
                return None
            raise
        for name in names:
            try:
                below = os.open(name, self.flags, dir_fd=current)
            except OSError as failed:
                os.close(current)
                if failed.errno in self.gone:
                    return None
                raise
            os.close(current)
            current = below
        return current

    def emptied(self, name: str) -> None:
        """Remove the cache `name`, never following a link: through a descriptor of `caches`, opened without following one, `shutil.rmtree` refusing a link in the cache's own place.

        Raise `FileNotFoundError` where the rooms keep no cache so named, and
        `OSError` where a room left a link in its place.
        """
        held = self.opened("caches")
        if held is None:
            raise FileNotFoundError(errno.ENOENT, "no caches", str(self.directory))
        try:
            shutil.rmtree(name, dir_fd=held)
        finally:
            os.close(held)
