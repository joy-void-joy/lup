"""Running a program: lup's one runner of them, which every other module's code uses.

The code rules steer every process call here (`subprocess`), so every program
lup runs is started, timed and killed the same way. `lup` re-exports it as a
namespace, `lup.programs`, never its names alone, which would read as lup's
own:

>>> from lup.core.programs import run
>>> run("printf", "%s", "$HOME; true").text()
'$HOME; true'
>>> run("false", checked=False).status
1

`run` waits for a program and returns how it ended (`Ran`); `awaited` does so
on an event loop, which goes on meanwhile; `started` keeps one running beside
its caller, talked to over its input and output; `spawned` runs one whose
output is the caller's own; and `detached` starts one that outlives its
caller. A program ending with a status its caller doesn't accept raises
`ProgramFailedError`, carrying how it ended, and each other way a run fails is
a `ProgramError` of its own. Its companion, `git`, runs git for every module,
imported when first used. Its decisions:
- **A program's arguments are a list, never a line a shell reads,** so a value
  holding a quote, a `$` or a `;` reaches it as written.
- **A program is started from C, as `subprocess` and asyncio do, never by
  forking Python:** a process whose other threads hold locks can fork a child
  that never gets them back, which Python warns of and `filelock` refuses.
- **`within` is the longest a program may run:** one reading what someone else
  writes can wait for good, as git does reading a ref a room made a named pipe
  (`git`).
- **`awaited` kills a process group, not a program:** it answers once every
  process holding the program's pipes has closed them, and a child still
  holding one, as git's `ssh` for a push may, would hold the call past the
  program's own end. So each program starts as the leader of a group of its
  own, and the group is killed.
- **`awaited` holds no thread,** so an event loop goes on serving while a
  program runs, and it kills its program where the wait is cancelled, so
  nothing runs on past its caller's interest in it.
"""

from lup.core.programs.beside import Apart, Child, Running, detached, spawned, started
from lup.core.programs.ended import (
    ProgramError,
    ProgramFailedError,
    ProgramMissingError,
    ProgramOverdueError,
    ProgramOverflowError,
    Ran,
)
from lup.core.programs.waited import awaited, run
lazy from lup.core.programs import git

__all__ = [
    "Apart",
    "Child",
    "ProgramError",
    "ProgramFailedError",
    "ProgramMissingError",
    "ProgramOverdueError",
    "ProgramOverflowError",
    "Ran",
    "Running",
    "awaited",
    "detached",
    "git",
    "run",
    "spawned",
    "started",
]
