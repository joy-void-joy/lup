"""Private: what never leaves under the operator's name, refused where it would.

Agents see details of the operator's machine in every room, which mounts the
repository at its real path: their home, their user name, the machine's name,
the ssh aliases of the project's remotes. Those, and values the operator adds
in the machine's layer (`~/.config/lup/lup_project.local.py`, which no room
mounts), never leave in a push or a post, and the gate's `private` step fails
on one in the files or a commit the remotes lack:

>>> from lup.private.module import Details, Private, Values
>>> private = Private(
...     values=Values().add("Kestrel Labs", "RTX 4090"),
...     details=Details().drop("hostname", why="my machine is called `desktop`"),
... )

An inbox item's number written in prose (`@1505`) is withheld too: on GitHub it
mentions a user. Its decisions:
- **The list is the machine's alone** (`Withholding`), never lent to a
  container, `Private`'s own parts included, nor shown to a room, so an agent
  never learns what's on it.
- **A refusal says where, never what,** by the kind it found and how to write
  it instead; a push's says to rewrite the commit carrying it, since a push
  sends every commit the remote lacks.
- **Where the list can't be built,** with no `git` or `ssh` on the machine,
  nothing is checked, so nothing leaves.
- **lup's own merge is checked as lup pushes it,** not where it's gated: the
  room lup gates it in reaches nothing of the machine's, list included, so
  the gate's step passes there, saying so, and the push is told at
  `Publishing` as any is (`guard.Checker.check`). Anywhere else, a check that
  can't reach the list is refused.
- **What it doesn't cover:** what leaves through a room's own network, a
  commit's author and committer, an annotated tag's message, and what's
  published already, whose GitHub edit history only the operator clears.
"""
