"""The review: what agents change while they work, recorded call by call in their own rooms, for the operator to follow and mark.

`Review` is a module of its own among lup's default modules (`DESIGN.md`,
*Looking in*).

**Each call is kept as it left the worktree.** A part in each session's own
room (`Recorder`) snapshots the worktree as the session first finds it, then
after every call, whichever conversation of the session made it, and where the
worktree changed, hands the call over to be kept: a version of the session's
`Writes` in the store, with each file it added, changed or removed. A
snapshot is the worktree as `git add --all` would commit it, so a command's
writes count as a file tool's, and nothing reads what a call was given. The
room is the wall: the machine never reads a worktree a room writes, so whatever
reads an agent's writes reads what was kept, git's objects in the repository's
store, each checked against its id, and lup's store.

**The project's own part keeps it** (`Keeper`), since the store keeps nothing
a room's code, the agent's own, says: run in the project's container from
approved code, it keeps what a room hands it as a version of that room's own
session's writes, the session being the one lup vouches for from where the
call came, never one the call names. Where lup can't keep a session's writes,
the operator is told, once for the session, in an item in its agent's name
(`WritesUnkept`), and the agent never is: it's lup's failure, not theirs.

**A branch is reviewed from the operator's marks** (`Following.changes`): each
file that differs from the version they last marked reviewed on its branch,
else from where the branch left the integration branch, so what the
integration branch took in since never shows as the branch undoing it. A
file's role (`lup docs roles`) decides how it shows: a test, data or a
generated file folds whole (`Review.folded`), scratch never shows nor is kept
among what a call changed (`Review.hidden`). Space d on a file marks it
reviewed at the version shown (`Following.reviewed`), the version's text kept
with the mark; standing there it's settled, and written again it shows only
what changed since.

**A file says why it's open and what it's for** (`lup.review.reading`): its
header says what its change is flagged for, a new file, a public name added or
removed, an added `ignore`, each such line marked with what it triggered, then
the summary of its package's docstring and of its own. A flag points the
operator's eye and asks nothing on its own, since every landing is reviewed
whole; it's read from the change since their mark, so what they've marked is
never flagged again.

**A landing's review reads the same marks** (`Following.landing_files`):
landing, which requires the review, lays out each file its tip changes as the
review does, from the operator's mark where there's one, a file standing as
marked settled, so they read at landing only what they haven't marked.
"""

from lup.core.doors.parties import Agent
from lup.core.types import Model
from lup.review.records import FileWrite, Writes


class WritesOf(Model):
    """Whose writes to show: an agent, with the subagents of theirs."""

    agent: Agent


class WritesIn(Model):
    """A worktree the calling session works in, by its root as the session's room mounts it: where to read back the last version kept of the session's writes."""

    worktree: str


class LastWrites(Model):
    """The last version kept of a session's writes in a worktree; none where none is."""

    version: Writes | None = None


class Snapshot(Model):
    """The calling session's worktree as its room's part snapshotted it, after one of its calls or as the session found it: what the room hands over to be kept as the next version of the session's writes there.

    Its session is the caller's, as lup vouches for it from where the call
    came: a snapshot names none.
    """

    worktree: str
    """The worktree's root, as the session's room mounts it."""
    branch: str | None = None
    head: str | None = None
    tree: str
    """The worktree's files, as a tree in the repository's store."""
    agent: Agent | None = None
    """The conversation whose call it is, the session's own or a subagent's;
    none where it's the worktree as the session found it."""
    call: str | None = None
    tool: str | None = None
    changed: list[FileWrite] = []
    """Each file that differs from the last version kept, in path order."""


class Unkept(Model):
    """Why the calling session's room couldn't snapshot what a call changed: for the operator, never the agent."""

    why: str


class Marking(Model):
    """A file to mark reviewed at the version shown: the branch it's on, its path from the worktree's root, and the version, as git names its content; none for its removal."""

    branch: str
    path: str
    blob: str | None = None


class LandingFiles(Model):
    """A landing's files to show: its repository, as lup names it, its branch, and the trees it's read against and lands, by their ids."""

    repository: str
    branch: str
    before: str
    after: str


__all__ = [
    "LandingFiles",
    "LastWrites",
    "Marking",
    "Snapshot",
    "Unkept",
    "WritesIn",
    "WritesOf",
]
