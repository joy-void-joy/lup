"""A module's parts: the classes it lists in its `parts` field, each grouping methods behind lup's doors.

A part is made once where it runs, as its container starts, so it may keep what
it holds between calls: a connection, a cache, a count. What must outlast it,
or be read by others, it keeps in the core's store, through its door
(`lup.store`), or, holding the store's database (a field typed `Database`), on
it directly, in the store's own process.

Where it runs follows from what it holds. A part holding nothing runs in each
session's own room, from the worktree's own code, acting for that session's
agent alone. One that's the project's own (`project=True`), one for the project,
serving the operator and every session, runs in its project's container, from
the commit the operator approved. One holding a secret (a field typed `Secret`),
what the operator's machine lends it (the project's `GitDirectory`, their
`SshAgent`, their `GitHubLogin`), the operator's machine itself (`machine=True`)
or anything else only approved code may hold (`approved=True`) runs in a
container of its own, from a commit the operator approved, with what it holds
alone, or on the machine. Every part holding the store's database runs in one,
the store's, one for the machine, sharing the database there.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import ClassVar, Unpack, override
lazy from datetime import timedelta

from packaging.specifiers import SpecifierSet
from packaging.version import InvalidVersion, Version
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from lup.core.declaration.errors import ProjectError
from lup.core.declaration.grammar import Named, Selection
from lup.core.doors.door import DoorError, Method, RefusedError, served
from lup.core.types import Model, MutableModel
lazy from lup.core.declaration.module import Module


def variable(command: str, secret: str) -> str:
    """Name the environment variable a secret is read from where it's set: a project's command's name, or its repository's on the machine, then the secret's, in capitals, each `-` a `_`.

    >>> variable("story-reader", "token")
    'STORY_READER_TOKEN'
    """
    # lup: ignore("string-replace", why="an environment variable's name can't hold a `-`, which a command's may: `story-reader`'s token is `STORY_READER_TOKEN`")
    return f"{command}_{secret}".upper().replace("-", "_")


class Secret(Model):
    """A secret a class holds: a field typed `Secret`, filled where the class runs with the value the operator stored under the field's name.

    Its value is never shown or written out with the class: it's left out of
    how the class prints and of its JSON.

    >>> token = Secret(value="hunter2")
    >>> token, token.model_dump()
    (Secret(), {})
    """

    value: str = Field(repr=False, exclude=True)
    """The secret itself."""


type State[T: BaseModel] = T
"""What a part keeps while it runs that its module's invariants read: a field typed `State[Tally]`, with its default, read and changed as a `Tally`.

The harness copies it before and after each slice of a call, and an invariant
over `Step[Tally]` of the part's module holds over the two
(`lup/core/testing/README.md`, *Invariants*).
"""


class Data(Model):
    """A directory a part keeps what it writes in: a field typed `Data`, given where the part runs, kept across its restarts, one for each such field.

    In each session's room, it's the session's own, kept across its room's
    restarts.

    >>> Data(path=Path("/srv/lup/data/chat.Bot/cache")).path.name
    'cache'
    """

    path: Path
    """The directory: it's there, and the part's alone to write."""


class Stored:
    """What the store's database derives from, so a part's field typed as it is read for here without importing the database, which loads SQLAlchemy and which `import lup` leaves out.

    A field typed `Database` (`lup.core.store.Database`), given where the part
    runs, is the store's database itself, every repository's records: the part
    runs in the store's own process, one for the machine, from approved code,
    with every other part holding it, so each reads and writes it directly, in
    one transaction where it needs, rather than through the store's door.
    """


class Runtime(Model):
    """A directory a part keeps what lasts only while it runs in: a field typed `Runtime`, given where the part runs, in memory, gone when the machine restarts, one for each such field: a socket, or a value handed over to be read once.

    In each session's room, it's in the room's memory.

    >>> Runtime(path=Path("/run/user/1000/lup/machine.Carrying/sockets")).path.name
    'sockets'
    """

    path: Path
    """The directory: it's there, and the part's alone to write."""


class GitDirectory(Model):
    """The project's common git directory: a field typed `GitDirectory`, given where the part runs, read-write at its own path but for its `config` and `hooks/`, as a room has it, for a part pushing and fetching for the project's rooms.

    A room writes the rest of it, so git runs there pinned to it
    (`lup.core.programs.git`, `Git.pinned`), never found from a worktree.

    >>> GitDirectory(path=Path("/srv/harmon.git")).path.name
    'harmon.git'
    """

    path: Path


class SshAgent(Model):
    """The operator's SSH agent: a field typed `SshAgent`, given where the part runs, so ssh signs with their keys without a key ever being read there.

    The agent's socket is bound where the part runs, and the operator's
    `~/.ssh` read-only at its own path, every file holding a private key
    hidden behind an empty one: ssh reads their configuration, resolving their
    aliases, and finds the key it asks the agent to sign with by the `.pub`
    beside where the private key was. With `IdentitiesOnly`, ssh offers the
    agent only the keys its configuration names, found by their files:
    OpenSSH 10.5p1 signed through the agent with the private key's file gone
    and its `.pub` there, or with `IdentityFile` naming the `.pub`, and was
    refused with both gone (measured in a room, 2026-11-21).

    >>> SshAgent(socket=Path("/run/user/1000/ssh-agent.socket"), home=Path("/home/op")).variables()
    {'SSH_AUTH_SOCK': '/run/user/1000/ssh-agent.socket', 'HOME': '/home/op'}
    """

    socket: Path
    """The agent's socket, as `SSH_AUTH_SOCK` names it."""
    home: Path
    """The operator's home, whose `.ssh` ssh reads."""

    def variables(self) -> dict[str, str]:
        """Return the variables ssh, and git running it, find the agent and the operator's home by.

        ssh's `~` is the home of the user's passwd entry, not `HOME`: with
        `HOME` naming a directory holding `.ssh/config`, OpenSSH 10.5p1's `ssh
        -G` read none of it (measured in a room, 2026-11-21). Whether the
        passwd entry podman writes under `--userns=keep-id` takes the `HOME` a
        container is given wasn't measured: where it doesn't, ssh in a part's
        container reads none of the operator's configuration.
        """
        return {"SSH_AUTH_SOCK": str(self.socket), "HOME": str(self.home)}


class GitHubLogin(Model):
    """The operator's GitHub login: a field typed `GitHubLogin`, filled where the part runs with the token `gh auth token` printed on their machine as the part started, never shown or written out with the part.

    It's read at each start, so a login the operator renews or changes with
    `gh auth login` is the one a part started after uses, with nothing to give
    lup again.

    >>> login = GitHubLogin(token="gho_x")
    >>> login, login.model_dump()
    (GitHubLogin(), {})
    """

    token: str = Field(repr=False, exclude=True)


class Declared(Model):
    """What the project's modules declare, every layer applied: a field typed `Declared`, given where the part runs, for a part reading every module's entries of a kind, as the gate reads each module's steps.

    A part is otherwise given its own module alone; this is the project's every
    module, in the declaration's order, so what one declares reaches a part of
    another without the declaration naming it twice.

    >>> from lup.core.declaration.grammar import Named
    >>> class Notes(Named[str]):
    ...     '''Notes.'''
    >>> class Noting(Module):
    ...     '''Noting.'''
    ...
    ...     name = "noting"
    ...     notes: Notes = Notes.of("a")
    >>> class Jotting(Module):
    ...     '''Jotting.'''
    ...
    ...     name = "jotting"
    ...     notes: Notes = Notes.of("b", "c")
    >>> Declared(modules=[Noting(), Jotting()]).held(Notes)
    ['a', 'b', 'c']
    """

    modules: list[Module] = []
    """The project's modules, every layer applied, in order."""

    def held[E](self, kind: type[Selection[E]]) -> list[E]:
        """Return every entry of `kind` the project's modules hold, each module's in its order, in the order of the modules (`Module.held`)."""
        return [entry for module in self.modules for entry in module.held(kind)]


class Finished(Model):
    r"""How a program a part ran ended: its status, and what it printed and said, as the bytes it wrote.

    >>> Finished(status=1, error=b"no such image\n").said()
    'no such image'
    """

    status: int
    output: bytes = b""
    """What it printed on its standard output."""
    error: bytes = b""
    """What it wrote on its standard error."""

    def text(self) -> str:
        """Return what it printed, as text, a byte that isn't UTF-8 replaced."""
        return self.output.decode(errors="replace")

    def said(self) -> str:
        """Return what it wrote on its standard error, as text, without the blank around it, as a refusal quotes it."""
        return self.error.decode(errors="replace").strip()


class Runs(ABC):
    """What runs the programs a part declares, where it runs: the machine's own, or a stand-in a promise scripts."""

    @abstractmethod
    async def ran(
        self,
        program: Program,
        arguments: list[str],
        given: bytes | None,
        env: dict[str, str],
        cwd: Path | None,
        *,
        within: timedelta | None,
        relayed: bool,
    ) -> Finished:
        """Run `program` with `arguments`, `given` on its input, `env` set beside the variables it runs with, from the directory `cwd` or, where it's none, where the part runs, killed past `within` or, where it's none, past the longest any program may run there, each line it prints said as it prints it where `relayed` (`lup.saying`), and say how it ended, whatever its status.

        Raise `UnrunError` where it can't be run at all, or runs past its time.
        """

    @abstractmethod
    async def found(self, program: Program) -> bool:
        """Say whether `program` is there where the part runs, to run by its name."""


class UnrunError(RefusedError):
    """A program a part declares can't be run: it isn't there, isn't at a version the part takes, or nothing runs programs where the part does; the call needing it is refused, saying why."""


class Program(Model, arbitrary_types_allowed=True):
    """A program a part runs, from outside its project's environment: a field typed `Program`, its default saying which, checked before the part starts, and run through the field.

    >>> Program(name="podman", version=">=5", probe=["--version"]).name
    'podman'
    """

    name: str
    """The program, as the `PATH` finds it."""
    version: str | None = None
    """The versions that will do, as a specifier (`>=5`); none for any."""
    probe: list[str] = []
    """The arguments that make it print its bare version, where `version` is
    given."""
    optional: bool = False
    """Whether its part may go without it: missing, the part doesn't start,
    said once, and nothing else stops."""
    why: str = ""
    """What the part runs it for, said where it's missing."""
    install: str = ""
    """How to install it, said where it's missing."""
    package: str | None = None
    """The package holding it, as the package manager of lup's containers
    names it (`github-cli` for `gh`), installed in the image of a container
    running its part, or of each session's room for a part run there; none
    where every container has it already, or its part runs on the operator's
    machine."""
    runs: Runs | None = Field(default=None, exclude=True, repr=False)
    """What runs it where the part runs, given as the part is made."""

    async def ran(
        self,
        *arguments: str,
        given: bytes | str | None = None,
        env: dict[str, str] | None = None,
        cwd: Path | None = None,
        within: timedelta | None = None,
        relayed: bool = False,
    ) -> Finished:
        """Run it with `arguments`, `given` on its input, text as UTF-8, `env` set beside the variables it runs with, from the directory `cwd` or, where it's none, where the part runs, killed past `within` or, where it's none, past the longest any program may run there, and say how it ended, whatever its status.

        `relayed`, each line it prints is said under the step running it as
        it prints it, to whoever hears the call being answered
        (`lup.saying`), as a build is shown as it goes; what it printed is
        kept whole in how it ended all the same. Raise `UnrunError` where it
        can't be run, or runs past its time.
        """
        if self.runs is None:
            message = (
                f"`{self.name}` is run where its part runs, which gives it what "
                "runs programs; nothing does here"
            )
            raise UnrunError(message, about=[self.name])
        sent = given.encode() if isinstance(given, str) else given
        return await self.runs.ran(
            self,
            list(arguments),
            sent,
            dict(env or {}),
            cwd,
            within=within,
            relayed=relayed,
        )

    def missing(self) -> str:
        """Say it isn't there, what lup runs it for and how to install it, as a refusal or a check says it."""
        return (
            f"`{self.name}` isn't there"
            + (f": lup runs it as it {self.why}" if self.why else "")
            + (f"; install it from {self.install}" if self.install else "")
        )

    async def checked(self) -> Checked:
        """Check it where its part runs: that it's there, and, where `version` says which it takes, that the version it reports is one.

        Nothing raises: a program that isn't there, or reports a version that
        isn't one or isn't taken, is said so.
        """
        if self.runs is None or not await self.runs.found(self):
            return Checked(name=self.name, there=False, why=self.missing())
        if self.version is None:
            return Checked(name=self.name, there=True, fits=True)
        try:
            probed = await self.ran(*self.probe)
        except UnrunError as unrun:
            return Checked(name=self.name, there=True, why=str(unrun))
        said = probed.text().strip()
        try:
            fits = Version(said) in SpecifierSet(self.version)
        except InvalidVersion:
            why = f"`{self.name}` says its version is `{said}`, which isn't one"
            return Checked(name=self.name, there=True, version=said, why=why)
        why = (
            ""
            if fits
            else f"`{self.name}` is {said}, where lup takes {self.version}"
            + (f"; install one from {self.install}" if self.install else "")
        )
        return Checked(name=self.name, there=True, version=said, fits=fits, why=why)


class Checked(Model):
    """A program a part declares, as checking it found it: whether it's there, the version it reports, and whether that's one the part takes, with why not."""

    name: str
    there: bool
    version: str | None = None
    fits: bool = False
    why: str = ""


class Given(Model, arbitrary_types_allowed=True):
    """What lup gives a part where it runs, beside its module: the secrets it holds, where it keeps its data, what runs its programs, and the project's modules."""

    secrets: dict[str, str] = {}
    """Each secret's value, by its name."""
    data: Path | None = None
    """The part's own directory, under which each field typed `Data` gets
    one; none where nothing gives it one."""
    runtime: Path | None = None
    """The part's own directory in memory, under which each field typed
    `Runtime` gets one; none where nothing gives it one."""
    runs: Runs | None = None
    """What runs the programs it declares; none where nothing runs any."""
    modules: list[Module] = []
    """The project's modules, every layer applied, in order, which each field
    typed `Declared` holds."""
    git: Path | None = None
    """The project's common git directory, which each field typed
    `GitDirectory` holds; none where nothing gives it."""
    ssh: SshAgent | None = None
    """The operator's SSH agent, which each field typed `SshAgent` holds; none
    where nothing gives it."""
    database: Stored | None = None
    """The store's database, which each field typed `Database` holds; none
    where nothing gives it."""


class Holds(Model):
    """What a part holds, which only code the operator approved may: where it runs follows from it."""

    secrets: list[str] = []
    """The secrets it holds, by their names: its fields typed `Secret`."""
    machine: bool = False
    """Whether it runs on the operator's machine itself, outside any container."""
    approved: bool = False
    """Whether it holds something else only approved code may, as the store
    holds the operator's acts."""
    shared: bool = False
    """Whether it's one for the whole machine, serving every project, as the
    store is: run once, from the home repository's approved code. One holding
    the store's database is."""
    store: bool = False
    """Whether it holds the store's database: a field typed `Database`, which
    runs it in the store's own process, with every other part holding it."""
    project: bool = False
    """Whether it's the project's own, one for the project, serving the
    operator and every session: run in the project's container, from the
    commit the operator approved."""
    room: bool = False
    """Whether it runs in each session's own room, made from the worktree's
    own code, so it sees the worktree as it stands: it holds nothing and isn't
    the project's own, the room being the wall already. Written where the part
    is planned, so a plan says where each part runs as the lup that made it
    meant: one made before parts ran in rooms by default says `False`, its
    parts holding nothing running in the project's container."""
    git: bool = False
    """Whether it holds the project's git directory: a field typed
    `GitDirectory`."""
    ssh: bool = False
    """Whether it holds the operator's SSH agent: a field typed `SshAgent`."""
    github: list[str] = []
    """The fields the operator's GitHub login fills, by their names: its
    fields typed `GitHubLogin`."""

    def anything(self) -> bool:
        """Say whether it holds anything, and so runs apart, from approved code."""
        return bool(self.secrets) or self.beyond_secrets()

    def beyond_secrets(self) -> bool:
        """Say whether it holds anything but secrets: the machine, what only approved code may, what the operator's machine lends, or one for the whole machine, none of which a command line started where it's typed gives."""
        return (
            self.machine
            or self.approved
            or self.shared
            or self.store
            or self.git
            or self.ssh
            or bool(self.github)
        )


class Part(MutableModel, arbitrary_types_allowed=True):
    """A part of a module: its methods, each behind one of lup's doors, made once where it runs.

    A subclass that reads its module's settings declares `module`, typed as its
    module's class (`module: Echo`), and lup hands it the module, every layer
    applied. Its other fields are what it keeps while it runs, each with a
    default, but what lup fills: a `Secret`, and what it holds of the
    operator's, the project's `GitDirectory`, their `SshAgent` and their
    `GitHubLogin`. What it holds says where it runs (`holds`).

    A part holding nothing runs in each session's own room, from the
    worktree's own code, for that session's agent alone. It says in its header
    what it holds beyond its fields, and the parts whose services it calls:
    `class Papers(Part, project=True)` is the project's own, one for the
    project, in its container, from approved code;
    `class Notices(Part, machine=True)` runs on the operator's machine;
    `class Store(Part, approved=True)` holds what only approved code may;
    `class Writing(Part, calls=[Papers])` calls `Papers`' services.
    """

    machine: ClassVar[bool] = False
    """Whether it runs on the operator's machine itself: its header's word."""
    approved: ClassVar[bool] = False
    """Whether it holds what only approved code may: its header's word."""
    shared: ClassVar[bool] = False
    """Whether it's one for the whole machine, serving every project: its
    header's word."""
    project: ClassVar[bool] = False
    """Whether it's the project's own, one for the project, run in its
    container from approved code rather than in each session's room: its
    header's word."""
    calls: ClassVar[list[type[Part]]] = []
    """The parts whose services its code calls: its header's word, which
    resolving a declaration holds to parts it serves, or the machine runs,
    and a call to any other part's service is refused against."""

    def __init_subclass__(
        cls,
        *,
        machine: bool | None = None,
        approved: bool | None = None,
        shared: bool | None = None,
        project: bool | None = None,
        calls: list[type[Part]] | None = None,
        **kwargs: Unpack[ConfigDict],
    ) -> None:
        """Keep what the class's header says it holds and calls, a subclass keeping its base's where it says nothing."""
        super().__init_subclass__(**kwargs)
        if machine is not None:
            cls.machine = machine
        if approved is not None:
            cls.approved = approved
        if shared is not None:
            cls.shared = shared
        if project is not None:
            cls.project = project
        if calls is not None:
            cls.calls = list(calls)

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: object) -> None:
        """Refuse a field of the class's own with no default, but those lup fills, and a method named as a field, which the field would hide: lup makes the class with its module and what it holds alone."""
        super().__pydantic_init_subclass__(**kwargs)
        hidden = [
            f"`{field}`"
            for field, info in cls.model_fields.items()
            if isinstance(info.default, Method)
        ]
        if hidden:
            message = (
                f"`{cls.__name__}`'s method {', '.join(hidden)} takes the name of a "
                "field of its model, which hides it: name it otherwise"
            )
            raise DoorError(message, about=[cls.__name__])
        bare = [
            f"`{field}`"
            for field, info in cls.model_fields.items()
            if field != "module"
            and info.is_required()
            and field not in cls.stores()
            and info.annotation
            not in (
                Secret,
                Data,
                Runtime,
                Declared,
                GitDirectory,
                SshAgent,
                GitHubLogin,
            )
        ]
        if bare:
            message = (
                f"`{cls.__name__}` holds {', '.join(bare)} with no default: lup "
                "makes a part with its module and its "
                "secrets alone, so what it keeps starts from a default"
            )
            raise ProjectError(message, about=[cls.__name__])

    @classmethod
    def holds(cls) -> Holds:
        """Return what the class holds: its secrets, what it holds of the operator's, the store's database, what its header says, and so whether it runs in each session's room, holding none of it."""
        store = bool(cls.stores())
        holds = Holds(
            secrets=cls.fields_typed(Secret),
            machine=cls.machine,
            approved=cls.approved,
            shared=cls.shared or store,
            store=store,
            project=cls.project,
            git=bool(cls.fields_typed(GitDirectory)),
            ssh=bool(cls.fields_typed(SshAgent)),
            github=cls.fields_typed(GitHubLogin),
        )
        return holds.model_copy(
            update={"room": not holds.anything() and not holds.project}
        )

    @classmethod
    def reaches(cls, method: Method) -> bool:
        """Say whether the class's code may call `method`, a service: it's one of its own, or of a part its header says it calls, or of a class either derives from."""
        return any(method in served(each).values() for each in [cls, *cls.calls])

    @classmethod
    def stores(cls) -> list[str]:
        """Return the names of the class's fields holding the store's database, typed `Database`, in the order it declares them."""
        return [
            field
            for field, info in cls.model_fields.items()
            if isinstance(info.annotation, type) and issubclass(info.annotation, Stored)
        ]

    @classmethod
    def fields_typed(cls, kind: type[Model]) -> list[str]:
        """Return the names of the class's fields typed `kind`, in the order it declares them."""
        return [
            field for field, info in cls.model_fields.items() if info.annotation is kind
        ]

    @classmethod
    def made(cls, module: Module, given: Given) -> Part:
        """Make the part where it runs, with its module and what lup gives it: the value of each secret it holds, a directory for each field typed `Data` or `Runtime`, made where it isn't there, what runs each program it declares, the project's modules for each field typed `Declared`, and what it holds of the operator's: the project's git directory, their SSH agent, and their GitHub login, handed over as a secret is, under its field's name.

        Raise `ProjectError` where a secret or a login it holds isn't given, it
        keeps data, or what lasts while it runs, and no directory is given, or
        it holds the git directory or the SSH agent and neither is given.
        """
        secrets, data, runtime = given.secrets, given.data, given.runtime
        kept = cls.fields_typed(Data)
        lasting = cls.fields_typed(Runtime)
        holds = cls.holds()
        if holds.git and given.git is None:
            message = (
                f"`{cls.__name__}` holds the project's git directory, and nothing "
                "gives it one"
            )
            raise ProjectError(message, about=[cls.__name__])
        if holds.store and given.database is None:
            message = (
                f"`{cls.__name__}` holds the store's database, and nothing gives "
                "it: only the store's own process does"
            )
            raise ProjectError(message, about=[cls.__name__])
        if holds.ssh and given.ssh is None:
            message = (
                f"`{cls.__name__}` holds the operator's SSH agent, and nothing "
                "gives it one: the machine reads it from `SSH_AUTH_SOCK`"
            )
            raise ProjectError(message, about=[cls.__name__])
        unlogged = [name for name in holds.github if name not in secrets]
        if unlogged:
            message = (
                f"`{cls.__name__}` holds the operator's GitHub login in "
                f"{', '.join(f'`{name}`' for name in unlogged)}, and nothing gave "
                "it: the machine reads it with `gh auth token`"
            )
            raise ProjectError(message, about=[cls.__name__])
        if kept and data is None:
            message = (
                f"`{cls.__name__}` keeps data in {', '.join(f'`{name}`' for name in kept)}, "
                "and nothing gives it a directory to keep it in"
            )
            raise ProjectError(message, about=[cls.__name__])
        if lasting and runtime is None:
            message = (
                f"`{cls.__name__}` keeps what lasts while it runs in "
                f"{', '.join(f'`{name}`' for name in lasting)}, and nothing gives it "
                "a directory in memory to keep it in"
            )
            raise ProjectError(message, about=[cls.__name__])
        missing = [name for name in holds.secrets if name not in secrets]
        if missing:
            message = (
                f"`{cls.__name__}` holds {', '.join(f'`{name}`' for name in missing)}, "
                "which nothing stored: the operator stores each under its name"
            )
            raise ProjectError(message, about=[cls.__name__])
        fields: dict[str, Model | Module | Stored] = {
            name: Secret(value=secrets[name]) for name in holds.secrets
        }
        for name in holds.github:
            fields[name] = GitHubLogin(token=secrets[name])
        for name in cls.fields_typed(Declared):
            fields[name] = Declared(modules=given.modules)
        for name in cls.fields_typed(GitDirectory):
            if given.git is not None:
                fields[name] = GitDirectory(path=given.git)
        for name in cls.fields_typed(SshAgent):
            if given.ssh is not None:
                fields[name] = given.ssh
        for name in cls.stores():
            if given.database is not None:
                fields[name] = given.database
        for name in kept:
            if data is not None:
                directory = data / name
                directory.mkdir(parents=True, exist_ok=True)
                fields[name] = Data(path=directory)
        for name in lasting:
            if runtime is not None:
                directory = runtime / name
                directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                fields[name] = Runtime(path=directory)
        for name, program in cls.programs().items():
            fields[name] = program.model_copy(update={"runs": given.runs})
        if "module" in cls.model_fields:
            fields["module"] = module
        return cls.model_validate(fields)

    @classmethod
    def programs(cls) -> dict[str, Program]:
        """Return each program the part declares, by its field's name, as its default says."""
        return {
            field: info.default
            for field, info in cls.model_fields.items()
            if isinstance(info.default, Program)
        }

    @classmethod
    def borrowed(cls, module: Module, declared: Declared) -> list[Path]:
        """Return the operator's directories the part reads where they are, lent it read-only: none, but where a part one for the whole machine says which, from its module and the project's modules.

        Each is from the operator's home with a leading `~`, or absolute, as the
        plan carries it (`PartPlan.lent`). The machine lends each that's there,
        at its own path, to the container of a part one for the whole machine
        in the home repository's plan alone, its user's home the operator's, so
        `~` reads as theirs there: no project's own code reads their home, and
        declaring one for any other part is refused as the declaration
        resolves. Read where the plan is made, so it reads no file.
        """
        del module, declared
        return []

    @classmethod
    def admits(cls, module: Module) -> bool:
        """Say whether the class can be made with `module`: whether the `module` it declares, where it does, is typed as that module's class."""
        # lup: ignore("dict-literal-key", why="pydantic lists a model's fields in a dict by name, and `module` is the one lup hands a class")
        declared = cls.model_fields.get("module")
        if declared is None or declared.annotation is None:
            return True
        try:
            TypeAdapter[object](declared.annotation).validate_python(module)
        except ValidationError:
            return False
        return True


class Parts(Named[type[Part]]):
    """A module's parts, each named by its class's name.

    `Parts.of(EchoPart)`; a module may hold several, and a project drops one by
    its class's name, `Parts().drop("EchoPart")`. Each is made with the module
    holding it, so a part reading its module types `module` as that module's
    class.
    """

    @override
    def named(self, entry: type[Part]) -> str:
        return entry.__name__
