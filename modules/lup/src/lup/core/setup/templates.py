"""Templates: the projects `lup new` makes and `lup init` lays in a repository, each offered by its name with a line saying what it is.

A template is a tree laid out as the project it makes, copied as it is, its own
modules keeping their names (`copied`); or, with none, a module of the
project's own named after the project, nothing in it, as `empty` is
(`Skeleton`). `Core.templates` lists those offered, in the order offered
(`README.md` here, *Templates*).
"""

from pathlib import Path
from typing import Annotated, override

from pydantic import AfterValidator, StringConstraints

from lup.core.declaration.grammar import Named
from lup.core.declaration.layout import RepositoryLayout
from lup.core.setup.layout import SHIPPED
from lup.core.setup.skeleton import ProjectName, Selected, Skeleton, declared
from lup.core.types import Model


def single(line: str) -> str:
    """Return `line` where it's one line, else raise `ValueError`.

    >>> single("agents writing maths papers")
    'agents writing maths papers'
    """
    if "\n" in line:
        message = "a template's description is one line"
        raise ValueError(message)
    return line


type Described = Annotated[
    str, StringConstraints(min_length=1, max_length=60), AfterValidator(single)
]
"""What a template is, in one line of 60 characters at most, as lup's help lists
a module by its docstring's first line."""


class Template(Model):
    """A project to start from: offered by its name and a line saying what it is, and either copied as it is from a tree laid out as the project it makes, or, with none, a module of the project's own named after it, nothing in it."""

    name: ProjectName
    """Its name, as `--template` takes it: lowercase words joined by `-`, as a
    project's is."""
    description: Described
    """What it is, as the question offering it says."""
    copied: Path | None = None
    """The tree laid out as the project it makes, copied as it is, from lup's
    shipped templates (`lup.core.setup.layout.SHIPPED`) where it's relative; none for
    a module of the project's own named after it, nothing in it, as `empty`'s."""
    passed_over: list[str] = ["__pycache__"]
    """The names of what's never copied from its tree: what running its code
    leaves there, as Python's bytecode."""

    def tree(self) -> Path | None:
        """Return the directory its project is copied from, where it's copied; none where its module is written after the project's name."""
        if self.copied is None:
            return None
        return SHIPPED / self.copied


class Templates(Named[Template]):
    """The templates `lup new` and `lup init` offer, each by its name, in the order offered."""

    @override
    def named(self, entry: Template) -> str:
        return entry.name


EMPTY = Template(
    name="empty", description="a module of your own, named after the project"
)
"""The template `lup new` starts from unless another is named: a module of the
project's own, named after it, with nothing in it (`Skeleton`)."""

MATHS_PAPERS = Template(
    name="maths-papers",
    description="agents writing maths papers you read and comment on",
    copied=Path("maths-papers"),
)
"""A project of agents writing maths papers in LaTeX, each run a session, which
the operator reads in the project's dashboard, statement by statement, and
comments on (`shipped/maths-papers/`)."""


class Laid(Model):
    """What a template lays in a project: each file, by its path from the project's root; its declaration's text; the lines its `.gitignore` adds; and its own modules, each a member of the project's workspace."""

    files: dict[Path, bytes]
    """Each file it writes, by its path from the project's root, with what it
    holds; its declaration and `.gitignore` among none of them."""
    declaration: str
    """The declaration's text, written where the project's declaration is."""
    ignored: list[str] = []
    """The lines its `.gitignore` holds, each added to the project's where it
    isn't there already."""
    modules: list[Path] = []
    """Its own modules' directories, from the project's root, each a member of
    the project's uv workspace."""

    @classmethod
    def written(cls, own: Skeleton, selected: Selected | None = None) -> Laid:
        """Return what a module of the project's own, `own`, lays: its files, and a declaration selecting the modules `selected` names, lup's defaults where it's none, and it."""
        return cls(
            files={path: text.encode() for path, text in own.files().items()},
            declaration=declared(own, selected),
            modules=[own.directory()],
        )

    @classmethod
    def copied(cls, template: Template, tree: Path) -> Laid:
        """Return what `template`, laid out at `tree`, lays: each of its files as it is, but what it passes over; its declaration; its `.gitignore`'s lines; and each directory under its `modules/` holding a `pyproject.toml`."""
        layout = RepositoryLayout(root=tree, main=tree)
        ignore = tree / ".gitignore"
        apart = [layout.declaration, ignore]
        files = {
            each.relative_to(tree): each.read_bytes()
            for each in sorted(tree.rglob("*"))
            if each.is_file()
            and each not in apart
            and not any(
                part in template.passed_over for part in each.relative_to(tree).parts
            )
        }
        modules = [
            each.parent.relative_to(tree)
            for each in sorted(tree.glob("modules/*/pyproject.toml"))
        ]
        ignored = ignore.read_text().splitlines() if ignore.is_file() else []
        return cls(
            files=files,
            declaration=layout.declaration.read_text(),
            ignored=[each for each in ignored if each.strip()],
            modules=modules,
        )
