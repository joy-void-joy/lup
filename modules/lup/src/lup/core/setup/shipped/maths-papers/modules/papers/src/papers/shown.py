"""A paper as the dashboard shows it: its abstract, then each section a fold, each statement a fold in it, its proof folded under it, and the text of each as Markdown, which the page draws, its maths among it.

Each block's id is the paper's and what it shows, a statement's by its label
where it has one, so a comment stays on the statement it's on as the paper
changes around it.
"""

from lup import Fold, Markdown, Span
from papers.lean import Linked, Standing
from papers.paper import Paper, Proof, Prose, Section, Statement


def shown(
    paper: Paper, at: str, linked: list[Linked] | None = None
) -> list[Fold | Markdown]:
    """Return `paper` as the dashboard shows it, each block's id under `at`: its abstract, then its sections, each statement saying how the Lean declaration it names stands, as `linked` says."""
    standing: dict[str, Standing] = {
        each.declaration: each.standing for each in linked or []
    }
    abstract = (
        []
        if paper.abstract is None
        else [
            Markdown(
                id=f"{at}/abstract",
                text=f"**Abstract.** {paper.abstract}",
                macros=paper.macros,
            )
        ]
    )
    return [
        *abstract,
        *(section(each, at, paper.macros, standing) for each in paper.sections),
    ]


def section(
    held: Section,
    at: str,
    macros: dict[str, str],
    standing: dict[str, Standing],
) -> Fold:
    """Return a section as a fold, its parts in it, its maths drawn with `macros`; what comes before a paper's first section headed as its opening."""
    within = f"{at}/{held.label or f'section-{held.number}'}"
    heading = (
        Span(text=f"{held.number}  {held.title}", tone="strong")
        if held.number
        else Span(text="Opening", tone="muted")
    )
    return Fold(
        id=within,
        kind="section",
        summary=[heading],
        content=[
            part(each, within, place, macros, standing)
            for place, each in enumerate(held.parts)
        ],
    )


def part(
    held: Prose | Statement | Proof,
    within: str,
    place: int,
    macros: dict[str, str],
    standing: dict[str, Standing],
) -> Fold | Markdown:
    """Return a section's part: prose as Markdown, a statement as a fold holding its proof's, and a proof following none as a fold of its own."""
    match held:
        case Prose():
            return Markdown(id=f"{within}/{place}", text=held.text, macros=macros)
        case Statement():
            return statement(held, within, macros, standing)
        case Proof():
            return Fold(
                id=f"{within}/{place}",
                kind="proof",
                summary=[Span(text=held.heading, tone="strong")],
                content=[
                    Markdown(id=f"{within}/{place}/text", text=held.text, macros=macros)
                ],
            )


def statement(
    held: Statement,
    within: str,
    macros: dict[str, str],
    standing: dict[str, Standing],
) -> Fold:
    """Return a statement as a fold: its heading, the Lean declaration proving it where one does, what it states, and its proof folded under it."""
    named = f"{within}/{held.label or held.number}"
    lean = (
        []
        if held.lean is None
        else [
            Span(
                text=f"  Lean: {held.lean}, {said(standing.get(held.lean))}",
                tone="muted",
            )
        ]
    )
    proof = (
        []
        if held.proof is None
        else [
            Fold(
                id=f"{named}/proof",
                kind="proof",
                summary=[Span(text="Proof", tone="strong")],
                content=[
                    Markdown(id=f"{named}/proof/text", text=held.proof, macros=macros)
                ],
            )
        ]
    )
    return Fold(
        id=named,
        kind="statement",
        summary=[Span(text=held.called(), tone="strong"), *lean],
        content=[
            Markdown(id=f"{named}/text", text=held.text, macros=macros),
            *proof,
        ],
    )


def said(standing: Standing | None) -> str:
    """Say how a Lean declaration stands, as a statement's line says it."""
    match standing:
        case "proved":
            return "proved"
        case "sorry":
            return "uses sorry"
        case "missing":
            return "not found"
        case None:
            return "not checked"
