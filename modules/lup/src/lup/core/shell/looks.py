"""What a project's modules declare for their views to name, and for the dashboard's page to draw: every tone, fold kind and mark kind, and every layout, each with its module.

Resolving a declaration gathers them (`Looks.of`), refusing two that share a
name, or two fold kinds that share a letter, since the page has one table of
them and one set of keys, and places each pane a module places in another's
layout there (`Placing`); answering a view checks that its blocks name only what
its module or the core declares (`Looks.checked`), so a view naming a kind
nobody declares fails as it's answered rather than drawing wrong (`README.md`
here, *Kinds*).
"""

from functools import reduce
from typing import TYPE_CHECKING, Literal

from lup.core.declaration.errors import ProjectError
from lup.core.declaration.grammar import Named, listed
from lup.core.shell.blocks import (
    BlockError,
    Blocks,
    Code,
    Diff,
    Fold,
    Line,
    Viewing,
)
from lup.core.shell.kinds import (
    FoldKind,
    Folds,
    MarkKind,
    Marks,
    Tone,
    Tones,
    Verb,
    Verbs,
)
from lup.core.shell.layouts import Layout, Layouts, Pane, Placing, Placings, Viewed
from lup.core.types import Model

if TYPE_CHECKING:
    from lup.core.declaration.module import Module

lazy from lup.core.module import Core


class Owned[K](Model):
    """A kind a module declares, with the module's name."""

    module: str
    kind: K


class Used(Model):
    """A kind a view's blocks name: what it is, its name, and, for a fold opening another module's view, that module."""

    what: Literal["tone", "fold kind", "mark kind"]
    name: str
    opens: str | None = None
    """The module whose view the fold reads as it opens, which may name its
    kind as that module's own view would: an item of a module's own kind, laid
    out under the inbox's view in a fold of the module's kind."""


class Looks(Model):
    """Every tone, fold kind and mark kind a project's modules declare, each with its module: what their views may name; and every layout they declare, which the dashboard's page draws."""

    tones: list[Owned[Tone]] = []
    folds: list[Owned[FoldKind]] = []
    marks: list[Owned[MarkKind]] = []
    verbs: list[Owned[Verb]] = []
    layouts: list[Owned[Layout]] = []

    @classmethod
    def of(cls, modules: list[Module]) -> Looks:
        """Return what `modules` declare, the core's first, each pane a module places in another's layout stacked there (`placed`).

        Raise `ProjectError` where two modules declare kinds or layouts of
        one name, two fold kinds take one letter, a tone takes the look of a
        tone neither the core nor its module declares, or a pane is placed
        where it can't be.
        """

        def owned[K](selection: type[Named[K]]) -> list[Owned[K]]:
            return [
                Owned(module=module.name, kind=kind)
                for module in modules
                for kind in module.held(selection)
            ]

        looks = cls(
            tones=owned(Tones),
            folds=owned(Folds),
            marks=owned(Marks),
            verbs=owned(Verbs),
            layouts=owned(Layouts),
        )
        apart(
            "layout",
            [Owned(module=each.module, kind=each.kind.name) for each in looks.layouts],
        )
        apart(
            "tone",
            [Owned(module=each.module, kind=each.kind.name) for each in looks.tones],
        )
        apart(
            "fold kind",
            [Owned(module=each.module, kind=each.kind.name) for each in looks.folds],
        )
        apart(
            "fold kind's letter",
            [Owned(module=each.module, kind=each.kind.letter) for each in looks.folds],
        )
        apart(
            "mark kind",
            [Owned(module=each.module, kind=each.kind.name) for each in looks.marks],
        )
        apart(
            "verb",
            [Owned(module=each.module, kind=each.kind.name) for each in looks.verbs],
        )
        apart(
            "verb's letter",
            [
                Owned(module=each.module, kind=each.kind.letter)
                for each in looks.verbs
                if each.kind.letter is not None
            ],
        )
        looks = looks.model_copy(
            update={"layouts": placed(looks.layouts, owned(Placings))}
        )
        for each in looks.tones:
            like = each.kind.like
            if like is not None and like not in looks.named(looks.tones, each.module):
                message = (
                    f"the tone `{each.kind.name}` of `{each.module}` takes the look "
                    f"of `{like}`, which neither the core nor `{each.module}` declares"
                )
                raise ProjectError(message, about=[each.module])
        return looks

    def beside(self, other: Looks) -> Looks:
        """Return these looks with each kind `other` declares whose name none of these takes, after them: what one project's caller is offered beside the machine's own, two declarations resolved apart.

        A name both take is these looks' alone, since the command line types
        one command per verb and draws one style per tone; a letter, which only
        the page reads, may be taken twice.

        >>> project = Looks(
        ...     verbs=[Owned(module="core", kind=Verb(name="done", says="Do it."))]
        ... )
        >>> machine = Looks(
        ...     verbs=[
        ...         Owned(module="core", kind=Verb(name="done", says="Done.")),
        ...         Owned(module="machine", kind=Verb(name="interrupt", says="Stop.")),
        ...     ]
        ... )
        >>> [(each.module, each.kind.says) for each in project.beside(machine).verbs]
        [('core', 'Do it.'), ('machine', 'Stop.')]
        """

        def added[K: Tone | FoldKind | MarkKind | Verb | Layout](
            own: list[Owned[K]], theirs: list[Owned[K]]
        ) -> list[Owned[K]]:
            taken = [each.kind.name for each in own]
            return [*own, *(each for each in theirs if each.kind.name not in taken)]

        return Looks(
            tones=added(self.tones, other.tones),
            folds=added(self.folds, other.folds),
            marks=added(self.marks, other.marks),
            verbs=added(self.verbs, other.verbs),
            layouts=added(self.layouts, other.layouts),
        )

    def named[K: Tone | FoldKind | MarkKind | Verb](
        self, owned: list[Owned[K]], module: str
    ) -> list[str]:
        """Return the names of the kinds in `owned` that a view of the module named `module` may name: the core's and its own."""
        return [each.kind.name for each in owned if each.module in [Core.name, module]]

    def checked(self, blocks: Blocks, module: str) -> None:
        """Raise `BlockError` where `blocks`, answered by a view of the module named `module`, name a tone, a fold kind or a mark kind neither the core nor that module declares; but for a fold opening another module's view, which may be of that module's kind, as a landing's item under the inbox's view is."""
        every = blocks.every()
        spans = [
            *blocks.summary,
            *(
                span
                for block in every
                if isinstance(block, Line)
                for span in block.spans
            ),
            *(
                span
                for block in every
                if isinstance(block, Fold)
                for span in block.summary
            ),
        ]
        used = [
            *(Used(what="tone", name=span.tone) for span in spans),
            *(
                Used(
                    what="fold kind",
                    name=block.kind,
                    opens=block.content.module
                    if isinstance(block.content, Viewing)
                    else None,
                )
                for block in every
                if isinstance(block, Fold)
            ),
            *(
                Used(what="mark kind", name=mark.kind)
                for block in every
                if isinstance(block, Code | Diff)
                for mark in block.marks
            ),
        ]
        allowed = {
            "tone": self.named(self.tones, module),
            "fold kind": self.named(self.folds, module),
            "mark kind": self.named(self.marks, module),
        }
        unknown = [
            f"the {each.what} `{each.name}`"
            for each in dict.fromkeys(used)
            if each.name not in allowed[each.what]
            and (
                each.opens is None
                or each.name not in self.named(self.folds, each.opens)
            )
        ]
        if unknown:
            message = (
                f"a view of `{module}` names {listed(unknown)}, which neither the "
                f"core nor `{module}` declares"
            )
            raise BlockError(message, about=[module])


def viewed_by(pane: Pane, module: str) -> Pane:
    """Return `pane`, its view the module named `module`'s where it names none, as a view a block reads is its own module's: the page reads a view by its module.

    >>> viewed_by(Viewed(name="runs", shows=Viewing(view="runs")), "papers").shows.module
    'papers'
    """
    match pane:
        case Viewed(shows=Viewing(module=None) as shows):
            return pane.model_copy(
                update={"shows": shows.model_copy(update={"module": module})}
            )
        case _:
            return pane


def placed(
    layouts: list[Owned[Layout]], placings: list[Owned[Placing]]
) -> list[Owned[Layout]]:
    """Return `layouts`, each pane's view its module's where it names none (`viewed_by`), with each pane of `placings` stacked under the column of the layout it names, in the order they're declared (`place`)."""
    own = [
        each.model_copy(
            update={
                "kind": each.kind.model_copy(
                    update={
                        "columns": [
                            column.model_copy(
                                update={
                                    "panes": [
                                        viewed_by(pane, each.module)
                                        for pane in column.panes
                                    ]
                                }
                            )
                            for column in each.kind.columns
                        ]
                    }
                )
            }
        )
        for each in layouts
    ]
    return reduce(place, placings, own)


def place(layouts: list[Owned[Layout]], placing: Owned[Placing]) -> list[Owned[Layout]]:
    """Return `layouts` with `placing`'s pane stacked under the column of the layout it names, its view the placing module's where it names none.

    Raise `ProjectError` where it names a layout none of `layouts` is, a
    column the layout hasn't, or a pane the layout has, naming its module.
    """
    named = placing.kind.layout
    pane = viewed_by(placing.kind.pane, placing.module)
    found = next((each for each in layouts if each.kind.name == named), None)
    if found is None:
        message = (
            f"`{placing.module}` places the pane `{pane.name}` in the layout "
            f"`{named}`, which no module declares"
        )
        raise ProjectError(message, about=[placing.module])
    try:
        moved = found.kind.placed(placing.kind.column, pane)
    except ValueError as wrong:
        message = f"`{placing.module}` places the pane `{pane.name}` in the layout `{named}` of `{found.module}`: {wrong}"
        raise ProjectError(message, about=[placing.module]) from wrong
    return [
        each.model_copy(update={"kind": moved}) if each is found else each
        for each in layouts
    ]


def apart(what: str, named: list[Owned[str]]) -> None:
    """Raise `ProjectError` where two modules give one name of `what`, naming both: each of `named` is a name, with the module giving it."""
    pairs = [
        (one, other)
        for at, one in enumerate(named)
        for other in named[at + 1 :]
        if one.kind == other.kind
    ]
    if pairs:
        clashes = [
            f"`{one.kind}` by `{one.module}` and `{other.module}`"
            for one, other in pairs
        ]
        about = [each.module for pair in pairs for each in pair]
        message = f"a {what} is one module's, and {'; '.join(clashes)} share one"
        raise ProjectError(message, about=list(dict.fromkeys(about)))
