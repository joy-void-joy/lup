# Types for `pylatexenc.latex2text`: LaTeX's text written as its characters.

from pylatexenc.latexwalker import LatexNode
from pylatexenc.macrospec import LatexContextDb

class LatexNodes2Text:
    def __init__(self, latex_context: LatexContextDb | None = None) -> None: ...
    def nodelist_to_text(self, nodelist: list[LatexNode]) -> str: ...
