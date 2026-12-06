"""`Review`: the module recording what agents change while they work, for the operator to follow, among lup's default modules."""

from typing import ClassVar, override

from lup.core.declaration.grammar import Named
from lup.core.declaration.module import Module, Side
from lup.core.doors.parts import Parts
from lup.core.roles import Role
from lup.core.shell.kinds import FoldKind, Folds, MarkKind, Marks
from lup.core.store.records import Recorded
from lup.review.following import Following
from lup.review.keeping import Keeper
from lup.review.promises import ReviewPromises
from lup.review.recording import Recorder
from lup.review.records import Mark, Writes, WritesUnkept


class Shown(Named[Role]):
    """Path roles, by their names, as the review shows their files."""

    @override
    def named(self, entry: Role) -> str:
        return entry


class Review(Module):
    """What agents change while they work.

    Each call that changes an agent's worktree, a command's as a file tool's,
    snapshotted in their session's own room as it lands, kept by the project's
    own part for that session alone, and read back from what was kept, never
    from a worktree a room writes.
    """

    name = "review"
    side: ClassVar[Side] = "dev"
    """What agents write on a project's code is reviewed where they work on it."""
    folded: Shown = Shown.of("test", "data", "generated")
    """The roles whose files fold whole under their header, which the operator
    has little use for the lines of, and opens where they want to."""
    hidden: Shown = Shown.of("scratch")
    """The roles whose files are never shown, nor kept among what a call
    changed."""
    kinds: Recorded = Recorded.of(Writes, Mark, WritesUnkept)
    """Each session's writes in a worktree, a version a call; how far the
    operator reviewed each file of each branch, a version a mark; and the item
    telling the operator lup couldn't keep a session's writes."""
    folds: Folds = Folds.of(
        FoldKind(name="reviewed", letter="u", called="files reviewed", level=1)
    )
    """The files of a branch standing as the operator marked them, under one
    line saying how many."""
    marks: Marks = Marks.of(MarkKind(name="flagged", colour="warn", says="flagged"))
    """A line a change flags: a public name added or removed, an added
    `ignore`, where the operator's eye goes first."""
    parts: Parts = Parts.of(Recorder, Keeper, Following, ReviewPromises)
