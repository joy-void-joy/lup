"""What the review keeps in the store: each agent's writes, call by call, as their room's part saw them land."""

from lup.core.store.records import Node
from lup.core.types import Model
from lup.inbox.records import Item


class FileWrite(Model):
    """One file a call changed: its path from the worktree's root, and its blob before and after, as git names its content."""

    path: str
    before: str | None = None
    """Its blob before the call; none where the file wasn't there."""
    after: str | None = None
    """Its blob after the call; none where the call removed it."""


class Writes(Node):
    """A session's writes in one worktree: each version one of its calls, as it left the worktree, with the files it changed since the version before.

    Its first version is the worktree as the session found it, so what was
    there before isn't counted as anyone's of it; so is a version taken as the
    session starts again, its files changed meanwhile by none of its calls.
    Every file git would commit is snapshotted, a command's writes as well as a
    file tool's, but those git ignores; each version's `tree` is the worktree's
    files as `git add --all` would commit them, kept as git objects in the
    repository's store, and `changed` what differs from the version before,
    scratch left out. Which conversation made the call is `agent`, the
    session's own or a subagent's, since they share the worktree. When each
    version was kept is the store's own `at`.
    """

    kind: str = "review:writes"
    session: str
    """lup's id for the session whose calls these are."""
    agent: str | None = None
    """lup's id for the conversation whose call this version is, the session's
    own or a subagent's; none where it's the worktree as the session found it."""
    worktree: str
    """The worktree's root, as the session's room mounts it."""
    branch: str | None = None
    """The branch checked out there as the call finished; none where `HEAD` is
    detached."""
    head: str | None = None
    """The commit `HEAD` named as the call finished; none before the first."""
    tree: str
    """The worktree's files as the call left them, as a tree in the
    repository's store."""
    call: str | None = None
    """The runtime's id for the call; none for the worktree as the session
    found it."""
    tool: str | None = None
    """The tool called, by the runtime's name for it."""
    changed: list[FileWrite] = []
    """Each file that differs from the version before, in path order."""


class Mark(Node):
    """How far the operator has reviewed a file on a branch: each version the version they marked reviewed, and its text.

    One node for each file of each branch, every version kept, the latest
    standing. A file's review starts from its latest mark: what changed since
    shows, and a file standing at the version marked is settled. The text is
    kept here, not only as the blob git names, since a version never
    committed is a loose object `git gc` may prune.
    """

    kind: str = "review:mark"
    branch: str
    path: str
    """The file's path from the worktree's root."""
    blob: str | None = None
    """The version marked, as git names its content; none where the operator
    marked the file's removal."""
    text: str | None = None
    """Its text, where it's text; none where it's removed or binary."""


class WritesUnkept(Item):
    """What lup couldn't keep of a session's writes for the operator's review, and why: said in the session's agent's name, beside their work, as news, since there's nothing for the operator to answer, and never told to the agent, whose failure it isn't."""

    kind: str = "review:unkept"
