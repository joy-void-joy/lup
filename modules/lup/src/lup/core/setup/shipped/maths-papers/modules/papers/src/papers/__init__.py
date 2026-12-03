"""`papers`: agents writing maths papers, which the operator reads and comments on, statement by statement."""

from lup import (
    Cache,
    Caches,
    Column,
    FoldKind,
    Folds,
    Following,
    Layout,
    Layouts,
    Module,
    Parts,
    Recorded,
    Viewed,
    Viewing,
)
from papers.editor import Editor, Listing, NewVersion
from papers.guidance import Guide
from papers.kinds import Of, Run, Submission
from papers.promises import PapersPromises
from papers.writing import Writing


class Papers(Module):
    """Agents writing maths papers, which you read and comment on.

    A paper is LaTeX, `papers/<slug>/paper.tex`, read into its sections,
    statements and proofs (`papers.paper`), and shown as Markdown with its
    maths as written, which the dashboard draws (`papers.markdown`). A run,
    a session writing one paper, compiles and submits it from its room
    (`papers.writing`), and the editor's desk keeps each version and shows
    the last (`papers.editor`). It serves the project side: its guidance and
    its room's tools reach the runs, never a session working on its code.
    """

    name = "papers"
    parts: Parts = Parts.of(Guide, Editor, Writing, PapersPromises)
    kinds: Recorded = Recorded.of(Run, Submission, Of, NewVersion)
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
    caches: Caches = Caches.of(
        Cache(
            name="elan",
            why="Lean's toolchains, which elan fetches on a run's first Lean check",
            variable="ELAN_HOME",
            programs="bin",
        ),
        Cache(
            name="mathlib",
            why="the Lean project with mathlib every run checks its proofs against, fetched once",
            variable="PAPERS_MATHLIB",
        ),
    )
    """Lean's, shared by every run of the project, so mathlib's gigabytes are
    fetched once rather than in each run's room (`papers.lean`)."""
    layouts: Layouts = Layouts.of(
        Layout(
            name="papers",
            columns=[
                Column(width=3, panes=[Following(name="paper", follows="runs")]),
                Column(
                    width=2,
                    panes=[
                        Viewed(name="runs", shows=Viewing.of(Editor.runs, Listing()))
                    ],
                ),
            ],
        )
    )
    """The project's dashboard: the paper of the run the cursor is in, and the
    runs, each with what's said between you and its agent under it."""
