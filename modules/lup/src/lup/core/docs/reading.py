"""Reading each package's page from the project's code: its docstring, the modules and parts the project declares in it, the names code imports from it, its guides and the packages under it.

A package is found by its directory and read from its source, never imported
to be listed; only a package naming what it exports (`__all__`) is imported, to
read what it names. A name is listed on the page of the package defining it,
spelled as the shortest export of it, so `Step`, defined in `lup.gate` and
re-exported by `lup`, is `lup.Step` on `lup.gate`'s page and nowhere else.
"""

import ast
import importlib
import importlib.util
import inspect
import pkgutil
import sys
from functools import cache
from itertools import pairwise
from pathlib import Path
from types import FunctionType, ModuleType

from markdown_it import MarkdownIt

from lup.core.declaration.module import Module
from lup.core.docs.layout import GUIDES
from lup.core.docs.page import DocsError, Given, Kind, Offered, Page
from lup.core.doors.command import CommandDoor
from lup.core.doors.door import Annotation, Method, RefusedError, is_model, served
from lup.core.doors.on import OnDoor
from lup.core.doors.parts import Part, Parts
from lup.core.doors.service import ServiceDoor
from lup.core.doors.tool import ToolDoor
from lup.core.shell.view import ViewDoor
from lup.core.testing.promise import PromiseDoor
from lup.core.told.door import GuidanceDoor
from lup.core.types import Model, written


def above(package: str) -> str | None:
    """Return the package holding `package`; none where it's at the top.

    >>> above("lup.core.docs"), above("lup")
    ('lup.core', None)
    """
    try:
        return importlib.util.resolve_name("..", package)
    except ImportError:
        return None


def home(module: str) -> str | None:
    """Return the package the loaded module named `module` is in, itself where it's a package; none where it's in none, as a declaration loaded from its file is."""
    loaded = sys.modules.get(module)
    return (loaded.__package__ or None) if loaded is not None else None


def top(package: str) -> str:
    """Return the package at the top of the one named `package`.

    >>> top("lup.core.docs")
    'lup'
    """
    holder = above(package)
    return package if holder is None else top(holder)


def fields(model: type) -> dict[str, str]:
    """Return the docstring of each field `model` declares or derives, by its name, a class's own winning over those it derives from."""
    return {
        name: said
        for klass in reversed(model.__mro__)
        for name, said in written(klass).items()
    }


@cache
def statements(path: Path, stood: int) -> list[ast.stmt]:
    """Return the statements of the Python source at `path` as it stood when last modified at `stood`, in nanoseconds: parsed once each time it changes, since a page reads the docstring of each name a module exports from the module's source, and every page a package's.

    Raise `OSError` where it can't be read.
    """
    del stood
    return ast.parse(path.read_text()).body


def said_after(module: str, name: str) -> str:
    """Return the docstring written under the module-level name `name` in the loaded module named `module`: a string standing alone just after its assignment; none where its source can't be read."""
    loaded = sys.modules.get(module)
    if loaded is None:
        return ""
    try:
        source = inspect.getsourcefile(loaded)
        if source is None:
            return ""
        path = Path(source)
        body = statements(path, path.stat().st_mtime_ns)
    except OSError, TypeError:
        return ""

    def names(statement: ast.stmt) -> bool:
        match statement:
            case ast.Assign(targets=targets):
                return any(
                    isinstance(each, ast.Name) and each.id == name for each in targets
                )
            case (
                ast.AnnAssign(target=ast.Name(id=assigned))
                | ast.TypeAlias(name=ast.Name(id=assigned))
            ):
                return assigned == name
            case _:
                return False

    return next(
        (
            inspect.cleandoc(after.value.value)
            for statement, after in pairwise(body)
            if names(statement)
            and isinstance(after, ast.Expr)
            and isinstance(after.value, ast.Constant)
            and isinstance(after.value.value, str)
        ),
        "",
    )


def kind_of(method: Method) -> Kind:
    """Return what a method behind a door is on a page, by its door.

    Raise `DocsError` for a door the page doesn't know, rather than leave the
    method off its page.
    """
    match method.door:
        case ToolDoor():
            return "tool"
        case CommandDoor():
            return "command"
        case ViewDoor():
            return "view"
        case ServiceDoor():
            return "service"
        case OnDoor():
            return "hook"
        case GuidanceDoor():
            return "guidance"
        case PromiseDoor():
            return "promise"
        case other:
            message = (
                f"`{method.taken.qualified}` is behind a door a page lists under no "
                f"heading, `{type(other).__name__}`"
            )
            raise DocsError(message, about=[method.taken.qualified])


def offered(name: str, method: Method) -> Offered:
    """Return a method behind a door as its package's page lists it: who may call it and what it takes, where its door says."""
    kind = kind_of(method)
    taken = method.taken
    calls = kind in ["tool", "command", "view", "service"]
    model: Annotation = taken.one() if calls and taken.model is not None else None
    given = (
        [
            Given(name=field, description=documented.get(field, ""))
            for documented in [fields(model)]
            for field in model.model_fields
        ]
        if is_model(model)
        else []
    )
    return Offered(
        kind=kind,
        name=name,
        description=taken.description,
        callers=[each.__name__ for each in method.parties()] if calls else [],
        given=given,
    )


def guide(path: Path) -> Offered:
    """Return a guide as its package's page lists it: by its title and its opening, what it brings you to; shown whole as it's written."""
    text = path.read_text()
    tokens = MarkdownIt("commonmark").parse(text)
    title = next(
        (
            tokens[at + 1].content
            for at, token in enumerate(tokens)
            if token.type == "heading_open"
        ),
        path.stem,
    )
    opening = next(
        (
            " ".join(tokens[at + 1].content.splitlines())
            for at, token in enumerate(tokens)
            if token.type == "paragraph_open"
        ),
        "",
    )
    return Offered(
        kind="guide",
        name=path.stem,
        description=text,
        said=f"{title}: {opening}" if opening else title,
    )


class Package(Model):
    """A package found under one of the project's roots, read from its source without importing it."""

    name: str
    """As it's imported: `lup.core.docs`."""
    directory: Path
    source: str
    """Its `__init__.py`'s text."""

    @classmethod
    def found(cls, name: str, directory: Path) -> list[Package]:
        """Return the package `name`, in `directory`, and every package under it; none where `directory` holds no package."""
        init = directory / "__init__.py"
        if not init.is_file():
            return []
        below = [
            each
            for info in pkgutil.iter_modules([str(directory)])
            if info.ispkg
            for each in cls.found(f"{name}.{info.name}", directory / info.name)
        ]
        return [cls(name=name, directory=directory, source=init.read_text()), *below]

    def about(self) -> str:
        """Return its docstring, as its source writes it."""
        return ast.get_docstring(ast.parse(self.source)) or ""

    def exports(self) -> bool:
        """Say whether its source names what it exports, `__all__`: the one reason to import it to read a page."""

        def exporting(statement: ast.stmt) -> bool:
            match statement:
                case ast.Assign(targets=targets):
                    return any(
                        isinstance(each, ast.Name) and each.id == "__all__"
                        for each in targets
                    )
                case ast.AnnAssign(target=ast.Name(id="__all__")):
                    return True
                case _:
                    return False

        return any(exporting(each) for each in ast.parse(self.source).body)

    def holds(self, other: str) -> bool:
        """Say whether the package named `other` is directly under this one."""
        return above(other) == self.name

    def guides(self) -> list[Offered]:
        """Return its guides, each a Markdown file in its `guides/` directory, by its file's name."""
        directory = self.directory / GUIDES
        return [guide(each) for each in sorted(directory.glob("*.md"))]


class Export(Model):
    """A name a package exports, with where it's defined."""

    package: str
    """The package exporting it."""
    name: str
    """Its name there."""
    home: str
    """The package defining it, whose page lists it."""
    key: str
    """What it is, whichever package exports it: where it's defined and its name
    there, so a re-export of it is told apart from another of the same name."""
    description: str

    def spelled(self) -> str:
        """Return it as code imports it from the package exporting it: `lup.Step`."""
        return f"{self.package}.{self.name}"

    def depth(self) -> int:
        """Return how deep the package exporting it is: an export from `lup` is shorter than one from `lup.gate`."""
        return self.package.count(".")


def exported(package: str) -> list[Export]:
    """Return each name the package named `package` exports, with where it's defined; a package it exports is left out, its own page saying it."""
    loaded = importlib.import_module(package)
    names: list[str] = getattr(loaded, "__all__", [])

    def export(name: str) -> Export | None:
        value = getattr(loaded, name)
        if isinstance(value, ModuleType):
            return None
        module = getattr(value, "__module__", None)
        defining = home(module) if isinstance(module, str) else None
        if module is None or defining is None:
            return None
        match value:
            case type() | FunctionType():
                description = inspect.getdoc(value) or ""
                qualified = value.__qualname__
            case _:
                description = said_after(module, name)
                qualified = name
        return Export(
            package=package,
            name=name,
            home=defining,
            key=f"{module}:{qualified}",
            description=description,
        )

    return [each for each in (export(name) for name in names) if each is not None]


class Shelf(Model, arbitrary_types_allowed=True):
    """Every page of a project's, read from its code: the packages its modules and parts come from and every package under them, and what it declares in each."""

    packages: list[Package]
    modules: list[Module]
    parts: list[type[Part]]

    @classmethod
    def of(cls, modules: list[Module], parts: list[type[Part]]) -> Shelf:
        """Return the shelf of a project declaring `modules`, which serve `parts`: every package under the top of each package one of them is defined in."""
        homes = [
            found
            for each in [*(type(module) for module in modules), *parts]
            if (found := home(each.__module__)) is not None
        ]
        roots = dict.fromkeys(top(each) for each in homes)
        packages = [
            package
            for root in roots
            for directory in sys.modules[root].__path__
            for package in Package.found(root, Path(directory))
        ]
        return cls(packages=packages, modules=modules, parts=list(dict.fromkeys(parts)))

    def roots(self) -> list[str]:
        """Return the packages at the top of the shelf's, each a page listing those under it."""
        return [each.name for each in self.packages if above(each.name) is None]

    def named(self, word: str) -> Package:
        """Return the package `word` names: the one defining the module named `word`, the one imported as `word`, or the one whose last names are `word`.

        Raise `RefusedError` where it names none, or several.
        """
        module = next((each for each in self.modules if each.name == word), None)
        wanted = home(type(module).__module__) if module is not None else None
        exact = [each for each in self.packages if each.name in [word, wanted]]
        ending = [each for each in self.packages if each.name.endswith(f".{word}")]
        found = exact or ending
        if len(found) == 1:
            return found[0]
        roots = ", ".join(f"`lup docs {each}`" for each in self.roots())
        if not found:
            message = (
                f"no package or module is named `{word}`: {roots} lists the packages "
                "under it"
            )
            raise RefusedError(message)
        said = ", ".join(f"`{each.name}`" for each in found)
        message = f"`{word}` names several packages, {said}: name one as it's imported"
        raise RefusedError(message)

    def page(self, package: Package) -> Page:
        """Return `package`'s page, read from the code."""
        own = [
            module
            for module in self.modules
            if home(type(module).__module__) == package.name
        ]
        settings = [
            Offered(kind="setting", name=name, description=documented.get(name, ""))
            for module in own
            for documented in [fields(type(module))]
            for name, field in type(module).model_fields.items()
            if name not in Module.model_fields and field.annotation is not Parts
        ]
        doors = [
            offered(name, method)
            for part in self.parts
            if home(part.__module__) == package.name
            for name, method in served(part).items()
        ]
        exports = [
            each
            for found in self.packages
            if found.exports()
            for each in exported(found.name)
        ]
        names = [
            Offered(kind="name", name=each.spelled(), description=each.description)
            for each in exports
            if each.home == package.name
            and each
            == min(
                (other for other in exports if other.key == each.key),
                key=Export.depth,
            )
        ]
        under = [
            Offered(kind="package", name=each.name, description=each.about())
            for each in self.packages
            if package.holds(each.name)
        ]
        return Page(
            package=package.name,
            about=package.about(),
            offered=[*settings, *doors, *names, *package.guides(), *under],
        )
