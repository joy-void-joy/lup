r"""A paper as `papers` reads it: its LaTeX, read with `pylatexenc`, as its title, its abstract, its sections and their statements, each with the proof that follows it, and each part's text as Markdown, its maths as written (`papers.markdown`).

A paper follows the template's conventions (this module's `README.md`):
`amsthm`'s statements sharing one counter, numbered within their section, each
with a `\label`, and with `\lean{…}` naming the Lean declaration that proves
it, where one does.
"""

from collections.abc import Iterator
from itertools import groupby, pairwise
from typing import get_args

from pylatexenc.latexwalker import (
    LatexCharsNode,
    LatexCommentNode,
    LatexEnvironmentNode,
    LatexMacroNode,
    LatexNode,
    LatexWalker,
    get_default_latex_context_db,
)
from pylatexenc.macrospec import EnvironmentSpec, MacroSpec

from lup import Model
from papers.markdown import Kind, Target, argument, markdown, plain, verbatim


class Prose(Model):
    """A run of a section's text between its statements, as Markdown."""

    text: str


class Statement(Model):
    """A numbered statement, and the proof that follows it, where one does."""

    kind: Kind
    number: str
    """Its number, its section's and its place there: `1.2`."""
    name: str | None = None
    """What it's called, as its optional argument gives it: `Rédei`."""
    label: str | None = None
    lean: str | None = None
    r"""The Lean declaration that proves it, as `\lean{…}` names it."""
    text: str
    """What it states, as Markdown."""
    proof: str | None = None
    """Its proof, as Markdown, where one follows it."""

    def called(self) -> str:
        """Say it as a paper heads it: `Theorem 1.1 (Rédei)`.

        >>> Statement(kind="theorem", number="1.1", name="Rédei", text="").called()
        'Theorem 1.1 (Rédei)'
        """
        named = "" if self.name is None else f" ({self.name})"
        return f"{self.kind.capitalize()} {self.number}{named}"


class Proof(Model):
    """A proof that doesn't follow the statement it proves, where the paper puts it: `Proof of Theorem 1.4`."""

    heading: str
    """What it's headed, as Markdown: its optional argument, or `Proof`."""
    text: str


class Section(Model):
    """A section: its number, its title, and its prose and statements in order."""

    number: str
    """Its number; empty for what comes before a paper's first section."""
    title: str
    """Its title, as Markdown."""
    label: str | None = None
    parts: list[Prose | Statement | Proof] = []


class Paper(Model):
    """A paper, read from its LaTeX."""

    title: str
    abstract: str | None = None
    sections: list[Section] = []
    macros: dict[str, str] = {}
    r"""The macros it defines (`\newcommand`, `\DeclareMathOperator`), each name
    to what it stands for, which its maths is drawn with."""

    def statements(self) -> list[Statement]:
        """Return its statements, in order."""
        return [
            part
            for section in self.sections
            for part in section.parts
            if isinstance(part, Statement)
        ]

    @classmethod
    def read(cls, latex: str) -> Paper:
        r"""Read a paper from its LaTeX: its document, or the whole text where there's no `document` environment.

        >>> paper = Paper.read(r'''
        ... \title{Paths}
        ... \begin{document}
        ... \section{Tournaments}\label{sec:t}
        ... A \emph{tournament} on $n$ vertices.
        ... \begin{theorem}[R\'edei]\label{thm:r}\lean{Tournament.path}
        ... Every tournament has a path, as in Section~\ref{sec:t}.
        ... \end{theorem}
        ... \begin{proof}By induction.\end{proof}
        ... \end{document}
        ... ''')
        >>> paper.title
        'Paths'
        >>> [statement] = paper.statements()
        >>> statement.called(), statement.lean, statement.proof
        ('Theorem 1.1 (Rédei)', 'Tournament.path', 'By induction.')
        >>> statement.text
        'Every tournament has a path, as in Section\xa01.'
        >>> paper.sections[0].parts[0].text
        'A *tournament* on $n$ vertices.'
        """
        nodes = walked(latex)
        document = next(
            (
                each.nodelist
                for each in nodes
                if isinstance(each, LatexEnvironmentNode)
                and each.environmentname == "document"
            ),
            nodes,
        )
        chunks = chunked(document)
        targets = {
            each.label: each.target for chunk in chunks for each in chunk.labelled()
        }
        titles = [
            markdown(argument(each, -1), targets)
            for each in [*nodes, *document]
            if isinstance(each, LatexMacroNode) and each.macroname == "title"
        ]
        abstracts = [
            markdown(each.nodelist, targets)
            for each in document
            if isinstance(each, LatexEnvironmentNode)
            and each.environmentname == "abstract"
        ]
        sections = [each.section(targets) for each in chunks]
        return cls(
            title=next(iter(titles), ""),
            abstract=next(iter(abstracts), None),
            sections=[each for each in sections if each.number or each.parts],
            macros={each.name: each.body for each in defined([*nodes, *document])},
        )


class Labelled(Model):
    """A label, and what it names."""

    label: str
    target: Target


class Found(Model, arbitrary_types_allowed=True):
    """A statement as it's found in a section, before its text is read as Markdown: its kind, its number, its place among the section's nodes, and its proof's, where one follows it."""

    kind: Kind
    number: str
    at: int
    node: LatexEnvironmentNode
    proof: int | None = None
    """The place of its proof among the section's nodes, where one follows it."""

    def labels(self) -> list[str]:
        """Return the labels it carries."""
        return carried(self.node.nodelist, "label")

    def statement(
        self, nodes: list[LatexNode], targets: dict[str, Target]
    ) -> Statement:
        """Read it as a statement, among its section's `nodes`, its text and its proof's as Markdown."""
        name = argument(self.node, 0)
        proof = None if self.proof is None else nodes[self.proof]
        return Statement(
            kind=self.kind,
            number=self.number,
            name=markdown(name, targets) if name else None,
            label=next(iter(self.labels()), None),
            lean=next(iter(carried(self.node.nodelist, "lean")), None),
            text=markdown(self.node.nodelist, targets),
            proof=markdown(proof.nodelist, targets)
            if isinstance(proof, LatexEnvironmentNode)
            else None,
        )


class Chunk(Model, arbitrary_types_allowed=True):
    r"""A section as it's found in a paper's document, before its text is read as Markdown: its number, the `\section` opening it, and its own nodes."""

    number: str
    """Its number; empty for what comes before the first section."""
    heading: LatexMacroNode | None = None
    r"""The `\section` opening it; none before the first section."""
    nodes: list[LatexNode] = []

    def found(self) -> list[Found]:
        """Return its statements, numbered in order, each with the proof that follows it, where one does."""
        stated = [
            (index, node)
            for index, node in enumerate(self.nodes)
            if isinstance(node, LatexEnvironmentNode) and kind(node) is not None
        ]
        return [
            Found(
                kind=found,
                number=f"{self.number}.{place}" if self.number else str(place),
                at=index,
                node=node,
                proof=proved(self.nodes, index),
            )
            for place, (index, node) in enumerate(stated, start=1)
            if (found := kind(node)) is not None
        ]

    def label(self) -> str | None:
        r"""Return the label right after its `\section`, where it carries one."""
        match said(self.nodes):
            case [LatexMacroNode(macroname="label") as first, *_] if self.number:
                return plain(argument(first, 0))
            case _:
                return None

    def labelled(self) -> list[Labelled]:
        """Return each label it holds, with what it names: itself, and its statements."""
        own = self.label()
        heading = Target(number=self.number, called="Section")
        return [
            *([] if own is None else [Labelled(label=own, target=heading)]),
            *(
                Labelled(
                    label=label,
                    target=Target(number=each.number, called=each.kind.capitalize()),
                )
                for each in self.found()
                for label in each.labels()
            ),
        ]

    def section(self, targets: dict[str, Target]) -> Section:
        """Read it as a section: its runs of text, its statements, each with the proof following it, and the proofs following none, in order, its text as Markdown."""
        found = self.found()
        proofs = [each.proof for each in found if each.proof is not None]
        alone = {
            index: Alone(node=node)
            for index, node in enumerate(self.nodes)
            if isinstance(node, LatexEnvironmentNode)
            and node.environmentname == "proof"
            and index not in proofs
        }
        by_place: dict[int, Found | Alone] = {each.at: each for each in found} | alone
        edges = [-1, *sorted([*by_place, *proofs]), len(self.nodes)]
        between = [
            part
            for start, end in pairwise(edges)
            for part in [
                *self.nodes[start + 1 : end],
                *([by_place[end]] if end in by_place else []),
            ]
        ]
        title = [] if self.heading is None else argument(self.heading, -1)
        return Section(
            number=self.number,
            title=markdown(title, targets),
            label=self.label(),
            parts=list(parted(between, self.nodes, targets)),
        )


class Alone(Model, arbitrary_types_allowed=True):
    """A proof as it's found in a section, following no statement."""

    node: LatexEnvironmentNode

    def proof(self, targets: dict[str, Target]) -> Proof:
        """Read it as a proof, headed by its optional argument, its text as Markdown."""
        heading = argument(self.node, 0)
        return Proof(
            heading=markdown(heading, targets) if heading else "Proof",
            text=markdown(self.node.nodelist, targets),
        )


def parted(
    between: list[LatexNode | Found | Alone],
    nodes: list[LatexNode],
    targets: dict[str, Target],
) -> Iterator[Prose | Statement | Proof]:
    """Yield what `between` holds as a section's parts: each run of nodes as prose, where it says anything, each statement found, and each proof following none."""
    for read, run in groupby(between, key=lambda each: isinstance(each, LatexNode)):
        held = list(run)
        if read:
            text = markdown(
                [each for each in held if isinstance(each, LatexNode)], targets
            )
            if text:
                yield Prose(text=text)
            continue
        for each in held:
            match each:
                case Found():
                    yield each.statement(nodes, targets)
                case Alone():
                    yield each.proof(targets)
                case _:
                    pass


def walked(latex: str) -> list[LatexNode]:
    """Return the nodes of `latex`, read knowing the template's macros and statements."""
    context = get_default_latex_context_db()
    context.add_context_category(
        "papers",
        macros=[
            MacroSpec("lean", "{"),
            MacroSpec("href", "{{"),
            MacroSpec("maketitle", ""),
        ],
        environments=[EnvironmentSpec(each, "[") for each in get_args(Kind.__value__)],
        prepend=True,
    )
    nodes, _, _ = LatexWalker(latex, latex_context=context).get_latex_nodes()
    return nodes


def chunked(document: list[LatexNode]) -> list[Chunk]:
    r"""Return `document` in sections: what comes before its first `\section`, then each section, its own nodes after its `\section`."""
    headings = [
        (index, node)
        for index, node in enumerate(document)
        if isinstance(node, LatexMacroNode) and node.macroname == "section"
    ]
    starts = [index for index, _ in headings]
    ends = [*starts, len(document)]
    opening = Chunk(
        number="",
        nodes=[
            each
            for each in document[: ends[0]]
            if not (
                isinstance(each, LatexEnvironmentNode)
                and each.environmentname == "abstract"
            )
        ],
    )
    return [
        opening,
        *(
            Chunk(number=str(place), heading=heading, nodes=document[index + 1 : end])
            for place, ((index, heading), end) in enumerate(
                zip(headings, ends[1:], strict=True), start=1
            )
        ),
    ]


def kind(node: LatexEnvironmentNode) -> Kind | None:
    """Return the kind of statement `node` is, where it's one."""
    return next(
        (each for each in get_args(Kind.__value__) if each == node.environmentname),
        None,
    )


def said(nodes: list[LatexNode]) -> list[LatexNode]:
    """Return `nodes` but space and comments, which say nothing."""
    return [
        each
        for each in nodes
        if not (isinstance(each, LatexCharsNode) and not each.chars.strip())
        and not isinstance(each, LatexCommentNode)
    ]


def proved(nodes: list[LatexNode], at: int) -> int | None:
    """Return the place in `nodes` of the proof right after the statement at `at`, nothing but space and comments between them; none where there's none."""
    match said(nodes[at + 1 :]):
        case [LatexEnvironmentNode(environmentname="proof") as proof, *_]:
            return next(index for index, node in enumerate(nodes) if node is proof)
        case _:
            return None


def carried(nodes: list[LatexNode], macro: str) -> list[str]:
    r"""Return what each `\<macro>{…}` among `nodes` says, as plain text: a statement's labels, or its Lean declaration."""
    return [
        plain(argument(each, 0))
        for each in nodes
        if isinstance(each, LatexMacroNode) and each.macroname == macro
    ]


class Defined(Model):
    """A macro a paper defines: its name, and what it stands for."""

    name: str
    body: str


def defined(nodes: list[LatexNode]) -> list[Defined]:
    r"""Return each macro `nodes` define, as the page draws maths with it: `\newcommand` and its kin as their body, `\DeclareMathOperator` as an operator's name.

    >>> [each.body for each in defined(walked(r"\newcommand{\R}{\mathbb{R}}\DeclareMathOperator{\rk}{rk}"))]
    ['\\mathbb{R}', '\\operatorname{rk}']
    """
    return [
        Defined(
            name=verbatim(argument(each, 1)).strip(),
            body=f"\\operatorname{{{verbatim(argument(each, -1))}}}"
            if each.macroname == "DeclareMathOperator"
            else verbatim(argument(each, -1)),
        )
        for each in nodes
        if isinstance(each, LatexMacroNode)
        and each.macroname
        in ("newcommand", "renewcommand", "providecommand", "DeclareMathOperator")
    ]
