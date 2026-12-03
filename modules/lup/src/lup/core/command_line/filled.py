"""Fields the command line fills from where it's typed: the repository whose worktree it's typed in, and that repository's common git directory.

A model a command or a view takes types such a field `Repository` or `Common`,
and its JSON Schema carries the mark (`MARK`), which the command line reads from
the plan alone, as it reads every field (`lup.core.command_line.parameters`). Typed,
a `Repository` is the option `-r`, `--repository`, and a `Common` the option
named for its field; left out, each is filled from where the words are typed
(`TypedIn`), so nobody types the repository they're standing in, or where git
keeps it. The method always gets one: from the dashboard, the block offering it
gives it.
"""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field, JsonValue

from lup.core.running.plan import Name
from lup.core.types import Model, written_schema

type Filled = Literal["repository", "common", "declaration"]
"""What the command line fills a field with where it's left out: the repository
whose worktree it's typed in, that repository's common git directory, or its
declaration."""

type Marked = Filled | Literal["words"]
"""What a field's mark says of it (`MARK`): filled from where it's typed, or
the words said with a verb."""

MARK = "x-lup-filled"
"""The key of a field's JSON Schema saying what fills it (`Marked`)."""

type Repository = Annotated[Name, Field(json_schema_extra={MARK: "repository"})]
"""A repository, as lup names it. Typed, `-r` or `--repository`; left out, the
repository whose worktree the command line is typed in, and refused outside
any."""

type Common = Annotated[Path, Field(json_schema_extra={MARK: "common"})]
"""A repository's common git directory on the machine, which every worktree
shares. Typed, the option named for its field; left out, the one of the
repository whose worktree the command line is typed in, and refused outside
any."""


type Words = Annotated[str, Field(json_schema_extra={MARK: "words"})]
"""What's said with a verb: the words typed after what's cited, `lup tell @12
"go on"`, or the comment written on the block a verb's key marks, on the
dashboard. A command offered under a verb takes them in the field typed so, as
a comment's words or a decline's reason; one with none takes no words."""


type Declaration = Annotated[Path, Field(json_schema_extra={MARK: "declaration"})]
"""A repository's declaration, relative to its root. Typed, the option named
for its field; left out, the one the `pyproject.toml` of the worktree the
command line is typed in names (`[tool.lup] declaration`, `lup_project.py`
where it names none), and refused outside any worktree."""


class TypedIn(Model):
    """Where the command line is typed: the directory, and the repository whose worktree holds it, which fill the fields marked so (`Filled`) that are left out."""

    directory: Path
    """The directory the words are typed in."""
    repository: str | None = None
    """The repository whose worktree holds it, as lup names it; none outside
    any, where a field filled from it and left out is refused."""
    common: Path | None = None
    """That repository's common git directory; none outside any."""
    declaration: Path | None = None
    """That worktree's declaration, relative to its root, as its
    `pyproject.toml` names it; none outside any."""
    asking: bool = False
    """Whether a field left out that's marked to be asked is asked here: at a
    terminal, with someone there to answer (`lup.core.command_line.asking`)."""
    piped: bool = False
    """Whether standard input isn't a terminal, and may give a hidden field's
    words (`lup.Hidden`)."""

    def filling(self, filled: Filled) -> str | None:
        """Return what fills a field marked `filled` that's left out, as it's sent; none outside any worktree.

        >>> TypedIn(directory=Path("/w"), repository="lup", declaration=Path("lup_declaration.py")).filling("declaration")
        'lup_declaration.py'
        """
        match filled:
            case "repository":
                return self.repository
            case "common":
                return None if self.common is None else str(self.common)
            case "declaration":
                return None if self.declaration is None else str(self.declaration)


def marked(model: type[BaseModel], filled: Filled) -> list[str]:
    """Return the fields of `model` marked to be filled with `filled` where they're left out, by its JSON Schema's mark (`MARK`), as the command line reads them.

    >>> class Asking(Model):
    ...     repository: Repository
    ...     branch: str
    >>> marked(Asking, "repository")
    ['repository']
    """
    schema = written_schema(model)
    defs = schema.get("$defs")
    properties = schema.get("properties")

    def mark(of: JsonValue) -> JsonValue:
        """Return the mark `of` carries, or the schema it refers to does."""
        if not isinstance(of, dict):
            return None
        ref = of.get("$ref")
        if MARK in of or not isinstance(ref, str) or not isinstance(defs, dict):
            return of.get(MARK)
        return mark(defs.get(ref.removeprefix("#/$defs/")))

    if not isinstance(properties, dict):
        return []
    return [name for name, each in properties.items() if mark(each) == filled]
