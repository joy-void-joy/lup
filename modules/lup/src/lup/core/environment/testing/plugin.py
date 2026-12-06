"""The pytest plugin a project's gate checks its modules' promises through: each promise of the modules its declaration resolves to, one check each.

pytest finds it by lup's core's entry point (`pytest11`), so a project with the
core installed runs it. The declaration is `lup_project.py` at pytest's root, or
the file `[tool.lup]`'s `declaration` names in its `pyproject.toml`, as lup reads
a repository's, and it's collected where pytest's paths reach it. A project's gate checks the promises of the
modules whose code it holds, not those of lup's it installs, which lup's own
gate checks; but a promise about every project (`@lup.scenario(every_project=True)`)
of any module it selects, checked over its own declaration.

Every other check pytest collects names no promise, and fails, saying so,
unless it's a docstring's example or marked `unpromised(why=…)`; and a class of
promises no module lists fails, since nothing would check it
(`lup/core/testing/README.md`, *What the gate runs*).

Every check is guarded against being stuck or too slow, by what it does rather
than the clock (`guarding`); one slow, or a promise that failed and then held
on the same values, passes, and is listed at the run's end to fix.
"""

import inspect
import sysconfig
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, override

import pytest
from pydantic import TypeAdapter, ValidationError

from lup.core.declaration.layout import RepositoryLayout
from lup.core.declaration.module import Module
from lup.core.doors.door import served
from lup.core.doors.parts import Part, Parts
from lup.core.environment.declaration import load, resolve
from lup.core.environment.testing.checking import Check, Exploring
from lup.core.environment.testing.guarding import Guard, HaltedError, Limits, seconds
from lup.core.environment.testing.harness import (
    constrain_every_model,
    invariants,
    promises,
)
from lup.core.environment.testing.reaching import Reach, located
from lup.core.errors import LupError
from lup.core.setup.layout import SHIPPED
from lup.core.testing.harness import Broken, Kept
from lup.core.testing.promise import PromiseDoor, ScenarioDoor
from lup.core.types import Model

if TYPE_CHECKING:
    from collections.abc import Generator, Iterator

    from _pytest._code.code import ExceptionInfo, TerminalRepr

    from lup.core.declaration.project import Project
    from lup.core.environment.doors import Entry


GUARD = pytest.StashKey[Guard]()
"""Where the run keeps its guard."""

REACH = pytest.StashKey[Reach]()
"""Where the run keeps what records which check runs which line, where it's asked to."""

SLOW = "lup-slow"
"""The property a slow check's report carries: the processor's seconds it took."""

FLAKY = "lup-flaky"
"""The property the report of a promise that failed and then held carries: its first failure."""

HALTED = "lup-halted"
"""The property the report of a check the guard halted carries: why."""


def pytest_addoption(parser: pytest.Parser) -> None:
    """Offer an exploring run, and the guard's limits, each in seconds."""
    for name, said in [
        ("stalled", "a check may go with nothing in it running before it fails"),
        ("slow", "of the processor's time a check may take before it's listed to fix"),
        ("ceiling", "of the processor's time a check may take before it fails"),
    ]:
        parser.addini(f"lup_{name}", f"How many seconds {said}.", default=None)
    parser.addoption(
        "--lup-explore",
        type=int,
        metavar="RUNS",
        default=None,
        help=(
            "Check each promise over RUNS runs of random values, rather than the "
            "gate's repeatable ones, to find what it doesn't; the gate never runs "
            "this."
        ),
    )
    parser.addoption(
        "--lup-reach",
        type=Path,
        metavar="PATH",
        default=None,
        help=(
            "Record which check runs which line of the repository's code into the "
            "coverage data file PATH, each check its own context, for a landing's "
            "mutation to read."
        ),
    )
    parser.addoption(
        "--lup-reach-only",
        type=Path,
        action="append",
        metavar="FILE",
        default=[],
        help="Record which check runs which line of FILE alone, with `--lup-reach`; repeatable.",
    )


def pytest_configure(config: pytest.Config) -> None:
    """Name the mark a check that names no promise is kept with, and start the guard."""
    config.addinivalue_line(
        "markers",
        "unpromised(why): a check that can't be said as an invariant or a scenario, kept, "
        "saying why; send a friction saying what couldn't be said",
    )
    given = {
        name: timedelta(seconds=float(str(value)))
        for name in ["stalled", "slow", "ceiling"]
        if (value := config.getini(f"lup_{name}")) is not None
    }
    path = config.getoption("lup_reach")
    only = TypeAdapter(list[Path]).validate_python(config.getoption("lup_reach_only"))
    if isinstance(path, Path):
        reach = Reach(
            path=path.resolve(),
            root=config.rootpath,
            only=[each.resolve() for each in only],
            worker=hasattr(config, "workerinput"),
        )
        reach.started()
        config.stash[REACH] = reach
    guard = Guard(limits=Limits.model_validate(given))
    guard.started()
    config.stash[GUARD] = guard


def pytest_unconfigure(config: pytest.Config) -> None:
    """Save which check ran which line, where that's recorded, and guard the run's end, which a thread a check left stuck would hold."""
    if REACH in config.stash:
        config.stash[REACH].stopped()
    if GUARD in config.stash:
        config.stash[GUARD].ending()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(
    item: pytest.Item,
) -> Generator[None, bool | None, bool | None]:
    """Guard each check while it runs, crediting the lines it runs to it where that's recorded."""
    reach = item.config.stash.get(REACH, None)
    if reach is not None:
        reach.checking(item.nodeid)
    try:
        with item.config.stash[GUARD].guarding(item.nodeid):
            return (yield)
    finally:
        if reach is not None:
            reach.checking("")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Item) -> Generator[None]:
    """Mark a check the guard halted, saying why, and one that took more of the processor's time than the guard's `slow`, to fix, passing or not."""
    guard = item.config.stash[GUARD]
    try:
        return (yield)
    except HaltedError as halted:
        item.user_properties.append((HALTED, halted.why))
        raise
    finally:
        taken = guard.taken()
        if taken >= guard.limits.slow:
            item.user_properties.append((SLOW, taken.total_seconds()))


def pytest_enter_pdb(config: pytest.Config) -> None:
    """Stop guarding the check a debugger takes over."""
    config.stash[GUARD].paused()


def pytest_terminal_summary(terminalreporter: pytest.TerminalReporter) -> None:
    """List the checks to fix though they passed: each slow, and each promise that failed and then held on the same values."""
    reports = [
        report
        for each in terminalreporter.stats.values()
        for report in each
        if isinstance(report, pytest.TestReport) and report.when == "call"
    ]
    marked = [
        (report.nodeid, name, value)
        for report in reports
        for name, value in report.user_properties
    ]
    slow = [
        f"{each} took {seconds(timedelta(seconds=float(str(value))))}"
        for each, name, value in marked
        if name == SLOW
    ]
    flaky = [
        f"{each}, which failed first:\n{value}"
        for each, name, value in marked
        if name == FLAKY
    ]
    if slow:
        terminalreporter.section("slow checks, to fix")
        terminalreporter.write_line(
            "Each took more of the processor's time than the guard's `slow`, "
            "which a busy machine barely changes:"
        )
        for line in slow:
            terminalreporter.write_line(f"  {line}")
    if flaky:
        terminalreporter.section(
            "promises that failed, then held on the same values, to fix"
        )
        for line in flaky:
            terminalreporter.write_line(line)


def pytest_collection_finish(session: pytest.Session) -> None:
    """Write where each check collected is written, beside which check runs which line, where that's recorded."""
    reach = session.config.stash.get(REACH, None)
    if reach is not None and session.items:
        located(reach.path.with_suffix(".checks.json"), session.items)


def pytest_collect_file(file_path: Path, parent: pytest.Collector) -> Declared | None:
    """Collect the declaration's file as its modules' promises, and each declaration of a template lup ships, which lup's own gate checks."""
    config = parent.config
    root = config.rootpath
    declarations = [
        RepositoryLayout(root=each, main=each).declaration
        for each in [root, template(file_path)]
        if each is not None
    ]
    if file_path not in declarations:
        return None
    # lup: ignore("reportUnknownMemberType", why="pytest leaves untyped the keyword arguments a node's constructor is passed")
    return Declared.from_parent(parent, path=file_path)


@pytest.hookimpl(tryfirst=True)
def pytest_pyfunc_call(pyfuncitem: pytest.Function) -> bool | None:
    """Fail a test function, which names no promise, unless it's kept `unpromised(why=…)`, saying why."""
    marker = pyfuncitem.get_closest_marker("unpromised")
    if marker is not None:
        try:
            Unpromised.model_validate(marker.kwargs)
        except ValidationError:
            message = (
                f"`{pyfuncitem.name}` is kept `unpromised` without saying why: "
                "`@pytest.mark.unpromised(why=…)`"
            )
            pytest.fail(message, pytrace=False)
        return None
    message = (
        f"`{pyfuncitem.name}` names no promise: write it as one, an invariant or a "
        "scenario behind `@lup.invariant` or `@lup.scenario` (`lup/core/testing/README.md`). Where it can't "
        "be said as one, keep it with `@pytest.mark.unpromised(why=…)` and send a "
        "friction saying what couldn't be said"
    )
    pytest.fail(message, pytrace=False)


class Unpromised(Model):
    """Why a check is kept though it names no promise: what `unpromised` is given."""

    why: str


def own(code: type, root: Path) -> bool:
    """Say whether the class `code`'s source is the repository's at `root`, rather than installed from elsewhere.

    A class declared in the declaration's own file is the repository's.
    """
    try:
        source = Path(inspect.getfile(code)).resolve()
    except TypeError:
        return True
    installed = [
        Path(sysconfig.get_path(each)).resolve() for each in ("purelib", "platlib")
    ]
    if any(source.is_relative_to(each) for each in installed):
        return False
    return source.is_relative_to(root.resolve())


def subclasses[C](base: type[C]) -> list[type[C]]:
    """Return every class deriving from `base` defined so far, however far below it."""
    return [
        found for each in base.__subclasses__() for found in [each, *subclasses(each)]
    ]


def unlisted(root: Path) -> list[type[Part]]:
    """Return each class of the repository's at `root` holding promises that no module lists in its `parts`, so the gate would never check them."""
    listed = [
        served for module in subclasses(Module) for served in module().held(Parts)
    ]
    return [
        each
        for each in subclasses(Part)
        if own(each, root)
        and each not in listed
        and any(
            isinstance(method.door, PromiseDoor) for method in served(each).values()
        )
    ]


class Declared(pytest.File):
    """A declaration's file, collected as the promises of its modules."""

    @override
    def collect(self) -> Iterator[pytest.Item | pytest.Collector]:
        """Collect each of the repository's own modules' promises, an invariant with nowhere to read its state failing here: for a template lup ships, the modules of its own alone, lup's being the repository's own."""
        project = load(self.path)
        resolved = resolve(project)
        invariants(resolved.doors)
        constrain_every_model()
        root = template(self.path) or self.config.rootpath
        for module in resolved.modules:
            mine = own(type(module), root)
            if mine or any(about_every_project(each) for each in promises(module)):
                # lup: ignore("reportUnknownMemberType", why="pytest leaves untyped the keyword arguments a node's constructor is passed")
                yield Held.from_parent(
                    self, name=module.name, module=module, project=project, every=mine
                )
        for each in unlisted(root):
            # lup: ignore("reportUnknownMemberType", why="pytest leaves untyped the keyword arguments a node's constructor is passed")
            yield Unlisted.from_parent(self, name=each.__qualname__, unlisted=each)


def template(path: Path) -> Path | None:
    """Return the template lup ships that `path` is in, where it's in one: its directory, which a project made from it has at its root."""
    return next(
        (
            each
            for each in [path, *path.parents]
            if each.parent.resolve() == SHIPPED.resolve()
        ),
        None,
    )


def about_every_project(entry: Entry) -> bool:
    """Say whether the promise behind `entry` is about whichever project's gate checks it."""
    door = entry.method.door
    return isinstance(door, ScenarioDoor) and door.every_project


class Held(pytest.Collector):
    """A module's promises, collected: every one of the repository's own module, and those about every project of another's."""

    def __init__(
        self,
        *,
        module: Module,
        project: Project,
        every: bool,
        name: str,
        parent: pytest.Collector,
    ) -> None:
        """Hold `module`, of `project`: every promise of it where `every`, else those about every project."""
        super().__init__(name=name, parent=parent)
        self.module = module
        self.project = project
        self.every = every

    @override
    def collect(self) -> Iterator[pytest.Item | pytest.Collector]:
        """Collect each promise of the module this gate checks, in the order declared."""
        runs = self.config.getoption("lup_explore")
        exploring = (
            Exploring() if runs is None else Exploring(runs=int(runs), seeded=False)
        )
        checked = [
            entry
            for entry in promises(self.module)
            if self.every or about_every_project(entry)
        ]
        for entry in checked:
            # lup: ignore("reportUnknownMemberType", why="pytest leaves untyped the keyword arguments a node's constructor is passed")
            yield Promised.from_parent(
                self,
                name=f"{entry.serves.part.__name__}.{entry.name}",
                entry=entry,
                project=self.project,
                exploring=exploring,
            )


class Unlisted(pytest.Item):
    """A class of promises no module lists, which fails: nothing would check them."""

    def __init__(
        self, *, unlisted: type[Part], name: str, parent: pytest.Collector
    ) -> None:
        """Hold the class no module lists."""
        # lup: ignore("reportUnknownMemberType", why="pytest leaves untyped the keyword arguments a node's constructor is passed")
        super().__init__(name=name, parent=parent)
        self.unlisted = unlisted

    @override
    def runtest(self) -> None:
        """Fail, naming the class and what to do."""
        message = (
            f"`{self.unlisted.__qualname__}` holds promises no module lists in its "
            "`parts`, so nothing checks them: list it in its module's"
        )
        pytest.fail(message, pytrace=False)

    @override
    # lup: ignore("tuple-shape", why="pytest takes where a check is as this tuple: its file, its line and its name")
    def reportinfo(self) -> tuple[Path, int | None, str]:
        """Point at the class."""
        lines, line = inspect.getsourcelines(self.unlisted)
        del lines
        return Path(inspect.getfile(self.unlisted)), line, self.name


class BrokenPromiseError(LupError):
    """A promise the gate checked was broken."""

    def __init__(self, broken: Broken) -> None:
        """Say which promise `broken` broke."""
        super().__init__(f"the promise `{broken.promise}` doesn't hold")
        self.broken = broken


class Promised(pytest.Item):
    """One promise, checked."""

    def __init__(
        self,
        *,
        entry: Entry,
        project: Project,
        exploring: Exploring,
        name: str,
        parent: pytest.Collector,
    ) -> None:
        """Hold the promise behind `entry`, of a module of `project`, to check as `exploring` says."""
        # lup: ignore("reportUnknownMemberType", why="pytest leaves untyped the keyword arguments a node's constructor is passed")
        super().__init__(name=name, parent=parent)
        self.check = Check(entry=entry, project=project, guard=self.config.stash[GUARD])
        self.exploring = exploring

    @override
    def runtest(self) -> None:
        """Check the promise; raise `BrokenPromiseError` where a run broke it.

        A promise the gate's repeatable check finds broken is checked once more
        on the same values: one that holds then depends on something besides
        its tree, so it passes, its first failure listed to fix rather than
        failing a branch it may have nothing to do with.
        """
        match self.check.checked(self.exploring):
            case Kept():
                return
            case Broken() as broken:
                if broken.halted:
                    self.user_properties.append((HALTED, broken.halted))
                if self.exploring.seeded and not broken.halted:
                    match self.check.checked(self.exploring):
                        case Kept():
                            told = said(
                                broken, self.check.entry.method.taken.description
                            )
                            self.user_properties.append((FLAKY, told))
                            return
                        case Broken():
                            pass
                raise BrokenPromiseError(broken) from broken.error

    @override
    def repr_failure(
        self,
        excinfo: ExceptionInfo[BaseException],
        style: str | None = None,
    ) -> str | TerminalRepr:
        """Say which promise broke, what it promises, the smallest run that broke it, and where."""
        match excinfo.value:
            case HaltedError() as halted:
                return str(halted)
            case BrokenPromiseError() as broken:
                return said(broken.broken, self.check.entry.method.taken.description)
            case _:
                return super().repr_failure(excinfo)

    @override
    # lup: ignore("tuple-shape", why="pytest takes where a check is as this tuple: its file, its line and its name")
    def reportinfo(self) -> tuple[Path, int | None, str]:
        """Point at the promise's method."""
        function = self.check.entry.method.function
        lines, line = inspect.getsourcelines(function)
        del lines
        return Path(inspect.getfile(function)), line, self.name


def said(broken: Broken, description: str) -> str:
    """Say what a broken promise promised, the smallest run that broke it, and where."""
    drawn = [f"  {each!r}" for each in broken.drawn]
    calls = [f"  {each.model_dump_json()}" for each in broken.calls]
    slices = [f"  {broken.calls.index(each) + 1}" for each in broken.slices]
    where = pytest.ExceptionInfo[BaseException].from_exception(broken.error)
    return "\n".join(
        [
            f"The promise `{broken.promise}` doesn't hold: {description}",
            *(["Drawn, the smallest that breaks it:", *drawn] if drawn else []),
            *(["Called, the shortest run that breaks it:", *calls] if calls else []),
            *(
                ["Each slice, by the call it was of, in the order they ran:", *slices]
                if len(calls) > 1
                else []
            ),
            *(
                [
                    f"Shrinking stopped short, the run above the smallest found so far: {broken.halted}"
                ]
                if broken.halted
                else []
            ),
            str(where.getrepr(style="short")),
        ]
    )
