"""`Carrying`: the machine's part deciding where each call goes, and who it's by, from the socket it came in on.

Each container lup starts gets a directory of sockets of its own, mounted at
`/run/lup` in it: `calling.sock`, which it calls out through, and
`listening.sock`, which it answers calls on. Who a call is by is this part's
word, from the directory it came in on, never what the call says: a project's
container is its project's `Codebase`, the container of a part one for the
whole machine is `Machinewide`, a session's room is that session's `Agent`,
the operator's directory is the `Operator`. A room may say which of
its session's conversations calls, a subagent's, and nothing else of who it
is. Every socket is a file in a directory no other container mounts,
never an abstract socket, which rooms, sharing the machine's network, could
reach (`README.md` here, *Carrying*).

The sockets themselves, binding and forwarding, are the environment's
(`lup.machine.environment.machine`), told of each directory as it's made
(`Listens`); this part keeps where each part runs and decides each route.
"""

import asyncio
import hashlib
from abc import ABC, abstractmethod
from datetime import timedelta
from pathlib import Path

from pydantic import Field, JsonValue, TypeAdapter, ValidationError

import lup
from lup.core.doors.door import RefusedError
from lup.core.doors.events import Heeded, Unheard
from lup.core.doors.parties import Agent, Codebase, Machine, Machinewide, Operator
from lup.core.doors.parts import Part, Runtime
from lup.core.errors import LupError
from lup.core.running.plan import DEV, Name, PartPlan, Plan
from lup.core.running.wire import (
    Answered,
    Call,
    Caller,
    CommandCalled,
    EventCalled,
    Offer,
    Reply,
    ServiceCalled,
    ToolCalled,
    ViewCalled,
    read,
)
from lup.core.types import Model
from lup.inbox.part import Inboxes
from lup.inbox.records import Item
from lup.inbox.said import Posting

REPLIED = TypeAdapter[Reply](Reply)


class Placement(Model):
    """A container lup started for a project's parts: their names, and its directory of sockets."""

    repository: Name
    """The project whose code it runs, as lup names it."""
    parts: list[str]
    """The parts it runs, each `module.Part`."""
    container: str
    directory: Path
    """Its sockets' directory on the machine, mounted at `/run/lup` in it."""

    def listening(self) -> Path:
        """Return the socket it answers calls on."""
        return self.directory / "listening.sock"

    def calling(self) -> Path:
        """Return the socket it calls out through."""
        return self.directory / "calling.sock"


class SessionRoom(Model):
    """A session's room, as `Carrying` vouches for what calls from it: the project it works on, the session it's for, the project's room it's in, and its directory of sockets."""

    repository: Name
    """The project the session works on, as lup names it."""
    session: str
    """lup's id for the session, whose agent every call from it is by."""
    room: str = DEV
    """The project's room the session is in, by its name, whose modules alone
    hear its events and serve it tools."""
    container: str
    directory: Path
    """Its sockets' directory on the machine, mounted at `/run/lup` in it."""


class Leaving(Model):
    """A session's room that stopped, by its session."""

    session: str


class Vouched(Model):
    """Who a call is by, as the socket it came in on says, the project it's of (theirs, where the operator names one), and the project's room it came from, where it's a session's."""

    by: Caller
    repository: str | None
    room: str | None = None


class Placing(Model):
    """Where a project's parts run, as they're started: its plan, and each container."""

    repository: Name
    plan: Plan
    placements: list[Placement]


class Arrival(Model):
    """A call come in on a socket: the directory it came in on, and the call as it was sent."""

    directory: Path
    call: Call
    repository: str | None = None
    """The project the operator's call is for, where it's theirs: the one
    whose repository their `lup` runs in. A container's own project is the
    container's, whatever this says."""


class Visiting(Model):
    """A question of what the caller may call, come in on a socket: the directory it came in on, and the project the operator asks about, where it's theirs."""

    directory: Path
    repository: str | None = None


class Aiming(Model):
    """A service call the machine's own parts make, to a part that doesn't run on the machine: the service, and the project it names, where it names one."""

    service: str
    project: Name | None = None


class Aimed(Model):
    """Where such a call goes: the socket of the container whose part answers it."""

    to: Path


class Route(Model):
    """Where a call goes, and the call as it's carried, its `by` this part's word."""

    to: Path | None
    """The socket of the container whose part answers it; none where the
    machine's own parts do."""
    call: Call
    container: str | None = None
    """The project's container answering it, by its name, where one does: it
    answers the call until whoever carries it says it's delivered
    (`Carrying.delivered`), which a container a newer opening replaced is
    stopped after."""


class Delivered(Model):
    """A call carried to a project's container, answered or cut: one fewer it answers."""

    container: str


class Draining(Model):
    """Containers to wait on until none answers a call, and how long at most."""

    containers: list[str]
    within: timedelta


class Drained(Model):
    """The containers still answering a call as a wait on them ended: none where each came to answer none in time."""

    left: list[str] = []


class Naming(Model):
    """A container to give a directory of sockets, by its name."""

    container: Name


class Directory(Model):
    """A container's directory of sockets on the machine."""

    path: Path


class Listens(ABC):
    """What listens on each directory's calling socket where the machine's parts run: the environment's, binding a socket file there and answering what comes in as `Carrying` routes it."""

    @abstractmethod
    async def listened(self, directory: Path) -> None:
        """Listen on `directory`'s calling socket from now on."""


class Forwards(ABC):
    """What carries a message from the machine to the socket a container answers on: the environment's, set where the machine's parts run."""

    @abstractmethod
    async def forwarded(self, socket: Path, text: bytes) -> bytes:
        """Send `text` on `socket` and return the answer.

        Raise `OSError` where nothing answers there.
        """


class Hearing(Model):
    """A session's event, for every part of its project hearing it: the project, the session, and the event, by its class's name, with its facts."""

    repository: str
    session: str
    event: str
    given: JsonValue


class Telling(Model):
    """A part's own event come in on a container's socket: the directory it came in on, and the event's class, by its name, with its facts."""

    directory: Path
    event: str
    given: JsonValue


class Missed(Model):
    """A part of a project that didn't hear an event its project's code fired, and why, as the operator was told it."""

    repository: str
    part: str
    """The part, `module.Part`."""
    why: str


class EventUnheard(Item):
    """An event a project's code fired that lup refused, as a part hearing it didn't hear it, and why, as the operator is told it: news, in lup's own name, since what keeps the part from hearing is theirs to look at, and there's nothing to answer."""

    kind: str = "machine:event-unheard"


def unplaced(part: PartPlan) -> str:
    """Say why `part`, which hears an event a project's code fired, isn't told it, no container of the project running it: the machine runs it, which a project's event never reaches; it waits on what it holds, which the operator gives; or it isn't running.

    >>> from lup.core.doors.parts import Holds
    >>> unplaced(PartPlan(module="private", part="Guard", holds=Holds(secrets=["key"])))
    "isn't running: it waits on a secret, or on what the machine lends it, which the operator gives"
    """
    if part.holds.machine or part.holds.shared:
        return (
            "is one the machine runs, which an event a project's code fires never "
            "reaches"
        )
    if part.apart():
        return (
            "isn't running: it waits on a secret, or on what the machine lends it, "
            "which the operator gives"
        )
    return "isn't running"


def unheard_in(
    hearing: list[str], why: str, detail: str, *, again: bool = False
) -> Heeded:
    """Return an event unheard by each part in `hearing`, one container's, for `why`, the operator reading `detail` beside it, each part hearing it there in a moment where `again`."""
    return Heeded(
        heard=[],
        unheard=[
            Unheard(part=each, why=why, detail=detail, again=again) for each in hearing
        ],
    )


class Carrying(Part, machine=True, shared=True, calls=[Inboxes]):
    """The machine's part deciding where each call goes, and who it's by, from the socket it came in on."""

    sockets: Runtime
    """Every directory of sockets, in memory: one per container, and the
    operator's."""
    listens: Listens | None = Field(default=None, exclude=True, repr=False)
    """What listens on each directory's socket as it's made: the
    environment's, set where the machine's parts run; none where calls are
    routed without sockets, as in a promise."""
    forwards: Forwards | None = Field(default=None, exclude=True, repr=False)
    """What carries an event to a container's socket: the environment's, set
    where the machine's parts run; none where nothing is carried, as in a
    promise."""
    plans: dict[str, Plan] = {}
    """Each project's plan, by its repository."""
    hosted: Plan = Field(default_factory=Plan)
    """The home repository's plan, its parts narrowed to those the machine
    runs, which every caller is offered beside its project's, its modules and
    looks among it: set where the machine's parts run."""
    placements: list[Placement] = []
    machinewide: list[Placement] = []
    """Each container running a part one for the whole machine that doesn't
    hold the machine, from the home repository's approved commit."""
    rooms: list[SessionRoom] = []
    """Each session's room that's running."""
    answering: dict[str, int] = {}
    """How many calls each project's container answers, by its name: routed to
    it, and not yet delivered."""
    changes: asyncio.Event = Field(default_factory=asyncio.Event)
    """Set as a container comes to answer one call fewer, then made anew: what
    a wait for a container to drain waits on."""
    missed: list[Missed] = []
    """Each part the operator was told didn't hear an event its project's code
    fired, with why, so each is told once while the machine runs (`tell`)."""

    def operator(self) -> Path:
        """Return the operator's directory of sockets, which no container mounts: a call coming in there is the operator's."""
        directory = self.sockets.path / "operator"
        directory.mkdir(mode=0o700, exist_ok=True)
        return directory

    @lup.service
    async def directory(self, naming: Naming, by: Machine) -> Directory:
        """Make a container's directory of sockets, its own, listened on from now on, and return it.

        It's named by a digest of the container's name, short, since a
        socket's path is limited to 108 bytes.
        """
        del by
        digest = hashlib.blake2b(naming.container.encode(), digest_size=8)
        directory = self.sockets.path / "containers" / digest.hexdigest()
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.listens is not None:
            await self.listens.listened(directory)
        return Directory(path=directory)

    @lup.service
    async def placed(self, placing: Placing, by: Machine) -> None:
        """Keep where a project's parts run, in place of where they ran before."""
        del by
        self.plans = {**self.plans, placing.repository: placing.plan}
        self.placements = [
            *[
                each
                for each in self.placements
                if each.repository != placing.repository
            ],
            *placing.placements,
        ]

    @lup.service
    async def sharing(self, placing: Placing, by: Machine) -> None:
        """Keep where the parts one for the whole machine that don't hold the machine run, each in a container of its own, in place of where they ran before."""
        del by
        self.machinewide = list(placing.placements)

    def machines(self, way: Way, call: Call) -> Route:
        """Route a call the machine answers: to the container of a part one for the whole machine that doesn't hold it, where the home repository's plan says one serves it, else to the machine's own parts, which refuse what none of them serves.

        Only the home repository's plan says which part is one for the whole
        machine: a project's plan claiming one is never followed. Where its
        container isn't running, as where podman isn't there and it runs in
        the machine's process, the machine answers, or refuses saying it isn't
        running.
        """
        serving = self.hosted.serving(way.door, way.name, way.module)
        if serving is None or serving.holds.machine or not serving.holds.shared:
            return Route(to=None, call=call)
        sharing = self.holding(serving.named())
        if sharing is None:
            return Route(to=None, call=call)
        return Route(to=sharing.listening(), call=call)

    @lup.service
    async def aimed(self, aiming: Aiming, by: Machine) -> Aimed:
        """Say where a service call the machine's own parts make goes, for a part that doesn't run on the machine: the container of a part one for the whole machine, as the home repository's plan says; else the container of the project the call names (`lup.within`) running the part serving it.

        Raise `RefusedError` where the part runs one per project and the call
        names none, the project named runs no part serving it, that part runs
        in each session's own room, or it isn't running.
        """
        del by
        machinewide = self.hosted.serving("service", aiming.service)
        if (
            machinewide is not None
            and machinewide.holds.shared
            and not machinewide.holds.machine
        ):
            sharing = self.holding(machinewide.named())
            if sharing is None:
                message = (
                    f"the service `{aiming.service}` is `{machinewide.named()}`'s, "
                    "one for the whole machine, which isn't running"
                )
                raise RefusedError(message)
            return Aimed(to=sharing.listening())
        if aiming.project is None:
            message = (
                f"the service `{aiming.service}` is served one per project: name "
                "which project's with `lup.within`"
            )
            raise RefusedError(message)
        plan = self.plans.get(aiming.project)
        serving = None if plan is None else plan.serving("service", aiming.service)
        if serving is None:
            message = f"{aiming.project} runs no part serving `{aiming.service}`"
            raise RefusedError(message)
        if serving.holds.room:
            message = (
                f"`{aiming.service}` is `{serving.named()}`'s, which runs in each "
                "session's own room, for its agent alone: the machine never calls it"
            )
            raise RefusedError(message)
        placement = next(
            (
                each
                for each in self.placements
                if each.repository == aiming.project and serving.named() in each.parts
            ),
            None,
        )
        if placement is None:
            message = f"{aiming.project}'s `{serving.named()}` isn't running"
            raise RefusedError(message)
        return Aimed(to=placement.listening())

    def holding(self, part: str) -> Placement | None:
        """Return the container running the part named `part` (`module.Part`) one for the whole machine; none where none does."""
        return next((each for each in self.machinewide if part in each.parts), None)

    @lup.service
    async def seated(self, room: SessionRoom, by: Machine) -> None:
        """Keep where a session's room is, in place of where it was before: every call from it is by that session's agent from now on."""
        del by
        self.rooms = [
            *[each for each in self.rooms if each.session != room.session],
            room,
        ]

    @lup.service
    async def left(self, leaving: Leaving, by: Machine) -> None:
        """Forget a session's room that stopped: a call coming in on its directory is refused from now on."""
        del by
        self.rooms = [each for each in self.rooms if each.session != leaving.session]

    @lup.service
    async def heard(self, hearing: Hearing, by: Machine) -> Heeded:
        """Carry a session's event to every part of its room's modules hearing it, in its project's containers and in the session's own room, and return what they answered: their words in that order, and the first refusal.

        A container that doesn't answer, as a room whose parts haven't
        started yet, is passed over.
        """
        del by
        plan = self.plans.get(hearing.repository)
        if plan is None or self.forwards is None:
            return Heeded()
        room = next(
            (each for each in self.rooms if each.session == hearing.session), None
        )
        furnished = plan.room(DEV if room is None else room.room)
        hearers = [
            each
            for each in plan.parts
            if hearing.event in each.hears
            and furnished is not None
            and each.module in furnished.modules
        ]
        sockets = [
            each.listening()
            for each in self.placements
            if each.repository == hearing.repository
            and any(part.named() in each.parts for part in hearers)
        ]
        if room is not None and any(part.holds.room for part in hearers):
            sockets = [*sockets, room.directory / "listening.sock"]
        call = EventCalled(
            event=hearing.event,
            given=hearing.given,
            by=Agent.of(hearing.session),
        )
        told: list[str] = []
        for socket in sockets:
            try:
                answer = await self.forwards.forwarded(
                    socket, call.model_dump_json().encode()
                )
                reply = read(answer, REPLIED)
            except OSError, LupError, ValidationError:
                continue
            if not isinstance(reply, Answered):
                continue
            heeded = Heeded.model_validate(reply.output)
            told = [*told, *heeded.told]
            if heeded.refused is not None:
                return Heeded(told=told, refused=heeded.refused)
        return Heeded(told=told)

    @lup.service
    async def fired(self, telling: Telling, by: Machine) -> Heeded:
        """Carry a part's own event to every part of its project hearing it in the project's other containers, and return what they answered: their words in that order, the parts that heard it, and the first refusal, after which none is told.

        Only a project's own code fires one, from its container, to its own
        project's parts alone; the container it came from told its own parts
        already. Every other part of its plan hearing it is accounted for, and
        one that doesn't hear it refuses it, since a check that didn't run lets
        nothing through (`Heeded.unheard`): one no container of the project
        runs, as one waiting on a secret, refuses it before any is told
        (`unplaced`); so does one whose container doesn't answer, which it may
        in a moment, as a container starting once the operator approves a
        commit doesn't yet, one whose container can't read it, and one its
        container says didn't hear it, failing as it heard it. The operator is
        told of each (`tell`). Raise `RefusedError` where the directory is no
        project's container.
        """
        del by
        vouched = self.vouched(telling.directory, None)
        repository = vouched.repository
        if not isinstance(vouched.by, Codebase) or repository is None:
            message = (
                f"`{telling.event}` is fired by a project's own code, from one of "
                "its containers, which this socket isn't"
            )
            raise RefusedError(message)
        plan = self.plans.get(repository)
        firing = next(
            (each for each in self.placements if each.directory == telling.directory),
            None,
        )
        hearers = [
            each
            for each in ([] if plan is None else plan.parts)
            if telling.event in each.hears
            and (firing is None or each.named() not in firing.parts)
        ]
        placed = {
            each.named(): next(
                (
                    placement
                    for placement in self.placements
                    if placement.repository == repository
                    and each.named() in placement.parts
                ),
                None,
            )
            for each in hearers
        }
        absent = [
            Unheard(part=each.named(), why=unplaced(each))
            for each in hearers
            if placed[each.named()] is None
        ]
        if absent:
            return await self.unheard(
                repository, telling.event, Heeded(heard=[]), absent
            )
        placements = list(
            {
                placement.container: placement
                for placement in placed.values()
                if placement is not None
            }.values()
        )
        call = EventCalled(event=telling.event, given=telling.given, by=vouched.by)
        answered = Heeded(heard=[])
        for placement in placements:
            hearing = [each for each, at in placed.items() if at == placement]
            there = await self.heard_in(placement, call, hearing)
            answered = answered.then(there)
            if there.unheard:
                return await self.unheard(
                    repository, telling.event, answered, there.unheard
                )
            if there.refused is not None:
                return answered
        return answered

    async def heard_in(
        self, placement: Placement, call: EventCalled, hearing: list[str]
    ) -> Heeded:
        """Carry an event to the container `placement` says, whose parts named in `hearing` hear it, and return what they answered, each of them accounted for: one its container doesn't say heard it, or each where its container doesn't answer or can't read it, didn't (`Heeded.unheard`). A container that doesn't say who heard it (`Heeded.heard`) is taken at its refusal alone."""
        container = placement.container
        try:
            if self.forwards is None:
                message = "nothing carries an event to a container here"
                raise RefusedError(message)
            answer = await self.forwards.forwarded(
                placement.listening(), call.model_dump_json().encode()
            )
        except OSError as lost:
            why = (
                f"doesn't answer in its container `{container}`: it may be starting, "
                "as a container does once the operator approves a commit"
            )
            return unheard_in(hearing, why, str(lost), again=True)
        except LupError as lost:
            why = f"isn't reached in its container `{container}`"
            return unheard_in(hearing, why, str(lost))
        try:
            reply = read(answer, REPLIED)
            if not isinstance(reply, Answered):
                why = f"couldn't read it in its container `{container}`"
                return unheard_in(hearing, why, reply.rejection.reason)
            heeded = Heeded.model_validate(reply.output)
        except (LupError, ValidationError) as lost:
            why = f"answered in its container `{container}` with what lup can't read"
            return unheard_in(hearing, why, str(lost))
        if heeded.refused is not None or heeded.heard is None:
            return heeded
        accounted = [*heeded.heard, *(each.part for each in heeded.unheard)]
        untold = [
            Unheard(part=each, why=f"said nothing of it in its container `{container}`")
            for each in hearing
            if each not in accounted
        ]
        return heeded.then(Heeded(heard=[], unheard=untold))

    async def unheard(
        self, repository: str, event: str, answered: Heeded, unheard: list[Unheard]
    ) -> Heeded:
        """Return `answered` refused for `unheard`, the parts of `repository` that didn't hear `event`, as `Heeded.missing` says it, the operator told of each (`tell`)."""
        told = await self.tell(repository, event, unheard)
        missing = Heeded.missing(unheard, told=told)
        return Heeded(
            told=answered.told,
            refused=missing.refused,
            heard=answered.heard,
            unheard=missing.unheard,
        )

    async def tell(self, repository: str, event: str, unheard: list[Unheard]) -> bool:
        """Tell the operator the parts of `repository` in `unheard` didn't hear `event`, which its code fired, so what it was about didn't go ahead, each with why: once for each part and why while the machine runs, in an item of lup's own, news, since what keeps a part from hearing is theirs to look at, and there's nothing to answer. Say, of each, whether they know of it: where the inbox can't take it, they don't.

        A part that may hear it in a moment, its container starting, is told
        too, since one that has stopped instead says the same.
        """
        untold = [
            each
            for each in unheard
            if Missed(repository=repository, part=each.part, why=each.why)
            not in self.missed
        ]
        if not untold:
            return True
        said = "; ".join(
            f"`{each.part}` {each.why}" + (f" ({each.detail})" if each.detail else "")
            for each in untold
        )
        text = (
            f"lup refused `{event}`, which {repository}'s code fired before what it "
            f"was about, as not every part hearing it heard it: {said}. What it was "
            "about didn't go ahead, and won't until each hears it."
        )
        try:
            await Inboxes.post(
                Posting.of(EventUnheard, repository=repository, text=text)
            )
        except RefusedError:
            return False
        self.missed = [
            *self.missed,
            *(
                Missed(repository=repository, part=each.part, why=each.why)
                for each in untold
            ),
        ]
        return True

    @lup.service
    async def routed(self, arrival: Arrival, by: Machine) -> Route:
        """Decide where a call come in on a socket goes, and who it's by: the operator on their own directory, a project's code on its container's.

        A call is answered by a part of the caller's project running in one
        of its containers, the project the operator names for theirs; by a
        part one for the whole machine that doesn't hold it, in its own
        container; or else by the machine's own parts, which refuse what none
        of them serves: never by another project's part, and a part a plan
        says is the machine's is only ever the machine's own. A part run in
        each session's own room is reached from that room alone, the call
        going back to the room it came from with its conversation kept, so
        what the room's code calls in turn is by the same agent. Raise
        `RefusedError` where the directory is no container's, no session's
        room nor the operator's, where a conversation is named from anywhere
        but a room, where the call is to a command answered where `lup` is
        typed (`here`), where it's to a part run in each session's room and
        comes from anywhere but a room, or where the project's part answering
        the call isn't running.
        """
        del by
        vouched = self.vouched(
            arrival.directory, arrival.repository, arrival.call.conversation
        )
        call = arrival.call.model_copy(update={"by": vouched.by, "conversation": None})
        repository = vouched.repository
        plan = None if repository is None else self.plans.get(repository)
        way = way_of(call)
        serving = None if plan is None else plan.serving(way.door, way.name, way.module)
        here = serving is not None and any(
            each.here
            for each in serving.doorways
            if each.door == way.door and each.name == way.name
        )
        if here:
            message = (
                f"{way.said()} is answered where `lup` is typed, over that "
                "worktree's declaration, never carried to where the project runs"
            )
            raise RefusedError(message)
        if (
            serving is not None
            and plan is not None
            and vouched.room is not None
            and not plan.reaches(vouched.room, serving, way.door)
        ):
            message = (
                f"{way.said()} is `{serving.module}`'s, a module the room "
                f"`{vouched.room}` doesn't hold"
            )
            raise RefusedError(message, about=[serving.module])
        if serving is None or serving.holds.machine or serving.holds.shared:
            return self.machines(way, call)
        if serving.holds.room:
            room = self.seat(arrival.directory)
            if room is None:
                message = (
                    f"{way.said()} is `{serving.named()}`'s, which runs in each "
                    "session's own room, from its worktree, for its agent alone: "
                    "it's reached from that room, never from here"
                )
                raise RefusedError(message)
            kept = call.model_copy(update={"conversation": arrival.call.conversation})
            return Route(to=room.directory / "listening.sock", call=kept)
        placement = next(
            (
                each
                for each in self.placements
                if each.repository == repository and serving.named() in each.parts
            ),
            None,
        )
        if placement is None:
            message = (
                f"{way.said()} is `{serving.named()}`'s, which isn't running: "
                "a part holding something waits for the operator"
            )
            raise RefusedError(message)
        self.answering = {
            **self.answering,
            placement.container: self.answering.get(placement.container, 0) + 1,
        }
        return Route(to=placement.listening(), call=call, container=placement.container)

    @lup.service
    async def delivered(self, delivered: Delivered, by: Machine) -> None:
        """Say a call carried to a project's container was answered, or cut: one fewer it answers, which a wait for it to drain hears."""
        del by
        left = self.answering.get(delivered.container, 0) - 1
        self.answering = {
            **{
                each: count
                for each, count in self.answering.items()
                if each != delivered.container
            },
            **({delivered.container: left} if left > 0 else {}),
        }
        woken, self.changes = self.changes, asyncio.Event()
        woken.set()

    @lup.service
    async def drained(self, draining: Draining, by: Machine) -> Drained:
        """Hold until none of `draining`'s containers answers a call, `within` at most, and return those that still do: what a container a newer opening of its project replaced is stopped after, routed no new call, so its calls end on the code they began on."""
        del by

        def left() -> list[str]:
            return [each for each in draining.containers if each in self.answering]

        try:
            async with asyncio.timeout(draining.within.total_seconds()):
                while left():
                    await self.changes.wait()
        except TimeoutError:
            return Drained(left=left())
        return Drained(left=left())

    @lup.service
    async def offered(self, visiting: Visiting, by: Machine) -> Offer:
        """Say what a caller asking on a socket may call: who they are, from the directory it came in on, and their project's plan, the machine's own parts' beside it.

        A project's parts that the machine runs are the machine's, offered
        once, as the machine's; a part run in each session's own room is
        offered to a room alone, the one place it's reached from. The modules
        and the looks of both are
        offered, the project's first, so a verb either declares reaches the
        command offered under it, and help names each module. Raise
        `RefusedError` where the directory is no container's, no session's
        room nor the operator's.
        """
        del by
        vouched = self.vouched(visiting.directory, visiting.repository)
        repository = vouched.repository
        own = Plan() if repository is None else self.plans.get(repository, Plan())
        roomed = self.seat(visiting.directory) is not None
        parts = [
            each
            for each in own.parts
            if not (each.holds.machine or each.holds.shared)
            and (roomed or not each.holds.room)
        ]
        unreached = [
            way.name
            for each in own.parts
            if each.holds.room and not roomed
            for way in each.doorways
            if way.door == "tool"
        ]
        named = [each.name for each in own.modules]
        furnished = None if vouched.room is None else own.room(vouched.room)
        tools = (
            own.tools
            if vouched.room is None
            else []
            if furnished is None
            else own.told_in(furnished)
        )
        return Offer(
            by=vouched.by,
            plan=Plan(
                modules=[
                    *own.modules,
                    *(each for each in self.hosted.modules if each.name not in named),
                ],
                parts=[*parts, *self.hosted.parts],
                tools=[
                    *(each for each in tools if each.name not in unreached),
                    *self.hosted.tools,
                ],
                looks=own.looks.beside(self.hosted.looks),
            ),
        )

    def seat(self, directory: Path) -> SessionRoom | None:
        """Return the session's room whose directory of sockets is `directory`; none where it's no running room's."""
        return next((each for each in self.rooms if each.directory == directory), None)

    def vouched(
        self, directory: Path, named: str | None, conversation: str | None = None
    ) -> Vouched:
        """Return who a call coming in on `directory` is by, and the project it's of: the one the operator names (`named`), else the caller's own.

        A session's room vouches for its session's agent, the conversation it
        names within that session where it names one; a project's container for
        its project's code; and the container of a part one for the whole
        machine for `Machinewide`, of the home repository, since only the home
        repository's plan places one (`sharing`). Raise `RefusedError`
        where the directory is no container's, no session's room nor the
        operator's, or where a caller that isn't a room names a conversation.
        """
        room = self.seat(directory)
        if room is not None:
            return Vouched(
                by=Agent.of(room.session, conversation),
                repository=room.repository,
                room=room.room,
            )
        if conversation is not None:
            message = (
                "only a session's room names the conversation a call is from: "
                f"{directory} is no session's room"
            )
            raise RefusedError(message)
        if directory == self.operator():
            return Vouched(by=Operator(), repository=named)
        sharing = next(
            (each for each in self.machinewide if each.directory == directory), None
        )
        if sharing is not None:
            return Vouched(by=Machinewide(), repository=sharing.repository)
        placement = next(
            (each for each in self.placements if each.directory == directory), None
        )
        if placement is None:
            message = (
                f"{directory} is no container's lup started, no session's room, "
                "nor the operator's"
            )
            raise RefusedError(message)
        return Vouched(
            by=Codebase(repository=placement.repository),
            repository=placement.repository,
        )


class Way(Model):
    """The door a call comes through, the name it's called by, and its module where the name is the module's alone."""

    door: str
    name: str
    module: str | None = None

    def said(self) -> str:
        """Name it as a refusal does: the command `keep` of `machine`."""
        within = "" if self.module is None else f" of `{self.module}`"
        return f"the {self.door} `{self.name}`{within}"


def way_of(call: Call) -> Way:
    """Return the door `call` comes through, and the name it's called by."""
    match call:
        case ToolCalled(tool=tool):
            return Way(door="tool", name=tool)
        case ServiceCalled(service=service):
            return Way(door="service", name=service)
        case CommandCalled(module=module, command=command):
            return Way(door="command", name=command, module=module)
        case ViewCalled(module=module, view=view):
            return Way(door="view", name=view, module=module)
