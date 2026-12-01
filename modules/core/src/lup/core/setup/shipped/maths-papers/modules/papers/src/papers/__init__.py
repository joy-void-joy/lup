"""`papers`: agents writing maths papers, which the operator reads and comments on, statement by statement."""

from lup import Module, Parts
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
