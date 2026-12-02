"""`Papers`' promises: what someone can count on of how a paper is read."""

from typing import Annotated

from annotated_types import Interval

import lup
from lup import Fold, Model, Part
from lup.core.testing import Testing
from papers.paper import Paper
from papers.shown import shown


class Before(Model):
    """What comes before a statement in its section: how many remarks."""

    remarks: Annotated[int, Interval(ge=0, le=3)]


class PapersPromises(Part):
    """What someone can count on of how `papers` reads a paper."""

    @lup.scenario
    async def every_statement_keeps_its_proof(self, by: Testing) -> None:
        """Each statement a paper holds is read with the proof right after it, and a proof after anything else belongs to no statement."""
        proving = by.any(bool)
        latex = "\\section{A}\n\\begin{lemma}\\label{l}One.\\end{lemma}\n" + (
            "\\begin{proof}Two.\\end{proof}\n" if proving else "Words.\n"
        )
        [statement] = Paper.read(latex).statements()
        assert statement.label == "l"
        assert (statement.proof is not None) == proving

    @lup.scenario
    async def a_statement_keeps_its_place_as_the_text_around_it_changes(
        self, by: Testing
    ) -> None:
        """A labelled statement shows as a fold holding its proof, and keeps its fold's id, which a comment on it is kept by, whatever prose and statements come before it."""
        before = "\\begin{remark}First.\\end{remark}\n" * by.any(Before).remarks
        latex = (
            f"\\section{{A}}\n{before}Some words.\n"
            "\\begin{theorem}\\label{thm:main}Main.\\end{theorem}\n"
            "\\begin{proof}Because.\\end{proof}\n"
        )
        [section] = shown(Paper.read(latex), "paper")
        assert isinstance(section, Fold)
        assert isinstance(section.content, list)
        folds = [each for each in section.content if isinstance(each, Fold)]
        [main] = [each for each in folds if each.id.endswith("/thm:main")]
        assert main.id == "paper/section-1/thm:main"
        assert isinstance(main.content, list)
        assert [each.kind for each in main.content if isinstance(each, Fold)] == [
            "proof"
        ]
