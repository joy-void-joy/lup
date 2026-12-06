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
time is ended, its room stopped; one that stopped under its agent, its holder
gone or its room stopped by the machine's restart, is said to the inbox once,
so an agent of it who was at work or waiting reads interrupted rather than
still at it (`told_stopped`); and one not running with something for it is
started again, its whole conversation resumed, so a reply always reaches it
(`README.md` here). Where lup can't, the operator is told why once, in an item
in the agent's name that waits on them until lup gets past it, the session
started again or a later turn carrying what waits for it (`SessionFailed`);
what fails for one session never stops the sweep for the others.

A conversation lup didn't start, as one the second lup ran, goes on in a
session of lup's where the operator takes it over (`lup spawn NAME --resume
ID --worktree PATH`, `taken_over`): in the worktree it ran in, since a runtime
may find a conversation's record by the directory it runs in, and under the
runtime's id for it as lup's, so the agent a conversion of the second lup's
inbox made of it is this session's. It goes on only from a record the
project's rooms keep, and never while the second lup still writes it.
"""

import asyncio
import itertools
import logging
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import ClassVar, Literal

import platformdirs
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
from lup.inbox.records import Item
from lup.inbox.said import (
    Ended,
    Ending,
    Finishing,
    Gone,
    Posting,
    Settling,
    Untelling,
    Woke,
)
from lup.inbox.said import Naming as Named2
from lup.machine.carrying import (
    Carrying,
    Hearing,
    Leaving,
    Naming,
    SessionRoom,
    Visiting,
)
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
from lup.machine.sessions.second_lup import writing
lazy from lup.machine.module import Hosting

log = logging.getLogger(__name__)
"""What the sessions say in the machine's log: a look of the sweep's failing, once per cause."""


class Stretch(Model):
    """One stretch of a session, from its runtime's start to its end: when it began, how, where, in which room, on which account."""

    began: datetime
    """When it began, an aware time."""
    begun: Literal["start", "resume", "fork"]
    worktree: Path
    container: str
    account: str


class SessionFailed(Item):
    """Something lup couldn't do for a session, as starting it again for a reply to it, said in its agent's name: it waits on the operator until lup gets past it, starting the session again or ordering a later turn carrying what waits for it, which settles it, telling nobody (`Sessions.recovered`)."""

    kind: str = "machine:session-failed"

    def waits(self) -> bool:
        """Say it waits on the operator: what was for the session isn't reaching it."""
        return True


class Failed(Model):
    """Why lup last couldn't do something for a session, as the operator was told, and the item telling them."""

    why: str
    item: int


def said(error: Exception) -> str:
    """Return what `error` says, as the operator is told it: a refusal's words alone, anything else's with its type, since it's a bug's."""
    if isinstance(error, RefusedError):
        return str(error)
    return f"{type(error).__name__}: {error}"


class Renamed(Model):
    """The name a session was started under, which its project's inbox held already, so its agent took the first variant of it free: what its agent is told once (`Sessions.arriving`)."""

    asked: str
    """The name it was started under, its branch's where it got a new one."""
    concern: int | None = None
    """The number of the concern holding that name, where a concern does."""

    def told(self, name: str) -> str:
        """Return what the session's agent, called `name`, is told of it.

        >>> print(Renamed(asked="tab-fix", concern=12).told("tab-fix-2"))
        You're `@tab-fix-2` in lup's inbox, where `@tab-fix`, the name you were started under, was concern @12's already.
        """
        whose = (
            "another party's" if self.concern is None else f"concern @{self.concern}'s"
        )
        return (
            f"You're `@{name}` in lup's inbox, where `@{self.asked}`, the name you "
            f"were started under, was {whose} already."
        )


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
    """What it's called, as its agent is in the project's inbox, `@` citing
    them by it."""
    room: str = DEV
    """The project's room it runs in, by its name: `dev`, where it was started
    before rooms were."""
    account: str = "default"
    model: str | None = None
    effort: str | None = None
    ended: bool = False
    """Whether it was ended, by the operator or by its own `stop`, and not
    started again since: a reply starts it again."""
    moved_in: bool = False
    """Whether it was taken over from a conversation lup didn't start, and
    isn't told yet that it goes on in this lup: told once, at its first start
    here (`Sessions.arrived`)."""
    renamed: Renamed | None = None
    """The name it was started under, where its project's inbox held it
    already, as its agent isn't told yet that they're called otherwise: told
    once (`Sessions.arriving`)."""
    stretches: list[Stretch] = []
    """Each stretch it ran, in order."""
    failed: Failed | None = None
    """Why lup last couldn't do something for it, as the operator was told
    once (`Sessions.failed`), until lup gets past it (`Sessions.recovered`)."""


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
    room on the project side, from the commit the project runs. With `resume`,
    the one the conversation ran in, by its whole path."""
    start: Name | None = None
    """The branch a new worktree in `dev` starts from: `dev`, unless it says
    another. A project-side session starts from the commit the project runs,
    and is refused one."""
    resume: uuid.UUID | None = None
    """The runtime's id for a conversation lup didn't start, as one the second
    lup ran, to go on with in this session rather than start one: taken over
    in `worktree`, whose record of it the project's rooms keep, where the
    second lup doesn't run it."""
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


class NameTaken(Done):
    """The name a session was started under, which its project's inbox held already: it's called the first variant of it free, as the start's line says."""

    line: ClassVar[str] = "{asked} was another's name in the project's inbox already"
    asked: str


class SessionBegun(Done):
    """A session started, in a room of its own, held by lup: why it's called otherwise than asked, where it is, and how many files its room hides, said under its line, each named in its data."""

    line: ClassVar[str] = (
        "started {name} in the room {room}, a {runtime} session in {worktree}"
    )
    name: str
    """What it's called, as its agent is in the project's inbox."""
    agent: Agent
    """Its own agent, whom a project's code keeps it by."""
    room: str
    runtime: str
    worktree: Path
    taken: NameTaken | None = None
    """The name it was started under, where the project's inbox held it
    already."""
    hid: RoomHid | None = None
    """How many its room hides, where it hides any."""
    hidden: list[Hidden] = []
    """What its room hides of the repository, each with why (`Roomed.hidden`)."""


class SessionTakenOver(Done):
    """A conversation lup didn't start, going on in a session of lup's, in the worktree it ran in: how many files its room hides said under its line, each named in its data."""

    line: ClassVar[str] = (
        "took {name} over, going on in the room {room} in {worktree}: close any "
        "terminal of the second lup's still running it"
    )
    name: str
    agent: Agent
    """Its own agent, the conversation's, whom the inbox knows by its id."""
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
    waking: list[str] = []
    """The sessions, by lup's id, a turn waking them on what waits is being
    ordered for (`woken`), from before one not running is started again: what
    waits is the turn's to tell, so their own agent's hooks tell none of it
    meanwhile."""
    told_gone: list[str] = []
    """The sessions, by lup's id, the inbox was told have stopped, each once
    since it last ran (`told_stopped`): none as the machine's parts start, so
    the first sweep tells it of every session the machine ran before, whose
    rooms its start stopped."""
    sweeping: timedelta = timedelta(seconds=2)
    """How often the sweep looks at each session."""
    failing: str | None = None
    """What the sweep's last look failed with, said in the machine's log: the
    same isn't said again until a look goes; none where the last went."""
    arrived: str = (
        "This conversation goes on in lup-next, the third lup, in a room of its "
        "own on the same worktree: the second lup no longer holds it. What it "
        "gave you earlier in this conversation isn't here, `lup-dev`, its tools "
        "and its guidance: your tools are lup-next's, as your list of tools "
        "says, `lup --help` lists its commands, and the operator reads you and "
        "answers through lup-next's inbox."
    )
    """What a session taken over from a conversation lup didn't start is told
    once, beside its first start here: that it goes on in this lup, and that
    what the one it left gave it isn't here."""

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
    async def launch(
        self, starting: NewSession, by: Operator
    ) -> SessionBegun | SessionTakenOver:
        """Start a session here, or take one over from the second lup.

        It runs in a room of its own, held by lup. `lup spawn tab-fix --prompt
        "fix the tabs"` in a worktree starts `@tab-fix` on that worktree's
        project, in its `dev` room, its first turn those words; `--room
        project` starts it on the project side instead. Without `--prompt` it
        starts idle, for `lup tell` to say the first thing. Refused where the
        project isn't running or has no such room, the runtime isn't one lup
        holds, the limit on sessions running is reached, or its room doesn't
        start.

        `--resume ID --worktree PATH` takes over the conversation the runtime
        calls `ID` instead, in the worktree it ran in, as `@tab-fix`: end the
        second lup's launch of it first (`lup-dev spawn end LAUNCH`, or close
        its terminal), since two processes writing one conversation branch its
        record. Refused where the project's rooms keep no record of it run
        there, or where the second lup still writes it (`taken_over`).
        """
        del by
        if starting.resume is not None:
            return await self.taken_over(starting)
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

        It's called as `starting` says, its new worktree and branch too; but
        where the project's inbox holds that name already, as a concern's or
        another party's, which `@` would cite in its place, its agent and the
        session are called the first variant of it free (`name-2`), which
        its agent is told once (`arriving`). It's named once its room has
        started, so a start that fails names no agent.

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
        naming = await Inboxes.agent_named(
            Named2(
                repository=kept.repository,
                agent=Agent.of(session),
                name=kept.name,
                spawner=spawner,
                room=room.name,
                free=True,
            )
        )
        called = naming.name or name
        if called != name:
            now = self.kept().get(session, kept)
            renamed = Renamed(asked=name, concern=naming.concern)
            self.keep(now.model_copy(update={"name": called, "renamed": renamed}))
        if starting.prompt:
            await self.ordered(session, Order(order="turn", text=starting.prompt))
        return SessionBegun(
            name=called,
            agent=Agent.of(session),
            room=room.name,
            runtime=starting.runtime,
            worktree=worktree,
            taken=NameTaken(asked=name) if called != name else None,
            hid=RoomHid(count=len(run.hidden)) if run.hidden else None,
            hidden=run.hidden,
        )

    async def taken_over(self, starting: NewSession) -> SessionTakenOver:
        """Go on with the conversation `starting.resume` names, one lup didn't start, in a session of lup's in the worktree it ran in, named as `starting` says.

        lup's id for the session is the runtime's for the conversation, so the
        agent a conversion of the second lup's inbox made of it under that id
        is this session's: named as `starting` says, what they held theirs
        again. It's told once, at its first start here, that it goes on in
        this lup (`arrived`), and its first turn is `starting.prompt`, where
        given.

        Raise `RefusedError` where no worktree is named by its whole path, or
        it isn't there, or a branch to start from is given; where lup holds
        the conversation already; where the project's rooms keep no record of
        it run in that worktree; where a launch of the second lup's still
        writes it; where the name is another party's; or as `begun` does.
        """
        known_as = str(starting.resume)
        try:
            runtime = named(starting.runtime)
        except ValueError as unknown:
            raise RefusedError(str(unknown)) from unknown
        worktree = starting.worktree
        if worktree is None or not worktree.is_absolute():
            message = (
                "a conversation goes on in the worktree it ran in: name it by its "
                "whole path, `--worktree`"
            )
            raise RefusedError(message, about=[known_as])
        if not worktree.is_dir():
            message = f"{worktree} isn't there for `{known_as}` to go on in"
            raise RefusedError(message, about=[known_as])
        if starting.start is not None:
            message = (
                "a conversation goes on in the worktree it ran in, started from "
                f"no branch: `{starting.start}` starts nothing here"
            )
            raise RefusedError(message, about=[starting.start])
        held = next(
            (
                each
                for each in self.kept().values()
                if known_as in [each.session, each.known_as]
            ),
            None,
        )
        if held is not None:
            message = f"lup holds `{known_as}` already, as `{held.name}`: a reply starts it again"
            raise RefusedError(message, about=[held.name])
        located = await Projects.located(Locating(repository=starting.repository))
        room = self.room_of(located.opened.plan, starting.room)
        history = self.kept_by_rooms().history(located.opening.common, runtime.name)
        if runtime.resuming.resumable(history, worktree, known_as) is None:
            message = (
                f"{starting.repository}'s rooms keep no record of `{known_as}` run "
                f"in {worktree}: a conversation goes on from a record they keep"
            )
            raise RefusedError(message, about=[known_as])
        state = self.module.second_lup_state or platformdirs.user_state_path("lup")
        launch = writing(state, runtime.name, known_as)
        if launch is not None:
            message = (
                f"the second lup's launch `{launch}` still runs `{known_as}`, and "
                "two processes writing one conversation branch its record: end it "
                f"there first (`lup-dev spawn end {launch}`, or close its terminal)"
            )
            raise RefusedError(message, about=[known_as, launch])
        self.limited(starting.repository)
        agent = Agent.of(known_as)
        await Inboxes.agent_named(
            Named2(
                repository=starting.repository,
                agent=agent,
                name=starting.name,
                room=room.name,
            )
        )
        kept = Session(
            session=known_as,
            repository=starting.repository,
            common=located.opening.common,
            runtime=runtime.name,
            known_as=known_as,
            worktree=worktree,
            name=starting.name,
            room=room.name,
            model=starting.model,
            effort=starting.effort,
            moved_in=True,
        )
        self.keep(kept)
        run = await self.opened(
            kept, Begin(begun="resume", session=known_as, known_as=known_as)
        )
        await Inboxes.agent_started(Ending(repository=kept.repository, agent=agent))
        if starting.prompt:
            await self.ordered(known_as, Order(order="turn", text=starting.prompt))
        return SessionTakenOver(
            name=kept.name,
            agent=agent,
            room=room.name,
            runtime=runtime.name,
            worktree=worktree,
            hid=RoomHid(count=len(run.hidden)) if run.hidden else None,
            hidden=run.hidden,
        )

    def kept_by_rooms(self) -> Kept:
        """Return where rooms keep what they share across sessions: each project's history, and each account's logins."""
        if self.module.rooms_keep is None:
            return Kept()
        return Kept(data=self.module.rooms_keep)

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

        It returns once the room has started, whether or not it has connected
        yet: a turn ordered then is kept by the holder until it has
        (`lup.machine.environment.sessions.holder`). The room is told its project's guidance, then each tool its agent may
        call that no section names, by its name and summary, from what its
        tool server will offer it, the machine's own tools among them, which
        no module of the project serves (`Guidance.offering`). Raise
        `RefusedError` where either doesn't start.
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
        try:
            await Carrying.seated(
                SessionRoom(
                    repository=session.repository,
                    session=session.session,
                    room=room.name,
                    container=container,
                    directory=sockets,
                )
            )
            offered = await Carrying.offered(Visiting(directory=sockets))
            told = guidance.offering(offered.plan.tools_for(type(offered.by).__name__))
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
                    guidance=told.text(),
                    account=session.account,
                    packages=located.opened.plan.roomed(),
                    secret_files=located.opened.plan.secret_files,
                    caches=located.opened.plan.caches,
                    declaration=located.opening.declaration,
                    serving=[
                        each.named() for each in located.opened.plan.served_in(room)
                    ],
                    code=None if room.side == "dev" else located.opened.root,
                    lent=located.opened.plan.lent,
                    kept=self.kept_by_rooms(),
                )
            )
        except Exception:
            await self.abandoned(session.session, control)
            raise
        run = Run(
            container=container,
            sockets=sockets,
            hidden=roomed.hidden,
            control=control,
            heard=asyncio.get_running_loop().time(),
        )
        self.running = {**self.running, session.session: run}
        self.told_gone = [each for each in self.told_gone if each != session.session]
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

    async def abandoned(self, session: str, control: Path) -> None:
        """End the holder listening on `control`, started for a session whose room then didn't start, and forget the room: so starting it again starts afresh, rather than beside a holder still waiting for its room.

        A holder gone already has nothing left to end: the failure that
        abandoned it is what's raised, and what's told.
        """
        try:
            await self.ordered_at(control, Order(order="end"))
        except RefusedError:
            pass
        await Carrying.left(Leaving(session=session))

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
        return await self.ordered_at(run.control, order)

    async def ordered_at(self, control: Path, order: Order) -> Standing:
        """Tell the holder listening on `control` `order`, and return where its session stands after.

        Raise `RefusedError` where its holder doesn't answer.
        """
        answered = await self.holder.ran(
            *self.running_holder,
            "order",
            str(control),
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
        on news its own start had taken. It's taken last, once the event's
        hearers have answered, so a hook failing before its answer leaves it
        untold.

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
        match heard.event:
            case TurnStarted() | CallFinished() | SessionStarted():
                waiting = await self.telling(session, heard.event.agent)
            case _:
                waiting = ""
        arriving = self.arriving(session, heard.event)
        told = "\n\n".join(each for each in [arriving, *heeded.told, waiting] if each)
        answer = Answer(stamp=stamp, told=told, refused=heeded.refused)
        return runtime.hooks.answered(given.hook, payload, answer)

    def arriving(self, session: Session, event: Happened | None) -> str:
        """Return what a session is told once, at the first hook of its own conversation telling it anything once it's due (its start, a turn's, a call's end): that it goes on in this lup, where it was taken over (`arrived`); what its agent is called, where the name it was started under was taken (`Renamed`). Nothing at any other event, or once told.

        A session taken over is due its word before it starts, so it's told
        beside the start, and stays in the conversation, as a runtime keeps
        what a session's start is told in its record and replays it on a
        resume (Claude Code's and Codex's docs, read 2026-10-16; the second
        lup's `docs/field-notes.md`, *A conversation resumed in a later
        launch*), whatever starts its first turn. A session is named once its
        room has started (`begun`), which its start's hook may come before:
        what it's called is told at the first hook after.
        """
        match event:
            case (
                SessionStarted(agent=agent)
                | TurnStarted(agent=agent)
                | CallFinished(agent=agent)
            ) if agent == Agent.of(session.session):
                pass
            case _:
                return ""
        if not session.moved_in and session.renamed is None:
            return ""
        now = self.kept().get(session.session, session)
        told = [
            *([self.arrived] if now.moved_in else []),
            *([] if now.renamed is None else [now.renamed.told(now.name)]),
        ]
        if told:
            self.keep(now.model_copy(update={"moved_in": False, "renamed": None}))
        return "\n\n".join(told)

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
        """Return what waits for `agent`, told them once: each item whole, or, where they're more than a hook tells at once, each named, for `inbox` to read whole.

        Nothing while a turn waking the session's own agent is ordered
        (`waking`): that turn carries what waits, and its own start's hook
        would tell it again.
        """
        if agent == Agent.of(session.session) and session.session in self.waking:
            return ""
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
        """Look at each session every `sweeping`, as long as the part runs: one whose holder is gone is taken for stopped, one idle with something told for it is woken, one idle past its idle time is ended, one stopped is said to the inbox once (`told_stopped`), and one not running with something for it is started again.

        A look that fails ends nothing: the next looks again. Looks fail as
        the machine starts, since its own parts start before the store's
        container, where the inbox runs, and a call to the inbox is refused
        until that's up; a failure ending the sweep would leave every reply to
        a session idle or stopped unheard from then on. What a look fails with
        is said in the machine's log once, until a look goes.
        """
        del starting
        while True:
            await asyncio.sleep(self.sweeping.total_seconds())
            try:
                await self.sweep()
            except Exception as failed:
                why = f"{type(failed).__name__}: {failed}"
                if why != self.failing:
                    log.warning("lup's sweep couldn't look at the sessions: %s", why)
                self.failing = why
            else:
                self.failing = None

    async def sweep(self) -> None:
        """Look at each session once, as the sweep does.

        Each session is looked at on its own: what fails for one, a holder
        that doesn't answer or a room that doesn't start, is told the
        operator once (`failed`), and the sweep goes on with the others, as
        it does at its next look.
        """
        kept = self.kept()
        for session, run in list(self.running.items()):
            each = kept.get(session)
            if each is None:
                continue
            try:
                await self.looked_at(each, run)
            except Exception as error:
                await self.failed(each, f"look at {each.name}", said(error))
        await self.told_stopped(kept)
        repositories = list(dict.fromkeys(each.repository for each in kept.values()))
        for repository in repositories:
            untold = await Inboxes.untold(Untelling(repository=repository))
            for agent in untold.agents:
                each = kept.get(agent.session)
                if each is None or agent != Agent.of(each.session):
                    continue
                doing = (
                    f"wake {each.name}"
                    if each.session in self.running
                    else f"start {each.name} again"
                )
                try:
                    await self.woken(each)
                except Exception as error:
                    await self.failed(each, doing, said(error))

    async def told_stopped(self, kept: dict[str, Session]) -> None:
        """Tell the inbox of each of `kept` not running and not told yet since it last ran, as one whose holder went away, or whose room the machine's start stopped: each of its agents with a turn under way, or holding on a wait, reads interrupted (`Inboxes.sessions_gone`).

        A session starting meanwhile, not running yet, is told too, which
        changes nothing, its agent having no turn under way; it isn't kept as
        told where it runs once the inbox has heard, so it's told once it
        stops.
        """
        stopped = [
            each
            for each in kept.values()
            if each.session not in self.running and each.session not in self.told_gone
        ]
        for repository in dict.fromkeys(each.repository for each in stopped):
            sessions = [
                each.session for each in stopped if each.repository == repository
            ]
            await Inboxes.sessions_gone(Gone(repository=repository, sessions=sessions))
            told = [each for each in sessions if each not in self.running]
            self.told_gone = [*self.told_gone, *told]

    async def looked_at(self, session: Session, run: Run) -> None:
        """Look at a running session once: one whose holder doesn't answer is taken for stopped, one idle past its idle time is ended."""
        try:
            standing = await self.ordered(session.session, Order(order="standing"))
        except RefusedError:
            await self.gone(session)
            return
        idle = timedelta(seconds=asyncio.get_running_loop().time() - run.heard)
        if not standing.busy and standing.up and idle > self.module.session_idle:
            await self.ended(session)

    async def woken(self, session: Session) -> None:
        """Start a turn of a session's own conversation on what waits for it: where it runs idle, at once; where it isn't running, once it's started again, its conversation resumed (`resumed`).

        What waits is told once the turn carrying it is ordered, never
        before: a start or a turn that fails leaves it untold, for the next
        turn that starts to carry, once. Until then its own agent's hooks
        tell none of it (`waking`), the turn's own start among them. Once it's
        ordered, what told the operator lup couldn't reach the session is
        settled (`recovered`): what it was about reaches it.

        Raise `RefusedError` where it can't be started again, or its holder
        doesn't answer the turn.
        """
        run = self.running.get(session.session)
        if run is not None and run.busy:
            return
        agent = Agent.of(session.session)
        self.waking = [*self.waking, session.session]
        try:
            if run is None:
                await self.resumed(session)
            waiting = await Inboxes.waking(
                Ending(repository=session.repository, agent=agent)
            )
            if not waiting.items:
                return
            text = "\n\n".join(each.said() for each in waiting.items)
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
            await Inboxes.woke(
                Woke(
                    repository=session.repository,
                    agent=agent,
                    items=[each.number for each in waiting.items],
                )
            )
            await self.recovered(session, f"woke {session.name}")
        finally:
            self.waking = [each for each in self.waking if each != session.session]

    async def resumed(self, session: Session) -> None:
        """Start a session that isn't running again, its whole conversation resumed: what told the operator it couldn't be is settled (`recovered`).

        Raise `RefusedError` where its runtime never said its id for it, so
        there's no conversation to resume, past the limits on sessions
        running, or where its holder or room doesn't start (`opened`).
        """
        if session.known_as is None:
            message = (
                f"{session.runtime} never said its id for {session.name}'s "
                "conversation, so there's none to resume"
            )
            raise RefusedError(message, about=[session.name])
        self.limited(session.repository)
        await self.opened(
            session,
            Begin(begun="resume", session=session.session, known_as=session.known_as),
        )
        started = self.kept().get(session.session, session)
        self.keep(started.model_copy(update={"ended": False}))
        await self.recovered(started, f"started {session.name} again")
        await Inboxes.agent_started(
            Ending(repository=session.repository, agent=Agent.of(session.session))
        )

    async def failed(self, session: Session, doing: str, why: str) -> None:
        """Tell the operator lup couldn't `doing` for a session, and `why`, once: in an item in its agent's name, waiting on them, which a later cause settles, and so does lup getting past it (`recovered`), each telling nobody."""
        now = self.kept().get(session.session, session)
        told = f"lup couldn't {doing}: {why}"
        if now.failed is not None and now.failed.why == told:
            return
        posted = await Inboxes.post(
            Posting.of(
                SessionFailed,
                by=Agent.of(session.session),
                repository=session.repository,
                text=told,
            )
        )
        self.keep(
            now.model_copy(update={"failed": Failed(why=told, item=posted.number)})
        )
        if now.failed is not None:
            await Inboxes.settle(
                Settling(
                    repository=session.repository,
                    item=now.failed.item,
                    text=f"a later cause, @{posted.number}",
                    told=False,
                )
            )

    async def recovered(self, session: Session, text: str) -> None:
        """Settle what told the operator lup couldn't do something for a session, where it did, once lup has got past it, saying `text`: it started the session again, or ordered a turn carrying what waits for it.

        It's settled telling nobody (`Settling.told`): its agent never read
        the item, which was the operator's, and what came of it, told them,
        would wake them for nothing.
        """
        now = self.kept().get(session.session, session)
        if now.failed is None:
            return
        self.keep(now.model_copy(update={"failed": None}))
        await Inboxes.settle(
            Settling(
                repository=session.repository,
                item=now.failed.item,
                text=text,
                told=False,
            )
        )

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
