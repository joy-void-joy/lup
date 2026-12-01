# Types for `pylatexenc.macrospec`: how a macro's and an environment's
# arguments are read.

from pylatexenc.latexwalker import LatexNode

class MacroSpec:
    def __init__(self, macroname: str, args_parser: str = "") -> None: ...

class EnvironmentSpec:
    def __init__(
        self, environmentname: str, args_parser: str = "", is_math_mode: bool = False
    ) -> None: ...

class ParsedMacroArgs:
    argspec: str
    argnlist: list[LatexNode | None]

class LatexContextDb:
    def add_context_category(
        self,
        category: str,
        macros: list[MacroSpec] = ...,
        environments: list[EnvironmentSpec] = ...,
        prepend: bool = False,
    ) -> None: ...
