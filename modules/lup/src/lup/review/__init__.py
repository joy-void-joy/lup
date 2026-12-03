"""The review: what agents change while they work, recorded call by call in their own rooms, for the operator to follow and mark.

`Review` is a module of its own among lup's default modules (`DESIGN.md`,
*Looking in*).

**Each call is kept as it left the worktree.** A part in each session's own
room (`Recorder`) keeps the worktree as the session first finds it, then
snapshots it after every call, whichever conversation of the session made it,
and keeps the call where the worktree changed: a version of the session's
`Writes` in the store, with each file it added, changed or removed. A
snapshot is the worktree as `git add --all` would commit it, so a command's
writes count as a file tool's, and nothing reads what a call was given. The
room is the wall: the machine never reads a worktree a room writes, so whatever
reads an agent's writes reads what the room's part kept, git's objects in the
repository's store, each checked against its id, and lup's store.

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


class WritesOf(Model):
    """Whose writes to show: an agent, with the subagents of theirs."""

    agent: Agent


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


__all__ = ["LandingFiles", "Marking", "WritesOf"]
