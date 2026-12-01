# Types for `pylatexenc.latexwalker`: the walker reading LaTeX into nodes, and
# the nodes it reads.

from pylatexenc.macrospec import LatexContextDb, ParsedMacroArgs

class LatexNode:
    pos: int
    len: int
    def latex_verbatim(self) -> str: ...

class LatexCharsNode(LatexNode):
    chars: str

class LatexCommentNode(LatexNode):
    comment: str

class LatexGroupNode(LatexNode):
    nodelist: list[LatexNode]

class LatexMacroNode(LatexNode):
    macroname: str
    nodeargd: ParsedMacroArgs | None

class LatexEnvironmentNode(LatexNode):
    environmentname: str
    nodelist: list[LatexNode]
    nodeargd: ParsedMacroArgs | None

class LatexSpecialsNode(LatexNode):
    specials_chars: str

class LatexMathNode(LatexNode):
    displaytype: str
    nodelist: list[LatexNode]

class LatexWalker:
    def __init__(self, s: str, latex_context: LatexContextDb | None = None) -> None: ...
    # lup: ignore("tuple-shape", why="pylatexenc returns the nodes read, where they start and how long they run, as a tuple")
    def get_latex_nodes(self, pos: int = 0) -> tuple[list[LatexNode], int, int]: ...

def get_default_latex_context_db() -> LatexContextDb: ...
