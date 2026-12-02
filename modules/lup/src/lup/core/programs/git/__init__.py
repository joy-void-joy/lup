"""git's companion to `lup.core.programs`: one place where lup runs git and reads what it answers, for every module.

A module asks git through it rather than running git itself: each question is
a method running one git command and reading git's answer into a model or a
value, so no caller writes git's arguments or takes its output apart. A part
passes its own git program (`through=self.git`), which a promise stands in;
lup's own code outside any part passes none, and git runs through
`lup.core.programs`:

>>> import asyncio, tempfile
>>> from pathlib import Path
>>> async def files(root: Path) -> list[str]:
...     worktree = await Git.initialised(root)
...     (root / "notes.md").write_text("to do")
...     return [str(each) for each in await worktree.files()]
>>> with tempfile.TemporaryDirectory() as scratch:
...     asyncio.run(files(Path(scratch)))
['notes.md']

It asks git of a worktree (`Git.located`, `Worktree`), found from a directory
in it as the agent's own git finds it, so what it says of the files is what
their `git add` or `git commit` would; of a store (`Git.pinned`, `Store`), a
repository's common git directory, for the machine reading or writing a
repository a room writes; and of no repository, making one, cloning one or
comparing two directories. Its decisions:
- **Every run is hardened, whoever asks** (`Git.options`, `Git.variables`):
  nothing a repository's files name is run, and nothing a room writes is read
  in place of a commit's own bytes, so no caller can forget to turn either
  off.
- **Every run is held to a time** (`Git.limit`): git reading a ref a room made
  a named pipe waits for good.
- **The machine pins git to a repository's common git directory,** never
  finding it from a worktree, whose `.git` and entry a room writes, and reads
  no configuration but the repository's own (`stores.py`).
- **What the machine reads of a commit is hashed against its id,** object by
  object, since git reads an object by its id without hashing it
  (`objects.py`).
"""

from lup.core.programs.git.objects import Entry, Kind, named_by, object_id
from lup.core.programs.git.running import Git, GitError
from lup.core.programs.git.stores import Merged, Store, UnverifiedError
from lup.core.programs.git.worktrees import Changed, Worktree

__all__ = [
    "Changed",
    "Entry",
    "Git",
    "GitError",
    "Kind",
    "Merged",
    "Store",
    "UnverifiedError",
    "Worktree",
    "named_by",
    "object_id",
]
