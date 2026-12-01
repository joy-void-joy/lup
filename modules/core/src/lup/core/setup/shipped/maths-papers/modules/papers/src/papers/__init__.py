"""`papers`: agents writing maths papers, which the operator reads and comments on, statement by statement."""

from lup import FoldKind, Folds, Module, Parts
from papers.guidance import Guide
from papers.promises import PapersPromises


class Papers(Module):
    """Agents writing maths papers, which you read and comment on.

    A paper is LaTeX, `papers/<slug>/paper.tex`, read into its sections,
    statements and proofs (`papers.paper`), and shown as Markdown with its
    maths as written, which the dashboard draws (`papers.markdown`).
    """

    name = "papers"
    # lup: defer(issue=4, why="the writing guide is told to every session of the project, those working on its code among them, until a project declares rooms of its own and a section reaches one room's sessions alone")
    parts: Parts = Parts.of(Guide, PapersPromises)
    folds: Folds = Folds.of(
        FoldKind(name="paper", letter="w", called="paper", level=1, outlined=True),
        FoldKind(
            name="section",
            letter="s",
            called="section",
            level=2,
            starts_open=True,
            outlined=True,
        ),
        FoldKind(
            name="statement",
            letter="e",
            called="statement",
            level=3,
            starts_open=True,
            outlined=True,
        ),
        FoldKind(name="proof", letter="o", called="proof", level=4, starts_open=True),
    )
    """The folds a paper shows in: the paper, its sections, their statements, and
    proofs, each kind open as it's first shown but the paper."""
