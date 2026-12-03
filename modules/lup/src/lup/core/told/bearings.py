"""What the core tells every session at its start: how its guidance stands, how lup's tools are found, and the room it works in.

The room is said here, not by the machine that makes it: the machine's own
parts hold the machine, and a section is said by a part holding nothing, of a
module every project holds; the core declares what every room holds and hides
(`Core.packages`, `Core.secret_files`), as `lup/machine/rooms/README.md`
describes. What reaches beyond the room is said by the module carrying it: a
push by `remote`, GitHub by `github`.
"""

from string.templatelib import Template

import lup
from lup.core.doors.parts import Part


class Bearings(Part):
    """What every session is told by the core: where it is."""

    @lup.guidance
    async def where_you_are(self) -> Template:
        """Say how the guidance stands, how lup's tools are found, and what the room holds and hides."""
        return where()


def where() -> Template:
    """Return the core's section: how the guidance stands, lup's tools, and the room."""
    return t"""## Where you are

lup is the environment you work in, and this is its guidance: the sections the project's modules say, lup's and its own. Where it differs from your runtime's own instructions, it holds; where two sections differ, the later one holds. Each line was written by an earlier session for the ones after, with its reason, so you can tell when one doesn't fit your case: when one doesn't, or something seems unclear or off, say so. How you work is yours.

**lup's tools** are deferred behind your tool search: each module's section names its own, the rest are listed last, and searching for one by its name loads its description, which says what it takes.

**Your room** is a container lup started for this session on the operator's machine. Its walls keep what runs here, a malicious package or an injected prompt, from harming that machine, which is why your commands run without asking: they aren't there to contain you.
- **It holds** the repository at its own path, its git directory and every worktree, read and written as on the machine, so you can look at another worktree; the same standard machine in every room, `lup` and `uv` on its `PATH`, each worktree given an environment of its own (a worktree's `.venv` reads as empty); and a home of the session's own, its runtime's history shared with the project's other rooms. Keep what matters in the repository, and scratch work under `tmp/`.
- **It hides** each file with a secret's name (an `.env`, a key, a credentials file) whose content the repository's git objects don't hold: it reads as an empty file you can't write. Tell the operator what needs the secret rather than looking for it.
- **git's `config` and `hooks/` are read-only,** since what's written there would run at the operator's next git command. You aren't root, so a system package can't be installed here: one the room lacks belongs in a module's `packages`, in the declaration, with what it's for.
- **It shares the machine's network:** a server you start opens in the operator's browser on `localhost`, and you reach what they run.
"""
