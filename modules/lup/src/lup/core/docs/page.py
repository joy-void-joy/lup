"""A package's page: what it says it's for, then what it offers, each by its docstring's first line."""

import inspect
from itertools import takewhile
from typing import Literal, get_args

from lup.core.errors import LupError
from lup.core.shell.blocks import Blocks, Markdown
from lup.core.types import Model


class DocsError(LupError):
    """A page can't be read from the code: `about` names what's in the way."""


type Kind = Literal[
    "setting",
    "command",
    "view",
    "tool",
    "service",
    "hook",
    "guidance",
    "name",
    "promise",
    "guide",
    "package",
]
"""What a package offers, in the order its page lists them."""


def heading(kind: Kind) -> str:
    """Return the heading a page lists what's of `kind` under.

    >>> heading("name")
    'What code imports'
    """
    match kind:
        case "setting":
            return "Settings"
        case "command":
            return "Commands"
        case "view":
            return "Views"
        case "tool":
            return "Tools"
        case "service":
            return "Services"
        case "hook":
            return "Hooks"
        case "guidance":
            return "Guidance"
        case "name":
            return "What code imports"
        case "promise":
            return "Promises"
        case "guide":
            return "Guides"
        case "package":
            return "Packages"


def one(kind: Kind) -> str:
    """Return what one thing of `kind` is, as it's shown whole.

    >>> one("tool")
    'A tool'
    """
    match kind:
        case "setting":
            return "A setting"
        case "command":
            return "A command"
        case "view":
            return "A view"
        case "tool":
            return "A tool"
        case "service":
            return "A service"
        case "hook":
            return "A hook"
        case "guidance":
            return "A section of guidance"
        case "name":
            return "A name code imports"
        case "promise":
            return "A promise"
        case "guide":
            return "A guide"
        case "package":
            return "A package"


def summary(text: str) -> str:
    r"""Return what a page lists a docstring by: its first paragraph, in one line, which a door's or a package's docstring holds to its first line alone.

    >>> summary("Keep a secret.\n\n    One of a project's.")
    'Keep a secret.'
    >>> summary("The verb it's typed by,\n    where it's typed.\n\n    More.")
    "The verb it's typed by, where it's typed."
    """
    lines = inspect.cleandoc(text).splitlines()
    return " ".join(each.strip() for each in takewhile(str.strip, lines))


class Given(Model):
    """One field of what a door's method takes, by its docstring."""

    name: str
    description: str = ""


class Offered(Model):
    """One thing a package offers, which its page lists by its docstring's first line, and which is shown whole on its own."""

    kind: Kind
    name: str
    """As it's typed, imported or named: `check`, `lup.Step`, `documenting-a-package`."""
    description: str = ""
    """Its docstring whole, or a guide's text."""
    said: str = ""
    """What its page lists it by, where its docstring's first line doesn't say
    it: a guide's title and opening."""
    callers: list[str] = []
    """Who may call it, by each party's class name, for a method behind a door
    that says."""
    given: list[Given] = []
    """The fields of what it takes, for a method behind a door taking a model."""

    def key(self) -> str:
        """Return the id its block keeps on a page: its kind, then its name.

        >>> Offered(kind="tool", name="say").key()
        'tool:say'
        """
        return f"{self.kind}:{self.name}"

    def named(self, name: str) -> bool:
        """Say whether `name` names it: its own name, or its last part, as `Step` names `lup.Step`.

        >>> Offered(kind="name", name="lup.Step").named("Step")
        True
        """
        return name == self.name or self.name.endswith(f".{name}")

    def line(self) -> str:
        r"""Return its line on its package's page: its name, then its docstring's first line; a promise's first line alone, its name saying it again.

        >>> Offered(kind="tool", name="say", description="Say it.\n\nAloud.").line()
        '- `say`: Say it.'
        >>> Offered(kind="promise", name="says_it", description="It's said.").line()
        "- It's said."
        """
        said = self.said or summary(self.description)
        if self.kind == "promise":
            return f"- {said}"
        if not said:
            return f"- `{self.name}`"
        return f"- `{self.name}`: {said}"

    def whole(self) -> str:
        """Return it whole, as `lup docs <package> <name>` shows it: a guide's text as it's written, else its name and docstring, who may call it, and what it takes, each field by its docstring."""
        if self.kind == "guide":
            return self.description
        callers = ", ".join(f"`{each}`" for each in self.callers)
        given = [
            f"- `{each.name}`: {summary(each.description)}"
            if each.description
            else f"- `{each.name}`"
            for each in self.given
        ]
        return "\n".join(
            [
                f"# {self.name}",
                "",
                f"{one(self.kind)}{f', called by {callers}' if callers else ''}.",
                *(["", inspect.cleandoc(self.description)] if self.description else []),
                *(["", "Takes:", *given] if given else []),
            ]
        )


class Page(Model):
    """A package's page: its docstring, then what it offers, by kind, each by its docstring's first line."""

    package: str
    """The package, as it's imported: `lup.gate`."""
    about: str = ""
    """Its docstring, from its `__init__.py`: the one passage written for the
    page."""
    offered: list[Offered] = []

    def blocks(self) -> Blocks:
        """Return the page as its view answers it: its title, its docstring, then each kind's heading and lines in `Kind`'s order, every block keyed so a comment or a fold stays on it.

        The docstring and each heading open on a blank line, so the page reads
        as Markdown does where its text is printed.
        """
        kinds = [
            kind
            for kind in get_args(Kind.__value__)
            if any(each.kind == kind for each in self.offered)
        ]
        return Blocks.of(
            Markdown(id="title", text=f"# {self.package}"),
            *([Markdown(id="about", text=f"\n{self.about}")] if self.about else []),
            *(
                block
                for kind in kinds
                for block in [
                    Markdown(id=kind, text=f"\n## {heading(kind)}"),
                    *(
                        Markdown(id=each.key(), text=each.line())
                        for each in self.offered
                        if each.kind == kind
                    ),
                ]
            ),
        )

    def shown(self, name: str) -> list[Offered]:
        """Return what the page offers that `name` names, each kind's."""
        return [each for each in self.offered if each.named(name)]
