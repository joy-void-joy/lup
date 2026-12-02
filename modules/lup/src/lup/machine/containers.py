"""`Containers`: the machine's part holding podman, which starts and stops every container lup runs, each behind the same walls.

Whatever runs podman can mount anything of the operator's, so it's as powerful as
they are: this part runs on their machine, from the home repository's approved
commit, and only the machine's own parts may call it (`Machine`). Every
container it starts is walled the same way, whatever asked for it (`walls`): the
operator's uid inside, so what it writes is theirs; every capability dropped and
no privileges gained; a limit on processes; `--init`, reaping what exits;
removed when it ends; no image fetched by a short name. A path a container
hides is covered read-only by an empty file or directory of the part's own
(`covering`). What a container that
runs on prints goes to a file of its own, capped in size, where nothing else
writes; one run to its end keeps nothing, its caller reading what it prints.
These are the second lup's room's walls, measured with rootless podman 6.1
(`docs/field-notes.md`, *the engine's command lines*), but for what's printed,
which a room kept nothing of.
"""

import csv
import hashlib
import io
import stat
import sys
from datetime import timedelta
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    Field,
    StringConstraints,
    TypeAdapter,
    model_validator,
)
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_fixed,
)

import lup
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Machine
from lup.core.doors.parts import Data, Finished, Part, Program
from lup.core.running.plan import Name
from lup.core.types import Model


class ContainerError(RefusedError):
    """podman couldn't build, start or stop a container as it was asked: its call is refused, saying why."""


type Pinned = Annotated[str, StringConstraints(pattern=r"@sha256:[0-9a-f]{64}$")]
"""An image named by its digest, so what's fetched under its name can't change:
`docker.io/library/archlinux@sha256:4bf3…`."""


class Image(Model):
    """An image lup builds: a Containerfile's text, from a base image named by its digest, for one project, tagged by its digest, so a changed definition is a new tag."""

    base: Pinned
    """The image it's built from, which its definition names: fetched by its
    digest where it isn't there, so the build itself fetches nothing."""
    definition: str
    """The Containerfile, built with an empty context, so it copies nothing in."""
    project: Name
    """The project it's built for, which its label names."""

    def tag(self) -> str:
        """Return its tag: the digest of its definition and its project.

        >>> pinned = "docker.io/library/archlinux@sha256:" + "4b" * 32
        >>> Image(
        ...     base=pinned,
        ...     definition=f"FROM {pinned}",
        ...     project="harmon",
        ... ).tag().startswith("localhost/lup:")
        True
        """
        digest = hashlib.sha256(self.model_dump_json().encode()).hexdigest()
        return f"localhost/lup:{digest}"


class Bind(Model):
    """A directory or file of the machine's mounted into a container, at its own path unless `target` says, read-only unless it says."""

    source: Path
    target: Path | None = None
    read_only: bool = True

    def destination(self) -> Path:
        """Return where it appears in the container."""
        return self.source if self.target is None else self.target


def imported() -> list[Path]:
    """Return each directory this process imports its code from, outside its environment and the interpreter: a source tree an editable install points at, as a commit's environment the machine runs from does. A container running the machine's own code mounts each beside the environment, or `lup` isn't whole there. Never the working directory, which no container of the machine's must import from."""
    here = Path.cwd()
    prefix = Path(sys.prefix)
    base = Path(sys.base_prefix)
    return [
        path
        for each in sys.path
        if each
        and (path := Path(each)).is_dir()
        and path != here
        and not path.is_relative_to(prefix)
        and not path.is_relative_to(base)
    ]


def passwd_home(value: Path) -> Path:
    """Return `value` where it can be a home in a passwd entry: an absolute path holding no `:`, which ends a field there, and no line break, which ends the entry.

    >>> passwd_home(Path("/home/op"))
    PosixPath('/home/op')
    """
    if not value.is_absolute():
        message = f"a home is an absolute path, not {value}"
        raise ValueError(message)
    if any(each in str(value) for each in [":", "\n"]):
        message = (
            f"a home in a passwd entry holds no `:` and no line break, unlike {value!r}"
        )
        raise ValueError(message)
    return value


class Spec(Model):
    """A container to start: its name, its image, what it runs, what's mounted, its variables, its user's home and its network."""

    name: Name
    """Its name while it runs, one container's at a time."""
    image: Image
    command: list[str]
    workdir: Path
    binds: list[Bind] = []
    hidden: list[Path] = []
    """Paths in the container hidden from it, each inside one of its binds:
    covered read-only, as it starts, by an empty file or an empty directory of
    the machine's own, as what the bind mounts there is then
    (`Containers.covering`)."""
    env: dict[str, str] = {}
    home: Annotated[Path, AfterValidator(passwd_home)] | None = None
    """Its user's home, in the passwd entry podman writes for them as in
    `HOME`, which `env` then names none of: ssh reads `~` from the passwd entry
    alone, never from `HOME` (`docs/field-notes.md`, *ssh through the
    operator's agent*), and podman makes that the working directory unless
    something is mounted at the user's home itself. None for podman's own."""
    network: Literal["host", "private"] = "host"
    """The machine's network, as rooms share it, or one of its own."""
    gpu: bool = False
    output: Path | None = None
    """The file what it prints goes to, capped in size; none to keep nothing,
    as for a container run to its end, whose output its caller reads."""

    @model_validator(mode="after")
    def one_home(self) -> Self:
        """Refuse a spec naming `HOME` among its variables beside a `home`, which `HOME` is taken from."""
        if self.home is not None and "HOME" in self.env:
            message = "a container given a `home` takes `HOME` from it, so its `env` names none"
            raise ValueError(message)
        return self

    def linked(self) -> list[Path]:
        """Return each directory or file it mounts whose path isn't its own: relative, or through a link, which podman would follow to wherever the link points."""
        return [
            each.source for each in self.binds if each.source.resolve() != each.source
        ]


class Run(Model):
    """A container this part started: what was asked, and the command line podman was given."""

    spec: Spec
    command: list[str]


class Walls(Model):
    """The walls every container lup starts stands behind, the same whatever asked for it."""

    pids_limit: int = 16_384
    """How many processes and threads it may hold at once: well above podman's
    default of 2,048, which a gate alone neared, and a limit still, which stops
    a fork bomb taking the machine down."""
    output_size: str = "10mb"
    """The most a container's output file holds, as podman reads a size: kept
    in memory, so a container printing without end fills nothing."""

    def options(self) -> list[str]:
        """Return podman's options for them.

        >>> "--cap-drop=all" in Walls().options()
        True
        """
        return [
            "--rm",
            "--init",
            "--pull=never",
            "--userns=keep-id",
            "--cap-drop=all",
            "--security-opt=no-new-privileges",
            f"--pids-limit={self.pids_limit}",
        ]


def mount_option(fields: list[str]) -> str:
    """Return podman's `--mount` value for these `key=value` fields: one CSV record, so a path holding a comma is quoted rather than split.

    >>> mount_option(["type=bind", "source=/a,b"])
    'type=bind,"source=/a,b"'
    """
    record = io.StringIO()
    csv.writer(record, lineterminator="").writerow(fields)
    return record.getvalue()


def command_of(spec: Spec, walls: Walls, *, detached: bool = True) -> list[str]:
    """Return the arguments that start `spec`'s container behind `walls`: detached, or run to its end, its input given."""
    binds = [
        "--mount="
        + mount_option(
            [
                "type=bind",
                f"source={each.source}",
                f"destination={each.destination()}",
                *(["ro=true"] if each.read_only else []),
            ]
        )
        for each in spec.binds
    ]
    logged = (
        ["--log-driver=none"]
        if spec.output is None
        else [
            "--log-driver=k8s-file",
            f"--log-opt=path={spec.output}",
            f"--log-opt=max-size={walls.output_size}",
        ]
    )
    return [
        "run",
        "--detach" if detached else "--interactive",
        *walls.options(),
        *logged,
        f"--name={spec.name}",
        "--label=lup.machine",
        f"--label=lup.project={spec.image.project}",
        f"--network={spec.network}",
        f"--workdir={spec.workdir}",
        *(["--device=nvidia.com/gpu=all"] if spec.gpu else []),
        *(f"--env={name}={value}" for name, value in spec.env.items()),
        *(
            []
            if spec.home is None
            else [
                f"--passwd-entry=$USERNAME:*:$UID:$GID:$NAME:{spec.home}:/bin/sh",
                f"--env=HOME={spec.home}",
            ]
        ),
        *binds,
        spec.image.tag(),
        *spec.command,
    ]


class Once(Model):
    """A container run to its end: what it runs, and what's given on its input."""

    spec: Spec
    given: str | None = None


class Named(Model):
    """A container, by its name."""

    name: Name


class Clearing(Model):
    """Asking about every container lup started, giving nothing."""


class Listed(Model):
    """A container as `podman ps --format=json` lists it, of which lup reads its names."""

    names: list[str] = Field(alias="Names")


LISTED = TypeAdapter(list[Listed])


class Alive(Model):
    """Each container lup started that's running, by its name."""

    names: list[str] = []


class Built(Model):
    """Whether an image was built, rather than found already there."""

    built: bool


class Containers(Part, machine=True, shared=True):
    """The machine's part holding podman: it builds images, and starts and stops every container lup runs, each behind the same walls."""

    podman: Program = Program(
        name="podman",
        version=">=5",
        probe=["version", "--format={{.Client.Version}}"],
        optional=True,
        why="starts every container lup runs",
        install="https://podman.io/docs/installation",
    )
    walls: Walls = Field(default_factory=Walls)
    empty: Data
    """An empty file and an empty directory of its own, which no container
    mounts but read-only: what covers each path a container hides."""
    attempts: int = 3
    """How many times an image is built before its call is refused: a build
    fetching packages fails at times for the network alone, as Arch's archive
    resetting a connection did."""
    pause: timedelta = timedelta(seconds=10)
    """How long to wait before building an image again."""
    running: list[Run] = []
    """Each container this part started that hasn't stopped, in order."""

    @lup.service
    async def built(self, image: Image, by: Machine) -> Built:
        """Build `image` where its tag isn't there yet, its base fetched by its digest first where it isn't there either, and say whether it was built.

        Raise `ContainerError` where podman can't say, fetch or build.
        """
        del by
        if await self.there(image.tag()):
            return Built(built=False)
        if not await self.there(image.base):
            await lup.saying(f"fetching {image.base}")
            pulled = await self.podman.ran("pull", "--quiet", image.base)
            if pulled.status != 0:
                message = f"podman couldn't fetch {image.base}: {pulled.said()}"
                raise ContainerError(message)
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self.attempts),
            wait=wait_fixed(self.pause.total_seconds()),
            retry=retry_if_exception_type(ContainerError),
            reraise=True,
        ):
            with attempt:
                tried = attempt.retry_state.attempt_number
                again = f", again ({tried} of {self.attempts})" if tried > 1 else ""
                await lup.saying(f"building {image.project}'s image{again}")
                await self.build(image)
        return Built(built=True)

    async def build(self, image: Image) -> None:
        """Build `image` once, each line podman prints said under its step as it goes.

        Raise `ContainerError` where podman fails to.
        """
        made = await self.podman.ran(
            "build",
            "--pull=never",
            "--tag",
            image.tag(),
            "--label",
            f"lup.project={image.project}",
            "--file",
            "-",
            "/var/empty",
            given=image.definition,
            relayed=True,
        )
        if made.status != 0:
            message = f"podman couldn't build {image.tag()}: {made.said()}"
            raise ContainerError(message)

    async def there(self, image: str) -> bool:
        """Say whether the image named `image` is there.

        Raise `ContainerError` where podman can't say.
        """
        exists = await self.podman.ran("image", "exists", image)
        match exists.status:
            case 0:
                return True
            case 1:
                return False
            case status:
                message = (
                    f"podman couldn't say whether {image} is there (status {status})"
                )
                raise ContainerError(message)

    def walled(self, spec: Spec) -> None:
        """Refuse a container mounting a path that isn't its own, which podman would follow wherever a link points.

        Raise `ContainerError` where one does.
        """
        linked = spec.linked()
        if linked:
            named = ", ".join(str(each) for each in linked)
            message = (
                f"{spec.name} would mount {named} through a link or by a relative "
                "path: lup mounts a path only as it is, resolved"
            )
            raise ContainerError(message)

    def covering(self, spec: Spec) -> list[Bind]:
        """Return what hides each of `spec`'s hidden paths, as what its bind mounts there is as the container starts: a file covered read-only by this part's empty file, a directory by its empty directory, so it reads as empty, a write to it fails and it can't be removed or moved; nothing for a path that isn't there, which podman would make on the machine, owned by a subordinate uid.

        Each is looked at on the machine through the deepest of the
        container's binds holding it. Listed after the container's own mounts,
        as podman mounts them in order. Raise `ContainerError` where a path is
        in none of its binds, is a link or something other than a file or a
        directory, or is reached through a link below its bind, which podman
        would follow to place the mount.
        """
        file = self.empty.path / "file"
        directory = self.empty.path / "directory"
        file.touch()
        directory.mkdir(exist_ok=True)

        def covered(path: Path) -> Bind | None:
            holding = [
                each for each in spec.binds if path.is_relative_to(each.destination())
            ]
            if not holding:
                message = (
                    f"{spec.name} would hide {path}, which none of its mounts holds"
                )
                raise ContainerError(message)
            bind = max(holding, key=lambda each: len(each.destination().parts))
            machine = bind.source / path.relative_to(bind.destination())
            if machine.parent.resolve() != machine.parent:
                message = (
                    f"{spec.name} would hide {path}, reached through a link: lup "
                    "hides a path only as it is"
                )
                raise ContainerError(message)
            try:
                seen = machine.lstat()
            except FileNotFoundError:
                return None
            if stat.S_ISDIR(seen.st_mode):
                return Bind(source=directory, target=path)
            if stat.S_ISREG(seen.st_mode):
                return Bind(source=file, target=path)
            message = (
                f"{spec.name} would hide {path}, which is neither a file nor a "
                "directory: podman would follow a link to wherever it points"
            )
            raise ContainerError(message)

        return [bind for each in spec.hidden if (bind := covered(each)) is not None]

    def hiding(self, spec: Spec) -> Spec:
        """Return `spec` walled as every container is (`walled`), each path it hides covered by a mount after its own (`covering`).

        Raise `ContainerError` where it can't be.
        """
        self.walled(spec)
        return spec.model_copy(update={"binds": [*spec.binds, *self.covering(spec)]})

    @lup.service
    async def started(self, spec: Spec, by: Machine) -> Run:
        """Start `spec`'s container, detached, behind the walls every container stands behind, each path it hides covered, and say how.

        Raise `ContainerError` where podman fails to.
        """
        del by
        command = command_of(self.hiding(spec), self.walls)
        await lup.saying(f"starting {spec.name}")
        ran = await self.podman.ran(*command)
        if ran.status != 0:
            message = (
                f"podman couldn't start {spec.name} (status {ran.status}): {ran.said()}"
            )
            raise ContainerError(message)
        run = Run(spec=spec, command=command)
        self.running = [*self.running, run]
        return run

    @lup.service
    async def ran(self, once: Once, by: Machine) -> Finished:
        """Run `once`'s container to its end, behind the same walls, each path it hides covered, what it's given on its input, and say how it ended, as a declaration is planned.

        Raise `ContainerError` where podman itself fails (status 125).
        """
        del by
        command = command_of(self.hiding(once.spec), self.walls, detached=False)
        finished = await self.podman.ran(*command, given=once.given)
        if finished.status == 125:
            message = f"podman couldn't run {once.spec.name}: {finished.said()}"
            raise ContainerError(message)
        return finished

    @lup.service
    async def stopped(self, named: Named, by: Machine) -> None:
        """Stop the container named so, its program asked to end and made to after a while; nothing where none is.

        Raise `ContainerError` where podman fails otherwise.
        """
        del by
        await lup.saying(f"stopping {named.name}")
        ran = await self.podman.ran("stop", "--ignore", "--time=10", named.name)
        if ran.status != 0:
            said = ran.said() or ran.text().strip() or "it said nothing"
            message = f"podman couldn't stop {named.name} (status {ran.status}): {said}"
            raise ContainerError(message)
        self.running = [each for each in self.running if each.spec.name != named.name]

    @lup.service
    async def alive(self, clearing: Clearing, by: Machine) -> Alive:
        """Name each container lup started that's running, as podman lists them: one whose program ended is gone, removed as it ended.

        Raise `ContainerError` where podman can't say.
        """
        del clearing, by
        ran = await self.podman.ran("ps", "--filter=label=lup.machine", "--format=json")
        if ran.status != 0:
            message = f"podman couldn't list the containers lup started: {ran.said()}"
            raise ContainerError(message)
        listed = LISTED.validate_json(ran.output or b"[]")
        return Alive(names=[name for each in listed for name in each.names])

    @lup.service
    async def cleared(self, clearing: Clearing, by: Machine) -> None:
        """Stop every container lup started, as the machine's parts start: those a machine that stopped before left running, which nothing routes calls to any more.

        Raise `ContainerError` where podman fails to.
        """
        del clearing, by
        ran = await self.podman.ran(
            "stop", "--ignore", "--time=10", "--filter=label=lup.machine"
        )
        if ran.status != 0:
            message = f"podman couldn't stop the containers lup started: {ran.said()}"
            raise ContainerError(message)
        self.running = []
