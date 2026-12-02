"""What the review reads of a file's change: why it's open, the lines that matter in it, and what the file is for.

A change is flagged where it's a design choice others will build on, which the
operator wants their eye on first (`DESIGN.md`, *Keeping the operator in the
loop*): a new file, a public name added or removed, an added `# lup: ignore`.
A flag says where to look, and asks nothing on its own: every landing is
reviewed whole, so the review marks the file's header and its lines, and that's
all. It's read from the change the review shows, since the version the operator
last marked reviewed: a file they marked while it was new is never said new
again, nor a public name they've seen.

What a file is for is read from the code: the docstring of the package holding
it, the nearest `__init__.py` up its path, then its own, each by its summary,
as `lup docs` lists them.
"""

import ast
from pathlib import PurePosixPath

from lup.code_rules import Ignore, read_directives
from lup.core.docs.page import summary
from lup.core.shell.blocks import FileBytes, FileText, Mark
from lup.core.types import Model


class PublicName(Model):
    """A name other code may call or import, and the line it's defined on."""

    name: str
    line: int


def surface(text: str) -> list[PublicName] | None:
    r"""Return the public names a Python file defines, each class, function and method whose name has no leading underscore, a dunder method aside; none where it doesn't parse.

    A nested function is the function's own, so it never counts.

    >>> [each.name for each in surface("class A:\n    def b(self): ...\n    def _c(self): ...\ndef d(): ...\n")]
    ['A', 'A.b', 'd']
    """
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None

    def public(name: str) -> bool:
        return not name.startswith("_") or (
            name.startswith("__") and name.endswith("__")
        )

    def defined(body: list[ast.stmt], within: str) -> list[PublicName]:
        return [
            found
            for each in body
            if isinstance(each, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
            and public(each.name)
            for found in [
                PublicName(name=f"{within}{each.name}", line=each.lineno),
                *(
                    defined(each.body, f"{within}{each.name}.")
                    if isinstance(each, ast.ClassDef)
                    else []
                ),
            ]
        ]

    return defined(tree.body, "")


def docstring(text: str) -> str | None:
    """Return a Python file's docstring by its summary, its first paragraph in one line; none where it has none, or doesn't parse."""
    try:
        found = ast.get_docstring(ast.parse(text))
    except SyntaxError:
        return None
    return None if found is None else summary(found)


def package_of(path: str, files: list[str]) -> str | None:
    """Return the `__init__.py` of the package nearest up `path` among `files`, the file itself where it's one; none where it's in no package."""
    for directory in PurePosixPath(path).parents:
        found = str(directory / "__init__.py")
        if found in files:
            return found
    return None


class Read(Model):
    """What the review reads of a file's change: what its header says, and its lines that matter."""

    says: list[str] = []
    marks: list[Mark] = []


def flagged(
    path: str, before: FileText | FileBytes | None, after: FileText | FileBytes | None
) -> Read:
    """Return why a change from `before` to `after` is flagged, as its header says it and on its lines: a new file, a public name added or removed, an added `ignore`; each side none where the file isn't there."""
    if after is None:
        return Read()
    if before is None:
        return Read(says=["new file"])
    if (
        not isinstance(before, FileText)
        or not isinstance(after, FileText)
        or PurePosixPath(path).suffix not in [".py", ".pyi"]
    ):
        return Read()
    reads = [
        public_api(before.text, after.text),
        ignores_added(before.text, after.text),
    ]
    return Read(
        says=[said for each in reads for said in each.says],
        marks=[mark for each in reads for mark in each.marks],
    )


def counted(count: int, one: str, many: str) -> str:
    """Say how many of a thing there are.

    >>> counted(1, "name", "names"), counted(3, "name", "names")
    ('1 name', '3 names')
    """
    return f"{count} {one if count == 1 else many}"


def public_api(before: str, after: str) -> Read:
    """Return the public names `after` adds and removes against `before`: how many in the header, and each by name on its line."""
    then = surface(before)
    now = surface(after)
    if then is None or now is None:
        return Read()
    known = [each.name for each in then]
    kept = [each.name for each in now]
    added = [each for each in now if each.name not in known]
    removed = [each for each in then if each.name not in kept]
    said = [
        *([f"adds {counted(len(added), 'name', 'names')}"] if added else []),
        *([f"removes {counted(len(removed), 'name', 'names')}"] if removed else []),
    ]
    if not said:
        return Read()
    return Read(
        says=[f"public API: {', '.join(said)}"],
        marks=[
            *(
                Mark(
                    kind="flagged",
                    says=f"public API: adds `{each.name}`",
                    first=each.line,
                )
                for each in added
            ),
            *(
                Mark(
                    kind="flagged",
                    says=f"public API: removes `{each.name}`",
                    side="before",
                    first=each.line,
                )
                for each in removed
            ),
        ],
    )


class Kept(Model):
    """What an `ignore` keeps, as two versions of a file are compared: its rule, its reason, and the code it covers, so one moved to another line is the same."""

    rule: str
    why: str
    covered: str


def kept(ignore: Ignore, lines: list[str]) -> Kept:
    """Return what `ignore` keeps, in a file of `lines`."""
    covered = (
        lines[ignore.covers - 1].strip() if 0 < ignore.covers <= len(lines) else ""
    )
    return Kept(rule=ignore.rule, why=ignore.why, covered=covered)


def ignores_added(before: str, after: str) -> Read:
    """Return each `# lup: ignore` `after` adds against `before`, by what it keeps, so one moved to another line isn't added."""
    known = [
        kept(each, before.splitlines())
        for each in read_directives(before)
        if isinstance(each, Ignore)
    ]
    added = [
        each
        for each in read_directives(after)
        if isinstance(each, Ignore) and kept(each, after.splitlines()) not in known
    ]
    if not added:
        return Read()
    return Read(
        says=[f"adds {counted(len(added), 'ignore', 'ignores')}"],
        marks=[
            Mark(
                kind="flagged", says=f"adds an ignore of `{each.rule}`", first=each.line
            )
            for each in added
        ],
    )
