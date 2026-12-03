"""`Sessions`: the machine's part holding every session lup starts, from its start to its end, one of the machine's own (`Hosting`), beside `Rooms`.

A session is kept for good once started: its project, its runtime, the id each
gives it, its worktree, its name. While it runs, a holder of its own holds its
runtime over its room's socket (`lup.machine.sessions.held`), and its room runs its
runtime (`Rooms`). Every hook of its runtime reaches the machine through the
room's socket (`hooked`): read with the session's runtime as lup's event, what
waits for the agent told beside it, a call to lup's own tools by a subagent
stamped with the conversation making it.

Between hooks, a sweep looks at each session (`swept`): an idle one with
something told for it is woken with a turn; one idle past its profile's idle
time is ended, its room stopped; and one not running with something for it is
started again, its whole conversation resumed, so a reply always reaches it
(`README.md` here).
"""

import asyncio
import itertools
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import ClassVar, Literal

from pydantic import TypeAdapter, ValidationError

import lup
from lup.core.command_line.filled import Repository
from lup.core.declaration.grammar import listed
from lup.core.declaration.rooms import PROJECT
from lup.core.doors.done import Done
from lup.core.doors.door import RefusedError
from lup.core.doors.events import (
    CallFinished,
    ConversationEnded,
    Happened,
    Heeded,
    SessionEnded,
    SessionEvent,
    SessionStarted,
    Starting,
    TurnEnded,
    TurnStarted,
)
from lup.core.doors.parties import Agent, Codebase, Machine, Operator
from lup.core.doors.parts import Data, Part, Runtime
from lup.core.running.plan import DEV, Name, Plan, RoomPlan
from lup.core.runtimes.known import named
from lup.core.runtimes.runtime import Answer, Begin, Spoken, Stamp
from lup.core.types import Model
from lup.inbox.part import Inboxes
from lup.inbox.said import Ended, Ending, Finishing, Untelling
from lup.inbox.said import Naming as Named2
from lup.machine.carrying import Carrying, Hearing, Leaving, Naming, SessionRoom
from lup.machine.containers import Bind, Named
from lup.machine.projects import Locating, Projects, Telling
from lup.machine.rooms.caches import CacheEmptied
from lup.machine.rooms.layout import Kept
from lup.machine.rooms.lending import apart, loaned
from lup.machine.rooms.part import (
    CacheNamed,
    Hidden,
    RoomFor,
    Rooms,
    WorktreeFor,
    mounted,
)
from lup.machine.sessions.held import Holds, Order, Standing
from lup.machine.sessions.said import Hooked
lazy from lup.machine.module import Hosting


class Stretch(Model):
    """One stretch of a session, from its runtime's start to its end: when it began, how, where, in which room, on which account."""

    began: datetime
    """When it began, an aware time."""
    begun: Literal["start", "resume", "fork"]
    worktree: Path
    container: str
    account: str


class Session(Model):
    """A session lup started, kept for good: its project, its runtime and the ids each gives it, where it works, what it's called, and each stretch it ran."""

    session: str
    """lup's id for the session, its own agent's."""
    repository: str
    common: Path
    """The project's common git directory on the machine."""
    runtime: str
    known_as: str | None = None
    """The runtime's own id for the session, once it's said."""
    worktree: Path
    name: str
    room: str = DEV
    """The project's room it runs in, by its name: `dev`, where it was started
    before rooms were."""
    account: str = "default"
    model: str | None = None
    effort: str | None = None
    ended: bool = False
    """Whether it was ended, by the operator or by its own `stop`, and not
    started again since: a reply starts it again."""
    stretches: list[Stretch] = []
    """Each stretch it ran, in order."""


class Known(Model):
    """Every session lup started, on every project."""

    sessions: list[Session] = []


class Nothing(Model):
    """Nothing: what reading every session takes."""


class Run(Model):
    """A session running: its room, what the room hides, its holder's control socket, and when it was last heard from or told something."""

    container: str
    sockets: Path
    hidden: list[Hidden] = []
    """What its room hides of the repository, as it started (`Roomed.hidden`)."""
    control: Path
    busy: bool = False
    heard: float
    """When it was last heard from or told something, on the event loop's
    clock, which measures how long it's been idle."""


SESSIONS = TypeAdapter(dict[str, Session])


class NewSession(Model):
    """A session to start: what it's called, in which project and room, on which runtime, where, and the first words it's told."""

    name: Name
    """What it's called, as it's cited (`@tab-fix`), and its branch and
    worktree where it gets new ones: what's typed after `lup spawn`."""
    repository: Repository
    """The project, as lup names it: one running (`lup machine open`)."""
    prompt: str = ""
    """The first words it's told, its first turn; left out, it starts idle,
    and `lup tell @name` says the first thing as any later one."""
    room: Name = DEV
    """The project's room it runs in, by its name: `dev`, its dev side's,
    unless it says another, such as `project`."""
    runtime: str = "claude"
    """The runtime, by lup's name for it: `claude` or `codex`."""
    worktree: Path | None = None
    """An existing worktree of the project to work in, that no running session
    holds; left out, a new one, on a new branch: in `dev`, from `start`; in a
    room on the project side, from the commit the project runs."""
    start: Name | None = None
    """The branch a new worktree in `dev` starts from: `dev`, unless it says
    another. A project-side session starts from the commit the project runs,
    and is refused one."""
    model: str | None = None
    effort: str | None = None


class Spawning(Model):
    """A session an agent or a project's code starts: what it's called, in which room of the project, its first words, and where it runs.

    What it leaves out is the caller's: an agent's own room and runtime, or,
    for a project's code, its room `project`, on Claude Code.
    """

    name: Name | None = None
    """What it's called, as it's cited (`@run-tournaments`), and its branch
    and worktree's; left out, its room's name and a number (`project-1`)."""
    room: Name | None = None
    """The project's room it runs in, by its name."""
    prompt: str = ""
    """Its first turn; left out, it starts idle."""
    runtime: str | None = None
    """The runtime it runs on, by lup's name for it: `claude` or `codex`."""
    start: Name | None = None
    """The branch a session in `dev` starts from: `dev`, unless it says
    another. A project-side session starts from the commit the project runs,
    and is refused one."""


class Beginning(Model):
    """A session on a project's project side, as its own command starts one: in which project and room, its first words, and, where it's named, what it's called."""

    repository: Repository
    """The project, as lup names it: one running (`lup machine open`)."""
    prompt: str = ""
    """Its first turn; left out, it starts idle."""
    room: Name = PROJECT
    """The project's room it runs in: `project`, unless it says another."""
    name: Name | None = None
    """What it's called; left out, its room's name and the first number no
    session of the project is called with it (`project-1`)."""
    runtime: str = "claude"
    """The runtime it runs on, by lup's name for it."""


class AgentOf(Model):
    """A session, by the agent whose it is, as the block showing the agent gives it."""

    agent: Agent


class RoomHid(Done):
    """How many of the repository's files and directories a session's room hid as it started, each named in the answer's data alone: a busy repository's run to dozens, the same at every start."""

    line: ClassVar[str] = (
        "its room hides {count} of the repository's files and directories, "
        "`--json` naming each"
    )
    count: int


class SessionBegun(Done):
    """A session started, in a room of its own, held by lup: how many files its room hides said under its line, each named in its data."""

    line: ClassVar[str] = (
        "started {name} in the room {room}, a {runtime} session in {worktree}"
    )
    name: str
    agent: Agent
    """Its own agent, whom a project's code keeps it by."""
    room: str
    runtime: str
    worktree: Path
    hid: RoomHid | None = None
    """How many its room hides, where it hides any."""
    hidden: list[Hidden] = []
    """What its room hides of the repository, each with why (`Roomed.hidden`)."""


class TurnInterrupted(Done):
    """A session's turn under way, interrupted."""

    line: ClassVar[str] = "interrupted {name}'s turn"
    name: str


class SessionFinished(Done):
    """A session running, ended: a reply starts it again."""

    line: ClassVar[str] = "ended {name}'s session"
    name: str


class IdleFinished(Done):
    """An agent whose session wasn't running, ended: a reply starts it again."""

    line: ClassVar[str] = "{name} wasn't running; what they held is in No agent"
    name: str


class Sessions(
    Part, machine=True, shared=True, calls=[Carrying, Inboxes, Projects, Rooms]
):
    """The machine's part holding every session lup starts: starting each, telling it what's for it, waking it, interrupting it, ending it, and starting it again."""

    module: Hosting
    holder: lup.Program = lup.Program(
        name=sys.executable,
        optional=True,
        why="runs each session's holder, the machine's own code, with the machine's own Python",
    )
    """The machine's own Python, which runs each session's holder
    (`lup.machine.environment.sessions.holder`), so a holder is always the code of the
    machine that starts it."""
    running_holder: list[str] = ["-I", "-m", "lup.machine.environment.sessions.holder"]
    """The holder's arguments to the machine's Python, before its own."""
    registry: Data
    """Every session started, kept for good."""
    controls: Runtime
    """Each running session's holder's control socket, and its log."""
    running: dict[str, Run] = {}
    """Each session running, by lup's id for it."""
    sweeping: timedelta = timedelta(seconds=2)
    """How often the sweep looks at each session."""
    connecting: timedelta = timedelta(minutes=1)
    """How long a session's room has to connect its runtime to its holder."""

    def kept(self) -> dict[str, Session]:
        """Return every session started, by lup's id for it."""
        place = self.registry.path / "sessions.json"
        if not place.is_file():
            return {}
        return SESSIONS.validate_json(place.read_bytes())

    def keep(self, session: Session) -> None:
        """Keep `session`, in place of what was kept of it."""
        kept = {**self.kept(), session.session: session}
        (self.registry.path / "sessions.json").write_bytes(SESSIONS.dump_json(kept))

    def agents(self, agent: Agent) -> Session:
        """Return the session `agent` is the agent of.

        Raise `RefusedError` where lup started none of theirs.
        """
        found = self.kept().get(agent.session)
        if found is None:
            message = f"lup started no session of the agent `{agent.id}`"
            raise RefusedError(message)
        return found

    @lup.command(verb="spawn", says="start a session here", alone=True)
    async def launch(self, starting: NewSession, by: Operator) -> SessionBegun:
        """Start a session in this project, in a room of its own.

        It's held by lup. `lup spawn tab-fix --prompt "fix the tabs"` in a
        worktree starts `@tab-fix` on that worktree's project, in its `dev`
        room, its first turn those words; `--room project` starts it on the
        project side instead. Without `--prompt` it starts idle, for `lup tell`
        to say the first thing. Refused where the project isn't running or has
        no such room, the runtime isn't one lup holds, the limit on sessions
        running is reached, or its room doesn't start.
        """
        del by
        return await self.begun(starting)

    @lup.service
    async def spawned(self, spawning: Spawning, by: Codebase) -> SessionBegun:
        """Start a session of the calling project, in its room `project` unless another is named, as its own command or a part of its own does.

        Its first turn is the words given; with none, it starts idle. Refused
        as `lup spawn` is (`launch`).
        """
        room = spawning.room or PROJECT
        return await self.begun(
            NewSession.model_validate(
                {
                    **spawning.model_dump(exclude_none=True),
                    "name": spawning.name or self.numbered(by.repository, room),
                    "repository": by.repository,
                    "room": room,
                }
            )
        )

    @lup.command
    async def begin(self, beginning: Beginning, by: Operator) -> SessionBegun:
        """Start a session on the project side, as its command does.

        It's what the project's own command does typed alone or with words
        (`harmon`, `papers "Rédei's theorem"`): a session in its room
        `project`, unless another is named, its first turn the words given,
        called after the room and a number unless it's named (`project-1`).
        Refused as `lup spawn` is.
        """
        del by
        return await self.begun(
            NewSession(
                name=beginning.name
                or self.numbered(beginning.repository, beginning.room),
                repository=beginning.repository,
                room=beginning.room,
                prompt=beginning.prompt,
                runtime=beginning.runtime,
            )
        )

    @lup.tool
    async def spawn(self, spawning: Spawning, by: Agent) -> str:
        """Start a session, in a room of your project.

        It runs in a room and worktree of its own, in your room unless you
        name another: `dev` works on the project's code, from your branch's
        start (`dev` unless you give `start`); a room on the project side
        uses the project, from the commit it runs. Its first turn is
        `prompt`. It's yours: you're told when it ends.
        """
        session = self.agents(by)
        room = spawning.room or session.room
        begun = await self.begun(
            NewSession(
                name=spawning.name or self.numbered(session.repository, room),
                repository=session.repository,
                room=room,
                prompt=spawning.prompt,
                runtime=spawning.runtime or session.runtime,
                start=spawning.start,
            ),
            spawner=by,
        )
        line = "".join(each.text for each in begun.spans())
        return f"{line}: you're told when it ends"

    async def begun(
        self, starting: NewSession, spawner: Agent | None = None
    ) -> SessionBegun:
        """Start the session `starting` says, under `spawner` where an agent starts it.

        Raise `RefusedError` where the project isn't running or has no such
        room, the runtime isn't one lup holds, a project-side session is given
        a branch to start from, the limit on sessions running is reached, a
        directory its profile lends can't be lent (`lent`), or its room
        doesn't start.
        """
        try:
            named(starting.runtime)
        except ValueError as unknown:
            raise RefusedError(str(unknown)) from unknown
        located = await Projects.located(Locating(repository=starting.repository))
        room = self.room_of(located.opened.plan, starting.room)
        if room.side != "dev" and starting.start is not None:
            message = (
                f"a session in `{room.name}`, on the project side, starts from the "
                f"commit the project runs, not from `{starting.start}`"
            )
            raise RefusedError(message, about=[room.name])
        self.limited(starting.repository)
        self.lent(located.opened.plan, located.opening.common)
        session = str(uuid.uuid4())
        name = starting.name
        worktree = (
            starting.worktree
            or (
                await Rooms.worktree(
                    WorktreeFor(
                        repository=starting.repository,
                        common=located.opening.common,
                        name=name,
                        start=starting.start or DEV,
                        commit=None if room.side == "dev" else located.opened.commit,
                        packages=located.opened.plan.roomed(),
                    )
                )
            ).path
        )
        kept = Session(
            session=session,
            repository=starting.repository,
            common=located.opening.common,
            runtime=starting.runtime,
            worktree=worktree,
            name=name,
            room=room.name,
            model=starting.model,
            effort=starting.effort,
        )
        self.keep(kept)
        run = await self.opened(kept, Begin(begun="start", session=session))
        await Inboxes.agent_named(
            Named2(
                repository=kept.repository,
                agent=Agent.of(session),
                name=kept.name,
                spawner=spawner,
                room=room.name,
            )
        )
        if starting.prompt:
            await self.ordered(session, Order(order="turn", text=starting.prompt))
        return SessionBegun(
            name=name,
            agent=Agent.of(session),
            room=room.name,
            runtime=starting.runtime,
            worktree=worktree,
            hid=RoomHid(count=len(run.hidden)) if run.hidden else None,
            hidden=run.hidden,
        )

    def numbered(self, repository: str, room: str) -> str:
        """Return a name for a session of `repository` in `room` that none it started has: the room's, then the first number free (`project-1`)."""
        taken = [
            each.name for each in self.kept().values() if each.repository == repository
        ]
        return next(
            name
            for number in itertools.count(1)
            if (name := f"{room}-{number}") not in taken
        )

    def room_of(self, plan: Plan, name: str) -> RoomPlan:
        """Return the room called `name` of the project whose plan is `plan`.

        Raise `RefusedError` where it has none so called, naming those it has.
        """
        room = plan.room(name)
        if room is None:
            raise RefusedError(plan.unfurnished(name), about=[name])
        return room

    def lent(self, plan: Plan, common: Path) -> None:
        """Refuse a session of the project whose plan is `plan`, whose common git directory is `common`, where a directory its profile lends can't be lent its room, naming it: before its worktree is made or anything started.

        Its room checks each again as it starts, against everything it
        mounts of its own (`lup.machine.rooms.lending`); this check is the
        repository's alone, which a lend overlaps where its path is mistaken.
        """
        repository = Bind(source=mounted(common), read_only=False)
        for each in plan.lent:
            apart(loaned(each, Path.home()), [repository])

    def limited(self, repository: str) -> None:
        """Refuse a session past the limits on sessions running: on the machine, and of one repository."""
        running = [self.kept()[each] for each in self.running if each in self.kept()]
        if len(running) >= self.module.most_sessions:
            message = f"{len(running)} sessions run already, the most lup runs at once"
            raise RefusedError(message)
        own = [each for each in running if each.repository == repository]
        if len(own) >= self.module.most_sessions_per_repository:
            message = f"{len(own)} sessions of {repository} run already, the most lup runs of one"
            raise RefusedError(message)

    async def opened(self, session: Session, begin: Begin) -> Run:
        """Start a session's holder, then its room, which connects its runtime to the holder, and keep it running.

        Raise `RefusedError` where either doesn't start.
        """
        agent = Agent.of(session.session)
        located = await Projects.located(Locating(repository=session.repository))
        room = self.room_of(located.opened.plan, session.room)
        guidance = await Projects.guided(
            Telling(repository=session.repository, agent=agent, room=room.name)
        )
        container = f"lup-{session.repository}-{session.session}"
        sockets = (await Carrying.directory(Naming(container=container))).path
        control = self.controls.path / f"{session.session}.sock"
        holds = Holds(
            session=session.session,
            runtime=session.runtime,
            begin=begin,
            worktree=session.worktree,
            room=sockets / "session.sock",
            control=control,
        )
        log = self.controls.path / f"{session.session}.log"
        await lup.saying(f"starting {session.name}'s holder")
        started = await self.holder.ran(
            *self.running_holder,
            "start",
            "--log",
            str(log),
            given=holds.model_dump_json(),
        )
        if started.status != 0:
            message = f"{session.name}'s holder didn't start: {started.said()}"
            raise RefusedError(message)
        await Carrying.seated(
            SessionRoom(
                repository=session.repository,
                session=session.session,
                room=room.name,
                container=container,
                directory=sockets,
            )
        )
        roomed = await Rooms.readied(
            RoomFor(
                repository=session.repository,
                common=session.common,
                session=session.session,
                runtime=session.runtime,
                begin=begin.model_copy(
                    update={"model": session.model, "effort": session.effort}
                ),
                worktree=session.worktree,
                guidance=guidance.text(),
                account=session.account,
                packages=located.opened.plan.roomed(),
                secret_files=located.opened.plan.secret_files,
                caches=located.opened.plan.caches,
                declaration=located.opening.declaration,
                serving=[each.named() for each in located.opened.plan.served_in(room)],
                code=None if room.side == "dev" else located.opened.root,
                lent=located.opened.plan.lent,
                kept=Kept(data=self.module.rooms_keep)
                if self.module.rooms_keep is not None
                else Kept(),
            )
        )
        run = Run(
            container=container,
            sockets=sockets,
            hidden=roomed.hidden,
            control=control,
            heard=asyncio.get_running_loop().time(),
        )
        self.running = {**self.running, session.session: run}
        stretch = Stretch(
            began=datetime.now(UTC),
            begun=begin.begun,
            worktree=session.worktree,
            container=container,
            account=session.account,
        )
        now = self.kept().get(session.session, session)
        self.keep(now.model_copy(update={"stretches": [*now.stretches, stretch]}))
        return run

    @lup.service
    async def known(self, nothing: Nothing, by: Machine) -> Known:
        """List every session lup started, on every project, each with the stretches it ran: where each ran and when, which a session's records don't say."""
        del nothing, by
        return Known(sessions=list(self.kept().values()))

    async def ordered(self, session: str, order: Order) -> Standing:
        """Tell the holder of the session lup knows as `session` `order`, and return where it stands after.

        Raise `RefusedError` where it isn't running, or its holder doesn't answer.
        """
        run = self.running.get(session)
        if run is None:
            message = "the session isn't running"
            raise RefusedError(message)
        answered = await self.holder.ran(
            *self.running_holder,
            "order",
            str(run.control),
            given=order.model_dump_json(),
        )
        if answered.status != 0:
            message = f"the session's holder didn't answer: {answered.said()}"
            raise RefusedError(message)
        try:
            return Standing.model_validate_json(answered.output)
        except ValidationError as wrong:
            message = f"the session's holder answered what lup doesn't read: {wrong}"
            raise RefusedError(message) from wrong

    @lup.command
    async def empty_cache(self, named: CacheNamed, by: Operator) -> CacheEmptied:
        """Empty a cache the project's rooms keep.

        It's emptied while none of the project's sessions runs: the next
        session to need what it held fetches it again, a toolchain or a
        library built. `lup machine caches` lists them, with what each
        holds. Refused while a session of the project runs, which may be
        filling it or reading it: `lup stop` each first.
        """
        del by
        kept = self.kept()
        running = [
            kept[each].name
            for each in self.running
            if each in kept and kept[each].repository == named.repository
        ]
        if running:
            message = (
                f"{listed(running)} of {named.repository} run, whose rooms may be "
                f"filling or reading `{named.name}`: stop them first"
            )
            raise RefusedError(message, about=running)
        return await Rooms.emptied(named)

    @lup.command(verb="interrupt", says="interrupt its turn")
    async def interrupt(self, of: AgentOf, by: Operator) -> TurnInterrupted:
        """Interrupt the turn an agent's session has under way.

        Its foreground command ends, and what waits for it is told at its next
        turn. Offered on the agent's block (`Hosting.offers`): `lup interrupt
        @agent`.
        """
        del by
        session = self.agents(of.agent)
        await self.ordered(session.session, Order(order="interrupt"))
        return TurnInterrupted(name=session.name)

    @lup.command(verb="stop", says="end their session")
    async def stop(self, of: AgentOf, by: Operator) -> SessionFinished | IdleFinished:
        """End an agent's session once its turn under way finishes.

        Its runtime and room end then, and what its agent held reads as in `No
        agent`; a reply starts it again. One that isn't running, stopped as it
        was idle, is ended all the same, its agent's word for being finished.
        Refuse one ended already and not started since. Offered on the agent's
        block (`Hosting.offers`): `lup stop @agent`.
        """
        del by
        session = self.agents(of.agent)
        running = session.session in self.running
        if session.ended and not running:
            message = f"`{session.name}` has ended already: a reply starts it again"
            raise RefusedError(message, about=[session.name])
        self.keep(session.model_copy(update={"ended": True}))
        if running:
            await self.ended(session)
        await Inboxes.agent_ended(
            Finishing(repository=session.repository, agent=Agent.of(session.session))
        )
        return (
            SessionFinished(name=session.name)
            if running
            else IdleFinished(name=session.name)
        )

    async def ended(self, session: Session) -> None:
        """End a running session: its holder told to end, which closes its runtime's input, its room stopped, and calls from it refused from then on."""
        run = self.running.get(session.session)
        if run is None:
            return
        try:
            await self.ordered(session.session, Order(order="end"))
        except RefusedError:
            pass
        await Rooms.closed(Named(name=run.container))
        await Carrying.left(Leaving(session=session.session))
        self.running = {
            each: kept for each, kept in self.running.items() if each != session.session
        }

    @lup.service
    async def hooked(self, given: Hooked, by: Agent) -> Spoken:
        """Answer one of a session's hooks, as its runtime ran it in the room: read as lup's event, the agent told what waits for them, a subagent's call to lup's own tools stamped with their conversation.

        What waits is told at a session's or a turn's start and at a call's
        end, never at a call's start: told there, it would reach the model
        only as the call returns, and a call waiting on the inbox would hold
        on news its own start had taken.

        Raise `RefusedError` where the session isn't one lup started, or its
        runtime doesn't read the payload as one of the hook's.
        """
        session = self.kept().get(by.session)
        if session is None:
            message = "the room's session isn't one lup started"
            raise RefusedError(message)
        runtime = named(session.runtime)
        payload = given.payload.encode()
        try:
            heard = runtime.hooks.heard(given.hook, payload, by.session)
        except (ValueError, ValidationError) as wrong:
            message = f"`{given.hook}` isn't read as one of {session.runtime}'s hooks: {wrong}"
            raise RefusedError(message) from wrong
        self.heard(session, heard.event)
        await self.kept_words(session, heard.event)
        await self.kept_conversation(
            session, heard.event, told_by_runtime=runtime.tells_subagent_ends
        )
        stamp = (
            Stamp(conversation=heard.conversation)
            if heard.ours and heard.conversation is not None
            else None
        )
        match heard.event:
            case TurnStarted() | CallFinished() | SessionStarted():
                waiting = await self.telling(session, heard.event.agent)
            case _:
                waiting = ""
        heeded = (
            Heeded()
            if heard.event is None
            else await Carrying.heard(
                Hearing(
                    repository=session.repository,
                    session=session.session,
                    event=type(heard.event).__name__,
                    given=heard.event.model_dump(mode="json"),
                )
            )
        )
        told = "\n\n".join(each for each in [*heeded.told, waiting] if each)
        answer = Answer(stamp=stamp, told=told, refused=heeded.refused)
        return runtime.hooks.answered(given.hook, payload, answer)

    async def kept_words(self, session: Session, event: Happened | None) -> None:
        """Say in the inbox that a conversation's turn started, or ended, keeping its last words of it, which answer what the operator told them since their last: what shows the agent at work, or not."""
        match event:
            case TurnStarted(agent=agent):
                await Inboxes.turn_started(
                    Ending(repository=session.repository, agent=agent)
                )
            case (
                TurnEnded(agent=agent, said=said)
                | ConversationEnded(agent=agent, said=said)
            ):
                await Inboxes.turn_ended(
                    Ended(repository=session.repository, agent=agent, text=said or "")
                )
            case _:
                pass

    async def kept_conversation(
        self, session: Session, event: Happened | None, *, told_by_runtime: bool
    ) -> None:
        """Say in the inbox that a subagent's conversation ended, told to whoever spawned them as their runtime does or doesn't tell them itself (`told_by_runtime`); at any other event of theirs, that they're running again, where they'd ended.

        A runtime may say a subagent's conversation started only as it's made,
        as Codex does, so a later turn of theirs shows only in the hooks it
        runs.
        """
        own = Agent.of(session.session)
        match event:
            case ConversationEnded(agent=agent):
                await Inboxes.agent_ended(
                    Finishing(
                        repository=session.repository,
                        agent=agent,
                        told_by_runtime=told_by_runtime,
                    )
                )
            case SessionEvent(agent=agent) if agent != own:
                await Inboxes.agent_started(
                    Ending(repository=session.repository, agent=agent)
                )
            case _:
                pass

    async def telling(self, session: Session, agent: Agent) -> str:
        """Return what waits for `agent`, told them once: each item whole, or, where they're more than a hook tells at once, each named, for `inbox` to read whole."""
        told = await Inboxes.told(Ending(repository=session.repository, agent=agent))
        whole = "\n\n".join(each.said() for each in told.items)
        if len(whole) <= self.module.told_beside_a_hook:
            return whole
        return "\n".join(
            f"{each.tag()}{len(each.text)} characters, read whole with `inbox` and number {each.number}</item>"
            for each in told.items
        )

    def heard(self, session: Session, event: Happened | None) -> None:
        """Keep what a session's event says of it: the runtime's id at its start, and whether its own conversation has a turn under way."""
        run = self.running.get(session.session)
        own = Agent.of(session.session)
        match event:
            case SessionStarted(known_as=known_as) if known_as != session.known_as:
                self.keep(session.model_copy(update={"known_as": known_as}))
            case TurnStarted(agent=agent) if run is not None and agent == own:
                run = run.model_copy(update={"busy": True})
            case TurnEnded(agent=agent) if run is not None and agent == own:
                run = run.model_copy(update={"busy": False})
            case SessionEnded():
                run = None
            case _:
                pass
        if run is not None and session.session in self.running:
            stamped = run.model_copy(
                update={"heard": asyncio.get_running_loop().time()}
            )
            self.running = {**self.running, session.session: stamped}

    @lup.on(Starting)
    async def swept(self, starting: Starting) -> None:
        """Look at each session every `sweeping`, as long as the part runs: one whose holder is gone is taken for stopped, one idle with something told for it is woken, one idle past its idle time is ended, and one not running with something for it is started again."""
        del starting
        while True:
            await asyncio.sleep(self.sweeping.total_seconds())
            await self.sweep()

    async def sweep(self) -> None:
        """Look at each session once, as the sweep does."""
        kept = self.kept()
        for session, run in list(self.running.items()):
            each = kept.get(session)
            if each is None:
                continue
            try:
                standing = await self.ordered(session, Order(order="standing"))
            except RefusedError:
                await self.gone(each)
                continue
            idle = timedelta(seconds=asyncio.get_running_loop().time() - run.heard)
            if not standing.busy and standing.up and idle > self.module.session_idle:
                await self.ended(each)
        repositories = list(dict.fromkeys(each.repository for each in kept.values()))
        for repository in repositories:
            untold = await Inboxes.untold(Untelling(repository=repository))
            for agent in untold.agents:
                each = kept.get(agent.session)
                if each is None or agent != Agent.of(each.session):
                    continue
                await self.woken(each)

    async def woken(self, session: Session) -> None:
        """Start a turn of a session's own conversation on what waits for it: where it runs idle, at once; where it isn't running, once it's started again, its conversation resumed."""
        run = self.running.get(session.session)
        if run is not None and run.busy:
            return
        if run is None:
            if session.known_as is None:
                return
            try:
                self.limited(session.repository)
                await self.opened(
                    session,
                    Begin(
                        begun="resume",
                        session=session.session,
                        known_as=session.known_as,
                    ),
                )
            except RefusedError:
                return
            started = self.kept().get(session.session, session)
            self.keep(started.model_copy(update={"ended": False}))
            await Inboxes.agent_started(
                Ending(repository=session.repository, agent=Agent.of(session.session))
            )
        told = await Inboxes.told(
            Ending(repository=session.repository, agent=Agent.of(session.session))
        )
        if not told.items:
            return
        text = "\n\n".join(each.said() for each in told.items)
        await self.ordered(
            session.session,
            Order(order="turn", text=f'<channel source="lup">\n{text}\n</channel>'),
        )
        woke = self.running.get(session.session)
        if woke is not None:
            stamped = woke.model_copy(
                update={"busy": True, "heard": asyncio.get_running_loop().time()}
            )
            self.running = {**self.running, session.session: stamped}

    async def gone(self, session: Session) -> None:
        """Take a session whose holder is gone for stopped: its room stopped, where it still runs, and calls from it refused from then on."""
        run = self.running.get(session.session)
        if run is None:
            return
        await Rooms.closed(Named(name=run.container))
        await Carrying.left(Leaving(session=session.session))
        self.running = {
            each: kept for each, kept in self.running.items() if each != session.session
        }
