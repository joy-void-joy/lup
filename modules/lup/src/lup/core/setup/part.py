"""`Setup`, the core's part setting a repository up for lup: `lup init` in one that exists, `lup new <name>` making one.

Both are lup's own program acting on the operator's machine, never a
project's code: they read nothing of the repository's declaration but whether
its file is there, and `lup` answers them in the process it's typed in, over
every module lup ships (`lup.core.environment.command_line.main`), any of which
a declaration they write may select. They run git and uv through the fields
declaring them, so a promise stands each in, and refuse with nothing written
where either is missing (`README.md` here).
"""

import importlib.metadata
import importlib.util
import keyword
import shutil
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, ClassVar

from pydantic import ValidationError

import lup
from lup.core.command_line.asking import MODULES, Ask
from lup.core.command_line.names import typed_methods
from lup.core.declaration.layout import RepositoryLayout
from lup.core.declaration.module import Module
from lup.core.doors.done import Done
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Operator
from lup.core.doors.parts import Checked, Declared, Finished, Part, Parts, Program
from lup.core.programs.git import Git
from lup.core.running.plan import CORE, typed
from lup.core.setup.presets import CUSTOM, DEFAULTS, Presets
from lup.core.setup.skeleton import Chosen, Selected, Skeleton, declared
from lup.core.setup.templates import EMPTY, Laid, Template, Templates
from lup.core.types import Model
lazy from lup.machine.module import Hosting

if TYPE_CHECKING:
    from lup.core.doors.door import Method


def ignoring(root: Path, lines: list[str]) -> None:
    """Add each of `lines` to the `.gitignore` at `root` where it isn't there already, making the file where there's none."""
    ignore = root / ".gitignore"
    held = ignore.read_text() if ignore.is_file() else ""
    adding = [each for each in lines if each not in held.splitlines()]
    if not adding:
        return
    ended = held if not held or held.endswith("\n") else f"{held}\n"
    ignore.write_text(ended + "".join(f"{each}\n" for each in adding))


NONE = "none"
"""The word `lup init` takes for no template: it lays the declaration alone."""


class Initializing(Model):
    """Where to set lup up: a repository that exists, the template laid in it, where one is, and the modules its declaration selects."""

    directory: Path = Path()
    """A directory in the repository's worktree, whose root lup is set up at:
    where `lup` is typed, unless given."""
    template: Annotated[
        str,
        Ask(
            "Lay a template too?",
            among="templates",
            choices={NONE: "nothing but the declaration"},
        ),
    ] = NONE
    """The template laid in the repository, by its name among those the core
    offers (`Core.templates`): `empty` makes a module of its own named after
    the worktree's root. `none` lays nothing but the declaration."""
    modules: Annotated[
        str,
        Ask(
            "Which modules?",
            among="presets",
            choices={CUSTOM: "pick each one yourself"},
            when={"template": [NONE, EMPTY.name]},
        ),
    ] = DEFAULTS.name
    """The modules the declaration selects, by a preset's name among those the
    core offers (`Core.presets`), or `custom`, those `picked` names; lup's
    defaults unless given. A template laid as a tree brings its own
    declaration, so takes none."""
    picked: Annotated[
        list[str] | None,
        Ask(
            "Which ones?",
            among=MODULES,
            when={"modules": CUSTOM},
        ),
    ] = None
    """With `custom`, the modules the declaration selects beside the core and
    what it requires, by name; lup's defaults where none are given."""


class Making(Model):
    """A project to make, set up for lup, from a template, selecting some of lup's modules."""

    name: Annotated[
        str,
        Ask(
            "What's it called?",
            hint="lowercase letters and digits, words joined by -, e.g. maths-papers",
        ),
    ]
    """Its name: its directory's, made in `directory`, and its workspace's;
    from `empty`, its own module's too, and, each `-` a `_`, its package's;
    lowercase letters and digits, words joined by `-` (`ProjectName`), which
    the command holds it to."""
    directory: Path = Path()
    """Where its directory is made: where `lup` is typed, unless given."""
    template: Annotated[str, Ask("Start from a template?", among="templates")] = (
        EMPTY.name
    )
    """The template it starts from, by its name among those the core offers
    (`Core.templates`): `empty`, a module of its own named after it, unless
    given."""
    modules: Annotated[
        str,
        Ask(
            "Which modules?",
            among="presets",
            choices={CUSTOM: "pick each one yourself"},
            when={"template": EMPTY.name},
        ),
    ] = DEFAULTS.name
    """The modules its declaration selects, by a preset's name among those the
    core offers (`Core.presets`), or `custom`, those `picked` names; lup's
    defaults unless given. A template laid as a tree brings its own
    declaration, so takes none."""
    picked: Annotated[
        list[str] | None,
        Ask(
            "Which ones?",
            among=MODULES,
            when={"modules": CUSTOM},
        ),
    ] = None
    """With `custom`, the modules its declaration selects beside the core and
    what it requires, by name; lup's defaults where none are given."""


class Missing(Done):
    """A program lup's other parts run that isn't there, or not at a version they take."""

    line: ClassVar[str] = "{why}"
    name: str
    why: str
    """Why it can't be run, and how to install it."""


class Unregistered(Done):
    """Why the operator's lup wasn't told of the repository set up."""

    line: ClassVar[str] = "not registered with your lup: {why}"
    why: str


class SetUp(Done):
    """What setting a repository up for lup did."""

    line: ClassVar[str] = "set {root} up for lup"

    root: Path
    """The worktree's root."""
    declaration: Path
    """The declaration written."""
    dependency: str
    """The requirement the project depends on lup's core by, which uv added."""
    modules: list[Path] = []
    """The directories of the project's own modules its template laid, each a
    member of its workspace."""
    missing: list[Missing] = []
    """The programs lup's other parts run that aren't there, or not at a
    version they take, each saying why and how to install it: none of them
    stops a project working on this machine, but each stops the part running
    it."""
    registered: bool = False
    """Whether the operator's lup was told of the repository, and lists it:
    `lup` tells it once the command has set the repository up, where it's
    typed (`lup.core.environment.setup`)."""
    unregistered: Unregistered | None = None
    """Why it wasn't, where `lup` tried."""


class Made(SetUp):
    """A project made, set up for lup, with a module of its own."""

    line: ClassVar[str] = "made {root}, set up for lup"


class VcsInfo(Model):
    """`vcs_info` in an installed distribution's `direct_url.json`: the commit it was installed from."""

    commit_id: str


class DirInfo(Model):
    """`dir_info` in an installed distribution's `direct_url.json`: a directory it was installed from."""

    editable: bool = False


class DirectUrl(Model):
    """An installed distribution's `direct_url.json` (PEP 610): where it was installed from, where that wasn't an index."""

    url: str
    vcs_info: VcsInfo | None = None
    dir_info: DirInfo | None = None


class Setup(Part, project=True):
    """Setting a repository up for lup: `lup init` and `lup new`, the operator's, run where they're typed."""

    module: Module
    declared: Declared
    """The modules lup ships, which `lup` answers these over: those a
    declaration it writes may select."""
    git: Program = Program(
        name="git",
        optional=True,
        why="finds the repository lup sets up, and makes a new one's",
        install="https://git-scm.com/downloads",
    )
    """Optional, as uv is, so a project's container without them still starts
    its other parts: missing, this part isn't made, and `init` and `new` are
    refused, saying how to install it, before anything is written."""
    uv: Program = Program(
        name="uv",
        optional=True,
        why="adds lup's core to a project, and makes a new one's workspace",
        install="https://docs.astral.sh/uv/getting-started/installation/",
    )
    # lup: defer(issue=23, why="lup's core is pinned from GitHub, at the commit of the lup running `init`, until its releases are published to PyPI, when a project depends on a version of it")
    source: str = "https://github.com/joy-void-joy/lup"
    """The repository lup's core is pinned from, at the commit installed."""
    within: str = "modules/lup"
    """The core's directory in that repository."""
    ignored: list[str] = [".venv/", "__pycache__/"]
    """What a new project's `.gitignore` holds, beside what its template adds:
    its environment, and Python's bytecode."""

    @lup.command
    async def init(self, initializing: Initializing, by: Operator) -> SetUp:
        """Set up the repository you're in for lup.

        It writes its declaration of the modules picked, lup's defaults unless
        another preset is named, and adds lup's core as its dependency, through
        uv; given a template, it lays the template in the repository too, its
        declaration selecting the template's modules. Refuse where git or uv is
        missing, where the directory is in no git worktree, where the template
        or the modules aren't ones the core offers, or where a declaration or a
        file the template lays is there already, which it never overwrites:
        nothing is written then.
        """
        del by
        template = (
            None
            if initializing.template == NONE
            else self.templated(initializing.template)
        )
        selected = self.selected(template, initializing.modules, initializing.picked)
        layout = await RepositoryLayout.found(initializing.directory, self.git)
        if layout is None:
            message = (
                f"{initializing.directory} is in no git worktree: `lup new <name>` "
                "makes a repository set up for lup"
            )
            raise RefusedError(message)
        if layout.declaration.exists():
            message = (
                f"{layout.declaration} is there already, and lup never overwrites a "
                "declaration"
            )
            raise RefusedError(message)
        laid = (
            None
            if template is None
            else self.laid(template, layout.root.name, selected)
        )
        done = await self.prepared(layout, laid, selected)
        if laid is not None:
            await self.joined(layout.root, laid)
        return done

    @lup.command
    async def new(self, making: Making, by: Operator) -> Made:
        """Make a project set up for lup, from a template.

        Its directory, a git repository and a uv workspace, what `init` writes,
        and what its template lays, `empty`'s module of its own unless another
        is named, which its declaration selects beside the modules picked,
        lup's defaults unless another preset is named. Refuse where git or uv
        is missing, where the template or the modules aren't ones the core
        offers, where the directory is there already, or where the name would
        shadow a command of lup's or a package Python finds: nothing is written
        then. Where a step fails after, the directory it made is removed.
        """
        del by
        template = self.templated(making.template)
        selected = self.selected(template, making.modules, making.picked)
        own = self.own(making.name)
        laid = self.laid(template, own.name, selected)
        root = (making.directory / making.name).absolute()
        if root.exists():
            message = f"{root} is there already: `lup init` sets up a repository there"
            raise RefusedError(message)
        root.mkdir(parents=True)
        kept = False
        try:
            done = await self.built(root, own, laid)
            kept = True
        finally:
            if not kept:
                shutil.rmtree(root, ignore_errors=True)
        return done

    def templated(self, name: str) -> Template:
        """Return the template named `name` among those the core offers (`Core.templates`), refusing one that isn't, saying which are."""
        offered = self.module.held(Templates)
        template = next((each for each in offered if each.name == name), None)
        if template is None:
            names = ", ".join(f"`{each.name}`" for each in offered)
            message = f"`{name}` isn't a template lup offers: {names}"
            raise RefusedError(message)
        return template

    def selected(
        self, template: Template | None, preset: str, picked: list[str] | None
    ) -> Selected:
        """Return the modules a declaration written for `template`, or for none, selects: the preset named `preset` among those the core offers (`Core.presets`), or, `custom`, those `picked` names, or lup's defaults where it names none; each beside the core and what it requires, in the order lup lists its modules.

        Refuse a preset the core doesn't offer, a module lup doesn't ship, one
        picked without a module it requires or whose parts its parts call
        (`Part.calls`), and modules picked for a template laid as a tree, whose
        own declaration selects its modules.
        """
        if template is not None and template.tree() is not None:
            if preset != DEFAULTS.name or picked is not None:
                message = (
                    f"`{template.name}` brings its own declaration, which selects "
                    "its modules: `--modules` is for a declaration lup writes"
                )
                raise RefusedError(message)
            return Selected()
        presets = self.module.held(Presets)
        if preset == CUSTOM:
            named = picked
        else:
            found = next((each for each in presets if each.name == preset), None)
            if found is None:
                offered = ", ".join(f"`{each.name}`" for each in presets)
                message = (
                    f"`{preset}` isn't a set of modules lup offers: {offered}, "
                    f"or `{CUSTOM}`"
                )
                raise RefusedError(message)
            named = found.modules
        if named is None:
            return Selected()
        shipped = [each.name for each in self.declared.modules]
        unknown = [each for each in named if each not in shipped]
        if unknown:
            message = (
                f"lup ships no module named {', '.join(f'`{each}`' for each in unknown)}: "
                f"{', '.join(f'`{each}`' for each in shipped)}"
            )
            raise RefusedError(message)
        always = [CORE, *(each.name for each in self.module.requires)]
        chosen = [
            each
            for each in self.declared.modules
            if each.name in always or each.name in named
        ]
        names = [each.name for each in chosen]
        serving = [
            (part, each.name)
            for each in self.declared.modules
            for part in each.held(Parts)
        ]
        calling = [
            (each.name, module)
            for each in chosen
            for part in each.held(Parts)
            for called in part.calls
            if not (called.machine or called.shared)
            for serves, module in serving
            if issubclass(serves, called)
        ]
        lacking = [
            *(
                f"`{each.name}` requires `{need.name}`"
                for each in chosen
                for need in each.requires
                if need.name not in names
            ),
            *(
                f"`{module}` calls on `{needed}`"
                for module, needed in dict.fromkeys(calling)
                if needed not in names
            ),
        ]
        if lacking:
            message = f"{', '.join(lacking)}: pick it too, or leave out what needs it"
            raise RefusedError(message)
        return Selected(
            only=[
                Chosen(package=type(each).__module__, called=type(each).__name__)
                for each in chosen
            ]
        )

    def own(self, name: str) -> Skeleton:
        """Return a module of the project's own named `name`, refusing a name a project can't take."""
        try:
            return Skeleton(name=name, requires=self.requires())
        except ValidationError as unnamed:
            message = (
                f"`{name}` isn't a project's name: lowercase letters and "
                "digits, words joined by `-`, starting with a letter"
            )
            raise RefusedError(message) from unnamed

    def laid(self, template: Template, name: str, selected: Selected) -> Laid:
        """Return what `template` lays in a project named `name`: its tree copied as it is, or a module of the project's own named after it, its declaration selecting it beside the modules `selected` names, refusing a name that module can't take."""
        tree = template.tree()
        if tree is not None:
            return Laid.copied(template, tree)
        own = self.own(name)
        self.named(own)
        return Laid.written(own, selected)

    async def built(self, root: Path, own: Skeleton, laid: Laid) -> Made:
        """Make the project named after `own` at `root`, its directory made, laying `laid` in it."""
        await Git.initialised(root, self.git)
        self.succeeded(
            await self.uv.ran(
                "--directory",
                str(root),
                "init",
                "--bare",
                "--no-workspace",
                f"--name={own.name}-workspace",
                f"--python={own.requires}",
            ),
            "uv init",
        )
        ignoring(root, self.ignored)
        done = await self.prepared(RepositoryLayout(root=root, main=root), laid)
        await self.joined(root, laid)
        return Made.model_validate(done.model_dump())

    async def joined(self, root: Path, laid: Laid) -> None:
        """Make each of `laid`'s modules a member of the uv workspace at `root`, and add what checking their promises needs to its dev group."""
        if not laid.modules:
            return
        members = [f"./{each}" for each in laid.modules]
        self.succeeded(await self.added(root, "--workspace", *members), "uv add")
        # lup: defer(issue=14, why="lup's harness imports the dashboard's server, so checking promises takes the `dashboard` extra beside `environment`, which says it's what checking promises needs, until the harness imports it only where a promise opens a dashboard")
        checking = await self.added(
            root, "--dev", "pytest", "lup-agents[environment,dashboard]"
        )
        self.succeeded(checking, "uv add")

    async def prepared(
        self,
        layout: RepositoryLayout,
        laid: Laid | None,
        selected: Selected | None = None,
    ) -> SetUp:
        """Write what `init` writes in `layout`'s worktree: lup's core as its dependency, first, where uv can refuse it, then what `laid` lays, where given, and the declaration, `laid`'s or one selecting the modules `selected` names, lup's defaults where it's none.

        Refuse, with nothing written, where a file `laid` lays is there
        already.
        """
        root = layout.root
        if laid is not None:
            there = [str(each) for each in laid.files if (root / each).exists()]
            if there:
                message = (
                    f"{', '.join(there)} in {root} is there already, and lup never "
                    "overwrites a file of a repository it sets up"
                )
                raise RefusedError(message)
        dependency = await self.pinned()
        begun = False
        if not layout.pyproject.exists():
            self.succeeded(
                await self.uv.ran(
                    "--directory",
                    str(root),
                    "init",
                    "--bare",
                    "--no-workspace",
                    f"--python={self.requires()}",
                ),
                "uv init",
            )
            begun = True
        added = await self.added(root, dependency)
        if added.status != 0:
            if begun:
                layout.pyproject.unlink(missing_ok=True)
            self.succeeded(added, "uv add")
        if laid is None:
            layout.declaration.write_text(declared(None, selected))
            modules: list[Path] = []
        else:
            for path, held in laid.files.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_bytes(held)
            ignoring(root, laid.ignored)
            layout.declaration.write_text(laid.declaration)
            modules = [root / each for each in laid.modules]
        return SetUp(
            root=root,
            declaration=layout.declaration,
            dependency=dependency,
            modules=modules,
            missing=[
                Missing(name=each.name, why=each.why) for each in await self.wanting()
            ],
        )

    async def added(self, root: Path, *words: str) -> Finished:
        """Run `uv add` with `words` in the project at `root`, locking what it adds and syncing no environment.

        uv would otherwise sync the environment `UV_PROJECT_ENVIRONMENT`
        names, which, where `lup` itself runs under `uv run`, is the one it runs
        in, not the project's: the project's first `uv run` syncs its own.
        """
        return await self.uv.ran("--directory", str(root), "add", "--no-sync", *words)

    async def wanting(self) -> list[Checked]:
        """Check the programs lup's shipped parts run, the core's and the machine's, beyond git and uv, where this part runs, and list those that aren't there or aren't at a version their part takes: podman, which runs a project's parts in containers, among them."""
        declared = {
            program.name: program
            for module in [self.module, Hosting()]
            for part in module.held(Parts)
            for program in part.programs().values()
            if program.name not in (self.git.name, self.uv.name)
        }
        runs = self.git.runs
        checked = [
            await each.model_copy(update={"runs": runs}).checked()
            for each in declared.values()
        ]
        return [each for each in checked if not each.fits]

    def named(self, own: Skeleton) -> None:
        """Refuse a name the project's module can't take: the core's, one `lup` types a command of the core's by, or one whose package Python finds already, which it would shadow."""
        taken: dict[str, Method] = typed_methods(self.module)
        package = own.package()
        if own.name == CORE or typed(own.name) in taken:
            message = (
                f"`{own.name}` is typed as one of lup's own commands, so `lup` "
                "couldn't type the module of that name: name the project otherwise"
            )
            raise RefusedError(message)
        if keyword.iskeyword(package) or importlib.util.find_spec(package):
            message = (
                f"`{package}` is a name Python has already, which the project's "
                "package would shadow: name the project otherwise"
            )
            raise RefusedError(message)

    def requires(self) -> str:
        """Return the Python versions lup's core runs on, as its distribution says: those a project depending on it runs on."""
        return importlib.metadata.metadata("lup-agents").get("Requires-Python") or ""

    async def pinned(self) -> str:
        """Return the requirement a project depends on lup's core by: the core from GitHub, at the commit of the lup running this.

        An install from git says its commit; one from a directory, as lup's
        own workspace installs it, is a checkout whose `HEAD` git gives.
        Raise `RefusedError` where it's neither, which says no commit.
        """
        found = importlib.metadata.distribution("lup-agents").read_text(
            "direct_url.json"
        )
        try:
            installed = DirectUrl.model_validate_json(found or "")
        except ValidationError as unsaid:
            message = (
                "lup's core was installed from an index, which says no commit to "
                "pin it at, until its releases are published (#23)"
            )
            raise RefusedError(message) from unsaid
        if installed.vcs_info is not None:
            commit = installed.vcs_info.commit_id
        else:
            checkout = Path.from_uri(installed.url)
            worktree = await Git.located(checkout, self.git)
            head = None if worktree is None else await worktree.head()
            if head is None:
                message = (
                    f"lup's core was installed from {checkout}, which holds no "
                    "commit to pin it at"
                )
                raise RefusedError(message)
            commit = head
        return f"lup-agents @ git+{self.source}@{commit}#subdirectory={self.within}"

    def succeeded(self, finished: Finished, ran: str) -> None:
        """Refuse, quoting what it said, where the program run as `ran` failed."""
        if finished.status != 0:
            message = f"`{ran}` failed: {finished.said()}"
            raise RefusedError(message)
