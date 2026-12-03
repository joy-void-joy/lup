"""Setting a repository up's promises: what the operator typing `lup init` or `lup new` can count on.

Each runs the command through the harness, as the operator, in a temporary
directory, a git repository where it sets one up, git run for real
(`lup.core.testing.RealGit`) and uv stood in for as each promise scripts it, and reads
what it answered and the files it wrote, never its words (`README.md` here,
*Promises*).
"""

import sys
import tempfile
import tomllib
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from pydantic import JsonValue

import lup
from lup import Model, Modules, Operator, Part, Project, Template, Templates
from lup.core.testing import (
    Accepted,
    Answering,
    Answers,
    RealGit,
    Refused,
    Repository,
    Scripted,
    Testing,
)
lazy from lup import Core

if TYPE_CHECKING:
    from collections.abc import Generator

GIT = RealGit()
"""git, run for real, for the command and for the promises' own repositories."""


class Missing(Model):
    """A program the command said isn't there."""

    name: str


class Done(Model):
    """What setting a repository up answered, as the command line prints it."""

    root: Path
    declaration: Path
    dependency: str
    modules: list[Path] = []
    missing: list[Missing] = []


class Picking(Model):
    """The modules picked for a declaration lup writes: a preset, or `custom`, and those named."""

    modules: Literal["lean", "default", "custom"]
    picked: list[Literal["gate", "landing", "github"]] | None = None


class Unpicked(Model):
    """Modules `lup new` can't select: a preset the core doesn't offer, a module lup doesn't ship, or any for a template bringing its own declaration."""

    wrong: Literal["a preset", "a module", "for a tree"]


class Taken(Model):
    """A name a new project can't take: the core's, one of the core's commands, or a package Python has."""

    name: Literal["core", "init", "new", "json"]


def standing(lacking: str | None = None) -> dict[str, RealGit | Scripted]:
    """Return git, run for real, and uv stood in for, doing whatever it's asked; without the one named `lacking`."""
    programs: dict[str, RealGit | Scripted] = {
        "git": GIT,
        "uv": Scripted(answers=[Answering()]),
    }
    return {name: each for name, each in programs.items() if name != lacking}


@contextmanager
def repository(named: str = "") -> Generator[Path]:
    """Hold a git repository of its own, made in a temporary directory, or in a directory `named` there, for as long as the block runs, and give its root, its links resolved, as git names it."""
    with tempfile.TemporaryDirectory() as made:
        yield GIT.made(Path(made).resolve() / named)


def head() -> str:
    """Return the commit lup's own checkout is at, as git says: the one `lup init` pins lup's core at, where it's installed from that checkout."""
    return GIT.git("rev-parse", "HEAD", cwd=Path(lup.__file__).parent)


def adding(run: list[str]) -> list[str]:
    """Return what `run` of uv added, where it's a `uv add`; nothing otherwise."""
    match run:
        case ["--directory", _, "add", "--no-sync", *requirements]:
            return requirements
        case _:
            return []


def added(runs: list[list[str]]) -> list[str]:
    """Return what each `uv add` among `runs` added, in order."""
    return [each for run in runs for each in adding(run)]


def entries(directory: Path) -> list[Path]:
    """List what `directory` holds, beside its git directory."""
    return [each for each in directory.iterdir() if each.name != ".git"]


@contextmanager
def importable(source: Path) -> Generator[None]:
    """Let the packages under `source` be imported while the block runs, as a project's environment installs them, then forget each imported from there."""
    sys.path.append(str(source))
    try:
        yield
    finally:
        sys.path.remove(str(source))
        imported = [
            name
            for name, module in list(sys.modules.items())
            if (file := getattr(module, "__file__", None)) is not None
            and Path(file).is_relative_to(source)
        ]
        for name in imported:
            del sys.modules[name]


def grove(tree: Path, own: bytes) -> Template:
    """Lay out a template at `tree` and return it, copied from there: a module of its own, `grove`, its declaration selecting it, a `.gitignore`, a file of its own holding `own`, and Python's bytecode beside its module."""
    laid = {
        "lup_project.py": (
            b"from lup import Modules, Project\n\nfrom grove import Grove\n\n"
            b"project = Project(modules=Modules.default().add(Grove()))\n"
        ),
        "modules/grove/pyproject.toml": b'[project]\nname = "grove"\nversion = "0.1.0"\n',
        "modules/grove/src/grove/__init__.py": (
            b'from lup import Module\n\n\nclass Grove(Module):\n    """Trees in rows."""\n\n'
            b'    name = "grove"\n'
        ),
        ".gitignore": b"*.pdf\n\n.lake/\n",
        "rows/first.txt": own,
        "modules/grove/src/grove/__pycache__/__init__.cpython-315.pyc": b"\x00",
    }
    for path, held in laid.items():
        (tree / path).parent.mkdir(parents=True, exist_ok=True)
        (tree / path).write_bytes(held)
    return Template(name="grove", description="trees in rows", copied=tree)


def offering(template: Template) -> Project:
    """Return lup's default modules, the core offering `template` beside its own."""
    return Project(
        modules=Modules.default().edit(
            Core(templates=Templates.default().add(template)),
            why="a template the promise lays out",
        )
    )


def tree(root: Path) -> dict[Path, bytes]:
    """Return each file under `root` but git's, by its path from there, with what it holds."""
    return {
        each.relative_to(root): each.read_bytes()
        for each in root.rglob("*")
        if each.is_file() and ".git" not in each.relative_to(root).parts
    }


class SetupPromises(Part):
    """What the operator setting a repository up for lup can count on."""

    @lup.scenario
    async def init_declares_lups_defaults(self, by: Testing) -> None:
        """`lup init` in a repository writes a declaration that loads and resolves to lup's default modules, and adds lup's core to the project through uv, pinned to a commit."""
        with repository() as root:
            started = await by.started(Project(), programs=standing())
            answered = await started.run(
                "core", "init", {"directory": str(root)}, Operator()
            )
            assert isinstance(answered, Accepted)
            done = Done.model_validate_json(answered.answer())
            assert done.declaration.parent == root
            declared = await by.started(
                Repository(declaration=done.declaration.read_text())
            )
            defaults = await by.started(Project())
            assert [each.name for each in declared.modules] == [
                each.name for each in defaults.modules
            ]
            assert added(started.ran("uv")) == [done.dependency]
            assert head() in done.dependency

    @lup.scenario
    async def init_never_overwrites_a_declaration(self, by: Testing) -> None:
        """`lup init` where a declaration is there already refuses, and leaves it, and everything else, as it was."""
        written = by.any(bytes)
        with repository() as root:
            declaration = root / "lup_project.py"
            declaration.write_bytes(written)
            started = await by.started(Project(), programs=standing())
            answered = await started.run(
                "core", "init", {"directory": str(root)}, Operator()
            )
            assert isinstance(answered, Refused)
            assert declaration.read_bytes() == written
            assert entries(root) == [declaration]
            assert added(started.ran("uv")) == []

    @lup.scenario
    async def init_writes_nothing_where_uv_refuses_the_core(self, by: Testing) -> None:
        """`lup init` where uv can't add lup's core to the project refuses, writing no declaration."""
        with repository() as root:
            refusing = Scripted(
                answers=[
                    Answering(when=["--directory", str(root), "add"], status=1),
                    Answering(),
                ]
            )
            programs = {**standing(), "uv": refusing}
            started = await by.started(Project(), programs=programs)
            answered = await started.run(
                "core", "init", {"directory": str(root)}, Operator()
            )
            assert isinstance(answered, Refused)
            assert entries(root) == []

    @lup.scenario
    async def a_missing_program_refuses_with_nothing_written(self, by: Testing) -> None:
        """`lup init` and `lup new`, where git or uv isn't there, refuse before anything runs or is written."""
        lacking = "git" if by.any(bool) else "uv"
        new = by.any(bool)
        with repository() as root:
            started = await by.started(Project(), programs=standing(lacking))
            if new:
                given = {"name": "orchard", "directory": str(root)}
                answered = await started.run("core", "new", given, Operator())
            else:
                given = {"directory": str(root)}
                answered = await started.run("core", "init", given, Operator())
            assert isinstance(answered, Refused)
            assert entries(root) == []
            assert started.ran("git") == []
            assert started.ran("uv") == []

    @lup.scenario
    async def init_says_which_optional_programs_are_missing(self, by: Testing) -> None:
        """`lup init` says which programs lup's other parts run aren't there, podman among them, and none that is, at a version its part takes."""
        there = by.any(bool)
        with repository() as root:
            fitting = Scripted(answers=[Answering(output="5.4.2\n")])
            podman = {"podman": fitting} if there else {}
            programs = {**standing(), **podman}
            started = await by.started(Project(), programs=programs)
            answered = await started.run(
                "core", "init", {"directory": str(root)}, Operator()
            )
            assert isinstance(answered, Accepted)
            done = Done.model_validate_json(answered.answer())
            missing = [each.name for each in done.missing]
            assert ("podman" in missing) == (not there)
            assert all(each not in missing for each in ["git", "uv"])

    @lup.scenario
    async def new_makes_a_project_selecting_its_own_module(self, by: Testing) -> None:
        """`lup new <name>` makes a project in a directory of that name, whose every Python file compiles and every TOML file reads, whose declaration loads and selects a module of its own, which is a member of its uv workspace."""
        with tempfile.TemporaryDirectory() as made:
            started = await by.started(Project(), programs=standing())
            given = {"name": "orchard", "directory": made}
            answered = await started.run("core", "new", given, Operator())
            assert isinstance(answered, Accepted)
            done = Done.model_validate_json(answered.answer())
            project = Path(made) / "orchard"
            assert done.root == project
            [module] = done.modules
            assert module.is_relative_to(project)
            for each in project.rglob("*.py"):
                compile(each.read_text(), str(each), "exec")
            for each in project.rglob("*.toml"):
                tomllib.loads(each.read_text())
            with importable(module / "src"):
                declared = await by.started(
                    Repository(declaration=done.declaration.read_text())
                )
            assert "orchard" in [each.name for each in declared.modules]
            assert GIT.git("rev-parse", "--show-toplevel", cwd=project) == str(
                project.resolve()
            )
            member = f"./{module.relative_to(project)}"
            assert member in added(started.ran("uv"))

    @lup.scenario
    async def new_refuses_a_name_it_cant_take(self, by: Testing) -> None:
        """`lup new` refuses, with nothing run or written, a name that would shadow the core, one of `lup`'s commands, or a package Python has."""
        name = by.any(Taken).name
        with tempfile.TemporaryDirectory() as made:
            started = await by.started(Project(), programs=standing())
            given = {"name": name, "directory": made}
            answered = await started.run("core", "new", given, Operator())
            assert isinstance(answered, Refused)
            assert entries(Path(made)) == []
            assert started.ran("git") == []
            assert started.ran("uv") == []

    @lup.scenario
    async def new_refuses_a_template_it_doesnt_offer(self, by: Testing) -> None:
        """`lup new` from a template the core doesn't offer refuses, with nothing run or written."""
        with tempfile.TemporaryDirectory() as made:
            started = await by.started(Project(), programs=standing())
            given = {"name": "orchard", "directory": made, "template": "grove"}
            answered = await started.run("core", "new", given, Operator())
            assert isinstance(answered, Refused)
            assert entries(Path(made)) == []
            assert started.ran("git") == []
            assert started.ran("uv") == []

    @lup.scenario
    async def new_lays_a_templates_tree_as_it_is(self, by: Testing) -> None:
        """`lup new` from a template laid out as a project lays it as it is, every file byte for byte but Python's bytecode, its declaration selecting its modules, each a member of the project's workspace, and its `.gitignore`'s lines among the project's."""
        own = by.any(bytes)
        with (
            tempfile.TemporaryDirectory() as made,
            tempfile.TemporaryDirectory() as kept,
        ):
            template = grove(Path(kept), own)
            started = await by.started(offering(template), programs=standing())
            given = {"name": "orchard", "directory": made, "template": "grove"}
            answered = await started.run("core", "new", given, Operator())
            assert isinstance(answered, Accepted)
            done = Done.model_validate_json(answered.answer())
            project = Path(made) / "orchard"
            laid = tree(project)
            assert laid[Path("rows/first.txt")] == own
            assert all(
                laid[path] == held
                for path, held in tree(Path(kept)).items()
                if "__pycache__" not in path.parts and path.name != ".gitignore"
            )
            assert not any("__pycache__" in each.parts for each in laid)
            ignored = (project / ".gitignore").read_text().splitlines()
            assert all(each in ignored for each in ["*.pdf", ".lake/"])
            assert done.modules == [project / "modules" / "grove"]
            with importable(project / "modules" / "grove" / "src"):
                declared = await by.started(
                    Repository(declaration=done.declaration.read_text())
                )
            assert "grove" in [each.name for each in declared.modules]
            assert "./modules/grove" in added(started.ran("uv"))

    @lup.scenario
    async def init_lays_a_template_beside_what_is_there(self, by: Testing) -> None:
        """`lup init` given a template lays it in the repository, adding its `.gitignore`'s lines to the one there, its declaration selecting its modules; and where a file it lays is there already, refuses, with nothing written or run."""
        clashing = by.any(bool)
        with repository() as root, tempfile.TemporaryDirectory() as kept:
            template = grove(Path(kept), b"rows")
            (root / ".gitignore").write_text("build/\n")
            if clashing:
                (root / "rows").mkdir()
                (root / "rows" / "first.txt").write_text("mine")
            before = tree(root)
            started = await by.started(offering(template), programs=standing())
            given = {"directory": str(root), "template": "grove"}
            answered = await started.run("core", "init", given, Operator())
            if clashing:
                assert isinstance(answered, Refused)
                assert tree(root) == before
                assert started.ran("uv") == []
                return
            assert isinstance(answered, Accepted)
            done = Done.model_validate_json(answered.answer())
            assert (root / "rows" / "first.txt").read_bytes() == b"rows"
            ignored = (root / ".gitignore").read_text().splitlines()
            assert all(each in ignored for each in ["build/", "*.pdf", ".lake/"])
            assert done.modules == [root / "modules" / "grove"]
            with importable(root / "modules" / "grove" / "src"):
                declared = await by.started(
                    Repository(declaration=done.declaration.read_text())
                )
            assert "grove" in [each.name for each in declared.modules]

    @lup.scenario
    async def init_from_empty_names_its_module_after_the_worktree(
        self, by: Testing
    ) -> None:
        """`lup init` from `empty` makes a module of the repository's own, named after its worktree's root, which its declaration selects."""
        with repository("orchard") as root:
            started = await by.started(Project(), programs=standing())
            given = {"directory": str(root), "template": "empty"}
            answered = await started.run("core", "init", given, Operator())
            assert isinstance(answered, Accepted)
            done = Done.model_validate_json(answered.answer())
            [module] = done.modules
            with importable(module / "src"):
                declared = await by.started(
                    Repository(declaration=done.declaration.read_text())
                )
            assert "orchard" in [each.name for each in declared.modules]

    @lup.scenario
    async def new_asks_its_template_and_modules_among_what_the_core_offers(
        self, by: Testing
    ) -> None:
        """`lup new` typed at a terminal with its words left out asks its name, its template among those the core offers, a layer's among them, then its modules, the core's presets and `custom`, and, `custom` picked, which of the modules lup ships beyond the core's own, those lup selects by default ticked; its declaration selects the core, what it requires and what was picked, and its own module."""
        custom = by.any(bool)
        defaults = [each.name for each in (await by.started(Project())).modules]
        with (
            tempfile.TemporaryDirectory() as made,
            tempfile.TemporaryDirectory() as kept,
        ):
            kit = grove(Path(kept), b"rows")
            started = await by.started(offering(kit), programs=standing())
            answers = Answers(
                answers={
                    "What's it called?": "orchard",
                    "Start from a template?": "empty",
                    "Which modules?": "custom" if custom else "lean",
                    "Which ones?": ["gate"],
                }
            )
            typed = await started.typed(
                ["new", f"--directory={made}"], Operator(), answers=answers
            )
            assert typed.status == 0, typed.error
            asked = answers.asked_questions
            assert [each.question for each in asked] == [
                "What's it called?",
                "Start from a template?",
                "Which modules?",
                *(["Which ones?"] if custom else []),
            ]
            _, template, modules, *picked = asked
            assert list(template.choices) == ["empty", "grove"]
            assert list(modules.choices) == ["lean", "default", "custom"]
            for ones in picked:
                assert "core" not in ones.choices
                assert "inbox" not in ones.choices
                assert "gate" in ones.choices
                assert ones.default == [
                    each for each in ones.choices if each in defaults
                ]
            project = Path(made) / "orchard"
            with importable(project / "modules" / "orchard" / "src"):
                declared = await by.started(
                    Repository(declaration=(project / "lup_project.py").read_text())
                )
            assert [each.name for each in declared.modules] == [
                "core",
                "inbox",
                *(["gate"] if custom else []),
                "orchard",
            ]

    @lup.scenario
    async def the_modules_picked_are_those_the_declaration_selects(
        self, by: Testing
    ) -> None:
        """`lup init` and `lup new` write a declaration selecting the modules picked: a preset's, lup's defaults for `default`, or, `custom`, those named, lup's defaults where none are; the core and what it requires always among them, in the order lup lists its modules. A module picked without one it requires, or one whose parts its parts call, is refused."""
        picking = by.any(Picking)
        initializing = by.any(bool)
        shipped = (await by.started(Project())).modules
        defaults = [each.name for each in shipped]
        expected = (
            defaults
            if picking.modules == "default"
            or (picking.modules == "custom" and picking.picked is None)
            else [
                each
                for each in defaults
                if each in ["core", "inbox"]
                or (picking.modules == "custom" and each in (picking.picked or []))
            ]
        )
        named: list[JsonValue] = [*(picking.picked or [])]
        chosen: dict[str, JsonValue] = {
            "modules": picking.modules,
            **({} if picking.picked is None else {"picked": named}),
        }
        with repository("orchard") as root:
            started = await by.started(Project(), programs=standing())
            if initializing:
                given: dict[str, JsonValue] = {"directory": str(root), **chosen}
                answered = await started.run("core", "init", given, Operator())
            else:
                given = {"name": "grove", "directory": str(root), **chosen}
                answered = await started.run("core", "new", given, Operator())
            serving = [
                (part, each.name) for each in shipped for part in each.held(lup.Parts)
            ]
            lacking = [
                *(
                    need.name
                    for each in shipped
                    if each.name in expected
                    for need in each.requires
                    if need.name not in expected
                ),
                *(
                    module
                    for each in shipped
                    if each.name in expected
                    for part in each.held(lup.Parts)
                    for called in part.calls
                    if not (called.machine or called.shared)
                    for serves, module in serving
                    if issubclass(serves, called) and module not in expected
                ),
            ]
            if lacking:
                assert isinstance(answered, Refused)
                return
            assert isinstance(answered, Accepted)
            done = Done.model_validate_json(answered.answer())
            [*own] = done.modules
            with importable(own[0] / "src") if own else nullcontext():
                declared = await by.started(
                    Repository(declaration=done.declaration.read_text())
                )
            assert [each.name for each in declared.modules] == [
                *expected,
                *([] if initializing else ["grove"]),
            ]

    @lup.scenario
    async def modules_it_cant_select_are_refused_with_nothing_written(
        self, by: Testing
    ) -> None:
        """`lup new` refuses, with nothing run or written, a preset the core doesn't offer, a module lup doesn't ship, and modules picked for a template that brings its own declaration."""
        wrong = by.any(Unpicked)
        with (
            tempfile.TemporaryDirectory() as made,
            tempfile.TemporaryDirectory() as kept,
        ):
            kit = grove(Path(kept), b"rows")
            started = await by.started(offering(kit), programs=standing())
            match wrong.wrong:
                case "a preset":
                    chosen: dict[str, JsonValue] = {"modules": "heavy"}
                case "a module":
                    chosen = {"modules": "custom", "picked": ["nowhere"]}
                case "for a tree":
                    chosen = {"template": "grove", "modules": "lean"}
            given: dict[str, JsonValue] = {
                "name": "orchard",
                "directory": made,
                **chosen,
            }
            answered = await started.run("core", "new", given, Operator())
            assert isinstance(answered, Refused)
            assert entries(Path(made)) == []
            assert started.ran("uv") == []

    @lup.scenario
    async def the_maths_papers_template_makes_a_project(self, by: Testing) -> None:
        """`lup new` from the maths-papers template lup ships makes a project holding its example paper, whose declaration loads and selects `papers`, a member of its workspace."""
        template = Template(
            name="maths-papers",
            description="agents writing maths papers you review",
            copied=Path("maths-papers"),
        )
        with tempfile.TemporaryDirectory() as made:
            started = await by.started(offering(template), programs=standing())
            given = {"name": "thesis", "directory": made, "template": "maths-papers"}
            answered = await started.run("core", "new", given, Operator())
            assert isinstance(answered, Accepted)
            done = Done.model_validate_json(answered.answer())
            project = Path(made) / "thesis"
            assert (project / "papers" / "tournaments" / "paper.tex").is_file()
            assert done.modules == [project / "modules" / "papers"]
            with importable(project / "modules" / "papers" / "src"):
                declared = await by.started(
                    Repository(declaration=done.declaration.read_text())
                )
            assert "papers" in [each.name for each in declared.modules]
            assert "./modules/papers" in added(started.ran("uv"))
