"""`Papers`' promises: what someone can count on of how a paper is read."""

import lup
from lup import Part
from lup.core.testing import Testing
from papers.paper import Paper


class PapersPromises(Part):
    """What someone can count on of how `papers` reads a paper."""

    @lup.promise
    async def every_statement_keeps_its_proof(self, by: Testing) -> None:
        """Each statement a paper holds is read with the proof right after it, and a proof after anything else belongs to no statement."""
        proving = by.any(bool)
        latex = "\\section{A}\n\\begin{lemma}\\label{l}One.\\end{lemma}\n" + (
            "\\begin{proof}Two.\\end{proof}\n" if proving else "Words.\n"
        )
        [statement] = Paper.read(latex).statements()
        assert statement.label == "l"
        assert (statement.proof is not None) == proving
