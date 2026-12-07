"""The inbox of one repository: its parties, the concerns they hold, what's said between them, and where each stands.

Every act is kept in the store as nodes and edges (`lup.inbox.records`), and
every reading is made from them when it's asked, so nothing says where a thing
stands but the edges drawn to it (`README.md` here). What came after what is the
store's order, an item's key and an edge's place, never a time: a clearing
stays until an item newer than the newest it cleared, and an agent's "done"
until an item newer than the newest they said it after.
"""

from datetime import UTC, datetime, timedelta
from itertools import accumulate, groupby
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from pydantic import Field, TypeAdapter, ValidationError

from lup.core.shell.blocks import Span, lines, parted
from lup.core.store.database import Database
from lup.core.store.errors import StoreError
from lup.core.store.records import Edge, Node, named
from lup.core.types import Model, MutableModel
from lup.inbox.parts import (
    ItemPart,
    Quoted,
    opening,
    part_cited,
    parts,
    quoted,
    stretches,
    whole,
)
from lup.inbox.records import (
    NO_AGENT,
    AgentEnd,
    AgentRecord,
    AgentState,
    Answer,
    Answers,
    Blocked,
    Cleared,
    Comment,
    Concern,
    Decision,
    Declined,
    Done,
    Ended,
    Felt,
    Filed,
    Friction,
    Hosted,
    In,
    Interrupted,
    Item,
    Laid,
    LupRecord,
    Message,
    OperatorRecord,
    Outcome,
    PartyRecord,
    PileRecord,
    Question,
    Ruling,
    Shown,
    Started,
    Stopped,
    Told,
    Tone,
    Turned,
    TurnEnd,
    Turning,
    Under,
    Withdrawn,
    WorksIn,
)
from lup.inbox.said import (
    Asks,
    Awaited,
    Comments,
    ConcernSaid,
    Inboxed,
    On,
    Parts,
    Placed,
    SaidItem,
    Telling,
    ToldItem,
    Waiting,
)
lazy from lup.core.doors.parties import Agent
lazy from lup.core.shell.draft import Commenting

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pydantic import JsonValue


DURATION = TypeAdapter(timedelta)
"""How a wait's `within` is said back: an ISO 8601 duration, as it's given."""


OWN_KINDS = "inbox:"
"""What the name of each of the inbox's own kinds of node starts with:
`inbox:item`, `inbox:outcome`; a module's own kinds start with the module's."""


class InboxError(StoreError):
    """The inbox can't do what it was asked: a party, a concern or an item it doesn't hold, or an act its kind refuses."""


type Waitable = Item | Concern | AgentRecord | OperatorRecord
"""What an agent can wait on: an item, a concern, an agent, or the operator."""


class Standing(Model):
    """Where a concern stands, read from the edges drawn to it and the items said in it."""

    holder: PartyRecord
    """Who holds it: the party it's under, or that its nearest parent concern is under."""
    left_by: AgentRecord | None = None
    """The agent who held it and has ended, where it reads as in `No agent`."""
    done: str | None = None
    """What its agent said of it being done, where they did and nothing's been said in it since."""
    cleared: bool = False
    """Whether the operator cleared it, and nothing's been said in it since."""
    declined: str | None = None
    """Why the operator declined it, where they did: nothing more will be done about it."""

    def waits(self) -> bool:
        """Say whether it waits on the operator: its agent says it's done, and the operator hasn't cleared or declined it since."""
        return self.done is not None and not self.cleared and self.declined is None


class Come(Model):
    """What came of one thing an agent waits on: what answers it, and what else was said of it, each a line."""

    cited: str
    """The thing waited on, as `@` cites it."""
    items: list[Item] = []
    """The items answering it, oldest first."""
    lines: list[str] = []
    """What came of it beyond those items, each a line: its withdrawal, its
    clearing, an agent's end, a concern's done."""

    def came(self) -> bool:
        """Say whether anything came of it."""
        return bool(self.items or self.lines)


class Worked(MutableModel):
    """What an inbox worked out over all its items, kept while its records stand as they were: the store's count of writes it was worked out at, and each answer.

    A view asks what waits on the operator and what's new to them once for
    each item it lays out, each answer a pass over every item of the
    repository: kept, a view's read makes that pass once.
    """

    writes: int = -1
    waiting: list[Item | Concern] | None = None
    new: list[Item] | None = None
    hosted: list[str] | None = None
    """The sessions lup's machine holds, by lup's id for each (`Inbox.hosted`)."""

    def current(self, writes: int) -> Worked:
        """Return itself, forgetting what it kept where the store has taken a write since: its answers worked out at `writes` from then on."""
        if self.writes != writes:
            self.writes = writes
            self.waiting = None
            self.new = None
            self.hosted = None
        return self


class Inbox(Model, arbitrary_types_allowed=True):
    """The inbox of `repository`, kept in `database`.

    >>> from lup.inbox.records import KINDS
    >>> inbox = Inbox(database=Database.opened(":memory:", KINDS), repository="lup")
    >>> agent = inbox.agent(Agent.of("s1"), "builder")
    >>> concern = inbox.opened(agent, "the gate hangs", "It hung twice today.", agent)
    >>> inbox.standing(concern).holder == agent, [each.text for each in inbox.said_in(concern)]
    (True, ['It hung twice today.'])
    """

    database: Database
    repository: str
    at: datetime | None = None
    """When every act is said to happen, where it's given: a conversion keeps
    when each was said in the second lup; none for the time each happens."""
    worked: Worked = Field(default_factory=Worked, exclude=True, repr=False)
    """What it worked out over all its items, kept until the store's next
    write: an inbox is made for each call, so a view's read works each out
    once."""

    def now(self) -> datetime:
        """Say when an act happens: the time a record of it carries, which says when and never decides an order."""
        return datetime.now(UTC) if self.at is None else self.at

    def edge[E: Edge](
        self,
        kind: type[E],
        target: Node,
        source: Node | None,
        by: PartyRecord | None,
        **fields: JsonValue,
    ) -> E:
        """Draw an edge of `kind` to `target`, from `source` where it has one, written by `by` (lup where none), and return it."""
        return self.database.drawn(
            kind.model_validate(
                {
                    "repository": self.repository,
                    "by": None if by is None else by.key,
                    "at": self.now(),
                    "target": target.key,
                    "source": None if source is None else source.key,
                    **fields,
                }
            )
        )

    # Parties

    def operator(self) -> OperatorRecord:
        """Return the operator, as a party of the repository, made the first time it's needed."""
        found = self.database.named(self.repository, "operator")
        if isinstance(found, OperatorRecord):
            return found
        return self.database.kept(
            OperatorRecord(repository=self.repository, by=None, at=self.now())
        )

    def lup(self) -> LupRecord:
        """Return lup itself, as a party of the repository, made the first time it's needed.

        Raise `InboxError` where another party holds its name, `lup`.
        """
        found = self.database.named(self.repository, "lup")
        if isinstance(found, LupRecord):
            return found
        if found is not None:
            message = (
                "`lup` names another party already, so lup can't say what it posts"
            )
            raise InboxError(message, about=["lup"])
        return self.database.kept(
            LupRecord(repository=self.repository, by=None, at=self.now())
        )

    def agent(
        self,
        agent: Agent,
        name: str | None = None,
        spawner: AgentRecord | None = None,
        room: str | None = None,
        *,
        free: bool = False,
        hosted: bool = True,
    ) -> AgentRecord:
        """Return the record of `agent`, as `recorded` finds or makes it, saying lup's machine holds their session (`host`) unless `hosted` says otherwise.

        An agent lup knows through its doors, by their own act or by what the
        machine says of them, is one whose session the machine holds: only a
        conversion, bringing over an agent of the second lup's, says nothing
        of it.
        """
        record = self.recorded(agent, name, spawner, room, free=free)
        if hosted:
            self.host(record)
        return record

    def recorded(
        self,
        agent: Agent,
        name: str | None = None,
        spawner: AgentRecord | None = None,
        room: str | None = None,
        *,
        free: bool = False,
    ) -> AgentRecord:
        """Return the record of `agent`, lup knowing them by their id, under `spawner` where they have one, in the project's room `room` where it's given: made the first time, and named `name` where a name is given, renamed where it changed.

        An agent lup hasn't named yet, as one whose session hasn't said its
        name, has none, and is found by their id. Where another node holds
        `name`, they're named the first variant of it no node holds (`free`)
        where `free` says so. Raise `InboxError` where `name`, or that variant,
        isn't one a node can take, or, where `free` doesn't say so, another
        node holds it.
        """
        known = next(
            (
                each
                for each in self.database.nodes(self.repository, AgentRecord)
                if each.id == agent.id
            ),
            None,
        )
        if name is not None and free:
            holder = self.database.named(self.repository, name)
            if holder is not None and (known is None or holder.key != known.key):
                name = self.free(name)
        if name is not None:
            try:
                named(name)
            except ValueError as wrong:
                raise InboxError(str(wrong), about=[name]) from wrong
        if known is not None:
            renamed = name is not None and known.name != name
            moved = room is not None and known.room != room
            if not renamed and not moved:
                return known
            update = {
                "name": known.name if name is None else name,
                "room": known.room if room is None else room,
                "at": self.now(),
            }
            return self.database.kept(known.model_copy(update=update))
        made = self.database.kept(
            AgentRecord(
                repository=self.repository,
                by=None,
                at=self.now(),
                name=name,
                id=agent.id,
                session=agent.session,
                room=room,
            )
        )
        if spawner is not None:
            self.edge(Under, spawner, made, None)
        return made

    def party(self, name: str) -> PartyRecord:
        """Return the party `name` names as the list of parties calls it (`listed`); raise `InboxError` where none is."""
        found = self.listed(name)
        if found is None:
            message = f"no party of {self.repository} is named `{name}`"
            raise InboxError(message, about=[name])
        return found

    def listed(self, shown: str) -> PartyRecord | None:
        """Return the party the list of parties shows as `shown` (`called`): by its name, `@` before it or not, or an agent lup hasn't named yet by lup's id for them, `agent <id>`; none where none is.

        So whatever the list shows of a party opens it, the line of an agent
        whose session hasn't said its name among it.
        """
        found = self.database.named(self.repository, shown.removeprefix("@"))
        if isinstance(found, PartyRecord):
            return found
        return next(
            (each for each in self.parties() if self.called(each) == shown), None
        )

    def pile(self, path: str, by: PartyRecord | None = None) -> PileRecord:
        """Return the pile at `path` (`frictions/dashboard/keys`), making it, and each pile above it that isn't there yet, under its parent.

        A path's first segments may name a party there already, an agent among
        them, which the piles below go under.
        """
        try:
            named(path)
        except ValueError as wrong:
            raise InboxError(str(wrong), about=[path]) from wrong
        found = self.database.named(self.repository, path)
        if isinstance(found, PileRecord):
            return found
        if found is not None:
            message = (
                f"`{path}` names a `{found.kind}` in {self.repository}, not a pile"
            )
            raise InboxError(message, about=[path])
        above = str(PurePosixPath(path).parent)
        parent = None if above == "." else self.party_or_pile(above, by)
        made = self.database.kept(
            PileRecord(
                repository=self.repository,
                by=None if by is None else by.key,
                at=self.now(),
                name=path,
            )
        )
        if parent is not None:
            self.edge(Under, parent, made, by)
        return made

    def party_or_pile(self, path: str, by: PartyRecord | None) -> PartyRecord:
        """Return the party at `path`, or a pile made there where nothing is."""
        found = self.database.named(self.repository, path)
        if isinstance(found, PartyRecord):
            return found
        return self.pile(path, by)

    def host(self, agent: AgentRecord) -> None:
        """Say lup's machine holds `agent`'s session, where nothing has said so of them yet (`hosted`)."""
        if not self.database.drawn_to(agent.key, Hosted):
            self.edge(Hosted, agent, None, None)

    def hosted(self, agent: AgentRecord) -> bool:
        """Say whether lup's machine holds `agent`'s session, running or ended: an agent of it was known through lup's doors (`agent`), or the machine said it stopped (`Inboxes.sessions_gone`), as it says of every session it holds at its first look after it starts.

        Never one a conversion alone brought over from the second lup, which
        lup never ran.
        """
        worked = self.worked.current(self.database.writes)
        if worked.hosted is None:
            worked.hosted = sorted(
                dict.fromkeys(
                    found.session
                    for each in self.database.drawn_of(Hosted)
                    if each.repository == self.repository
                    and isinstance(
                        found := self.database.found(each.target), AgentRecord
                    )
                )
            )
        return agent.session in worked.hosted

    def ended(self, agent: AgentRecord) -> bool:
        """Say whether `agent` has ended: their latest `Ended` or `Started` is an `Ended`."""
        marks = [
            each
            for each in self.database.drawn_to(agent.key, Edge)
            if isinstance(each, Ended | Started)
        ]
        return bool(marks) and isinstance(marks[-1], Ended)

    def end(self, agent: AgentRecord, *, told_by_runtime: bool = False) -> None:
        """Say `agent` ended: what they held reads as in `No agent` until they start again, and whoever spawned them is told.

        Where their runtime tells the spawner of the end itself, with their last
        words, lup's word points at those words and wakes nobody; where it
        doesn't, it carries them whole, and wakes the spawner where they're
        idle.
        """
        self.edge(Ended, agent, None, None)
        spawner = self.spawner(agent)
        if spawner is None:
            return
        words = [
            each
            for each in self.database.nodes(self.repository, TurnEnd)
            if each.by == agent.key
        ]
        ends = [
            each
            for each in self.database.nodes(self.repository, AgentEnd)
            if each.agent == agent.key
        ]
        last = (
            words[-1] if words and (not ends or words[-1].key > ends[-1].key) else None
        )
        ended = f"{self.called(agent)} ended."
        match last:
            case None:
                text = ended
            case TurnEnd() if told_by_runtime:
                text = f"{ended} Their last words are @{last.number}."
            case TurnEnd():
                text = f"{ended} Their last words, @{last.number}:\n\n{last.text}"
        self.database.kept(
            AgentEnd(
                repository=self.repository,
                by=None,
                at=self.now(),
                to=[spawner.key],
                text=text,
                agent=agent.key,
                wakes=not told_by_runtime,
            )
        )

    def start(self, agent: AgentRecord) -> None:
        """Say `agent` started again, where they'd ended or been interrupted: what they held is theirs again, and they read as interrupted no more."""
        if self.ended(agent) or self.interrupted(agent):
            self.edge(Started, agent, None, None)

    def turning(self, agent: AgentRecord) -> None:
        """Say a turn of `agent`'s started: they're at work until it ends (`turned`)."""
        self.edge(Turning, agent, None, None)

    def turned(self, agent: AgentRecord) -> None:
        """Say a turn of `agent`'s ended, with or without last words."""
        self.edge(Turned, agent, None, None)

    def at_work(self, agent: AgentRecord) -> bool:
        """Say whether `agent` has a turn under way: their latest turn's start, end or interruption is a start, and they haven't ended."""
        marks = [
            each
            for each in self.database.drawn_to(agent.key, Edge)
            if isinstance(each, Turning | Turned | Interrupted)
        ]
        return bool(marks) and isinstance(marks[-1], Turning) and not self.ended(agent)

    def stopped_under(self, agent: AgentRecord, holding: list[int]) -> None:
        """Say `agent`'s session stopped under them, `holding` the keys of the agents holding on a wait: where a turn of theirs was under way, or they held, they read as interrupted (`interrupted`); where neither, or they've ended, nothing's said, so saying it again of a session long stopped changes nothing."""
        if self.ended(agent) or self.interrupted(agent):
            return
        if self.at_work(agent) or agent.key in holding:
            self.edge(Interrupted, agent, None, None)

    def interrupted(self, agent: AgentRecord) -> bool:
        """Say whether `agent` reads as interrupted: their session stopped under them, and since, they haven't turned, started again nor ended, nor has the operator cleared them, as their line's Space d does.

        The operator's clearing settles it, their buffer cleared whole with
        it: they read as idle after, or ended, until something new happens,
        since only a session stopping under a turn of theirs, or a wait,
        draws it again (`stopped_under`).
        """
        marks = [
            each
            for each in self.database.drawn_to(agent.key, Edge)
            if isinstance(
                each, Interrupted | Turning | Turned | Started | Ended | Cleared
            )
        ]
        return bool(marks) and isinstance(marks[-1], Interrupted)

    def open_for_operator(self, agent: AgentRecord) -> list[Item]:
        """Return what `agent` said to the operator that's still open: not cleared, answered nor withdrawn, oldest first."""
        operator = self.operator()
        return [
            each
            for each in self.database.nodes(self.repository, Item)
            if each.by == agent.key
            and operator.key in each.to
            and not self.is_cleared(each)
            and not self.answered_by(each)
            and not any(
                isinstance(edge, Withdrawn)
                for edge in self.database.drawn_to(each.key, Edge)
            )
        ]

    def state(self, agent: AgentRecord, holding: list[int]) -> AgentState:
        """Say how `agent` stands, `holding` the keys of the agents holding on the operator (an `ask` they wait on, a `wait_inbox`): interrupted, their session stopped under them and not cleared since, whatever they were doing; at work, a turn under way; waiting on the operator, holding on them or with something said to them still open; ended, their session stopped; else idle.

        Ended, they wait on the operator while something they said to them is
        open only where lup's machine holds their session (`hosted`): one it
        never ran, as one a conversion brought over from the second lup and
        ended, reads ended whatever of theirs is open, until the machine takes
        their session over. Every other agent is known through lup's doors, so
        the machine holds theirs, and an agent who ends here ends through them.
        """
        if self.interrupted(agent):
            return "interrupted"
        if self.ended(agent):
            opens = self.hosted(agent) and bool(self.open_for_operator(agent))
            return "waiting" if opens else "ended"
        if agent.key in holding:
            return "waiting"
        if self.at_work(agent):
            return "running"
        return "waiting" if self.open_for_operator(agent) else "idle"

    def spawner(self, agent: AgentRecord) -> AgentRecord | None:
        """Return the agent who spawned `agent`, where lup knows it: the agent they're under, else, for a subagent, their session's own conversation; none for a session no agent started."""
        above = self.under(agent)
        if isinstance(above, AgentRecord):
            return above
        if agent.id == agent.session:
            return None
        return next((each for each in self.agents() if each.id == agent.session), None)

    def under(self, node: Node) -> Node | None:
        """Return what `node` is under, its latest `Under`; none where it's at the top."""
        places = self.database.drawn_from(node.key, Under, current=True)
        return None if not places else self.database.found(places[-1].target)

    def agents(self) -> list[AgentRecord]:
        """Return every agent of the repository, in the order made."""
        return self.database.nodes(self.repository, AgentRecord)

    def parties(self) -> list[PartyRecord]:
        """Return every party of the repository, in the order made."""
        return self.database.nodes(self.repository, PartyRecord)

    # Concerns

    def opened(
        self,
        by: PartyRecord,
        title: str,
        words: str,
        under: PartyRecord | Concern,
        *,
        friction: bool = False,
        name: str | None = None,
        also: list[PartyRecord] | None = None,
    ) -> Concern:
        """Open a concern titled `title`, under `under`, with `by`'s `words` its first item, for the operator and each of `also`: a `Friction` where `friction` says so.

        It's named `name`, which no other node may hold (`unheld`), or after
        its title where none is given (`slug`), with a number after where
        another node holds that name.
        """
        if name is not None:
            name = self.unheld(name, by)
        kind = Friction if friction else Concern
        concern = self.database.kept(
            kind(
                repository=self.repository,
                by=by.key,
                at=self.now(),
                title=title,
                name=name or self.free(slug(title)),
            )
        )
        self.edge(Under, under, concern, by)
        self.filed(by, concern, words, also)
        return concern

    def filed(
        self,
        by: PartyRecord,
        concern: Concern,
        words: str,
        also: list[PartyRecord] | None = None,
    ) -> Item:
        """Keep `by`'s `words` filed in `concern`, for the operator and each of `also`, and return them: in a friction a note, news as any is; in a concern words read with it, never news."""
        kind = Message if isinstance(concern, Friction) else Filed
        item = self.database.kept(
            kind(
                repository=self.repository,
                by=by.key,
                at=self.now(),
                to=[self.operator().key, *(each.key for each in also or [])],
                text=words,
            )
        )
        self.edge(In, concern, item, by)
        return item

    def unheld(self, name: str, by: PartyRecord) -> str:
        """Return `name` bare, `@` before it or not, as a concern `by` opens takes it; raise `InboxError` where it can't: where no node can take it, or another holds it.

        `@` cites a party and a concern alike, so a concern never takes a
        party's name, an agent's own among them, as the concern for a
        session's work, named after its branch as the session is, would. The
        refusal says whose name it is and what to do instead, its `about` the
        name and the kind of what holds it.
        """
        bare = name.removeprefix("@")
        try:
            named(bare)
        except ValueError as wrong:
            raise InboxError(str(wrong), about=[name]) from wrong
        holder = self.database.named(self.repository, bare)
        if holder is None:
            return bare
        match holder:
            case AgentRecord() if holder.key == by.key:
                whose = "your own name"
            case AgentRecord():
                whose = "an agent's name"
            case PileRecord():
                whose = "a pile's name"
            case PartyRecord():
                whose = f"{self.called(holder)}'s name"
            case _:
                whose = f"a `{holder.kind}`'s name"
        pile = (
            f"; `under` set to `{bare}` opens it in the pile"
            if isinstance(holder, PileRecord)
            else ""
        )
        message = (
            f"`{bare}` is {whose}, which a concern can't take: give it another "
            f"`name`, or none to name it after its title{pile}"
        )
        raise InboxError(message, about=[bare, holder.kind])

    def free(self, name: str | None) -> str | None:
        """Return `name`, or `name` with the first number after it that no node of the repository holds; none for none."""
        if name is None:
            return None
        taken = self.database.named(self.repository, name)
        if taken is None:
            return name
        return next(
            candidate
            for count in range(2, 10_000)
            if self.database.named(self.repository, candidate := f"{name}-{count}")
            is None
        )

    def found_concern(self, cited: str) -> Concern | None:
        """Return the concern `cited` names, by its number or its name; none where none is."""
        bare = cited.removeprefix("@")
        found = (
            self.database.numbered(int(bare))
            if bare.isascii() and bare.isdigit()
            else self.database.named(self.repository, bare)
        )
        return found if isinstance(found, Concern) else None

    def cited(self, what: str) -> Node | ItemPart:
        """Return what `what` names: an item or a concern by its number, a part of an item by its place in it (`@12.3`), or a party or a concern by its name; raise `InboxError` where nothing is."""
        named = part_cited(what)
        if named is None:
            return self.node(what)
        item = self.node(str(named.item))
        if not isinstance(item, Item):
            message = f"`{what}` names a part, and @{named.item} is no item"
            raise InboxError(message, about=[what])
        return self.part(item, named.place)

    def part(self, item: Item, place: int) -> ItemPart:
        """Return the part of `item` at `place`, from 1; raise `InboxError` where it has none there."""
        found = parts(item)
        for each in found:
            if each.part.place == place:
                return each
        message = (
            f"@{item.number} has {len(found)} parts: none is `@{item.number}.{place}`"
        )
        raise InboxError(message, about=[f"{item.number}.{place}"])

    def node(self, what: str) -> Node:
        """Return the node `what` names: an item or a concern by its number, a party or a concern by its name, or a party as the list of parties calls it (`listed`); raise `InboxError` where nothing is."""
        bare = what.removeprefix("@")
        found = (
            self.database.numbered(int(bare))
            if bare.isascii() and bare.isdigit()
            else self.database.named(self.repository, bare)
        )
        if found is None:
            found = self.listed(what)
        if found is None:
            message = f"nothing of {self.repository} is `{what}`"
            raise InboxError(message, about=[what])
        return found

    def place(self, agent: AgentRecord, under: str | None) -> PartyRecord | Concern:
        """Return where `agent` puts what they open: the party or concern `under` names, else the concern they work in, else themselves."""
        if under is None:
            return self.working_in(agent) or agent
        found = self.cited(under)
        if not isinstance(found, PartyRecord | Concern):
            message = f"`{under}` is no party nor concern: nothing goes under it"
            raise InboxError(message, about=[under])
        return found

    def thread(self, agent: AgentRecord, cited: str | None) -> Concern | None:
        """Return the concern `cited` names, else the one `agent` works in, else none."""
        if cited is None:
            return self.working_in(agent)
        return self.concern(cited)

    def by(self, node: Node) -> PartyRecord:
        """Return the party who wrote `node`: the operator where lup did, of its own accord, since lup acts for them."""
        found = None if node.by is None else self.database.found(node.by)
        return found if isinstance(found, PartyRecord) else self.operator()

    def writer(self, node: Node) -> str:
        """Name who wrote `node`, as `@` cites them, or `lup`."""
        return "lup" if node.by is None else self.called(self.by(node))

    def called(self, node: Node) -> str:
        """Name `node` as `@` cites it: by its name where it has one, else by its number; an agent not named yet by lup's id for them, else by its key."""
        if node.name is not None:
            return f"@{node.name}"
        if node.number is not None:
            return f"@{node.number}"
        if isinstance(node, AgentRecord):
            return f"agent {node.id}"
        return f"node {node.key}"

    def acted(self, agent: AgentRecord, concern: Concern, said: ConcernSaid) -> str:
        """Do to `concern` what `agent` says of it, each field given one act (`acting`), and say what came of it; with nothing given, say where it stands."""
        done = self.acting(agent, concern, said)
        if not done:
            return self.described(concern)
        return f"{self.called(concern)}: {'; '.join(done)}."

    def acting(
        self, agent: AgentRecord, concern: Concern, said: ConcernSaid
    ) -> list[str]:
        """Do to `concern` what `agent` says of it, each field given one act, and say what came of each, in the order done; none where nothing's given."""

        def acts() -> Iterator[str]:
            if said.text is not None:
                self.filed(agent, concern, said.text)
                yield "your words are in it"
            if said.body is not None:
                self.rewritten(agent, concern, said.body)
                yield "its body is rewritten"
            for number in said.move:
                self.edge(In, concern, self.item(str(number)), agent)
                yield f"@{number} is in it"
            if said.hold:
                self.moved(agent, concern, agent)
                self.works_in(agent, concern)
                yield "you hold it, and work in it"
            if said.join and not said.hold:
                self.works_in(agent, concern)
                yield "you work in it"
            if said.hand is not None:
                to = self.party(said.hand)
                self.moved(agent, concern, to)
                yield f"it's {self.called(to)}'s"
            if said.done is not None:
                self.done(agent, concern, said.done)
                yield "it's done, for the operator to clear"

        return list(acts())

    def described(self, concern: Concern) -> str:
        """Say where `concern` stands, in a line: its title, who holds it, and its marks."""
        standing = self.standing(concern)
        marks = [
            f"left by {self.called(standing.left_by)}" if standing.left_by else "",
            "done, to clear" if standing.done is not None else "",
            "cleared" if standing.cleared else "",
            "declined" if standing.declined is not None else "",
        ]
        said = ", ".join(each for each in marks if each)
        return (
            f"{self.called(concern)}, {concern.title}: held by "
            f"{self.called(standing.holder)}{f', {said}' if said else ''}."
        )

    def read(
        self, agent: AgentRecord, number: int | None, part: int | None = None
    ) -> str:
        """Read the inbox for `agent`, changing nothing: one item or concern whole, by its number, each of an item's parts with its id; the part of an item at `part` alone; or what waits on the operator and the concerns they hold."""
        if part is not None:
            if number is None:
                message = "a part is read by its item's number and its place in it"
                raise InboxError(message, about=[str(part)])
            found = self.part(self.item(str(number)), part)
            return (
                f"{found.cited()} from {self.writer(found.item)}:\n{found.part.text()}"
            )
        if number is not None:
            found = self.node(str(number))
            match found:
                case Concern():
                    words = [
                        f"{self.called(each)}: {each.words()}"
                        for each in self.said_in(found)
                    ]
                    return "\n".join(
                        [self.described(found), found.body, *words]
                    ).strip()
                case Item():
                    said = lines([each.block() for each in stretches(found)])
                    return "\n".join(
                        [f"{self.called(found)} from {self.writer(found)}:", *said]
                    )
                case _:
                    return self.called(found)
        waiting = [
            f"{self.called(each)} waits on the operator"
            for each in self.waits_on_operator()
        ]
        held = [self.described(each) for each in self.held(agent)]
        return "\n".join([*waiting, *held]) or "Nothing waits, and you hold nothing."

    def concern(self, cited: str) -> Concern:
        """Return the concern `cited` names, by its number or its name, `@` before it or not; raise `InboxError` where none is."""
        bare = cited.removeprefix("@")
        found = (
            self.database.numbered(int(bare))
            if bare.isascii() and bare.isdigit()
            else self.database.named(self.repository, bare)
        )
        if not isinstance(found, Concern):
            message = f"no concern of {self.repository} is `{cited}`"
            raise InboxError(message, about=[cited])
        return found

    def rewritten(self, by: PartyRecord, concern: Concern, body: str) -> Concern:
        """Rewrite `concern`'s body whole, as `by` understands it, its body before kept as an earlier version."""
        return self.database.kept(
            concern.model_copy(update={"body": body, "by": by.key, "at": self.now()})
        )

    def moved(
        self, by: PartyRecord, concern: Concern, to: PartyRecord | Concern
    ) -> None:
        """Move `concern` under `to`: it's in one place, where it's moved."""
        self.edge(Under, to, concern, by)

    def done(self, by: AgentRecord, concern: Concern, said: str) -> None:
        """Say, for `by`, that `concern` is done: what's done, what isn't, and what to try, for the operator to clear."""
        self.edge(Done, concern, by, by, said=said, newest=self.newest(concern))

    def said_done(self, concern: Concern) -> list[str]:
        """Return what each saying `concern` is done said, oldest first."""
        return [each.said for each in self.database.drawn_to(concern.key, Done)]

    def cleared(self, node: Node) -> None:
        """Clear `node`, for the operator: an item, a concern, or a party's buffer whole, until something new happens in it.

        A party's buffer whole is what it wrote or was told, and each concern
        it holds, with every concern under one: so whatever it holds for the
        operator is cleared, its line reading so, and each comes back as
        something new happens in it.
        """
        match node:
            case Concern():
                newest = self.newest(node)
            case PartyRecord():
                newest = max((each.key for each in self.involving(node)), default=0)
                for each in self.holding(node):
                    for concern in self.concerns_from(each):
                        self.cleared(concern)
            case _:
                newest = node.key
        self.edge(Cleared, node, self.operator(), self.operator(), newest=newest)

    def concerns_from(self, concern: Concern) -> list[Concern]:
        """Return `concern`, then each concern under it however deep."""
        return [
            concern,
            *(
                each
                for under in self.nested(concern)
                for each in self.concerns_from(under)
            ),
        ]

    def involving(self, party: PartyRecord) -> list[Item]:
        """Return each item `party` wrote or was for, oldest first: what their buffer shows."""
        return [
            each
            for each in self.database.nodes(self.repository, Item)
            if each.by == party.key or party.key in each.to
        ]

    def is_cleared(self, item: Item) -> bool:
        """Say whether the operator cleared `item`: itself, the concern it's in, or the buffer of a party who wrote it or was for it, with nothing newer there since."""
        places = [item.key, *item.to]
        if item.by is not None:
            places.append(item.by)
        within = self.database.drawn_from(item.key, In, current=True)
        places.extend(each.target for each in within)
        return any(
            edge.newest >= item.key
            for place in places
            for edge in self.database.drawn_to(place, Cleared)
        )

    def declined(self, concern: Concern, why: str) -> None:
        """Decline `concern`, for the operator, saying why: nothing more will be done about it."""
        self.edge(Declined, concern, self.operator(), self.operator(), why=why)

    def works_in(self, agent: AgentRecord, concern: Concern) -> None:
        """Have `agent` work in `concern`: what they say without naming another lands there."""
        self.edge(WorksIn, concern, agent, agent)

    def working_in(self, agent: AgentRecord) -> Concern | None:
        """Return the concern `agent` works in; none where they work in none."""
        places = self.database.drawn_from(agent.key, WorksIn, current=True)
        found = None if not places else self.database.found(places[-1].target)
        return found if isinstance(found, Concern) else None

    def said_in(self, concern: Concern) -> list[Item]:
        """Return each item in `concern`, oldest first."""
        keys = [
            each.source
            for each in self.database.drawn_to(concern.key, In, current=True)
            if each.source is not None
        ]
        return [
            found for key in keys if isinstance(found := self.database.found(key), Item)
        ]

    def newest(self, concern: Concern) -> int:
        """Return the key of the newest item in `concern`, 0 where none is."""
        return max((each.key for each in self.said_in(concern)), default=0)

    def holding(self, party: PartyRecord) -> list[Concern]:
        """Return each concern that reads as held by `party`, oldest first: those under it, and, for `no-agent`, those of agents who have ended."""
        return [
            each
            for each in self.database.nodes(self.repository, Concern)
            if not isinstance(self.under(each), Concern)
            and self.standing(each).holder.key == party.key
        ]

    def nested(self, concern: Concern) -> list[Concern]:
        """Return each concern right under `concern`, oldest first."""
        keys = [
            each.source
            for each in self.database.drawn_to(concern.key, Under, current=True)
            if each.source is not None
        ]
        return [
            found
            for key in keys
            if isinstance(found := self.database.found(key), Concern)
        ]

    def within(self, concern: Concern) -> list[Item]:
        """Return each item said in `concern`, then in each concern under it however deep, oldest first in each: what its fold holds."""
        return [
            *self.said_in(concern),
            *(item for each in self.nested(concern) for item in self.within(each)),
        ]

    def asking(self, concern: Concern) -> bool:
        """Say whether something said in `concern`, or in a concern under it, waits on the operator, as a question an agent asks there does."""
        waiting = {
            each.key: each
            for each in self.waits_on_operator()
            if isinstance(each, Item)
        }
        return any(each.key in waiting for each in self.within(concern))

    def top(self) -> list[PartyRecord]:
        """Return each party at the top of the repository, in the order made: an agent no other spawned, and a pile under none; never the operator, whose list it is."""
        return [
            each
            for each in self.parties()
            if self.under(each) is None and not isinstance(each, OperatorRecord)
        ]

    def beneath(self, party: PartyRecord) -> list[PartyRecord]:
        """Return each party right under `party`, in the order made: the agents it spawned, the piles under it."""
        keys = [
            each.source
            for each in self.database.drawn_to(party.key, Under, current=True)
            if each.source is not None
        ]
        return [
            found
            for key in keys
            if isinstance(found := self.database.found(key), PartyRecord)
        ]

    def known(self, known_as: str) -> AgentRecord:
        """Return the repository's agent lup knows by the id `known_as` (`lup.Agent.id`); raise `InboxError` where it knows none."""
        found = next((each for each in self.agents() if each.id == known_as), None)
        if found is None:
            message = f"no agent of {self.repository} is known by `{known_as}`"
            raise InboxError(message, about=[known_as])
        return found

    def with_beneath(self, parties: list[PartyRecord]) -> list[PartyRecord]:
        """Return `parties`, each followed by every party under it however deep, as a buffer nests them: the agents each spawned, the piles under each."""
        return [
            found
            for each in parties
            for found in [each, *self.with_beneath(self.beneath(each))]
        ]

    def loose(self, party: PartyRecord) -> list[Item]:
        """Return each item `party` wrote or was for that's in no concern, oldest first."""
        return [
            each
            for each in self.involving(party)
            if not self.database.drawn_from(each.key, In, current=True)
        ]

    def new_involving(self, party: PartyRecord) -> list[Item]:
        """Return each item new to the operator that `party` wrote or was for, oldest first."""
        new = self.new_to_operator()
        return [each for each in self.involving(party) if each in new]

    def held(self, party: PartyRecord) -> list[Concern]:
        """Return each concern right under `party`, as the store holds them, oldest first."""
        keys = [
            each.source
            for each in self.database.drawn_to(party.key, Under, current=True)
            if each.source is not None
        ]
        return [
            found
            for key in keys
            if isinstance(found := self.database.found(key), Concern)
        ]

    def holder(self, concern: Concern) -> PartyRecord:
        """Return the party `concern` is under, or its nearest parent concern is under."""
        place = self.under(concern)
        match place:
            case PartyRecord():
                return place
            case Concern():
                return self.holder(place)
            case _:
                return self.pile(NO_AGENT)

    def standing(self, concern: Concern) -> Standing:
        """Read where `concern` stands, from the edges drawn to it and what's been said in it."""
        holder = self.holder(concern)
        left_by = (
            holder if isinstance(holder, AgentRecord) and self.ended(holder) else None
        )
        newest = self.newest(concern)
        edges = self.database.drawn_to(concern.key, Edge)
        done = [each for each in edges if isinstance(each, Done)]
        cleared = [each for each in edges if isinstance(each, Cleared)]
        declined = [each for each in edges if isinstance(each, Declined)]
        return Standing(
            holder=self.pile(NO_AGENT) if left_by is not None else holder,
            left_by=left_by,
            done=done[-1].said if done and done[-1].newest >= newest else None,
            cleared=bool(cleared) and cleared[-1].newest >= newest,
            declined=declined[-1].why if declined else None,
        )

    # Items

    def sent(
        self,
        by: PartyRecord,
        to: list[PartyRecord],
        text: str,
        tone: Tone = "note",
        concern: Concern | None = None,
    ) -> Message:
        """Send `by`'s `text` to `to`, of `tone`, in `concern` where it's said in one, and return it."""
        message = self.database.kept(
            Message(
                repository=self.repository,
                by=by.key,
                at=self.now(),
                to=[each.key for each in to],
                text=text,
                tone=tone,
            )
        )
        if concern is not None:
            self.edge(In, concern, message, by)
        return message

    def asked(
        self,
        by: AgentRecord,
        text: str,
        decisions: list[Decision],
        concern: Concern | None = None,
    ) -> Question:
        """Ask the operator `text`, with `decisions`, each with `by`'s lean, and return the question."""
        question = self.database.kept(
            Question(
                repository=self.repository,
                by=by.key,
                at=self.now(),
                to=[self.operator().key],
                text=text,
                decisions=decisions,
            )
        )
        if concern is not None:
            self.edge(In, concern, question, by)
        return question

    def answered(self, question: Question, rulings: list[Ruling], text: str) -> Answer:
        """Answer `question`, for the operator: a ruling on each decision and their words, told to whoever asked."""
        asker = self.by(question)
        answer = self.database.kept(
            Answer(
                repository=self.repository,
                by=self.operator().key,
                at=self.now(),
                to=[asker.key],
                text=text,
                rulings=rulings,
            )
        )
        self.edge(Answers, question, answer, self.operator())
        return answer

    def commented(self, on: Item, said: Commenting, part: int | None = None) -> Comment:
        """Keep the operator's comment `said` on `on`: told to whoever wrote it, and to each it was for where an agent wrote it to another.

        It's on the part of it at `part`, where one is given; else on the
        parts the lines it quotes are in; else on the item whole. Its heading
        alone, as its views head it (`heading`), is none of its lines, and
        picks nothing out of it. Raise `InboxError` where it has no part at
        `part`.
        """
        operator = self.operator()
        writer = [] if on.by is None or on.by == operator.key else [on.by]
        readers = [each for each in on.to if each != operator.key]
        on_parts = (
            quoted(on, said.lines, said.line)
            if part is None
            else Quoted(part=self.part(on, part).part.place)
        )
        heading = said.lines in (
            ["".join(each.text for each in parted(self.heading(on, writing=True)))],
            ["".join(each.text for each in parted(self.heading(on, writing=False)))],
        )
        if heading and (part is not None or on_parts is None):
            said = Commenting(words=said.words, version=said.version)
        comment = self.database.kept(
            Comment(
                repository=self.repository,
                by=self.operator().key,
                at=self.now(),
                to=list(dict.fromkeys([*writer, *readers])),
                text=said.words,
                on=on.key,
                part=None if on_parts is None else on_parts.part,
                last=None if on_parts is None else on_parts.last,
                lines=said.lines,
                start=said.start,
                end=said.end,
                version=said.version,
            )
        )
        self.edge(
            Answers,
            on,
            comment,
            operator,
            part=None if on_parts is None else on_parts.part,
        )
        return comment

    def heading(self, item: Item, *, writing: bool) -> list[Span]:
        """Return what heads `item` in the operator's views, as the second lup headed an item: its number, its kind, and, a part of its own, who wrote it where `writing` says to, in a buffer that isn't theirs.

        >>> from lup.inbox.records import KINDS
        >>> inbox = Inbox(database=Database.opened(":memory:", KINDS), repository="r")
        >>> felt = inbox.felt(inbox.agent(Agent.of("s1"), "port"), "fine")
        >>> "".join(each.text for each in parted(inbox.heading(felt, writing=True)))
        '@1 how-it-felt · @port'
        """
        return [
            Span(text=f"@{item.number}", tone="strong"),
            Span(text=f" {item.kind.removeprefix('inbox:')}"),
            *([Span(text=self.writer(item), apart=True)] if writing else []),
        ]

    def told_party(self, party: PartyRecord, said: Commenting) -> Comment:
        """Keep the operator's words `said` to `party` alone: to an agent, or to a pile, where they open a concern."""
        if isinstance(party, PileRecord):
            self.opened(self.operator(), first_line(said.words), said.words, party)
        return self.database.kept(
            Comment(
                repository=self.repository,
                by=self.operator().key,
                at=self.now(),
                to=[party.key],
                text=said.words,
                lines=said.lines,
                start=said.start,
                end=said.end,
                version=said.version,
            )
        )

    def felt(self, by: AgentRecord, text: str) -> Felt:
        """Keep how it is for `by`, in their words, told to the operator."""
        return self.database.kept(
            Felt(
                repository=self.repository,
                by=by.key,
                at=self.now(),
                to=[self.operator().key],
                text=text,
            )
        )

    def blocked(self, by: AgentRecord, text: str) -> Blocked:
        """Keep `by`'s word that their work can't go on, waiting on the operator."""
        return self.database.kept(
            Blocked(
                repository=self.repository,
                by=by.key,
                at=self.now(),
                to=[self.operator().key],
                text=text,
            )
        )

    def stopped(self, by: AgentRecord, text: str) -> Stopped:
        """Keep `by`'s word that they ended their work by their own choice."""
        return self.database.kept(
            Stopped(
                repository=self.repository,
                by=by.key,
                at=self.now(),
                to=[self.operator().key],
                text=text,
            )
        )

    def turn_ended(self, by: AgentRecord, text: str) -> TurnEnd:
        """Keep `by`'s last words of a turn, answering each of the operator's items told to them since their last turn's end."""
        end = self.database.kept(
            TurnEnd(
                repository=self.repository,
                by=by.key,
                at=self.now(),
                to=[self.operator().key],
                text=text,
            )
        )
        operator = self.operator()
        ends = [
            each
            for each in self.database.nodes(self.repository, TurnEnd)
            if each.by == by.key and each.key != end.key
        ]
        since = ends[-1].key if ends else 0
        for told in self.told_to(by):
            if told.key > since and told.by == operator.key:
                self.edge(Answers, told, end, by)
        return end

    def posted[I: Item](
        self,
        by: AgentRecord | LupRecord,
        kind: type[I],
        text: str,
        fields: dict[str, JsonValue],
    ) -> I:
        """Keep an item of `kind`, a module's own, as `by`'s to the operator in `text`, its own fields `fields`, in the concern `by` works in where it's an agent working in one, and return it as kept.

        Raise `InboxError` where `fields` aren't its kind's.
        """
        try:
            item = kind.model_validate(
                {
                    **fields,
                    "repository": self.repository,
                    "by": by.key,
                    "at": self.now(),
                    "to": [self.operator().key],
                    "text": text,
                }
            )
        except ValidationError as wrong:
            message = f"what's posted isn't a `{kind.declared()}`: {wrong}"
            raise InboxError(message, about=[kind.__name__]) from wrong
        kept = self.database.kept(item)
        concern = self.working_in(by) if isinstance(by, AgentRecord) else None
        if concern is not None:
            self.edge(In, concern, kept, by)
        return kept

    def settled(
        self, item: Item, text: str, laid: Laid | None = None, *, told: bool = True
    ) -> Outcome:
        """Keep what came of `item`, in `text`, as its module says it: by lup, since only a call lup sees come from the operator is theirs, told to whoever wrote it where `told` says so, answering it, clearing it, and laying it out from then on as `laid` says, or, where it says nothing, as its kind does, offering nothing (`laid`).

        A settled item is done with, whatever settled it: the operator's act
        on it, which their Space d or `lup done` runs, so the key clears the
        item it's on unless what it runs refuses; or what came after it, a
        branch landed again, a later commit asking for approval, which leaves
        nothing for the operator to do on it either.
        """
        outcome = self.database.kept(
            Outcome(
                repository=self.repository,
                by=None,
                at=self.now(),
                to=[] if item.by is None or not told else [item.by],
                text=text,
                relaid=laid,
            )
        )
        self.edge(Answers, item, outcome, None)
        self.edge(Cleared, item, None, None, newest=item.key)
        return outcome

    def laid(self, item: Item) -> Laid | None:
        """Return how `item` is laid out beyond its words: as the last of what came of it says, where one re-lays it (`Outcome.relaid`), else as its kind says, offering nothing once something came of it; none for its words alone.

        What its kind offers is what can be done with it while it waits on
        the operator: once its module settled it, nothing is left to do on it
        but what came of it says, so the key on it clears it, and no command
        offered on it acts on what was answered already, as a yes to a commit
        a later one replaced would roll back what runs. Only a module's own kind
        of item is settled, so only such an item's answers are read: the
        inbox's own kinds, each named `inbox:`, are laid out as their kind
        says, with no read of the store each.
        """
        if item.kind.startswith(OWN_KINDS):
            return item.laid()
        outcomes = [
            each for each in self.answered_by(item) if isinstance(each, Outcome)
        ]
        relaid = [each.relaid for each in outcomes if each.relaid is not None]
        if relaid:
            return relaid[-1]
        laid = item.laid()
        if laid is None or not outcomes:
            return laid
        return laid.model_copy(update={"offers": []})

    def withdrawn(self, by: AgentRecord, item: Item, why: str) -> None:
        """Take back `by`'s `item`, saying why: it waits on nobody after."""
        if item.by != by.key:
            message = f"@{item.number} isn't {self.called(by)}'s to withdraw"
            raise InboxError(message, about=[str(item.number)])
        self.edge(Withdrawn, item, by, by, why=why)

    def item(self, cited: str) -> Item:
        """Return the item `cited` names by its number, `@` before it or not; raise `InboxError` where none is."""
        bare = cited.removeprefix("@")
        found = (
            self.database.numbered(int(bare))
            if bare.isascii() and bare.isdigit()
            else None
        )
        if not isinstance(found, Item) or found.repository != self.repository:
            message = f"no item of {self.repository} is `{cited}`"
            raise InboxError(message, about=[cited])
        return found

    # What stands

    def concern_of(self, item: Item) -> Concern | None:
        """Return the concern `item` is in, its latest `In`; none for an item in none."""
        places = self.database.drawn_from(item.key, In, current=True)
        found = None if not places else self.database.found(places[-1].target)
        return found if isinstance(found, Concern) else None

    def told_as(self, item: Item, party: PartyRecord) -> str:
        """Return `item` as it's told to `party`: whole, but words filed in a friction, told to someone who neither wrote it nor holds it, as a subagent's parent is, as one line saying who filed what, where."""
        places = self.database.drawn_from(item.key, In, current=True)
        friction = None if not places else self.database.found(places[-1].target)
        if (
            not isinstance(friction, Friction)
            or item.by == party.key
            or self.holder(friction).key == party.key
        ):
            return item.words()
        pile = self.under(friction)
        where = "" if pile is None else f" in {self.called(pile)}"
        return (
            f"{self.writer(item)} filed a friction, @{friction.number}{where}: "
            f"{friction.title}"
        )

    def on(self, item: Item) -> On | None:
        """Return what `item` is on, as whoever it's for is told: for a comment, the item or the parts of it, and the passage picked out of them, whole, or, on them whole, how they begin; on no item, the lines it quotes; for an answer or an outcome, the item it answers; none for anything else."""
        match item:
            case Comment(on=int() as key):
                target = self.database.found(key)
                return self.on_item(item, target) if isinstance(target, Item) else None
            case Comment() if item.passage().strip():
                return On(quote=item.passage())
            case Answer() | Outcome():
                targets = [
                    found
                    for edge in self.database.drawn_from(item.key, Answers)
                    if isinstance(found := self.database.found(edge.target), Item)
                ]
                return next(
                    (
                        On(item=each.number, opening=opening(each.words()))
                        for each in targets
                    ),
                    None,
                )
            case _:
                return None

    def on_item(self, comment: Comment, target: Item) -> On:
        """Return what `comment` is on of `target`, the item it's on: an item of one part by its number alone, which names the part too."""
        passage = comment.passage()
        found = parts(target)
        begins = next(
            (each.part.text() for each in found if each.part.place == comment.part),
            target.words(),
        )
        on = On(
            item=target.number,
            part=comment.part if len(found) > 1 else None,
            last=comment.last if len(found) > 1 else None,
        )
        picked = (
            passage.strip() != ""
            if comment.part is None
            else "\n".join(comment.lines) != passage
            or not whole(
                target, Quoted(part=comment.part, last=comment.last), comment.lines
            )
        )
        return on.model_copy(
            update={"quote": passage} if picked else {"opening": opening(begins)}
        )

    def answered_by(self, item: Item) -> list[Item]:
        """Return each item answering `item`, oldest first."""
        keys = [
            each.source
            for each in self.database.drawn_to(item.key, Answers)
            if each.source is not None
        ]
        return [
            found for key in keys if isinstance(found := self.database.found(key), Item)
        ]

    def waits_on_operator(self) -> list[Item | Concern]:
        """Return what waits on the operator, oldest first: each item for them whose kind waits, answered by nobody it was for, not cleared and not withdrawn; then each concern an agent says is done, not cleared or declined since.

        Worked out once while the store takes no write, and afresh after one:

        >>> from lup.inbox.records import KINDS
        >>> inbox = Inbox(database=Database.opened(":memory:", KINDS), repository="lup")
        >>> agent = inbox.agent(Agent.of("s1"), "builder")
        >>> concern = inbox.opened(agent, "the gate hangs", "It hung twice today.", agent)
        >>> inbox.waits_on_operator()
        []
        >>> inbox.done(agent, concern, "it passes now")
        >>> inbox.waits_on_operator() == [concern]
        True
        >>> inbox.cleared(concern)
        >>> inbox.waits_on_operator()
        []
        """
        worked = self.worked.current(self.database.writes)
        if worked.waiting is None:
            worked.waiting = self.worked_waiting()
        return list(worked.waiting)

    def worked_waiting(self) -> list[Item | Concern]:
        """Work out what waits on the operator, as `waits_on_operator` says it, from the store's records."""
        operator = self.operator()
        items: list[Item | Concern] = [
            each
            for each in self.database.nodes(self.repository, Item)
            if operator.key in each.to
            and each.waits()
            and not self.answered_by(each)
            and not self.is_cleared(each)
            and not any(
                isinstance(edge, Withdrawn)
                for edge in self.database.drawn_to(each.key, Edge)
            )
        ]
        concerns = [
            each
            for each in self.database.nodes(self.repository, Concern)
            if self.standing(each).waits()
        ]
        return [*items, *concerns]

    def awaiting(self) -> list[Waiting]:
        r"""Return what waits on the operator, as `waits_on_operator` finds it, each as a desktop notice tells of it: what makes it the one it is, who it's from, what it asks, and its first line.

        >>> from lup.inbox.records import KINDS
        >>> inbox = Inbox(database=Database.opened(":memory:", KINDS), repository="lup")
        >>> agent = inbox.agent(Agent.of("s1"), "builder")
        >>> question = inbox.asked(agent, "Which way?\nEither works.", [])
        >>> [(each.by, each.asks, each.line) for each in inbox.awaiting()]
        [('@builder', 'question', 'Which way?')]
        """
        return [self.waiting(each) for each in self.waits_on_operator()]

    def waiting(self, node: Item | Concern) -> Waiting:
        """Say `node`, an item or a concern waiting on the operator, as a desktop notice tells of it.

        A concern came to wait as its agent said it's done, after the newest
        item in it then, which, with its number, makes this wait the one it is:
        said done again with nothing new in it, it's the same wait.
        """
        match node:
            case Concern():
                last = self.database.drawn_to(node.key, Done)[-1]
                sayer = None if last.by is None else self.database.found(last.by)
                return Waiting(
                    repository=self.repository,
                    number=node.number or 0,
                    since=last.newest,
                    by="lup" if sayer is None else self.called(sayer),
                    asks="done",
                    line=node.title,
                )
            case Question():
                asks: Asks = "question"
            case Message(tone="problem" | "disagreement" | "question" as tone):
                asks = tone
            case Blocked():
                asks = "block"
            case _:
                asks = "posted"
        return Waiting(
            repository=self.repository,
            number=node.number or 0,
            since=node.key,
            by=self.writer(node),
            asks=asks,
            line=first_line(node.text),
            their_own=node.their_own,
        )

    def unseen(self, item: Item) -> bool:
        """Say whether `item` is someone else's that the operator hasn't had on their screen, nor cleared: whoever it was for, since they read every exchange."""
        return (
            item.by != self.operator().key
            and not self.database.drawn_to(item.key, Shown)
            and not self.is_cleared(item)
        )

    def new_to_operator(self) -> list[Item]:
        """Return the news the operator hasn't had on their screen, nor cleared, oldest first: each unseen item but words filed in a concern, which mark the concern instead, lup's word of an agent's end, whose last words they have, and what came of their own act on a module's item."""
        worked = self.worked.current(self.database.writes)
        if worked.new is None:
            worked.new = self.worked_new()
        return list(worked.new)

    def worked_new(self) -> list[Item]:
        """Work out the news the operator hasn't had on their screen, as `new_to_operator` says it, from the store's records."""
        return [
            each
            for each in self.database.nodes(self.repository, Item)
            if not isinstance(each, Filed | AgentEnd | Outcome) and self.unseen(each)
        ]

    def fresh(self, concern: Concern) -> bool:
        """Say whether something in `concern`, or in a concern under it, hasn't been on the operator's screen: its line is new to them until they've seen what's in it."""
        return any(self.unseen(each) for each in self.within(concern))

    def shown(self, items: list[Item]) -> None:
        """Say `items` have been on the operator's screen: none of them is new to them after."""
        operator = self.operator()
        for each in items:
            self.edge(Shown, each, operator, operator)

    def told_to(self, party: PartyRecord) -> list[Item]:
        """Return each item for `party` already told to them, oldest first."""
        return [
            each
            for each in self.database.nodes(self.repository, Item)
            if party.key in each.to and self.told(party, each)
        ]

    def told(self, party: PartyRecord, item: Item) -> bool:
        """Say whether `item` has been told to `party`."""
        return any(
            each.source == party.key for each in self.database.drawn_to(item.key, Told)
        )

    def untold(self, party: PartyRecord) -> list[Item]:
        """Return each item for `party` not yet told to them, oldest first: what reaches them at their next call."""
        return [
            each
            for each in self.database.nodes(self.repository, Item)
            if party.key in each.to and not self.told(party, each)
        ]

    def taken(self, party: PartyRecord) -> list[Item]:
        """Return each item for `party` not yet told them, and say it's told, in one transaction: what reaches them at their next call, told once."""
        with self.database.writing():
            untold = self.untold(party)
            self.tell(party, untold)
        return untold

    def carried(self, party: PartyRecord, numbers: list[int]) -> None:
        """Say each item for `party` among `numbers` was told them, in one transaction: what a turn waking them carried, told once it was ordered, never again."""
        with self.database.writing():
            untold = self.untold(party)
            self.tell(party, [each for each in untold if each.number in numbers])

    def wakes(self, item: Item) -> bool:
        """Say whether `item` wakes whoever it's for where they're idle: everything does but an agent's end their runtime tells them of itself."""
        return not isinstance(item, AgentEnd) or item.wakes

    def told_item(self, item: Item, party: PartyRecord) -> ToldItem:
        """Return `item` as it's told to `party`: its number, who wrote it, its kind, its words as they're told, and what it's on."""
        return ToldItem(
            number=item.number or 0,
            by=self.writer(item),
            kind=item.kind,
            text=self.told_as(item, party),
            on=self.on(item),
        )

    # Waiting

    def awaitable(self, cited: str) -> Waitable:
        """Return what `cited` names, for an agent to wait on: an item, the item a part of it is in, a concern, an agent, or the operator; raise `InboxError` where it names another repository's, a party that says nothing to wait on, or nothing."""
        # The operator is made the first time they're needed (`operator`):
        # made here, citing them finds them however new the repository.
        self.operator()
        found = self.cited(cited)
        node = found.item if isinstance(found, ItemPart) else found
        if node.repository != self.repository:
            message = f"no item or concern of {self.repository} is `{cited}`"
            raise InboxError(message, about=[cited])
        if not isinstance(node, Item | Concern | AgentRecord | OperatorRecord):
            message = (
                f"`{cited}` is {self.called(node)}, which says nothing to wait on: "
                "wait on an item, a concern, an agent or the operator"
            )
            raise InboxError(message, about=[cited])
        return node

    def latest(self) -> int:
        """Return the key of the repository's newest item, 0 where it has none: what a wait on a concern reads what's new after."""
        return max(
            (each.key for each in self.database.nodes(self.repository, Item)),
            default=0,
        )

    def come(self, waiter: AgentRecord, on: Waitable, since: int) -> Come:
        """Return what came of `on`, which `waiter` waits on: nothing where nothing has yet.

        An item comes with what answers it (an answer, a comment, a module's
        outcome), its withdrawal or its clearing, and, sent to an agent, with
        anything that agent says to its writer after it, or their end. A
        concern, with another than `waiter` saying it's done, the operator
        clearing or declining it, or anything another says in it, or on what's
        in it, after the item keyed `since`. An agent, with anything they say
        to `waiter` not told them yet, or their end. The operator, with
        anything they say to `waiter` not told them yet: an answer, a comment,
        their words sent them.
        """
        match on:
            case Item():
                return self.item_come(on)
            case Concern():
                return self.concern_come(waiter, on, since)
            case AgentRecord():
                return Come(
                    cited=self.called(on),
                    items=[each for each in self.untold(waiter) if each.by == on.key],
                    lines=[f"{self.called(on)} ended."] if self.ended(on) else [],
                )
            case OperatorRecord():
                return Come(
                    cited=self.called(on),
                    items=[each for each in self.untold(waiter) if each.by == on.key],
                )

    def item_come(self, item: Item) -> Come:
        """Return what came of `item`: what answers it, its withdrawal or clearing, and, sent to an agent, what they say to its writer after it, or their end."""
        withdrawn = self.database.drawn_to(item.key, Withdrawn)
        lines = (
            [f"@{item.number} is withdrawn: {withdrawn[-1].why}"] if withdrawn else []
        )
        if self.is_cleared(item):
            lines.append(f"The operator cleared @{item.number}.")
        readers = [
            found
            for key in item.to
            if key != item.by
            and isinstance(found := self.database.found(key), AgentRecord)
        ]
        replies = [
            each
            for each in self.database.nodes(self.repository, Item)
            if each.key > item.key
            and item.by is not None
            and item.by in each.to
            and any(each.by == reader.key for reader in readers)
        ]
        lines.extend(
            f"{self.called(each)} ended." for each in readers if self.ended(each)
        )
        items = {each.key: each for each in [*self.answered_by(item), *replies]}
        return Come(
            cited=self.called(item),
            items=[items[key] for key in sorted(items)],
            lines=lines,
        )

    def concern_come(self, waiter: AgentRecord, concern: Concern, since: int) -> Come:
        """Return what came of `concern` for `waiter`: another saying it's done, the operator clearing or declining it, and what another said in it, or on what's in it, after the item keyed `since`."""
        cited = self.called(concern)
        standing = self.standing(concern)
        done = [
            each
            for each in self.database.drawn_to(concern.key, Done)
            if each.source != waiter.key
        ]
        lines = (
            [f"{self.drawer(done[-1])} says {cited} is done: {standing.done}"]
            if done and standing.done is not None
            else []
        )
        if standing.cleared:
            lines.append(f"The operator cleared {cited}.")
        if standing.declined is not None:
            lines.append(f"The operator declined {cited}: {standing.declined}")
        said = self.said_in(concern)
        answers = [answer for each in said for answer in self.answered_by(each)]
        items = {
            each.key: each
            for each in [*said, *answers]
            if each.key > since and each.by != waiter.key
        }
        return Come(
            cited=cited, items=[items[key] for key in sorted(items)], lines=lines
        )

    def drawer(self, edge: Edge) -> str:
        """Name who drew `edge`, as `@` cites them, or `lup`."""
        found = None if edge.source is None else self.database.found(edge.source)
        return "lup" if found is None else self.called(found)

    def woken(self, waiter: AgentRecord, on: list[Waitable], since: int) -> bool:
        """Say whether a wait of `waiter`'s on `on` ends: something came of one of them, or, waiting on nothing, anything's for them not told yet; whatever it waits on, the operator's news for them not told yet."""
        untold = self.untold(waiter)
        operator = self.operator()
        if any(each.by == operator.key for each in untold):
            return True
        if not on:
            return bool(untold)
        return any(self.come(waiter, each, since).came() for each in on)

    def waited(
        self,
        waiter: AgentRecord,
        on: list[Waitable],
        since: int,
        within: timedelta | None = None,
    ) -> Awaited:
        """Return what `waiter`'s wait on `on` says, as they read it: what came of each, which still wait, and everything else for them, each item whole, saying `within` passed where it's given. What it tells them is told, once."""
        comes = [self.come(waiter, each, since) for each in on]
        came = [each for each in comes if each.came()]
        untold = self.taken(waiter)
        shown = {item.key: item for each in came for item in each.items}
        rest = [each for each in untold if each.key not in shown]

        def sections() -> Iterator[str]:
            if within is not None:
                yield f"Nothing came within {DURATION.dump_python(within, mode='json')}."
            for each in came:
                told = [self.told_item(item, waiter).said() for item in each.items]
                yield "\n\n".join([f"What came of {each.cited}:", *each.lines, *told])
            still = [each.cited for each in comes if not each.came()]
            if still:
                yield f"Still waiting: {', '.join(still)}."
            if rest:
                told = [self.told_item(each, waiter).said() for each in rest]
                yield "\n\n".join(["Also for you:" if on else "For you:", *told])

        return Awaited(
            settled=bool(came) or (not on and bool(untold)),
            text="\n\n".join(sections()),
        )

    def inboxed(self) -> Inboxed:
        """Read the repository's inbox as data: where each concern stands, what waits on the operator, what's new to them, what's cleared and settled, what's been told, and the operator's comments."""
        with self.database.together():
            concerns = [
                Placed(
                    number=each.number or 0,
                    name=each.name,
                    title=each.title,
                    kind=each.kind,
                    holder=self.called((standing := self.standing(each)).holder),
                    left_by=None
                    if standing.left_by is None
                    else self.called(standing.left_by),
                    said=len(self.said_in(each)),
                    new=self.fresh(each),
                    done=standing.done is not None,
                    cleared=standing.cleared,
                    declined=standing.declined is not None,
                )
                for each in self.database.nodes(self.repository, Concern)
            ]
            items = self.database.nodes(self.repository, Item)
            told = [
                Telling(
                    item=item.number or 0,
                    party=self.called(party),
                    times=sum(
                        1
                        for edge in self.database.drawn_to(item.key, Told)
                        if edge.source == party.key
                    ),
                )
                for item in items
                for key in item.to
                if isinstance(party := self.database.found(key), PartyRecord)
            ]
            return Inboxed(
                repository=self.repository,
                concerns=concerns,
                waiting=[each.number or 0 for each in self.waits_on_operator()],
                new=[each.number or 0 for each in self.new_to_operator()],
                cleared=[each.number or 0 for each in items if self.is_cleared(each)],
                settled=[
                    each.number or 0
                    for each in items
                    if any(isinstance(one, Outcome) for one in self.answered_by(each))
                ],
                told=told,
                comments=[
                    Comments(
                        item=each.number or 0,
                        reaches=len(each.to),
                        on=None if target is None else target.number,
                        places=[
                            place
                            for place in [each.part, each.last]
                            if place is not None
                        ],
                    )
                    for each in items
                    if isinstance(each, Comment)
                    for target in [
                        None if each.on is None else self.database.found(each.on)
                    ]
                ],
                parts=[
                    Parts(
                        item=each.number or 0,
                        parts=[one.part.text() for one in parts(each)],
                    )
                    for each in items
                ],
            )

    def as_said(self, item: Item) -> SaidItem:
        """Read `item` as it reads in a search: who said it, its words whole, and what it's on."""
        writer = self.by(item)
        match item:
            case Comment(on=int() as on):
                target = self.database.found(on)
                part = next(
                    (
                        each.part.text()
                        for each in (parts(target) if isinstance(target, Item) else [])
                        if each.part.place == item.part
                    ),
                    None,
                )
                return self.said_item(
                    item, writer, item.words(), target, "\n".join(item.lines) or part
                )
            case Answer():
                asked = next(
                    (
                        found
                        for edge in self.database.drawn_from(item.key, Answers)
                        if isinstance(
                            found := self.database.found(edge.target), Question
                        )
                    ),
                    None,
                )
                decisions = asked.decisions if asked is not None else []
                ruled = "\n".join(
                    f"{number}. {each.decision}"
                    for number, each in enumerate(decisions, start=1)
                    if any(ruling.number == number for ruling in item.rulings)
                )
                return self.said_item(item, writer, item.words(), asked, ruled or None)
            case _:
                return self.said_item(item, writer, item.words(), None, None)

    def said_item(
        self,
        item: Item,
        writer: PartyRecord,
        text: str,
        on: Node | None,
        quoted: str | None,
    ) -> SaidItem:
        """Return `item` as it reads in a search, its words `text`, on `on` where it's on an item."""
        return SaidItem(
            key=item.key,
            number=item.number or 0,
            repository=item.repository,
            at=item.at,
            kind=item.kind,
            by=self.called(writer),
            agent=Agent(id=writer.id, session=writer.session)
            if isinstance(writer, AgentRecord)
            else None,
            to=[
                self.called(found)
                for key in item.to
                if isinstance(found := self.database.found(key), PartyRecord)
            ],
            text=text,
            on=on.number if isinstance(on, Item) else None,
            quoted=quoted,
        )

    def tell(self, party: PartyRecord, items: list[Item]) -> None:
        """Say `items` were told to `party`: each is told once, never again."""
        for each in items:
            if not self.told(party, each):
                self.edge(Told, each, party, None)


def slug(title: str, longest: int = 40) -> str | None:
    """Return a name made of `title`: its letters and digits, lower case, words joined by `-`, cut at a word's end to `longest`; none where it holds no letter.

    >>> slug("The gate hangs on a fresh worktree!"), slug("42")
    ('the-gate-hangs-on-a-fresh-worktree', None)
    """
    words = [
        "".join(letters)
        for kept, letters in groupby(
            title.lower(), key=lambda each: each.isalnum() and each.isascii()
        )
        if kept
    ]
    ends = accumulate(len(each) + 1 for each in words)
    kept = [each for each, end in zip(words, ends, strict=True) if end - 1 <= longest]
    name = "-".join(kept)
    return name if any(each.isalpha() for each in name) else None


def first_line(text: str) -> str:
    r"""Return `text`'s first line, as a title where none was given.

    >>> first_line("The gate hangs\nIt hung twice.")
    'The gate hangs'
    """
    return next(iter(text.splitlines()), "")
