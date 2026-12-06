"""`Rooms`: the machine's part making each session's room, the container its runtime runs in.

A room is the standard machine and the packages the project's modules declare
(`Packages`), built once per definition; the repository it works in, read-write,
its git `config` and `hooks/` read-only, the files that hold its secrets and
each worktree's environment hidden (`hiding.py`); each directory the profile
its session runs on lends, at its own path, read-only unless the profile says,
what holds a secret in it hidden as in the repository (`lending.py`); the
session's own files lup writes, read-only, and its runtime's own directory and
home, on disk; the history its project's rooms share and its account's login,
kept where the second lup keeps them; the newest CLI of every runtime lup holds
sessions on, so a session on one can run the other; the machine's own lup,
read-only, which the room's first program, hooks and tool server run from; and
the room's directory of sockets, the machine's and its holder's (`README.md`
here).
"""

import asyncio
import shlex
import shutil
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal, override

from pydantic import Field

import lup
from lup.core.command_line.filled import Repository
from lup.core.declaration.layout import MachineLayout
from lup.core.declaration.profiles import DirectoryName, Lend
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Machine, Operator
from lup.core.doors.parts import Data, Finished, Part, Program
from lup.core.programs.git.answers import line
from lup.core.programs.git.running import Git, unconfigured
from lup.core.running.caches import Cache
from lup.core.running.packages import Package
from lup.core.running.plan import Name
from lup.core.running.secret_files import SecretFile, standard
from lup.core.running.wire import Start
from lup.core.runtimes.known import known, named
from lup.core.runtimes.runtime import Begin, Bridge, Fetched, Got, Placed, Runtime
from lup.core.types import Model
from lup.machine.approvals import Asking
from lup.machine.carrying import Carrying, Naming
from lup.machine.containers import Bind, Containers, Image, Named, Once, Spec, imported
from lup.machine.projects import Projects
from lup.machine.rooms.caches import (
    CacheEmptied,
    CachesSized,
    RoomsKept,
)
from lup.machine.rooms.environments import environment
from lup.machine.rooms.environments import launcher as placing
from lup.machine.rooms.hiding import Found, Search, hidden
from lup.machine.rooms.layout import InRoom, Kept, digest
from lup.machine.rooms.lending import Loan, apart, loaned
from lup.machine.trees import Commit
from lup.remote.rooms import configured, launcher


class RoomFor(Model):
    """A session's room to start: the project it works on, the session, its runtime and how it begins, its worktree, its guidance and its account."""

    repository: Name
    """The project, as lup names it."""
    common: Path
    """Its common git directory on the machine."""
    session: str
    runtime: str
    begin: Begin
    worktree: Path
    guidance: str
    """What the session is told at its start, at system level."""
    account: str = "default"
    packages: list[Package] = []
    """What the project's modules add to the standard machine."""
    secret_files: list[SecretFile] = Field(default_factory=standard)
    """The files its project keeps secrets in, which the room hides where its
    git objects don't hold their content: lup's own names where none are
    given."""
    caches: list[Cache] = []
    """The caches its project's modules declare, which every room of the
    project shares."""
    declaration: Path = Path("lup_project.py")
    """The project's declaration, relative to its root, which the room's own
    parts are made from, at the worktree."""
    kept: Kept
    """Where what rooms share across sessions is kept: each project's
    history, each account's logins."""
    serving: list[str] = []
    """The parts run in the room, each `module.Part`: none starts nothing."""
    code: Path | None = None
    """The project's tree the room's parts run from, written out on the
    machine and mounted read-only at its own path: the commit the project
    runs, for a session on its project side. None runs them from the
    worktree's own code, as on the dev side."""
    lent: list[Lend] = []
    """The directories the profile its session runs on lends it, each mounted
    at its path, read-only unless it says (`lending.py`)."""
    held: bool = True
    """Whether lup holds it over its input and output; a terminal's otherwise."""


class Unattended(Model):
    """A command a project's room runs to its end with no session in it, as the gate on a commit lup made: where, what, and what of the machine's it reads."""

    repository: Name
    """The project, as lup names it."""
    common: Path
    """Its common git directory on the machine."""
    name: Name
    """What the run is called beside the project: its container's name, and
    its environment's, each of its own."""
    workdir: Path
    """Where it runs: a worktree of the repository, or the directory holding
    them."""
    command: list[str]
    packages: list[Package] = []
    """What the project's modules add to the standard machine, as a session's
    room has them."""
    secret_files: list[SecretFile] = Field(default_factory=standard)
    """The files its project keeps secrets in, hidden as a session's room hides
    them."""
    read: list[Path] = []
    """Files of the machine's it reads, each mounted read-only at its own path,
    where it's there: the repository's own layer of the declaration, which a
    gate's pass is keyed on; never the machine's layer, which no container is
    lent."""
    env: dict[str, str] = {}
    """Its variables beyond a room's own."""


class CachesOf(Model):
    """A project, whose rooms' caches are listed: the one typed in, unless named."""

    repository: Repository


class CacheNamed(Model):
    """One of a project's rooms' caches, by its name, as its module declares it."""

    repository: Repository
    name: DirectoryName


class WorktreeFor(Model):
    """A session's own worktree to make: in which repository, on a new branch of its name, from which branch or commit."""

    repository: Name
    common: Path
    name: Name
    """Its branch's name, and its directory's under the repository's `tree/`."""
    start: Name
    """The branch it starts from, unless it's given a `commit`."""
    commit: Commit | None = None
    """The commit it starts from in place of `start`'s tip: the one a project
    runs, for a session on its project side."""
    packages: list[Package] = []
    """The room's packages, whose image runs git."""


class Worktree(Model):
    """A worktree made: where it is, and its branch."""

    path: Path
    branch: str


type Why = Literal[
    "a secret's name, its content not in git",
    "a secret's name, too large to read",
    "a secret's name, in a repository nested in this one",
    "a secret's name, git unable to say what it holds",
    "lup couldn't look in it",
]
"""Why a room hides a path."""


class Hidden(Model):
    """A file or directory hidden from a session's room as it started, of its repository or of a directory it's lent, reading as empty there, and why."""

    path: Path
    why: Why

    @classmethod
    def found(cls, found: Found) -> list[Hidden]:
        """Return each file and directory `found` hides, a worktree's environment left out, which every room hides."""

        def why(path: Path) -> Why:
            if path in found.large:
                return "a secret's name, too large to read"
            if path in found.nested:
                return "a secret's name, in a repository nested in this one"
            if path in found.unchecked:
                return "a secret's name, git unable to say what it holds"
            return "a secret's name, its content not in git"

        return [
            *(cls(path=each, why=why(each)) for each in found.files),
            *(cls(path=each, why="lup couldn't look in it") for each in found.unlisted),
        ]


class Roomed(Model):
    """A session's room as it started: its container, its directory of sockets on the machine, and what it hides of the repository and of what it's lent."""

    container: str
    sockets: Path
    """Its directory of sockets on the machine, mounted at `/run/lup` in it."""
    hidden: list[Hidden] = []
    """The files with a secret's name and the directories lup couldn't look in
    that it hides, of the repository and of each directory it's lent, each
    worktree's environment left out."""


class Base(Model):
    """The image every room starts from: Arch Linux's, pinned with the day of its archive its packages come from, as a project's containers' is."""

    image: str = (
        "docker.io/library/archlinux:base-20260816.0.574111"
        "@sha256:4bf33b21a715aac0b48ce6e9eaed4782a898eae96f88f5da3635572129c2584a"
    )
    archive: str = "https://archive.archlinux.org/repos/2026/08/15/$repo/os/$arch"
    locale: str = "en_US.UTF-8"

    def definition(self, packages: list[Package]) -> str:
        """Return the Containerfile of a room holding `packages`, each named once, in order."""
        names = list(dict.fromkeys(each.name for each in packages))
        steps = [
            f"echo 'Server = {self.archive}' > /etc/pacman.d/mirrorlist",
            "pacman -Syu --noconfirm --needed -- " + " ".join(names),
            f"echo '{self.locale} UTF-8' >> /etc/locale.gen",
            "locale-gen",
            "rm -rf /var/cache/pacman/pkg/*",
        ]
        return f"FROM {self.image}\nRUN " + " \\\n    && ".join(steps) + "\n"


def mounted(common: Path) -> Path:
    """Return the directory a room of the repository whose common git directory is `common` mounts whole: a clone's root, which holds its `.git`, or a bare repository's own directory; each holds every worktree lup makes, under its git directory's `tree/`.

    >>> mounted(Path("/src/app/.git")), mounted(Path("/src/lup.git"))
    (PosixPath('/src/app'), PosixPath('/src/lup.git'))
    """
    return common.parent if common.name == ".git" else common


def made(base: Path, *names: str) -> Path:
    """Make each directory of `names` below `base` in turn, returning the last: a link a room left in the way removed first, since rooms write below `base`, so nothing made follows a room's link out of it.

    `base` itself is the machine's, which no room mounts.
    """
    base.mkdir(parents=True, exist_ok=True)
    here = base
    for name in names:
        here /= name
        if here.is_symlink():
            here.unlink()
        here.mkdir(exist_ok=True)
    return here


def typed(python: Path, uv: Path, image: Path) -> str:
    """Return the room's `lup`: the lup of the project the working directory is in, run through the room's own `uv`, as `uv run lup` runs it; else the machine's own, its `python` mounted at its own path, as the room's hooks run.

    A command that runs where it's typed (`lup check`) loads the worktree's
    declaration and runs its gate in the worktree's environment, so it needs
    the worktree's lup, not the commit the machine runs. The image's uv
    (`image`) says whether the working directory is in a project, its input
    closed, since a held session's input is its socket.

    >>> print(typed(Path("/srv/lup/bin/python"), Path("/s/bin/uv"), Path("/usr/bin/uv")), end="")
    #!/bin/sh
    if /usr/bin/uv workspace dir </dev/null >/dev/null 2>&1; then
        exec /s/bin/uv run lup "$@"
    fi
    exec /srv/lup/bin/python -I -m lup.core.environment.command_line "$@"
    """
    probe = shlex.join([str(image), "workspace", "dir"])
    project = shlex.join([str(uv), "run", "lup"])
    machine = shlex.join([str(python), "-I", "-m", "lup.core.environment.command_line"])
    return (
        "#!/bin/sh\n"
        f"if {probe} </dev/null >/dev/null 2>&1; then\n"
        f'    exec {project} "$@"\n'
        "fi\n"
        f'exec {machine} "$@"\n'
    )


def replaced(path: Path, text: str) -> None:
    """Write `text` to `path`, in a directory a room writes: a link a room left there removed first, so the write never follows it out."""
    if path.is_symlink():
        path.unlink()
    path.write_text(text)


def own_layer(own: Path, reads: Path) -> list[Bind]:
    """Return the operator's own layer of the repository's declaration at `own`, where they keep one, mounted read-only at `reads`, where the room's `lup` reads it; none where they keep none.

    A room's `lup` reads it under `$HOME/.config`, since a room sets `HOME`
    and no `XDG_CONFIG_HOME`. The gate keys a pass on that layer (`lup.gate.checking.keyed`), and `land`
    looks a pass up on the machine with the operator's own: lent where the
    room reads it, a pass recorded in a room is found as the branch lands. It
    holds the operator's settings for the repository, which the container
    planning the project and the gate on a merge are lent too; the machine's
    layer, which holds `lup.private`'s values, is never lent. Nothing on the
    machine makes its mount point: the room writes its home, where a link it
    left would lead a write astray.
    """
    # podman 6.2.0, seen 2026-12-06: a file mounted at a path under a directory
    # mounted before it, the path not there yet, makes its parents and an empty
    # file there, and refuses a write to it inside.
    return [Bind(source=own, target=reads)] if own.is_file() else []


class Fresh(Model):
    """A runtime's CLI as last fetched: its version, and when its vendor was last asked for the newest."""

    fetched: Fetched
    asked: datetime


class Curled(Model, Got):
    """What fetches a URL for a runtime's channel on the machine: `curl`, through the part's program, its redirects followed, failing on an HTTP error."""

    curl: Program
    within: timedelta = timedelta(minutes=10)
    """The longest one fetch may take, a CLI of hundreds of megabytes among them."""

    @override
    async def got(self, url: str, into: Path) -> None:
        fetched = await self.curl.ran(
            "--fail",
            "--silent",
            "--show-error",
            "--location",
            "--max-time",
            str(int(self.within.total_seconds())),
            "--output",
            str(into),
            url,
        )
        if fetched.status != 0:
            message = f"curl couldn't fetch {url}: {fetched.said()}"
            raise OSError(message)


class Rooms(Part, machine=True, shared=True, calls=[Carrying, Containers, Projects]):
    """The machine's part making each session's room: its image, its CLIs, its files and homes, and the container it runs in."""

    sessions: Data
    """Each session's own, a directory each: lup's files for it, its runtime's
    own directory, and its room's home."""
    clis: Data
    """Each runtime's CLIs as fetched, a directory per version."""
    rooms: Data
    """Each project's rooms' own: uv's cache and each session's environment,
    one directory a project, so an environment's files are links into the
    cache."""
    curl: Program = Program(
        name="curl",
        optional=True,
        why="fetches each runtime's newest CLI from its vendor",
        install="your distribution's `curl` package",
    )
    uv: Program = Program(
        name="uv",
        optional=True,
        why="says where the machine keeps Python, which the room's lup runs on",
        install="https://docs.astral.sh/uv/getting-started/installation/",
    )
    git: Program = Program(
        name="git",
        optional=True,
        why=(
            "reads a project's remotes, and writes the room's git configuration "
            "sending them through lup"
        ),
        install="https://git-scm.com",
    )
    base: Base = Field(default_factory=Base)
    inside: InRoom = Field(default_factory=InRoom)
    fresh: dict[str, Fresh] = {}
    """Each runtime's CLI as last fetched, by the runtime's name."""
    asking: timedelta = timedelta(hours=1)
    """How long a CLI fetched stays the newest before its vendor is asked
    again: CLIs release daily, and a session's start shouldn't wait on the
    network each time."""

    @lup.service
    async def readied(self, room: RoomFor, by: Machine) -> Roomed:
        """Start a session's room, its runtime held over the room's socket or run in a terminal, and say where it is.

        Raise `RefusedError` where its runtime isn't one lup holds, its CLI
        can't be fetched and none was before, or a directory it's lent can't
        be mounted (`lending.py`).
        """
        del by
        runtime = self.runtime(room.runtime)
        loans = [loaned(each, Path.home()) for each in room.lent]
        image = Image(
            base=self.base.image,
            definition=self.base.definition(room.packages),
            project=room.repository,
        )
        await Containers.built(image)
        clis = {each.name: await self.cli(each.name) for each in known()}
        own = self.sessions.path / room.session
        files, home, directory = own / "files", own / "home", own / "runtime"
        for each in [files, home, directory]:
            each.mkdir(parents=True, exist_ok=True)
        placed = Placed(
            worktree=room.worktree, home=home, runtime=directory, session=files
        )
        python = Path(sys.executable)
        bridge = Bridge(
            hook=[str(python), "-I", "-m", "lup.machine.environment.sessions.hook"],
            tools=[str(python), "-I", "-m", "lup.machine.environment.sessions.tools"],
        )
        prepared = runtime.rooming.prepared(
            room.begin, placed, bridge, room.guidance, held=room.held
        )
        for name, text in prepared.files.items():
            (files / name).write_text(text)
        helping = files / "bin"
        helping.mkdir(exist_ok=True)
        helper = helping / "git-remote-lup"
        helper.write_text(launcher(python))
        helper.chmod(0o755)
        rooms = made(self.rooms.path, digest(room.common))
        environments = made(rooms, "environments", room.session)
        uv = helping / "uv"
        uv.write_text(placing(python, environments, self.inside.uv))
        uv.chmod(0o755)
        typing = helping / "lup"
        typing.write_text(typed(python, uv, self.inside.uv))
        typing.chmod(0o755)
        await configured(
            Git.pinned(room.common, through=self.git), files / "gitconfig", self.git
        )
        await self.identified(room.common, files / "gitconfig")
        for name, text in prepared.homed.items():
            replaced(directory / name, text)
        history = room.kept.history(room.common, runtime.name)
        for name in runtime.rooming.kept():
            self.linked(directory / name, history / name)
        container = f"lup-{room.repository}-{room.session}"
        sockets = (await Carrying.directory(Naming(container=container))).path
        interpreters = await self.interpreters()
        found = await hidden(
            Search(secret_files=room.secret_files),
            mounted(room.common),
            Git.pinned(room.common, through=self.git),
        )
        spec = self.spec(
            room,
            container=container,
            rooms=rooms,
            placed=placed,
            env=prepared.env,
            clis=clis,
            sockets=sockets,
            interpreters=interpreters,
            hiding=[*found.files, *found.unlisted, *found.environments],
        )
        code = (
            []
            if room.code is None or not room.serving
            else [
                "--code",
                str(room.code),
                "--environment",
                str(environment(environments, room.code)),
            ]
        )
        serving = (
            []
            if not room.serving
            else [
                "--serving",
                Start(
                    root=room.worktree if room.code is None else room.code,
                    declaration=room.declaration,
                    repository=room.repository,
                    session=room.session,
                    parts=room.serving,
                    listening=self.inside.sockets / "listening.sock",
                    calling=self.inside.calling(),
                    data=made(rooms, "data", room.session),
                    runtime=self.inside.sockets / "runtime",
                ).model_dump_json(),
            ]
        )
        command = [
            str(python),
            "-I",
            "-m",
            "lup.machine.environment.sessions.connected",
            "--sync",
            str(home / "sync.log"),
            *serving,
            *code,
            str(self.inside.holder()),
            "--",
            *prepared.command,
        ]
        login = room.kept.login(room.account, runtime.name, runtime.rooming.login())
        binds = [
            *spec.binds,
            *[
                Bind(source=files / each.name, target=each.at)
                for each in prepared.placed
            ],
            *(
                [Bind(source=login, target=directory / login.name, read_only=False)]
                if login.is_file() and login.stat().st_size > 0
                else []
            ),
            Bind(source=history, read_only=False),
            *([] if room.code is None else [Bind(source=room.code)]),
            *own_layer(
                (await Projects.layered(Asking(project=room.repository))).own,
                MachineLayout(configuration=home / ".config").local(
                    room.repository, room.declaration
                ),
            ),
        ]
        for each in loans:
            apart(each, binds)
        lent = [await self.lent(each, room.secret_files) for each in loans]
        started = spec.model_copy(
            update={
                "command": command if room.held else prepared.command,
                "binds": [*binds, *(bind for each in loans for bind in each.binds())],
                "hidden": [
                    *spec.hidden,
                    *(
                        path
                        for each in lent
                        for path in [*each.files, *each.unlisted, *each.environments]
                    ),
                ],
            }
        )
        await Containers.started(started)
        return Roomed(
            container=container,
            sockets=sockets,
            hidden=[
                *Hidden.found(found),
                *(hid for each in lent for hid in Hidden.found(each)),
            ],
        )

    @lup.service
    async def worktree(self, making: WorktreeFor, by: Machine) -> Worktree:
        """Make a session's own worktree, at `tree/<name>` in the repository's git directory, on a new branch named so, from `start` or `commit`, by git in a container of the room's image run to its end, never by the machine's own git.

        A room writes the repository's git directory, so git run on the
        machine could be led by what a room planted there (a filter, a hook,
        `core.fsmonitor`); in a container, the most it could do is what a
        room can. Raise `RefusedError` where git refuses, a branch or a
        directory of that name being there already among it.
        """
        del by
        image = Image(
            base=self.base.image,
            definition=self.base.definition(making.packages),
            project=making.repository,
        )
        await Containers.built(image)
        start = making.start if making.commit is None else making.commit
        await lup.saying(f"making {making.name}'s worktree, from {start}")
        tree = mounted(making.common)
        path = making.common / "tree" / making.name
        hooks = making.common / "hooks"
        hooks.mkdir(exist_ok=True)
        spec = Spec(
            name=f"lup-{making.repository}-worktree-{making.name}",
            image=image,
            command=[
                "git",
                f"--git-dir={making.common}",
                "-c",
                "core.hooksPath=/dev/null",
                "-c",
                "core.fsmonitor=false",
                "worktree",
                "add",
                "-b",
                making.name,
                str(path),
                f"refs/heads/{making.start}"
                if making.commit is None
                else making.commit,
            ],
            workdir=tree,
            binds=[
                Bind(source=tree, read_only=False),
                Bind(source=making.common / "config"),
                Bind(source=hooks),
            ],
            env={
                "HOME": "/var/empty",
                "GIT_CONFIG_GLOBAL": "/dev/null",
                "GIT_CONFIG_NOSYSTEM": "1",
            },
        )
        made = await Containers.ran(Once(spec=spec))
        if made.status != 0:
            message = f"git couldn't make {making.name}'s worktree: {made.said()}"
            raise RefusedError(message)
        return Worktree(path=path, branch=making.name)

    @lup.service
    async def unattended(self, alone: Unattended, by: Machine) -> Finished:
        """Run a command to its end in a room of a project with no session in it, and say how it ended: the room's image, the repository read-write as a session's room has it, its git `config` and `hooks/` read-only, the files holding its secrets and each worktree's environment hidden, uv's cache and an environment of the run's own, removed as it ends, and the machine's Python.

        No runtime, no socket to the machine, nothing of a session's: what runs
        reaches nothing of lup's, as a gate on a commit lup made needs nothing
        of it. Raise `RefusedError` where podman itself fails.
        """
        del by
        image = Image(
            base=self.base.image,
            definition=self.base.definition(alone.packages),
            project=alone.repository,
        )
        await Containers.built(image)
        tree = mounted(alone.common)
        hooks = alone.common / "hooks"
        hooks.mkdir(exist_ok=True)
        rooms = made(self.rooms.path, digest(alone.common))
        cache = made(rooms, "cache")
        own = made(rooms, "alone", alone.name)
        home, environment = made(own, "home"), own / "environment"
        interpreters = await self.interpreters()
        found = await hidden(
            Search(secret_files=alone.secret_files),
            tree,
            Git.pinned(alone.common, through=self.git),
        )
        spec = Spec(
            name=f"lup-{alone.repository}-{alone.name}",
            image=image,
            command=alone.command,
            workdir=alone.workdir,
            binds=[
                Bind(source=tree, read_only=False),
                *(
                    [Bind(source=alone.common, read_only=False)]
                    if alone.common != tree
                    else []
                ),
                Bind(source=alone.common / "config"),
                Bind(source=hooks),
                Bind(source=rooms, read_only=False),
                Bind(source=interpreters.resolve(), target=interpreters),
                *[Bind(source=each) for each in alone.read if each.is_file()],
            ],
            hidden=[*found.files, *found.unlisted, *found.environments],
            env={
                "HOME": str(home),
                "PATH": "/usr/local/bin:/usr/bin:/bin",
                "LANG": self.base.locale,
                "GIT_CONFIG_GLOBAL": "/dev/null",
                "GIT_CONFIG_NOSYSTEM": "1",
                "UV_CACHE_DIR": str(cache),
                "UV_PROJECT_ENVIRONMENT": str(environment),
                "UV_PYTHON_DOWNLOADS": "never",
                "UV_PYTHON_INSTALL_DIR": str(interpreters),
                **alone.env,
            },
        )
        try:
            return await Containers.ran(Once(spec=spec))
        finally:
            shutil.rmtree(own, ignore_errors=True)

    @lup.service
    async def closed(self, named: Named, by: Machine) -> None:
        """Stop a session's room: its runtime made to end, where it hasn't."""
        del by
        await Containers.stopped(named)

    @lup.command
    async def caches(self, of: CachesOf, by: Operator) -> CachesSized:
        """List what a project's rooms keep, and what each holds.

        uv's cache and the sessions' environments, then each cache its modules
        declare, each with what it takes on disk, read without following a
        link a room left. `lup machine empty-cache` empties one.
        """
        del by
        kept = await self.kept(of.repository)
        return await asyncio.to_thread(kept.sized, of.repository)

    @lup.service
    async def emptied(self, named: CacheNamed, by: Machine) -> CacheEmptied:
        """Empty one of a project's rooms' caches, never following a link a room left.

        Raise `RefusedError` where its rooms keep no cache so named, or a room
        left something other than a directory in its place.
        """
        del by
        kept = await self.kept(named.repository)
        size = await asyncio.to_thread(kept.size, "caches", named.name)
        try:
            await asyncio.to_thread(kept.emptied, named.name)
        except FileNotFoundError as missing:
            message = f"{named.repository}'s rooms keep no cache `{named.name}`"
            raise RefusedError(message, about=[named.name]) from missing
        except OSError as wrong:
            message = (
                f"{named.repository}'s cache `{named.name}` isn't a directory, "
                f"which lup empties: {wrong}"
            )
            raise RefusedError(message, about=[named.name]) from wrong
        return CacheEmptied(
            repository=named.repository,
            name=named.name,
            megabytes=size / 1_000_000,
        )

    async def kept(self, repository: str) -> RoomsKept:
        """Return the directory the rooms of the project registered as `repository` keep what they share in.

        Raise `RefusedError` where no project is registered so.
        """
        opening = await Projects.registered(Asking(project=repository))
        return RoomsKept(directory=self.rooms.path / digest(opening.common))

    async def identified(self, common: Path, file: Path) -> None:
        """Add to a room's git configuration `file` who commits: `user.name` and `user.email` as the operator's own git reads them in the repository whose common git directory is `common`, its `config` first, then theirs, `includeIf` among it; each left out where neither sets it.

        A room reads none of the operator's configuration, and git refuses a
        commit naming nobody. git is pointed at the common git directory alone
        (`GIT_DIR` and `GIT_COMMON_DIR`), so it reads no `commondir` a room
        planted, and runs with every run's hardening (`Git.options`): it only
        reads configuration, and runs nothing a room's files name.
        """
        git = Git(through=self.git)
        pinned = {"GIT_DIR": str(common), "GIT_COMMON_DIR": str(common)}
        for key in ["user.name", "user.email"]:
            found = await git.ran("config", "get", key, env=pinned, cwd=common)
            value = line(found)
            if found.status == 0 and value:
                await git.done(
                    "config", "--file", str(file), key, value, env=unconfigured()
                )

    def runtime(self, name: str) -> Runtime:
        """Return the runtime lup names `name`.

        Raise `RefusedError` where it holds none so named.
        """
        try:
            return named(name)
        except ValueError as unknown:
            raise RefusedError(str(unknown)) from unknown

    async def cli(self, runtime: str) -> Fetched:
        """Return runtime `runtime`'s newest CLI, fetched where its vendor has a newer one than the one fetched last, asking it at most every `asking`.

        Raise `RefusedError` where it can't be fetched and none was before.
        """
        now = datetime.now(UTC)
        fresh = self.fresh.get(runtime)
        if fresh is not None and now - fresh.asked < self.asking:
            return fresh.fetched
        channel = named(runtime).channel
        got = Curled(curl=self.curl)
        try:
            scratch = self.clis.path / runtime / "asked"
            scratch.mkdir(parents=True, exist_ok=True)
            version = await channel.latest(got, scratch)
            into = self.clis.path / runtime / version
            record = into / "fetched.json"
            if record.is_file():
                fetched = Fetched.model_validate_json(record.read_text())
            else:
                await lup.saying(f"fetching {runtime}'s command line, {version}")
                fetched = await channel.fetched(version, into / "cli", got)
            record.write_text(fetched.model_dump_json())
        except (OSError, ValueError) as failed:
            if fresh is not None:
                return fresh.fetched
            message = f"{runtime}'s newest CLI can't be fetched, and none was before: {failed}"
            raise RefusedError(message) from failed
        self.fresh = {**self.fresh, runtime: Fresh(fetched=fetched, asked=now)}
        return fetched

    def linked(self, place: Path, history: Path) -> None:
        """Make `place`, in a runtime's own directory, a link to `history`, in the history its project's rooms share: made where it isn't, a directory where its name has no suffix, a file otherwise.

        Both are in directories rooms write, so a link a room left in either's
        place is removed first, and nothing made follows it out.
        """
        history.parent.mkdir(parents=True, exist_ok=True)
        if history.is_symlink():
            history.unlink()
        if not history.exists():
            if history.suffix:
                history.touch()
            else:
                history.mkdir()
        if place.is_symlink() and place.readlink() == history:
            return
        if place.is_symlink():
            place.unlink()
        if place.exists():
            return
        place.symlink_to(history)

    def spec(
        self,
        room: RoomFor,
        *,
        container: str,
        rooms: Path,
        placed: Placed,
        env: dict[str, str],
        clis: dict[str, Fetched],
        sockets: Path,
        interpreters: Path,
        hiding: list[Path],
    ) -> Spec:
        """Return a session's room, its runtime's command to come: the repository read-write, its git `config` and `hooks/` read-only, its project's rooms' own directory `rooms` read-write, lup's own files, homes and CLIs, its variables.

        The machine's own lup is mounted whole, read-only at its own paths:
        its environment, and every directory it imports its code from beside
        it (`imported`), the source tree a commit's environment points at as
        an editable install among them. Without that tree, the room's first
        program, its hooks and its tool server can't import `lup`, and the
        room ends as it starts. A clone's `.git` is a mount of its own inside
        the clone's root, as a bare repository's directory is the root of its
        mount: no room renames or replaces a mount, so none plants a git
        directory of its own, its `config` among it, where the machine's git
        reads the repository's.
        """
        tree = mounted(room.common)
        hooks = room.common / "hooks"
        hooks.mkdir(exist_ok=True)
        cache = made(rooms, "cache")
        caches = {each.name: made(rooms, "caches", each.name) for each in room.caches}
        lup_environment = Path(sys.prefix)
        binds = [
            Bind(source=tree, read_only=False),
            *(
                [Bind(source=room.common, read_only=False)]
                if room.common != tree
                else []
            ),
            Bind(source=room.common / "config"),
            Bind(source=hooks),
            Bind(source=rooms, read_only=False),
            Bind(source=lup_environment.resolve(), target=lup_environment),
            *[Bind(source=each.resolve(), target=each) for each in imported()],
            Bind(source=interpreters.resolve(), target=interpreters),
            Bind(source=placed.session),
            Bind(source=placed.runtime, read_only=False),
            Bind(source=placed.home, read_only=False),
            Bind(source=sockets, target=self.inside.sockets, read_only=False),
            *[
                Bind(source=each.directory, target=self.inside.cli(name))
                for name, each in clis.items()
            ],
        ]
        path = ":".join(
            [
                *[
                    str(self.inside.cli(name) / each.program.parent)
                    for name, each in clis.items()
                ],
                str(placed.session / "bin"),
                *[
                    str(caches[each.name] / each.programs)
                    for each in room.caches
                    if each.programs is not None
                ],
                "/usr/local/bin",
                "/usr/bin",
                "/bin",
            ]
        )
        own = {
            "HOME": str(placed.home),
            "PATH": path,
            "LANG": self.base.locale,
            "LUP_CALLING": str(self.inside.calling()),
            "GIT_CONFIG_GLOBAL": str(placed.session / "gitconfig"),
            "LUP_SESSION": room.session,
            "UV_CACHE_DIR": str(cache),
            "UV_PYTHON_DOWNLOADS": "never",
            "UV_PYTHON_INSTALL_DIR": str(interpreters),
            **env,
        }
        told = {
            each.variable: str(caches[each.name])
            for each in room.caches
            if each.variable is not None
        }
        taken = [
            f"`{each.name}` names `{each.variable}`"
            for each in room.caches
            if each.variable in own
        ]
        if taken:
            message = (
                f"the cache {'; '.join(taken)}, which the room sets itself: a "
                "cache is told in a variable of its own"
            )
            raise RefusedError(message)
        return Spec(
            name=container,
            image=Image(
                base=self.base.image,
                definition=self.base.definition(room.packages),
                project=room.repository,
            ),
            command=[],
            workdir=room.worktree,
            binds=binds,
            hidden=hiding,
            env={**told, **own},
        )

    async def lent(self, loan: Loan, secret_files: list[SecretFile]) -> Found:
        """Return what a room hides of a directory it's lent, as it hides what's in its repository (`hiding.py`): its files named as `secret_files` name them, checked against its own store where it's a repository, every one hidden where it isn't."""
        store = (
            None if loan.common is None else Git.pinned(loan.common, through=self.git)
        )
        return await hidden(Search(secret_files=secret_files), loan.path, store)

    async def interpreters(self) -> Path:
        """Return where the machine's uv keeps its Python interpreters, which the machine's lup and every room's environment run on, mounted read-only at their own path.

        Raise `RefusedError` where uv can't say.
        """
        found = await self.uv.ran("python", "dir")
        if found.status != 0:
            message = f"uv can't say where it keeps Python: {found.said()}"
            raise RefusedError(message)
        return Path(found.text().strip())
