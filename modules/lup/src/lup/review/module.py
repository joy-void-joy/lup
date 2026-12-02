"""`Review`: the module recording what agents change while they work, for the operator to follow, among lup's default modules."""

from lup.core.declaration.module import Module
from lup.core.doors.parts import Parts
from lup.core.store.records import Recorded
from lup.review.following import Following
from lup.review.promises import ReviewPromises
from lup.review.recording import Recorder
from lup.review.records import Writes


class Review(Module):
    """What agents change while they work.

    Each call that changes an agent's worktree, a command's as a file tool's,
    recorded in their session's own room as it lands, and read back from what
    was recorded, never from a worktree a room writes.
    """

    name = "review"
    kinds: Recorded = Recorded.of(Writes)
    """Each session's writes in a worktree, a version a call."""
    parts: Parts = Parts.of(Recorder, Following, ReviewPromises)
