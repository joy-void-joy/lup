"""The loader: what the installed `lup` runs to bring the machine's parts up, the one thing of lup's that isn't a module.

`lup` calls through the machine's socket, and where nothing answers there it
starts the machine, detached, so it outlives the command (`Loader.ensured`). The
machine's parts run from the home repository the machine's layer names
(`Core.home`), at the commit the operator approved; with none named, from the
installed `lup` itself, installing being the approval. Where the home
repository's running branch moved since the commit approved, the operator is
asked at the terminal, as adlib asked: a summary of what changed first, read
from each object's own bytes, then whether to show the whole diff, then whether
to approve, each no by default. Declined, the commit approved before runs.

To ask, the loader starts `Trees` and `Approvals` in its own process, from the
installed `lup`'s code, never the home repository's, which is what's asked
about. The commit approved is written out from git's objects, its environment
synced, and the machine started from it; where its socket doesn't answer in
time, it's stopped, and the last commit that came up starts again, saying why
(`lup/machine/README.md`, *The loader*).
"""

import asyncio
import io
import operator
import os
import signal
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import platformdirs
import typer
from pydantic import AwareDatetime
from tenacity import (
    AsyncRetrying,
    RetryCallState,
    retry_if_result,
    stop_after_delay,
    wait_fixed,
)

import lup.machine.installed
from lup.core.command_line.printing import Saying
from lup.core.declaration.grammar import applied, set_fields
from lup.core.declaration.layout import MachineLayout, Pyproject, RepositoryLayout
from lup.core.declaration.project import Project
from lup.core.doors.door import Accepted, RefusedError
from lup.core.doors.parties import Machine, Operator
from lup.core.environment.declaration import load, resolve
from lup.core.environment.running.calling import Calling
from lup.core.environment.running.moving import Moving
from lup.core.environment.running.programs import Local
from lup.core.errors import LupError
from lup.core.module import Core
from lup.core.programs import awaited, detached
from lup.core.programs.git import Git
from lup.core.running.wire import Answered, CommandCalled, Declined, Host, ServiceCalled
from lup.core.types import Model, MutableModel
from lup.machine.approvals import Approved, Question
from lup.machine.carrying import Carrying
from lup.machine.module import Hosting
from lup.machine.projects import Opening, Registration
from lup.machine.trees import Diffed, Exported
lazy from lup.core.environment.doors import Running, Serves
lazy from lup.core.programs import Apart


class LoaderError(LupError):
    """The machine's parts can't be brought up: nothing of the home repository is approved, or neither the commit approved nor the last that came up answers."""


class Places(Model):
    """Where the machine keeps what it keeps, in the platform's own places: its parts' data, the environments of the commits it runs, and what lasts while it runs."""

    state: Path
    """Its parts' data and what the loader keeps: `$XDG_STATE_HOME/lup`."""
    data: Path
    """Each machine commit's Python environment: `$XDG_DATA_HOME/lup`."""
    runtime: Path
    """Its sockets, and what it hands over to be read once:
    `$XDG_RUNTIME_DIR/lup`, a short path, in memory."""

    @classmethod
    def found(cls) -> Places:
        """Return the places on this machine, as `platformdirs` says them."""
        return cls(
            state=platformdirs.user_state_path("lup"),
            data=platformdirs.user_data_path("lup"),
            runtime=platformdirs.user_runtime_path("lup"),
        )

    def socket(self) -> Path:
        """Return the operator's socket, which `Carrying` makes in its directory of sockets, under the directory the machine's runtime place gives it, named as a plan names a part, so renaming its module moves both.

        >>> Places(state=Path("/s"), data=Path("/d"), runtime=Path("/r")).socket()
        PosixPath('/r/machine.Carrying/sockets/operator/calling.sock')
        """
        carrying = Serves(module=Hosting(), part=Carrying).named()
        return self.runtime / carrying / "sockets" / "operator" / "calling.sock"

    def log(self) -> Path:
        """Return where the machine's output goes, appended."""
        return self.state / "machine.log"

    def record(self) -> Path:
        """Return where the loader keeps what came up last."""
        return self.state / "machine.json"


class Came(Model):
    """A machine that came up: the commit of the home repository it runs, none for the installed `lup`, its process, and when it came up."""

    commit: str | None = None
    pid: int
    since: AwareDatetime | None = None
    """When it came up; none in what a loader before this kept."""

    def at(self) -> str:
        """Say what it runs: its commit, or the installed `lup`.

        >>> Came(pid=1).at(), Came(commit="0810411", pid=1).at()
        ('the installed lup', '0810411')
        """
        return "the installed lup" if self.commit is None else self.commit


class Tailing(MutableModel):
    """The machine's log, read as it grows while it starts: where reading has reached, and when it last said something on the loop's clock."""

    path: Path
    at: int = 0
    heard: float = 0.0

    def relayed(self, saying: Saying, now: float) -> None:
        """Say each whole line written to the log since, under the step under way, and note when, at `now`."""
        if not self.path.is_file():
            return
        with self.path.open("rb") as log:
            log.seek(self.at)
            lines = io.BytesIO(log.read()).readlines()
        whole = [each for each in lines if each.endswith(b"\n")]
        for each in whole:
            saying.relayed(each.removesuffix(b"\n").decode(errors="replace"))
        self.at += sum(len(each) for each in whole)
        if whole:
            self.heard = now


class Hosted(Model):
    """A machine to start: the commit of the home repository it runs, none for the installed `lup`, and how it's hosted."""

    commit: str | None = None
    host: Host


class Repository(Model):
    """A repository, as the loader reads it: its name, its common git directory, and its running branch's tip."""

    name: str
    common: Path
    tip: str

    @classmethod
    async def at(cls, common: Path) -> Repository:
        """Read the repository whose common git directory is `common`, git pinned there: its name, after its main worktree, and its running branch's tip.

        Never through a worktree, whose `.git` file and `commondir` a room
        writes, and would aim at a git directory of its own, its `config`
        among it. Raise `LoaderError` where `common` isn't a git directory, a
        worktree among what isn't, or `lup.core.programs.git.GitError` where it has
        no `dev`.
        """
        held = (
            (common / "HEAD").is_file()
            and (common / "objects").is_dir()
            and (common / "refs").is_dir()
        )
        if not held:
            message = (
                f"{common} isn't a git directory: lup reads a repository at its own, "
                "a clone's `.git` or a bare repository's directory, never through a "
                "worktree"
            )
            raise LoaderError(message)
        store = Git.pinned(common)
        main = common if await store.bare() else common.parent
        # lup: defer(issue=10, why="the running commit computed from `dev` and the branches the operator picked to run, rather than `dev`'s tip")
        tip = await store.branch("dev")
        return cls(name=main.name, common=common, tip=tip)


async def answering(socket: Path) -> bool:
    """Say whether the machine answers on `socket`."""
    try:
        await Calling(socket=socket).offered()
    except RefusedError:
        return False
    return True


def home_of(machine: MachineLayout) -> Path | None:
    """Return the home repository the machine's layer names, `Core.home`; none where it names none, or there's no layer."""
    if not machine.layer.is_file():
        return None
    layer = load(machine.layer)
    resolved = resolve(applied(layer, Project(), set_fields(layer)))
    core = next((each for each in resolved.modules if isinstance(each, Core)), None)
    return None if core is None else core.home


def asked(question: Question, diff: Diffed | None) -> bool:
    """Ask the operator at the terminal whether to approve the commit `question` is about: a summary first, what a part holding something runs and the dependencies called out, the whole diff where they ask for it; no by default."""
    before = question.before or "nothing yet"
    typer.echo(
        f"lup's machine runs {question.project} at the commit you approved: {before}."
    )
    typer.echo(
        f"Its running branch is at {question.tip}, "
        f"{len(question.changes)} files changed since."
    )
    if question.holding:
        typer.echo("Changed where a part holding something runs:")
        typer.echo("".join(f"  {each.how} {each.path}\n" for each in question.holding))
    if question.dependencies:
        typer.echo("Every part's dependencies changed.")
    typer.echo("".join(f"  {each.how} {each.path}\n" for each in question.changes))
    if diff is not None and typer.confirm("Show the whole diff?", default=False):
        typer.echo(diff.text)
    return typer.confirm(f"Approve {question.tip} to run?", default=False)


class Loader(Model):
    """What brings the machine's parts up: where it keeps what it keeps, how long a machine may take to answer, and whether the operator is there to ask."""

    places: Places
    machine: MachineLayout
    within: timedelta = timedelta(minutes=1)
    """How long a machine started may take to answer on its socket, past
    which it's stopped and the last that came up starts again."""
    interactive: bool = True
    """Whether the operator can be asked at this terminal; where not, the
    commit approved last runs, and none approved refuses."""
    stopping: timedelta = timedelta(minutes=2)
    """How long a machine asked to stop may take to end, its parts stopping
    every container it runs, before lup says it hasn't."""
    saying: Saying = Saying()
    """Where it says what it's doing as it works: nowhere, unless given."""

    async def running(self) -> Came | None:
        """Return the machine running, as it came up; none where nothing answers on the machine's socket."""
        if not await answering(self.places.socket()):
            return None
        return self.last() or Came(pid=0)

    async def ensured(self) -> Path:
        """Return the machine's socket, the machine started first where nothing answers there.

        What parts kept under a module's older name is moved to the name this
        `lup` reads it by for as long as it reads what's approved, and renamed
        back before anything starts: the commit that starts may read the older
        names, and moves it with its own as it starts, where it reads the newer.

        Raise `LoaderError` where nothing of the home repository is approved,
        or neither the commit approved nor the last that came up answers.
        """
        socket = self.places.socket()
        if await answering(socket):
            return socket
        moving = Moving(state=self.places.state)
        moving.moved()
        try:
            home = home_of(self.machine)
            hosted = self.installed() if home is None else await self.approved(home)
        finally:
            moving.undone()
        return await self.started(hosted)

    def installed(self) -> Hosted:
        """Return the installed `lup`'s own machine parts, hosted from the declaration it ships."""
        declaration = Path(lup.machine.installed.__file__)
        return Hosted(
            host=Host(
                root=declaration.parent,
                declaration=Path(declaration.name),
                repository="lup",
                state=self.places.state,
                runtime=self.places.runtime,
            )
        )

    async def approved(self, home: Path) -> Hosted:
        """Return the commit of `home` approved to run, asking the operator where its running branch moved since, hosted from that commit written out.

        Raise `LoaderError` where nothing of it is approved.
        """
        repository = await Repository.at(home)
        running = await self.asking()
        try:
            commit = await self.answered(running, repository)
            exported = await running.serve(
                "exported",
                {
                    "repository": repository.name,
                    "common": str(repository.common),
                    "commit": commit,
                },
                Machine(),
            )
        finally:
            await running.stopped()
        if not isinstance(exported, Accepted):
            raise LoaderError(exported.rejection.reason)
        root = Exported.model_validate(exported.output).path
        declaration = Pyproject.read(root / "pyproject.toml").tool.lup.declaration
        return Hosted(
            commit=commit,
            host=Host(
                root=root,
                declaration=Path(declaration),
                repository=repository.name,
                state=self.places.state,
                runtime=self.places.runtime,
            ),
        )

    async def reviewed(self, socket: Path, layout: RepositoryLayout) -> str | None:
        """Ask the operator, where the project whose worktree `lup` runs in moved since the commit they approved, whether to approve its tip, and open it again at that commit where they do: the question at start, for a project as for the home repository; say what happened, none where nothing needed asking.

        A project registered is read at the git directory registered for it
        (`registered`), and where the worktree's git leads elsewhere, as a
        `.git` file or a `commondir` a room rewrote would lead it, nothing is
        asked, and that's said. One that isn't registered yet is read where the
        worktree's git leads, as `lup init` registers one, and opening it
        registers it. Asks nothing where `lup` can't ask here, or the worktree
        holds no declaration: its project isn't one lup runs. Nor where the
        machine running keeps what its parts keep under names they had before
        (`unmoved`): asking would read what's approved where nothing is yet,
        and start keeping it there.
        """
        if not self.interactive or not layout.declaration.is_file():
            return None
        if Moving(state=self.places.state).unmoved():
            return (
                "the machine running keeps its data under the names its parts had "
                "before: stop it, and the next `lup` moves that and starts it again"
            )
        try:
            common = await self.registered(socket, layout)
        except LoaderError as unread:
            return str(unread)
        repository = await Repository.at(common)
        running = await self.asking()
        try:
            approval = await running.serve(
                "approval", {"project": repository.name}, Machine()
            )
            before = (
                Approved.model_validate(approval.output).commit
                if isinstance(approval, Accepted)
                else None
            )
            if before == repository.tip:
                return None
            try:
                commit = await self.answered(running, repository)
            except LoaderError as unapproved:
                return str(unapproved)
        finally:
            await running.stopped()
        if commit == before:
            return f"{repository.name} runs {commit}, as you approved before"
        opening = Opening(
            repository=repository.name,
            common=repository.common,
            declaration=layout.declaration.relative_to(layout.root),
        )
        reply = await Calling(socket=socket).answered(
            CommandCalled(
                module="machine",
                command="open",
                given=opening.model_dump(mode="json"),
            )
        )
        match reply:
            case Answered(output=str() as said):
                return said
            case Answered():
                return f"{repository.name} opened at {commit}"
            case Declined(rejection=rejection):
                return f"{repository.name} is approved at {commit}, and didn't open: {rejection.reason}"

    async def registered(self, socket: Path, layout: RepositoryLayout) -> Path:
        """Return the common git directory of the project whose worktree is `layout`: the one the machine registered under its name, else the one its git leads to, where nothing is registered under it.

        Raise `LoaderError` where the worktree's git leads elsewhere than the
        directory registered, or the machine can't say.
        """
        worktree = await Git.located(layout.root)
        if worktree is None:
            message = (
                f"{layout.root} is in no git worktree, so lup has no repository to read"
            )
            raise LoaderError(message)
        name = worktree.main.name
        reply = await Calling(socket=socket).answered(
            ServiceCalled(service="registration", given={"project": name})
        )
        match reply:
            case Answered(output=output):
                registration = Registration.model_validate(output)
            case Declined(rejection=rejection):
                raise LoaderError(rejection.reason)
        if registration.opening is None:
            return worktree.common
        if registration.opening.common != worktree.common:
            message = (
                f"{layout.root}'s git leads to {worktree.common}, but {name} is "
                f"registered at {registration.opening.common}, so lup asks nothing "
                "of it: a room may have rewritten a `.git` file or a `commondir` "
                "there, so look before you run anything in it"
            )
            raise LoaderError(message)
        return registration.opening.common

    async def answered(self, running: Running, repository: Repository) -> str:
        """Return the commit of `repository` approved to run: the one approved last, or its tip where the operator, asked here, approves it.

        Raise `LoaderError` where none is approved.
        """
        approval = await running.serve(
            "approval", {"project": repository.name}, Machine()
        )
        if not isinstance(approval, Accepted):
            raise LoaderError(approval.rejection.reason)
        commit = Approved.model_validate(approval.output).commit
        if commit != repository.tip and self.interactive:
            question = await running.serve(
                "question",
                {
                    "project": repository.name,
                    "common": str(repository.common),
                    "tip": repository.tip,
                },
                Machine(),
            )
            diffed = await running.serve(
                "diffed",
                {
                    "repository": repository.name,
                    "common": str(repository.common),
                    "before": commit,
                    "after": repository.tip,
                },
                Machine(),
            )
            if not isinstance(question, Accepted):
                raise LoaderError(question.rejection.reason)
            diff = (
                Diffed.model_validate(diffed.output)
                if isinstance(diffed, Accepted)
                else None
            )
            self.saying.finished()
            if asked(Question.model_validate(question.output), diff):
                await running.run(
                    "machine",
                    "approve",
                    {"repository": repository.name, "commit": repository.tip},
                    Operator(),
                )
                commit = repository.tip
        if commit is None:
            message = (
                f"nothing of {repository.name} is approved to run: approve a commit "
                "of it at a terminal, where `lup` asks"
            )
            raise LoaderError(message)
        return commit

    async def asking(self) -> Running:
        """Start `Trees` and `Approvals` in this process, from the installed `lup`'s code, over the machine's own data, to ask with."""
        resolved = resolve(load(Path(lup.machine.installed.__file__)))
        return await resolved.doors.started(
            "lup",
            {},
            only=[f"{Hosting.name}.Trees", f"{Hosting.name}.Approvals"],
            data=self.places.state / "data",
            runtime=self.places.runtime,
            runs=Local(),
            machine=True,
        )

    async def started(self, hosted: Hosted) -> Path:
        """Start the machine `hosted` says, detached, and return its socket once it answers; where it doesn't within `within`, stop it and start the last that came up again, what the failed start moved renamed back first (`Moving.undone`).

        Raise `LoaderError` where neither answers.
        """
        came = Came(commit=hosted.commit, pid=0)
        self.saying.step(f"starting the machine at {came.at()}")
        log = self.places.log()
        tailing = Tailing(path=log, at=log.stat().st_size if log.is_file() else 0)
        apart = await self.spawned(hosted)
        socket = self.places.socket()
        moving = Moving(state=self.places.state)
        if await self.up(socket, tailing):
            came = came.model_copy(
                update={"pid": apart.process.pid, "since": datetime.now(UTC)}
            )
            self.places.record().write_bytes(came.model_dump_json().encode())
            moving.settled()
            return socket
        apart.end(timedelta(seconds=10))
        before = self.last()
        if before is None or before.commit == hosted.commit:
            message = (
                f"lup's machine didn't answer within {self.within}: what it said "
                f"is in {self.places.log()}"
            )
            raise LoaderError(message)
        back = moving.undone()
        undone = f"; what it moved is back under {', '.join(back)}" if back else ""
        self.saying.step(
            f"the machine at {came.at()} said nothing for {self.within}, so the "
            f"one at {before.at()} runs again{undone}; what it said is in "
            f"{self.places.log()}"
        )
        if before.commit is None:
            return await self.started(self.installed())
        again = hosted.host.model_copy(
            update={"root": hosted.host.root.with_name(before.commit)}
        )
        return await self.started(Hosted(commit=before.commit, host=again))

    def last(self) -> Came | None:
        """Return what came up last; none where nothing has."""
        record = self.places.record()
        if not record.is_file():
            return None
        return Came.model_validate_json(record.read_bytes())

    async def spawned(self, hosted: Hosted) -> Apart:
        """Start the program hosting the machine, detached: the installed `lup`'s own where `hosted` names no commit, else the commit's, in an environment of its own, synced first."""
        asked_for = f"LUP_ASKED={hosted.host.model_dump_json()}"
        if hosted.commit is None:
            return detached(
                "env",
                asked_for,
                sys.executable,
                "-I",
                "-m",
                "lup.core.environment.running",
                log=self.places.log(),
            )
        environment = self.places.data / "environments" / hosted.commit
        project = str(hosted.host.root)
        uses = f"UV_PROJECT_ENVIRONMENT={environment}"
        self.saying.step("syncing its environment")
        await awaited("env", uses, "uv", "sync", "--frozen", "--project", project)
        return detached(
            "env",
            uses,
            asked_for,
            "uv",
            "run",
            "--frozen",
            "--no-sync",
            "--project",
            project,
            "python",
            "-I",
            "-m",
            "lup.core.environment.running",
            log=self.places.log(),
        )

    async def up(self, socket: Path, tailing: Tailing) -> bool:
        """Wait for the machine to answer on `socket`, asking every half second, each line its log gains relayed under the start's step, and say whether it did; it gives up once the log has said nothing for `within`.

        A first start builds images and syncs environments, which takes what
        it takes: a machine saying what it's doing is waited on, and one
        silent past `within` isn't.
        """
        loop = asyncio.get_running_loop()
        tailing.heard = loop.time()

        def gave_up(state: RetryCallState) -> bool:
            del state
            return False

        def silent(state: RetryCallState) -> bool:
            del state
            return loop.time() - tailing.heard > self.within.total_seconds()

        async def answered() -> bool:
            tailing.relayed(self.saying, loop.time())
            return await answering(socket)

        waiting = AsyncRetrying(
            stop=silent,
            wait=wait_fixed(0.5),
            retry=retry_if_result(operator.not_),
            retry_error_callback=gave_up,
        )
        return await waiting(answered)

    async def stopped(self) -> Came | None:
        """Stop the machine running, asked to end, and wait until it has, its parts stopping every container it runs; return it, none where none was running.

        Raise `LoaderError` where it's still there past `stopping`.
        """
        came = await self.running()
        if came is None:
            return None
        if came.pid <= 0:
            message = (
                "lup's machine answers, but no process of it is recorded in "
                f"{self.places.record()}, so lup can't say which to stop"
            )
            raise LoaderError(message)
        self.saying.step(f"stopping the machine at {came.at()} (pid {came.pid})")
        try:
            os.kill(came.pid, signal.SIGTERM)
        except ProcessLookupError:
            self.saying.step(f"its process ({came.pid}) had ended already")

        def gone(pid: int) -> bool:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return True
            except PermissionError:
                return False
            return False

        async def ended() -> bool:
            return gone(came.pid) and not await answering(self.places.socket())

        def lasted(state: RetryCallState) -> bool:
            del state
            return False

        waiting = AsyncRetrying(
            stop=stop_after_delay(self.stopping.total_seconds()),
            wait=wait_fixed(0.5),
            retry=retry_if_result(operator.not_),
            retry_error_callback=lasted,
        )
        if not await waiting(ended):
            message = (
                f"lup's machine (pid {came.pid}) is still there after "
                f"{self.stopping}: what it said is in {self.places.log()}"
            )
            raise LoaderError(message)
        return came
