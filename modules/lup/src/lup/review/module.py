"""`Review`: the module recording what agents change while they work, for the operator to follow, among lup's default modules."""

from typing import ClassVar, override

from lup.core.declaration.grammar import Named
from lup.core.declaration.module import Module, Side
from lup.core.doors.parts import Parts
from lup.core.roles import Role
from lup.core.shell.kinds import FoldKind, Folds, MarkKind, Marks
from lup.core.store.records import Recorded
from lup.review.following import Following
from lup.review.promises import ReviewPromises
from lup.review.recording import Recorder
from lup.review.records import Mark, Writes


class Shown(Named[Role]):
    """Path roles, by their names, as the review shows their files."""

    @override
    def named(self, entry: Role) -> str:
        return entry


class Review(Module):
    """What agents change while they work.

    Each call that changes an agent's worktree, a command's as a file tool's,
    recorded in their session's own room as it lands, and read back from what
    was recorded, never from a worktree a room writes.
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
    kinds: Recorded = Recorded.of(Writes, Mark)
    """Each session's writes in a worktree, a version a call; and how far the
    operator reviewed each file of each branch, a version a mark."""
    folds: Folds = Folds.of(
        FoldKind(name="reviewed", letter="u", called="files reviewed", level=1)
    )
    """The files of a branch standing as the operator marked them, under one
    line saying how many."""
    marks: Marks = Marks.of(MarkKind(name="flagged", colour="warn", says="flagged"))
    """A line a change flags: a public name added or removed, an added
    `ignore`, where the operator's eye goes first."""
    parts: Parts = Parts.of(Recorder, Following, ReviewPromises)
