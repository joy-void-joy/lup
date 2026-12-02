"""Path roles: what each file of a worktree is, by its path, read the same way by every module reading files.

A module declares the roles of the paths it brings in a `PathRoles` field, as it
declares its room's packages. `Core` holds the roles every project's paths start
from (`standard`), and each layer adds or drops one as it would any selection:
`PathRoles.of(PathRole(pattern="corpus/**", role="data", why="the story's
text"))`. A pattern is a path from a worktree's root, matched whole
(`PurePath.full_match`), `**` for any directories.

A path's role is the last pattern matching it, in the order the declaration
holds them (`Roles.declared`): a module declared later says more than one before
it, as a layer does, and the core's own patterns run from the general to the
particular. A path no pattern matches is production code. A file with a
secret's name (`SecretFiles`) is protected, whatever a pattern says of it.

A role says what a file is, not what a change to it asks: the review shows a
test, data or generated file folded whole and never shows scratch, and the code
rules' rules for tests read the files whose role is a test; what holds a write
is what the change does, read by the module that knows that kind of file.
"""

from pathlib import PurePosixPath
from typing import Literal, override

from pydantic import Field

from lup.core.declaration.grammar import Named
from lup.core.doors.parts import Declared
from lup.core.running.secret_files import SecretFiles
from lup.core.types import Model

type Role = Literal[
    "production",
    "test",
    "docs",
    "data",
    "generated",
    "scratch",
    "protected",
    "operator",
]
"""What a file is: production code, the code under review, which a path no
pattern matches is; a test, a module's promises among them; documentation; data;
what a tool writes, a lockfile or an install's packages; scratch work; a file
whose change reaches past the agent's own code, a manifest, a tool's
configuration, what runs outside the room; or one of the operator's documents."""


class PathRole(Model):
    """The role of the paths a pattern matches, and why they have it."""

    pattern: str
    """A path from a worktree's root, matched whole (`PurePath.full_match`),
    `**` for any directories."""
    role: Role
    why: str
    """What the files it matches are, said where the role is shown."""

    def matches(self, path: PurePosixPath) -> bool:
        """Say whether the pattern matches `path` whole.

        >>> PathRole(pattern="**/tests/**", role="test", why="").matches(PurePosixPath("lup/tests/a.py"))
        True
        >>> PathRole(pattern="**/tests/**", role="test", why="").matches(PurePosixPath("lup/a.py"))
        False
        """
        return path.full_match(self.pattern)


class PathRoles(Named[PathRole]):
    """The roles of the paths a module brings, each by its pattern."""

    @override
    def named(self, entry: PathRole) -> str:
        return entry.pattern


class Placing(Model):
    """What `lup role` is asked: the paths to place, each from the worktree's root."""

    paths: list[str] = Field(min_length=1)


class Listing(Model):
    """Nothing: what `lup roles` takes."""


PRODUCTION = PathRole(
    pattern="**", role="production", why="code no pattern says otherwise of"
)
"""What a path no pattern matches is."""


class Roles(Model):
    """Every path role a project's modules declare, in the declaration's order, read as one: what each path is."""

    entries: list[PathRole] = []
    """Each module's roles, in the order the declaration holds the modules, then
    each file with a secret's name as protected."""

    @classmethod
    def declared(cls, declared: Declared) -> Roles:
        """Return the roles `declared`'s modules hold, each file with a secret's name protected after them, so no module's pattern takes that away."""
        secrets = [
            PathRole(pattern=each.pattern, role="protected", why=each.why)
            for each in declared.held(SecretFiles)
        ]
        return cls(entries=[*declared.held(PathRoles), *secrets])

    def placed(self, path: str | PurePosixPath) -> PathRole:
        """Return the role `path` has, as the last entry matching it says, else production.

        >>> roles = Roles(entries=[
        ...     PathRole(pattern="**/*.md", role="docs", why="Markdown"),
        ...     PathRole(pattern="DESIGN.md", role="operator", why="the design"),
        ... ])
        >>> roles.placed("docs/a.md").role, roles.placed("DESIGN.md").role, roles.placed("a.py").role
        ('docs', 'operator', 'production')
        """
        found = PurePosixPath(path)
        return next(
            (each for each in reversed(self.entries) if each.matches(found)),
            PRODUCTION,
        )

    def of(self, path: str | PurePosixPath) -> Role:
        """Return `path`'s role (`placed`)."""
        return self.placed(path).role


def standard() -> list[PathRole]:
    """Return the roles every project's paths start from, from the general to the particular, so a later one says more.

    Data is by its format: tables and records, which a project keeps as data
    wherever they are. JSON, YAML and TOML are left as production, since in a
    project they're mostly configuration read as code is. A lockfile is
    generated: what it changes is what its manifest's change says.
    """
    docs = "documentation"
    data = "data: tables and records"
    tests = "a test, which its runner finds by its name"
    promises = "a module's promises, checked by the gate"
    scratch = "scratch work, never reviewed"
    generated = "written by a tool, never by hand"
    lockfile = "a lockfile, written by its package manager from its manifest"
    manifest = "a manifest, which chooses what the project installs and runs"
    configuration = "a tool's configuration, which decides what the gate checks"
    outside = "what runs outside the agent's room"
    return [
        PathRole(pattern="**/*.md", role="docs", why=docs),
        PathRole(pattern="docs/**", role="docs", why=docs),
        *(
            PathRole(pattern=f"**/*.{suffix}", role="data", why=data)
            for suffix in ["csv", "tsv", "jsonl", "ndjson", "parquet"]
        ),
        PathRole(pattern="**/tests/**", role="test", why=tests),
        PathRole(pattern="**/test_*.py", role="test", why=tests),
        PathRole(pattern="**/*_test.py", role="test", why=tests),
        PathRole(pattern="**/conftest.py", role="test", why=tests),
        PathRole(pattern="**/*.test.ts", role="test", why=tests),
        PathRole(pattern="**/*.test.tsx", role="test", why=tests),
        PathRole(pattern="**/promises.py", role="test", why=promises),
        PathRole(pattern="**/promises.ts", role="test", why=promises),
        PathRole(pattern="**/tmp/**", role="scratch", why=scratch),
        PathRole(pattern=".lup/**", role="scratch", why=scratch),
        PathRole(pattern="**/*.log", role="scratch", why=scratch),
        PathRole(pattern="**/node_modules/**", role="generated", why=generated),
        PathRole(pattern="**/__pycache__/**", role="generated", why=generated),
        PathRole(pattern="**/.venv/**", role="generated", why=generated),
        *(
            PathRole(pattern=f"**/{name}", role="generated", why=lockfile)
            for name in [
                "uv.lock",
                "pnpm-lock.yaml",
                "package-lock.json",
                "npm-shrinkwrap.json",
                "yarn.lock",
                "bun.lock",
            ]
        ),
        *(
            PathRole(pattern=f"**/{name}", role="protected", why=manifest)
            for name in [
                "pyproject.toml",
                "package.json",
                "pnpm-workspace.yaml",
                ".pnpmfile.cjs",
                ".pnpmfile.mjs",
                ".npmrc",
                ".python-version",
            ]
        ),
        *(
            PathRole(pattern=f"**/{name}", role="protected", why=configuration)
            for name in [
                "ruff.toml",
                ".ruff.toml",
                "pyrightconfig.json",
                "pytest.ini",
                "setup.cfg",
                "tox.ini",
                ".importlinter",
                "uv.toml",
                ".gitignore",
            ]
        ),
        PathRole(
            pattern="lup_project.py",
            role="protected",
            why="the project's declaration: the modules it's made of",
        ),
        *(
            PathRole(pattern=pattern, role="protected", why=outside)
            for pattern in [
                ".github/**",
                ".githooks/**",
                ".husky/**",
                ".pre-commit-config.yaml",
                ".devcontainer/**",
                ".vscode/**",
            ]
        ),
        PathRole(
            pattern="DESIGN.md",
            role="operator",
            why="the operator's document: what the project is meant to be",
        ),
        PathRole(
            pattern="AGENTS.md",
            role="operator",
            why="the operator's document: what every session is told",
        ),
    ]
