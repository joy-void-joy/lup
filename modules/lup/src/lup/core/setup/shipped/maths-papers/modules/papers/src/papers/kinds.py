"""What `papers` keeps in lup's store: each run, a session writing one paper, and each version of its paper the run's agent submitted, drawn to its run."""

from lup import Edge, Node
from papers.lean import Linked


class Run(Node):
    """A session writing one paper: which session, and the paper's directory under `papers/`."""

    kind: str = "papers:run"
    session: str
    """lup's id for the session, every conversation of which is the run's."""
    slug: str = ""
    """The paper's directory under `papers/`, as its first version named it;
    empty until then."""
    topic: str = ""
    """What the paper is to be about: the run's first words, as `papers <topic>`
    started it; empty where its first turn wasn't heard."""


class Submission(Node):
    """One version of a run's paper, as its agent submitted it: its LaTeX, whole, and where it was in their worktree."""

    kind: str = "papers:submission"
    source: str
    path: str
    """The paper's file, from the worktree's root: `papers/<slug>/paper.tex`."""
    lean: list[Linked] = []
    """How each Lean declaration its statements name stood as it was submitted."""
    item: int | None = None
    """The inbox's item telling the operator of it, once it's posted."""


class Of(Edge):
    """A submission, drawn to its run."""

    kind: str = "papers:of"
