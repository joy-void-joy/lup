"""Layouts: how a dashboard's page lays out its panes, which modules declare as they declare fold kinds.

A layout is columns of panes, side by side, each column's panes stacked. A pane
shows a view (`Viewed`), drawn by a shell of its own as lup's document is, with
its folds, margin, comments and keys; or what the block holding the cursor in
another pane shows beside it (`Following`), a run's paper beside the run; or
another pane's outline (`Outlining`). lup's own dashboard is the core's layout,
the outline beside the document, and a project's own dashboard is one its
modules declare (`README.md` here, *Layouts*), so the page draws whatever
layout it's given and keeps none of its own. A module also places a pane in a
layout another module declares (`Placing`), under one of its columns' panes,
as landing places what's on trial under lup's own document: so what a module
shows sits where the operator already looks, with no layout drawn twice.

    layouts: Layouts = Layouts.of(
        Layout(
            name="papers",
            columns=[
                Column(width=2, panes=[Viewed(name="runs", shows=Viewing.of(PapersPart.runs, Runs()))]),
                Column(width=3, panes=[Following(name="paper", follows="runs")]),
            ],
        )
    )
"""

from typing import Annotated, Literal, Self, override

from pydantic import Field, model_validator

from lup.core.declaration.grammar import Named
from lup.core.shell.blocks import Viewing
from lup.core.types import Model


class Viewed(Model):
    """A pane showing a view: the dashboard's document where it names none, the view lup's own layout shows."""

    pane: Literal["viewed"] = "viewed"
    name: str
    shows: Viewing | None = None
    """The view it shows; none for the dashboard's document, the home
    repository's `Core.document`, else the inbox's parties."""
    height: int = Field(default=1, ge=1)
    """How tall it is beside the other panes of its column: their share of it."""


class Following(Model):
    """A pane showing what the block holding the cursor in another pane shows beside it (`Shown.beside`), the innermost that shows something; what it showed last where none does."""

    pane: Literal["following"] = "following"
    name: str
    follows: str
    """The pane it follows, by its name: one of its layout showing a view, or
    following another."""
    height: int = Field(default=1, ge=1)
    """How tall it is beside the other panes of its column: their share of it."""


class Outlining(Model):
    """A pane showing another's outline: its folds of an outlined kind, each under its summary, moving with it."""

    pane: Literal["outlining"] = "outlining"
    name: str
    outlines: str
    """The pane it outlines, by its name: one of its layout showing a view, or
    following another."""
    height: int = Field(default=1, ge=1)
    """How tall it is beside the other panes of its column: their share of it."""


type Pane = Annotated[Viewed | Following | Outlining, Field(discriminator="pane")]


class Column(Model):
    """A column of a layout: its panes, stacked, and how wide it is beside the others."""

    panes: list[Pane] = Field(min_length=1)
    width: int = Field(default=1, ge=1)
    """How wide it is beside the layout's other columns: their share of what
    the columns of a set width leave."""
    characters: int | None = Field(default=None, ge=1)
    """A width of its own, in characters, as the outline beside lup's document
    has; none for a share of the page (`width`)."""


class Layout(Model):
    """How a dashboard's page lays out its panes: columns of them, by its name, which its address on the dashboard names."""

    name: str
    columns: list[Column] = Field(min_length=1)
    side: Literal["dev", "project"] = "project"
    """The side of the project it's for (`lup.core.declaration.rooms`): the dev
    side, where its code is worked on, as lup's own dashboard is; or the
    project side, where it's used, as a project's own dashboard is. The tab
    line lists a project's dev side's first."""

    def panes(self) -> list[Pane]:
        """Return its panes, column by column, each column's from the top."""
        return [pane for column in self.columns for pane in column.panes]

    def placed(self, column: int, pane: Pane) -> Layout:
        """Return it with `pane` stacked under the panes of its column `column`, counted from 0, joined again (`joined`).

        Raise `ValueError` where it has no such column, or the pane doesn't join it.
        """
        if column >= len(self.columns):
            message = f"the layout `{self.name}` has {len(self.columns)} columns: none is column {column}"
            raise ValueError(message)
        return Layout(
            name=self.name,
            side=self.side,
            columns=[
                each.model_copy(update={"panes": [*each.panes, pane]})
                if at == column
                else each
                for at, each in enumerate(self.columns)
            ],
        )

    @model_validator(mode="after")
    def joined(self) -> Self:
        """Refuse two panes of one name, and a pane following or outlining one that isn't its layout's or shows no view: the page draws each pane by its name, and only what shows a view has a cursor to follow or folds to outline."""
        panes = self.panes()
        names = [each.name for each in panes]
        twice = [each for at, each in enumerate(names) if each in names[:at]]
        if twice:
            message = f"the layout `{self.name}` has two panes named {', '.join(f'`{each}`' for each in twice)}"
            raise ValueError(message)
        drawn = [each.name for each in panes if not isinstance(each, Outlining)]
        for each in panes:
            match each:
                case Following(follows=named) | Outlining(outlines=named):
                    if named not in drawn or named == each.name:
                        message = f"the pane `{each.name}` of the layout `{self.name}` names `{named}`, which is none of its panes showing a view"
                        raise ValueError(message)
                case Viewed():
                    pass
        return self


class Layouts(Named[Layout]):
    """The layouts a module declares for a dashboard's page, each by its name."""

    @override
    def named(self, entry: Layout) -> str:
        return entry.name


LUP = "lup"
"""The name of lup's own layout, the core's: the outline beside the document."""


class Placing(Model):
    """A pane a module places in a layout another module declares, stacked under the panes of one of its columns.

    The layout's own panes stay as they are, so the core's layout keeps no
    list of what modules place in it, and a module left out takes its pane
    with it. Resolving a declaration refuses one placed in a layout no module
    declares, under a column the layout hasn't, or named as a pane the layout
    has (`lup.core.shell.looks.Looks.of`).
    """

    layout: str
    """The layout it goes in, by its name: `LUP` for lup's own."""
    column: int = Field(ge=0)
    """The column it goes under, counted from 0, the leftmost."""
    pane: Pane


class Placings(Named[Placing]):
    """The panes a module places in layouts other modules declare, each by its layout and its name."""

    @override
    def named(self, entry: Placing) -> str:
        return f"{entry.layout}:{entry.pane.name}"
