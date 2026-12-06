"""What a session's room hides of the repository it mounts, and of each directory it's lent: the files that hold secrets, and every worktree's own environment.

The machine walks the repository's directory as the room is about to start
(`Search.found`), and asks its git objects which of the files found they hold
(`hidden`) (`README.md` here, *What a room hides*); it walks each directory
the room is lent the same way, asking the store of the repository it is, where
it's one (`lending.py`):
- **A file with a secret's name** (`SecretFile`) is hidden unless the
  repository's store holds its exact content: it's hashed as git hashes a blob,
  and the store asked for that id. A room reads the store, so hiding committed
  content protects nothing, and a room can't plant an object holding a secret
  without knowing it. Not what git ignores, which a room steers through
  `.gitignore`, `info/exclude` and the index. Hidden whatever it holds: one in a
  repository nested in this one, whose git directory a room wrote whole; one
  over `Search.largest` bytes, unread; and every one, where the store reads
  objects from outside itself, which a room can't read.
- **A directory lup can't list** is hidden whole: a room could `chmod` one to
  have the next start pass over it, then `chmod` it back.
- **Each worktree's `.venv`,** at its root, is hidden and not looked in: the
  operator's own uv runs it, so what a room wrote there would run on their
  machine. A room's environments are its own (`environments.py`).

Not looked in: what package managers install (`Search.installed`), whose keys
and certificates are the packages' own, by name rather than by what a
directory holds. The tree is walked through directory descriptors, never
following a link, since a room writes it and could swap a link in to aim the
machine elsewhere; a pattern is matched from the root of the worktree a file is
in, the nearest directory holding a `.git`, else the tree.
"""

import asyncio
import os
import stat
from contextlib import ExitStack
from itertools import groupby, takewhile
from pathlib import Path, PurePath, PurePosixPath
from typing import TYPE_CHECKING

from lup.core.programs.git import GitError, Store, object_id
from lup.core.running.secret_files import SecretFile
from lup.core.types import Model

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


def literal(characters: Iterable[str], wildcards: str) -> str:
    """Return the characters of `characters` before the first of `wildcards`.

    >>> literal("id_rsa*", "*?["), literal("plain", "*?[")
    ('id_rsa', 'plain')
    """
    return "".join(takewhile(lambda character: character not in wildcards, characters))


def runs(last: str) -> list[str]:
    """Return each run of characters between the wildcards of `last`, a pattern's last part holding no bracket expression.

    >>> runs("*credentials*.json")
    ['credentials', '.json']
    """
    grouped = groupby(last, key=lambda character: character in "*?")
    return ["".join(run) for wild, run in grouped if not wild]


class Pattern(Model):
    """One pattern of the files that hold secrets, and what a file's name must hold to match its last part."""

    pattern: str
    last: str
    """Its last part, which a file's name must match."""
    prefix: str
    """What a name matching `last` starts with, up to its first wildcard."""
    suffix: str
    """What a name matching `last` ends with, after its last wildcard."""
    part: str
    """The longest text a name matching `last` holds: its prefix, its suffix,
    or, without a bracket expression, a run between two wildcards. Empty where
    there's none, so every name is tested."""

    @classmethod
    def of(cls, pattern: str) -> Pattern:
        """Read `pattern`'s last part, and the text a name matching it must hold.

        >>> each = Pattern.of("**/*[sS]ervice*[aA]ccount*.json")
        >>> each.last, each.prefix, each.suffix, each.part
        ('*[sS]ervice*[aA]ccount*.json', '', '.json', '.json')
        >>> each = Pattern.of("**/*credentials*.json")
        >>> each.prefix, each.suffix, each.part
        ('', '.json', 'credentials')
        >>> each = Pattern.of("config/master.key")
        >>> each.last, each.prefix, each.suffix, each.part
        ('master.key', 'master.key', 'master.key', 'master.key')
        """
        last = PurePosixPath(pattern).name
        prefix = literal(last, "*?[")
        suffix = "".join(reversed(literal(reversed(last), "*?]")))
        inner = [] if "[" in last else runs(last)
        return cls(
            pattern=pattern,
            last=last,
            prefix=prefix,
            suffix=suffix,
            part=max([prefix, suffix, *inner], key=len),
        )

    def named(self, name: str) -> bool:
        """Say whether a file called `name` matches the pattern's last part.

        >>> Pattern.of("**/.env*").named(".env.local"), Pattern.of("**/*.pem").named("a.pub")
        (True, False)
        """
        return (
            name.startswith(self.prefix)
            and name.endswith(self.suffix)
            and PurePosixPath(name).full_match(self.last)
        )


class Listing(Model):
    """A directory being walked: the regular files in it, the root of the worktree it's in, whether it's a git directory, its descriptor, held while what's under it is walked, and the directories in it still to walk."""

    directory: Path
    names: list[str]
    """The names of the regular files in it."""
    root: Path
    """The root of the worktree it's in, which patterns are matched from: the
    nearest directory at or above it holding a `.git` file or directory, else
    the tree walked."""
    git: bool
    """Whether it's a git directory: a `HEAD` file, and `objects/` and `refs/`,
    in it."""
    environment: bool
    """Whether it holds the worktree's own environment, a `.venv` directory at
    its root."""
    descriptor: int
    inside: list[str]
    """The names of the directories in it still to walk, taken as each is."""


def listed(
    tree: Path, installed: list[str], environment: str, unlisted: list[Path]
) -> Iterator[Listing]:
    """Yield each directory under `tree`, itself among them, with the names of the regular files in it, never following a link; passing over a directory named among `installed`, and a worktree's environment, named `environment` at its root; adding to `unlisted` each one that couldn't be listed.

    Each says the root of the worktree it's in (`Listing.root`), from its
    entries and its parent's: never from what a `.git` file says, which a room
    writes. Depth first, holding a descriptor for each directory on the way
    down alone, so a directory holding thousands never runs out of them. Each
    listing is built without validation (`model_construct`): a tree may hold a
    hundred thousand directories, and what's built is the walk's own.
    """
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC

    def entered(directory: Path, name: str, above: Listing | None) -> Listing | None:
        try:
            descriptor = (
                os.open(tree, flags)
                if above is None
                else os.open(name, flags, dir_fd=above.descriptor)
            )
        except OSError:
            unlisted.append(directory)
            return None
        try:
            # lup: ignore("os-file-ops", why="pathlib has no listing relative to a directory's descriptor, which is what keeps a link a room swaps in on the way from aiming the walk elsewhere")
            with os.scandir(descriptor) as listing:
                entries = list(listing)
        except OSError:
            os.close(descriptor)
            unlisted.append(directory)
            return None
        names = [each.name for each in entries if each.is_file(follow_symlinks=False)]
        directories = [
            each.name for each in entries if each.is_dir(follow_symlinks=False)
        ]
        rooted = above is None or ".git" in names or ".git" in directories
        holds = rooted and environment in directories
        return Listing.model_construct(
            directory=directory,
            names=names,
            root=directory if rooted or above is None else above.root,
            git="objects" in directories and "refs" in directories and "HEAD" in names,
            environment=holds,
            descriptor=descriptor,
            inside=[
                each
                for each in directories
                if each not in installed and not (holds and each == environment)
            ],
        )

    top = entered(tree, tree.name, None)
    walking = [] if top is None else [top]
    try:
        yield from walking
        while walking:
            current = walking[-1]
            if not current.inside:
                os.close(walking.pop().descriptor)
                continue
            name = current.inside.pop()
            below = entered(current.directory / name, name, current)
            if below is not None:
                walking.append(below)
                yield below
    finally:
        for each in walking:
            os.close(each.descriptor)


def walked(tree: Path, path: Path, stack: ExitStack) -> int | None:
    """Open the directory holding `path`, inside `tree`, walking from `tree` a directory at a time without following a link, and return its descriptor, closed with `stack`; none where a directory on the way isn't one, or is gone.

    None, too, where `path` holds a `..`: inside `tree` by its text, it leads
    out of it, and a `..` isn't a link that refusing links would stop.
    """
    if (
        path == tree
        or not path.is_relative_to(tree)
        or ".." in path.relative_to(tree).parts
    ):
        return None
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    try:
        current = os.open(tree, flags)
    except OSError:
        return None
    stack.callback(os.close, current)
    for part in path.relative_to(tree).parent.parts:
        try:
            current = os.open(part, flags, dir_fd=current)
        except OSError:
            return None
        stack.callback(os.close, current)
    return current


def blob(tree: Path, path: Path, digest: str, largest: int) -> str | None:
    """Return the id git would give the regular file at `path`, inside `tree`, as a blob hashed with `digest`; none where it isn't one, or holds more than `largest` bytes. Read through the directory holding it, never following a link.

    A file that changes size as it's read gets an id no object has.
    """
    with ExitStack() as stack:
        holding = walked(tree, path, stack)
        if holding is None:
            return None
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
        try:
            reading = os.open(path.name, flags, dir_fd=holding)
        except OSError:
            return None
        stack.callback(os.close, reading)
        seen = os.fstat(reading)
        if not stat.S_ISREG(seen.st_mode) or seen.st_size > largest:
            return None
        chunks = iter(lambda: os.read(reading, 1 << 20), b"")
        return object_id("blob", seen.st_size, chunks, digest)


class Found(Model):
    """What a walk of the repository found: the files with a secret's name, those of them in a repository nested in its own or too large to read, the directories it couldn't list, and each worktree's environment."""

    files: list[Path] = []
    nested: list[Path] = []
    """Those of `files` in a repository nested in this one, hidden whatever
    they hold."""
    large: list[Path] = []
    """Those of `files` holding more than `Search.largest` bytes, hidden
    unread."""
    unchecked: list[Path] = []
    """Those of `files` hidden without asking the store, which reads objects
    from outside itself or that git can't read."""
    unlisted: list[Path] = []
    environments: list[Path] = []


class Search(Model):
    """What a room's start looks for in the repository it mounts, and what it passes over."""

    secret_files: list[SecretFile]
    """The patterns of the files that hold secrets, from a worktree's root."""
    installed: list[str] = ["node_modules", "site-packages", "dist-packages"]
    """Directories package managers install into, by name, not looked in: their
    keys and certificates are packages' own. Each of 95 `cacert.pem` found in
    the operator's repositories' environments was `certifi`'s."""
    environment: str = ".venv"
    """A worktree's own environment, at its root, which the operator's uv runs:
    hidden, and not looked in."""
    largest: int = 1 << 20
    """The most bytes a file with a secret's name holds to be read and checked,
    1 MiB: the largest of the 86 such files on the operator's machine held 6 KB,
    and a room could plant a sparse one of a terabyte, in an instant, for the
    next start to hash."""

    def found(self, tree: Path, git: Path | None) -> Found:
        """Walk `tree`, holding the repository whose common git directory is `git`, where it holds one, for each file whose path from its worktree's root matches a pattern, those of them in a repository nested in it, each directory that couldn't be listed, and each worktree's environment.

        A nested repository is a git directory other than `git`, with what's
        under it, and the directory holding it where it's that directory's
        `.git`: a clone's worktree. A directory's names are tested first, all
        at once, for the text each pattern's last part holds (`Pattern.part`),
        so the hundreds of thousands of files a tree may hold cost little more
        than listing them: only a name in a directory holding some pattern's
        text is matched, against those patterns alone.
        """
        patterns = [
            Pattern.of(each)
            for each in dict.fromkeys(each.pattern for each in self.secret_files)
        ]
        unlisted: list[Path] = []
        repositories: list[Path] = []
        environments: list[Path] = []

        def files() -> Iterator[Path]:
            for listing in listed(tree, self.installed, self.environment, unlisted):
                if listing.git and listing.directory != git:
                    directory = listing.directory
                    repositories.append(
                        directory.parent if directory.name == ".git" else directory
                    )
                if listing.environment:
                    environments.append(listing.directory / self.environment)
                joined = "\0".join(listing.names)
                present = [each for each in patterns if each.part in joined]
                for name in listing.names if present else []:
                    if not any(each.named(name) for each in present):
                        continue
                    path = listing.directory / name
                    relative = PurePath(path.relative_to(listing.root))
                    if any(relative.full_match(each.pattern) for each in present):
                        yield path

        matched = list(files())
        holding = dict.fromkeys(repositories)
        nested = [
            path for path in matched if any(each in holding for each in path.parents)
        ]

        def size(path: Path) -> int:
            """Return how many bytes the file at `path` holds, opened through the directory holding it as `blob` reads it, never following a link; none where it can't be opened."""
            with ExitStack() as stack:
                holding = walked(tree, path, stack)
                if holding is None:
                    return 0
                flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
                try:
                    reading = os.open(path.name, flags, dir_fd=holding)
                except OSError:
                    return 0
                stack.callback(os.close, reading)
                return os.fstat(reading).st_size

        large = [
            path for path in matched if path not in nested and size(path) > self.largest
        ]
        return Found(
            files=matched,
            nested=nested,
            large=large,
            unlisted=unlisted,
            environments=environments,
        )


async def hidden(search: Search, tree: Path, store: Store | None) -> Found:
    """Return what a room mounting `tree`, which holds the repository `store` reads, hides of it: each file with a secret's name whose exact content the store doesn't hold, each in a repository nested in it or too large to read; each directory that couldn't be listed; and each worktree's environment.

    Every file with a secret's name is hidden where the store reads objects
    from outside itself, through `objects/info/alternates` or a link under
    `objects/`, from a store a room can't read; where git can't say what
    the store holds; and where there's no store, as in a directory lent to a
    room that isn't a repository, or one whose git directory it doesn't hold
    at its root (`lending.py`), every git directory in it a nested one.
    """
    common = None if store is None else store.common
    found = await asyncio.to_thread(search.found, tree, common)
    unread = [*found.nested, *found.large]
    asked = [each for each in found.files if each not in unread]
    unchecked = found.model_copy(update={"unchecked": asked})
    if not asked:
        return found
    if store is None or not await asyncio.to_thread(store.self_contained):
        return unchecked
    try:
        digest = await store.object_format()
        ids = {
            path: await asyncio.to_thread(blob, tree, path, digest, search.largest)
            for path in asked
        }
        held = await store.holding(
            list(dict.fromkeys(each for each in ids.values() if each is not None))
        )
    except GitError:
        return unchecked
    shown = [path for path, each in ids.items() if each is not None and each in held]
    return found.model_copy(
        update={"files": [each for each in found.files if each not in shown]}
    )
