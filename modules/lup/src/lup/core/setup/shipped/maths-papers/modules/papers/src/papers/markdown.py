r"""A paper's LaTeX as Markdown, as the dashboard shows it: its text, its maths as written between `$` and `$$`, which the page draws, and what LaTeX's macros say written out.

- **Maths** is kept as written: inline between `$`, displayed (`\[…\]`,
  `equation`, `align` and the like) between `$$` on lines of their own, so a
  comment on a passage quotes the LaTeX the paper holds.
- **Text** is the source's, each line's indentation set down to one space at
  most, since four would read as Markdown's code; LaTeX's own text macros are
  written as their characters (`\'e` as `é`, `~` as a space that doesn't
  break).
- **Emphasis, lists and references** are Markdown's: `\emph` as `*…*`,
  `itemize` as `- …`, `\ref{…}` as what it names, `\cite{…}` as `[…]`.
- **What can't be drawn,** as a figure or a TikZ picture, is its LaTeX in a
  block of code.
"""

from typing import Literal, get_args

from pylatexenc.latex2text import LatexNodes2Text
from pylatexenc.latexwalker import (
    LatexCharsNode,
    LatexCommentNode,
    LatexEnvironmentNode,
    LatexGroupNode,
    LatexMacroNode,
    LatexMathNode,
    LatexNode,
)

from lup import Model

type Kind = Literal[
    "theorem",
    "lemma",
    "proposition",
    "corollary",
    "definition",
    "example",
    "remark",
    "conjecture",
]
"""The statements a paper numbers, each `amsthm`'s environment of that name."""

type Displayed = Literal[
    "equation",
    "equation*",
    "align",
    "align*",
    "gather",
    "gather*",
    "multline",
    "multline*",
]
"""The environments of displayed maths, drawn as written between `$$`."""

type Holding = Literal[
    "center",
    "flushleft",
    "flushright",
    "quote",
    "quotation",
    "abstract",
    "document",
    "proof",
    Kind,
]
"""The environments of text, drawn as the text they hold."""

type Listing = Literal["itemize", "enumerate", "description"]
"""The environments of lists, drawn as Markdown's."""

type Unsaid = Literal[
    "label",
    "lean",
    "title",
    "author",
    "date",
    "maketitle",
    "noindent",
    "smallskip",
    "medskip",
    "bigskip",
    "newpage",
    "clearpage",
    "item",
]
"""The macros that say nothing in a paper's text: what they mark is read
apart, or only sets its page."""


class Target(Model):
    r"""What a label names: its number, and what it is, as `\cref` says it."""

    number: str
    r"""Its number, as `\ref` says it: `1.2` for a statement, `1` for a section."""
    called: str
    r"""What it is, as `\cref` says it before its number: `Lemma`, `Section`."""


def markdown(nodes: list[LatexNode], targets: dict[str, Target]) -> str:
    r"""Return `nodes` as Markdown, each label they cite named as `targets` say, with no blank line repeated and none at its ends.

    >>> from pylatexenc.latexwalker import LatexWalker
    >>> def read(latex: str) -> str:
    ...     nodes, _, _ = LatexWalker(latex).get_latex_nodes()
    ...     return markdown(nodes, {"a": Target(number="2.1", called="Lemma")})
    >>> read(r"By \cref{a}, $\{x\}$ is \textbf{finite}.")
    'By Lemma 2.1, $\\{x\\}$ is **finite**.'
    >>> print(read(r"Hence \[ \sum_i i \] and so on."))
    Hence
    <BLANKLINE>
    $$
    \sum_i i
    $$
    <BLANKLINE>
    and so on.
    """
    text = "".join(drawn(each, targets) for each in nodes)

    def settled(line: str) -> str:
        """Return a line, the one space a run of text left at its start taken off, a list's own indentation, two spaces or more, kept."""
        if line.startswith("  ") or line == line.lstrip():
            return line.rstrip()
        return line.strip()

    lines = [settled(each) for each in text.splitlines()]
    kept = [line for at, line in enumerate(lines) if line or (at > 0 and lines[at - 1])]
    return "\n".join(kept).strip()


def drawn(node: LatexNode, targets: dict[str, Target]) -> str:
    """Return one node as Markdown."""
    match node:
        case LatexCommentNode():
            return ""
        case LatexCharsNode():
            return dedented(node.chars)
        case LatexMathNode(displaytype="inline"):
            return f"${verbatim(node.nodelist)}$"
        case LatexMathNode():
            return f"\n\n$$\n{verbatim(node.nodelist).strip()}\n$$\n\n"
        case LatexGroupNode():
            return "".join(drawn(each, targets) for each in node.nodelist)
        case LatexEnvironmentNode():
            return environment(node, targets)
        case LatexMacroNode():
            return macro(node, targets)
        case _:
            return LatexNodes2Text().nodelist_to_text([node])


def environment(node: LatexEnvironmentNode, targets: dict[str, Target]) -> str:
    """Return an environment as Markdown: displayed maths as written, a list as Markdown's, an environment of text as what it holds, and any other as its LaTeX in a block of code."""
    name = node.environmentname
    if name in get_args(Displayed.__value__):
        return f"\n\n$$\n{node.latex_verbatim().strip()}\n$$\n\n"
    if name in get_args(Listing.__value__):
        return f"\n\n{listed(node, targets)}\n\n"
    if name in get_args(Holding.__value__):
        return f"\n\n{markdown(node.nodelist, targets)}\n\n"
    return f"\n\n```latex\n{node.latex_verbatim().strip()}\n```\n\n"


def listed(node: LatexEnvironmentNode, targets: dict[str, Target]) -> str:
    r"""Return a list as Markdown's: each `\item` a line, numbered where it's `enumerate`, what it holds after its marker, its own lines under it."""
    starts = [
        index
        for index, each in enumerate(node.nodelist)
        if isinstance(each, LatexMacroNode) and each.macroname == "item"
    ]
    ends = [*starts[1:], len(node.nodelist)]
    items = [
        markdown(node.nodelist[start + 1 : end], targets)
        for start, end in zip(starts, ends, strict=True)
    ]
    numbered = node.environmentname == "enumerate"
    return "\n".join(
        marked(f"{place}. " if numbered else "- ", item)
        for place, item in enumerate(items, start=1)
    )


def marked(marker: str, item: str) -> str:
    """Return a list's item as Markdown: its marker before its first line, each line after under it."""
    lines = item.splitlines() or [""]
    under = " " * len(marker)
    return "\n".join(
        [marker + lines[0], *(under + each if each else "" for each in lines[1:])]
    )


def macro(node: LatexMacroNode, targets: dict[str, Target]) -> str:
    """Return a macro as Markdown: emphasis as Markdown's, a reference as what it names, a citation in brackets, a subsection as a heading, and what LaTeX writes as text otherwise."""
    name = node.macroname
    if name in get_args(Unsaid.__value__):
        return ""
    held = markdown(argument(node, -1), targets)
    match name:
        case "emph" | "textit":
            return f"*{held}*"
        case "textbf":
            return f"**{held}**"
        case "texttt":
            return f"`{held}`"
        case "ref" | "cref" | "Cref" | "eqref":
            return cited(name, plain(argument(node, -1)), targets)
        case "cite":
            return f"[{plain(argument(node, -1))}]"
        case "url":
            return f"<{plain(argument(node, -1))}>"
        case "href":
            return f"[{held}]({plain(argument(node, 0))})"
        case "footnote":
            return f" ({held})"
        case "subsection" | "subsubsection" | "paragraph":
            return f"\n\n### {held}\n\n"
        case "par":
            return "\n\n"
        case "\\":
            return "\\\n"
        case _:
            return LatexNodes2Text().nodelist_to_text([node])


def cited(how: str, label: str, targets: dict[str, Target]) -> str:
    r"""Return a reference to `label` as LaTeX writes it: `\ref` its number, `\cref` what it is and its number, `\eqref` its number in brackets; `??` where nothing has that label, as LaTeX writes it.

    >>> cited("cref", "a", {"a": Target(number="1", called="Section")})
    'Section 1'
    >>> cited("ref", "b", {})
    '**??**'
    """
    target = targets.get(label)
    if target is None:
        return "**??**"
    match how:
        case "cref" | "Cref":
            return f"{target.called} {target.number}"
        case "eqref":
            return f"({target.number})"
        case _:
            return target.number


def argument(macro: LatexMacroNode | LatexEnvironmentNode, at: int) -> list[LatexNode]:
    """Return the nodes of `macro`'s argument at `at`, as its arguments are counted, its last at -1; none where it wasn't given."""
    given = [] if macro.nodeargd is None else macro.nodeargd.argnlist
    if not -len(given) <= at < len(given):
        return []
    match given[at]:
        case None:
            return []
        case LatexGroupNode() as group:
            return group.nodelist
        case found:
            return [found]


def plain(nodes: list[LatexNode]) -> str:
    """Return what `nodes` say as plain text: a label, a key, a Lean name."""
    return LatexNodes2Text().nodelist_to_text(nodes).strip()


def verbatim(nodes: list[LatexNode]) -> str:
    """Return `nodes` as written: maths, which the page draws from its LaTeX."""
    return "".join(each.latex_verbatim() for each in nodes)


def dedented(chars: str) -> str:
    r"""Return a run of a paper's text with each line's indentation set down to one space at most, and a line holding only space empty, but a run holding only space on one line, which stays one space between what's around it.

    >>> dedented("a  ")
    'a  '
    >>> dedented("\n    By induction.\n")
    '\n By induction.\n'
    """
    lines = chars.splitlines()
    if len(lines) == 1 and not lines[0].strip():
        return " "
    ended = "\n" if chars.endswith("\n") else ""
    return (
        "\n".join(
            (
                ""
                if not each.strip()
                else (" " if each != each.lstrip() else "") + each.lstrip()
            )
            for each in lines
        )
        + ended
    )
