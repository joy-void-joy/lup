"""The inbox's parts: the one holding the store, which every act goes through, and the one speaking for agents.

`Inboxes` holds the store's database, one for the machine, since concerns cross
repositories and the operator reads every project's: what an agent says comes
to it as a service, called by its project's code, which lup vouches for, so the
repository an act is kept under is never one the caller names; what the
operator does comes to it as their actions and commands. `Speaking` is the
agents' side, in each project: their tools, each a service call on `Inboxes`
for the agent calling (`README.md` here, *Tools and acts*).
"""

import asyncio
from contextlib import contextmanager
from datetime import timedelta
from typing import TYPE_CHECKING, override
lazy from pathlib import Path

from pydantic import Field, JsonValue

import lup
from lup.core.declaration.module import Module
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Agent, Codebase, Machine, Machinewide, Operator
from lup.core.doors.parts import Data, Declared, Part
from lup.core.shell.blocks import Blocks
from lup.core.shell.draft import Commented, Commenting
from lup.core.shell.kinds import Offerings
from lup.core.store.database import Database
from lup.core.store.errors import StoreError
from lup.inbox import conversion, views
from lup.inbox.conversion import Converted
from lup.inbox.inbox import Inbox, InboxError, first_line
from lup.inbox.layout import LEDGER_COPY
from lup.inbox.parts import ItemPart
from lup.inbox.records import (
    NODES,
    AgentRecord,
    Concern,
    Item,
    Laid,
    PartyRecord,
    PileRecord,
    Question,
)
from lup.inbox.said import (
    Addressing,
    AgentNamed,
    Answering,
    Asked,
    AskSaid,
    Awaited,
    Citing,
    Clearing,
    CommentKept,
    ConcernDeclined,
    ConcernOf,
    ConcernSaid,
    Converting,
    Declining,
    Ended,
    Ending,
    Everywhere,
    Finishing,
    FrictionSaid,
    Gone,
    Inboxed,
    ItemsSeen,
    Naming,
    NodeCleared,
    NoteSaid,
    Nothing,
    OnItem,
    PartiesOf,
    PartyOf,
    Pile,
    PileMade,
    Piling,
    Posted,
    Posting,
    QuestionAnswered,
    Reached,
    Reading,
    SaidSince,
    SendSaid,
    SentTo,
    Settling,
    Showing,
    Since,
    Spoken,
    Told,
    Untelling,
    Untold,
    Utterance,
    Uttered,
    WaitingNow,
    WaitSaid,
    WithdrawSaid,
    Woke,
)
from lup.inbox.views import OfferedOn, Shows
lazy from lup.inbox.module import Inbox as InboxModule

if TYPE_CHECKING:
    from collections.abc import Generator


class Inboxes(Part):
    """Every repository's inbox, kept in the store's database, which it holds, so it runs in the store's process, one for the machine: what's said and done goes through it."""

    module: Module
    """The inbox's module, whose settings it reads (`Inbox.ledger`): typed as
    any module, since the module's class is defined beside the parts it
    lists, and this one's own name, `Inbox`, is the inbox it keeps."""
    declared: Declared
    """Every module of the project lup runs on the machine, for what each
    offers on the inbox's blocks."""
    data: Data
    """Where a conversion keeps its copy of the second lup's ledger."""
    database: Database
    """The store's database, which the inbox reads and writes directly."""
    changes: asyncio.Event = Field(default_factory=asyncio.Event)
    """Set at the database's next write, then made anew: what a held question
    waits on, each waiter reading what it waits for again once it's set."""
    state: Everywhere | None = None
    """Every repository's inbox as data, as last read: read again only once the database has taken a write since."""
    holding: list[int] = []
    """The keys of the agents holding on the operator, a wait of theirs under
    way, once for each wait: what shows them as waiting on the operator."""
    state_at: int = -1
    """How many writes the database had taken when `state` was read."""
    waiting_now: WaitingNow | None = None
    """What waits on the operator in every repository, as last read: read
    again only once the database has taken a write since, since the machine
    asks every few seconds (`awaiting`)."""
    waiting_at: int = -1
    """How many writes the database had taken when `waiting_now` was read."""
    longest: timedelta = timedelta(days=7)
    """How long a wait holds where it says no `within`, before it says nothing
    came: shorter than a runtime holds a call to lup's tools (24 days), so the
    call answers rather than the runtime giving up on it."""

    @classmethod
    @override
    def borrowed(cls, module: Module, declared: Declared) -> list[Path]:
        """Return the directory of the second lup's ledger a conversion reads, lent it read-only (`Inbox.ledger`): the ledger's own, which holds its write-ahead log beside it."""
        del declared
        lent = cls.lent(module)
        return [] if lent is None else [lent]

    @staticmethod
    def lent(module: Module) -> Path | None:
        """Return the directory of the second lup's ledger `module` says a conversion reads, where it's the inbox and says one."""
        if not isinstance(module, InboxModule) or module.ledger is None:
            return None
        return module.ledger.parent

    def changed(self) -> None:
        """Wake whatever waits on the database changing, and wait anew."""
        woken, self.changes = self.changes, asyncio.Event()
        woken.set()

    def change(self) -> asyncio.Event:
        """Return what's set at the database's next write: told of each from the first wait on one."""
        if self.changed not in self.database.watchers:
            self.database.watchers.append(self.changed)
        return self.changes

    def inbox(self, repository: str) -> Inbox:
        """Return `repository`'s inbox."""
        return Inbox(database=self.database, repository=repository)

    def elsewhere(self, own: str, other: str | None) -> Inbox:
        """Return the inbox of the repository `other` names, else `own`'s: where an agent of `own` sends what they say; raise `InboxError` where the store holds nothing of `other`."""
        if other is None or other == own:
            return self.inbox(own)
        # lup: defer(issue=2, why="any repository the store holds, until #2 resolves the repositories a declaration relates, which alone an agent's project may write into")
        if other not in self.database.repositories():
            message = f"the store holds nothing of a repository named `{other}`"
            raise InboxError(message, about=[other])
        return self.inbox(other)

    # Agents' acts, called by their project's code

    @lup.service
    async def concern(self, given: Spoken[ConcernSaid], by: Codebase) -> str:
        """Do what an agent says of a concern, and say what came of it: kept whole, or, refused, not at all.

        Where `text` opens one, the rest of what they give is done to it too,
        so `join` works in it from the start. A name that's another node's,
        theirs among them, is refused saying whose, whether they open a concern
        by it or say something of one (`Inbox.unheld`).
        """
        inbox = self.inbox(by.repository)
        agent = inbox.agent(given.agent)
        said = given.said
        with refusing(), inbox.database.writing():
            found = None if said.name is None else inbox.found_concern(said.name)
            if found is not None:
                return inbox.acted(agent, found, said)
            if said.text is None:
                if said.name is None:
                    message = (
                        "give `text` to open a concern, or the `name` of one there"
                    )
                    raise InboxError(message)
                name = inbox.unheld(said.name, agent)
                message = (
                    f"no concern of {by.repository} is `{name}`: give `text` to open it"
                )
                raise InboxError(message, about=[name])
            under = inbox.place(agent, said.under)
            title = said.title or first_line(said.text)
            concern = inbox.opened(agent, title, said.text, under, name=said.name)
            done = inbox.acting(agent, concern, said.model_copy(update={"text": None}))
        opened = f"Opened {inbox.called(concern)}, under {inbox.called(under)}"
        return f"{opened}: {'; '.join(done)}." if done else f"{opened}."

    @lup.service
    async def friction(
        self, given: Spoken[FrictionSaid], by: Codebase | Machine
    ) -> str:
        """Keep what got in an agent's way as a friction, where they send it, and say where.

        Called by the machine, as a landing files what its gate found, the
        agent's repository is the one the friction names, which it must name.
        """
        said = given.said
        own = by.repository if isinstance(by, Codebase) else said.repository
        if own is None:
            message = "a friction the machine files names the agent's repository"
            raise RefusedError(message)
        agent = self.inbox(own).agent(given.agent)
        with refusing():
            inbox = self.elsewhere(own, said.repository)
            under = inbox.party_or_pile(said.under, agent)
            spawner = inbox.under(agent)
            friction = inbox.opened(
                agent,
                said.title or first_line(said.text),
                said.text,
                under,
                friction=True,
                also=[spawner]
                if isinstance(spawner, AgentRecord)
                and spawner.repository == inbox.repository
                else [],
            )
        return f"Your friction is @{friction.number}, in {inbox.called(under)}."

    @lup.service
    async def note(self, given: Spoken[NoteSaid], by: Codebase) -> str:
        """Keep an agent's remark for the operator, in the concern it names or the one they work in."""
        inbox = self.inbox(by.repository)
        agent = inbox.agent(given.agent)
        with refusing():
            concern = inbox.thread(agent, given.said.thread)
            item = inbox.sent(
                agent, [inbox.operator()], given.said.remark, "note", concern
            )
        return f"Your note is @{item.number}."

    @lup.service
    async def send(self, given: Spoken[SendSaid], by: Codebase) -> str:
        """Send an agent's message to the party it names: a pile opens a concern with it."""
        own = self.inbox(by.repository)
        agent = own.agent(given.agent)
        said = given.said
        with refusing():
            inbox = self.elsewhere(by.repository, said.repository)
            to = inbox.party(said.to)
            concern = (
                own.thread(agent, said.thread)
                if inbox.repository == own.repository
                else None
            )
            if isinstance(to, PileRecord):
                opened = inbox.opened(agent, first_line(said.text), said.text, to)
                return f"Opened @{opened.number} in {inbox.called(to)}."
            item = inbox.sent(agent, [to], said.text, said.tone, concern)
        return f"Sent to {inbox.called(to)}, @{item.number}."

    @lup.service
    async def ask(self, given: Spoken[AskSaid], by: Codebase) -> Asked:
        """Ask the operator an agent's question, waiting on them until they answer it, and return its number."""
        inbox = self.inbox(by.repository)
        agent = inbox.agent(given.agent)
        with refusing():
            concern = inbox.thread(agent, given.said.thread)
            question = inbox.asked(
                agent, given.said.question, given.said.decisions, concern
            )
        return Asked(number=question.number or 0)

    @lup.service
    async def waited(self, given: Spoken[WaitSaid], by: Codebase) -> Awaited:
        """Hold until something an agent waits on comes, or, waiting on nothing, anything's for them, at most `within`, and say what: what came of each, which still wait, and everything else for them, told here rather than again at their next call.

        The operator's news for them ends it, whatever it waits on, so a wait
        on the operator alone ends at nothing else. Raise `RefusedError` where
        what it cites isn't an item, a concern, an agent or the operator of
        the repository.
        """
        inbox = self.inbox(by.repository)
        agent = inbox.agent(given.agent)
        with refusing():
            on = [inbox.awaitable(each) for each in given.said.on]
        since = inbox.latest()
        within = given.said.within or self.longest
        self.holding = [*self.holding, agent.key]
        try:
            async with asyncio.timeout(within.total_seconds()):
                while not inbox.woken(agent, on, since):
                    await self.change().wait()
        except TimeoutError:
            return inbox.waited(agent, on, since, within=within)
        finally:
            at = self.holding.index(agent.key)
            self.holding = [*self.holding[:at], *self.holding[at + 1 :]]
        return inbox.waited(agent, on, since)

    @lup.service
    async def spoke(self, given: Spoken[Uttered], by: Codebase) -> str:
        """Keep an agent's own words of a kind: how it felt, a block, a stop, a turn's end."""
        inbox = self.inbox(by.repository)
        agent = inbox.agent(given.agent)
        text = given.said.text
        match given.said.kind:
            case "how it felt":
                item: Item = inbox.felt(agent, text)
            case "blocked":
                item = inbox.blocked(agent, text)
            case "stop":
                item = inbox.stopped(agent, text)
            case "turn's end":
                item = inbox.turn_ended(agent, text)
        return f"Kept, @{item.number}."

    @lup.service
    async def withdraw(self, given: Spoken[WithdrawSaid], by: Codebase) -> str:
        """Take back an item an agent sent, saying why."""
        inbox = self.inbox(by.repository)
        agent = inbox.agent(given.agent)
        with refusing():
            inbox.withdrawn(agent, inbox.item(str(given.said.item)), given.said.why)
        return f"Withdrew @{given.said.item}."

    @lup.service
    async def read(self, given: Spoken[Reading], by: Codebase) -> str:
        """Read the inbox, changing nothing: one item or concern whole, or what stands."""
        inbox = self.inbox(by.repository)
        agent = inbox.agent(given.agent)
        with refusing():
            return inbox.read(agent, given.said.number, given.said.part)

    @lup.service
    async def standing(self, given: Nothing, by: Codebase) -> Inboxed:
        """Read the repository's inbox as data, changing nothing."""
        del given
        return self.inbox(by.repository).inboxed()

    @lup.tool(reads=True)
    async def everywhere(self, nothing: Nothing, by: Operator) -> Everywhere:
        """Read every repository's inbox as data.

        Where each concern stands, what waits on the operator, what's new to
        them, what's been told, and the operator's comments. Yours alone, since
        it holds every project's exchange with you.
        """
        del nothing, by
        database = self.database
        if self.state is None or self.state_at != database.writes:
            self.state = Everywhere(
                inboxes=[
                    self.inbox(repository).inboxed()
                    for repository in database.repositories()
                ]
            )
            self.state_at = database.writes
        return self.state

    @lup.service
    async def awaiting(self, given: Nothing, by: Machine) -> WaitingNow:
        """Read what waits on the operator in every repository, each as a desktop notice tells of it: what makes it the one it is, who it's from, what it asks, and its first line.

        The machine's alone, as every repository's: the notices ask it every
        few seconds (`lup.notices`), so it's read again only once the database
        has taken a write since.
        """
        del given, by
        database = self.database
        if self.waiting_now is None or self.waiting_at != database.writes:
            self.waiting_now = WaitingNow(
                waiting=[
                    each
                    for repository in database.repositories()
                    for each in self.inbox(repository).awaiting()
                ]
            )
            self.waiting_at = database.writes
        return self.waiting_now

    @lup.service
    async def said(self, given: Since, by: Machine | Machinewide) -> SaidSince:
        """Read every item kept since `given`'s key, every repository's, in the order kept: each with who said it, its words whole, and what it's on, as a search reads them.

        Reading every repository's exchange with the operator is theirs
        (`everywhere`), never a project's code's: the machine's own parts call
        it, and a part one for the whole machine, run from the home
        repository's approved commit, as transcripts' index is.
        """
        del by
        database = self.database
        items = [each for each in database.every(Item) if each.key > given.after]
        return SaidSince(
            items=[self.inbox(each.repository).as_said(each) for each in items],
            last=max((each.key for each in items), default=given.after),
        )

    # What sessions say, from the machine's own part holding them

    @lup.service
    async def told(self, given: Ending, by: Machine) -> Told:
        """Tell an agent each item for them not told yet, once: what reaches them at their next call."""
        del by
        inbox = self.inbox(given.repository)
        agent = inbox.agent(given.agent)
        return Told(items=[inbox.told_item(each, agent) for each in inbox.taken(agent)])

    @lup.service
    async def waking(self, given: Ending, by: Machine) -> Told:
        """Return what a turn waking an agent carries, telling them nothing: each item for them not told yet, told once the turn is ordered (`woke`), so a turn that isn't leaves it for the next."""
        del by
        inbox = self.inbox(given.repository)
        agent = inbox.agent(given.agent)
        return Told(
            items=[inbox.told_item(each, agent) for each in inbox.untold(agent)]
        )

    @lup.service
    async def woke(self, given: Woke, by: Machine) -> None:
        """Say a turn waking an agent was ordered: each item it carried is told them, once, never again."""
        del by
        inbox = self.inbox(given.repository)
        inbox.carried(inbox.agent(given.agent), given.items)

    @lup.service
    async def untold(self, given: Untelling, by: Machine) -> Untold:
        """List each agent of a repository who has something not yet told them that wakes them: whom a session wakes, or starts again."""
        del by
        inbox = self.inbox(given.repository)
        return Untold(
            agents=[
                each.caller()
                for each in inbox.agents()
                if any(inbox.wakes(item) for item in inbox.untold(each))
            ]
        )

    @lup.service
    async def turn_ended(self, given: Ended, by: Machine) -> str:
        """Say an agent's turn ended, and keep their last words of it, where they said any, answering what the operator told them since their last."""
        del by
        inbox = self.inbox(given.repository)
        agent = inbox.agent(given.agent)
        inbox.turned(agent)
        if not given.text:
            return "Kept."
        item = inbox.turn_ended(agent, given.text)
        return f"Kept, @{item.number}."

    @lup.service
    async def agent_named(self, given: Naming, by: Machine) -> AgentNamed:
        """Name an agent, as their session says its name, under the agent who spawned them where one did, in the room their session runs in where it's said, and say the name they have.

        Where another party or a concern holds the name, they're refused it,
        or, where `free` says so, named its first variant none holds
        (`name-2`), and the concern holding it is said, where one does.
        """
        del by
        inbox = self.inbox(given.repository)
        spawner = None if given.spawner is None else inbox.agent(given.spawner)
        with refusing():
            record = inbox.agent(
                given.agent, given.name, spawner, room=given.room, free=given.free
            )
            holder = None if record.name == given.name else inbox.node(given.name)
        return AgentNamed(
            name=record.name,
            concern=holder.number if isinstance(holder, Concern) else None,
        )

    @lup.service
    async def agent_ended(self, given: Finishing, by: Machine) -> None:
        """Say an agent's conversation ended: what they held reads as in `no-agent` until they start again, and whoever spawned them is told, woken where their runtime doesn't tell them itself."""
        del by
        inbox = self.inbox(given.repository)
        inbox.end(inbox.agent(given.agent), told_by_runtime=given.told_by_runtime)

    @lup.service
    async def turn_started(self, given: Ending, by: Machine) -> None:
        """Say a turn of an agent's started: they're at work until a turn's end of theirs."""
        del by
        inbox = self.inbox(given.repository)
        inbox.turning(inbox.agent(given.agent))

    @lup.service
    async def agent_started(self, given: Ending, by: Machine) -> None:
        """Say an agent started again: what they held is theirs again, and they read as interrupted no more."""
        del by
        inbox = self.inbox(given.repository)
        inbox.start(inbox.agent(given.agent))

    @lup.service
    async def sessions_gone(self, given: Gone, by: Machine) -> None:
        """Say sessions stopped under their agents, as a room or a holder going away stops one: each of their agents with a turn under way, or holding on a wait, reads interrupted until the operator clears them or they start again (`Inbox.stopped_under`).

        The machine holds each of them, as it tells of every session it holds
        at its first look after it starts: each of their agents is said to be
        held by it (`Inbox.host`).
        """
        del by
        inbox = self.inbox(given.repository)
        with inbox.database.writing():
            for agent in inbox.agents():
                if agent.session in given.sessions:
                    inbox.host(agent)
                    inbox.stopped_under(agent, self.holding)

    # What modules say, in their own kinds of item

    @lup.service
    async def post(self, given: Posting, by: Machine | Codebase) -> Posted:
        """Keep an item of a module's own kind, said to the operator by an agent, in the concern the agent works in, or by lup itself, and return its number: it waits on the operator as its kind says, laid out as its kind says, until the module settles it or the operator comments on it.

        Its kind is read as the class declaring it, else, as a project's own,
        which the inbox has no class for, the nearest it derives from, and
        whether it waits and how it's laid out as the module said posting it
        are kept with it, as is whether the operator's own act posted it, which
        no desktop notice tells them of (`Item.their_own`). Raise
        `RefusedError` where its kind is the inbox's own or doesn't derive from
        `Item`, where it opens another module's view or offers another module's
        command than the one its kind's name says, where its fields aren't its
        kind's, or, called by a project's code, where it names another
        repository than the project's.
        """
        kind = self.database.kinds.node(given.kind, given.ancestry)
        if not issubclass(kind, Item) or given.kind in owned():
            message = (
                f"`{given.kind}` isn't a module's own kind of item: a module "
                "declares one deriving from `Item`"
            )
            raise RefusedError(message, about=[given.kind])
        owns(given.kind, given.laid)
        theirs(by, given.repository)
        inbox = self.inbox(given.repository)
        posted: dict[str, JsonValue] = {
            **given.fields,
            "kind": given.kind,
            "ancestry": [*given.ancestry],
            "waits_until_answered": given.waits,
            "layout": None
            if given.laid is None
            else given.laid.model_dump(mode="json"),
            "their_own": given.their_own,
        }
        with refusing():
            saying = inbox.lup() if given.by is None else inbox.agent(given.by)
            kept = inbox.posted(saying, kind, given.text, posted)
        return Posted(number=kept.number or 0)

    @lup.service
    async def settle(self, given: Settling, by: Machine | Codebase) -> None:
        """Say what came of an item of a module's own kind, for the operator's act or for what came after it: told to whoever wrote it, at their next call, unless it says not to (`Settling.told`), answering it, so it waits no more, and clearing it, so the operator's Space d on it clears it unless what it runs refuses; laid out from then on as it says, or, where it says nothing, as its kind is, offering nothing.

        Raise `RefusedError` where the item isn't one of a module's own kind,
        where it lays it out opening another module's view or offering another
        module's command than its kind's, or, called by a project's code, where
        it's another repository's than the project's.
        """
        theirs(by, given.repository)
        inbox = self.inbox(given.repository)
        with refusing():
            item = inbox.item(str(given.item))
            if item.kind in owned():
                message = (
                    f"@{given.item} is the inbox's own kind of item, which a "
                    "module doesn't settle"
                )
                raise InboxError(message, about=[str(given.item)])
        owns(item.kind, given.laid)
        with refusing():
            inbox.settled(item, given.text, given.laid, told=given.told)

    # The operator's acts

    @lup.command
    async def answer(self, answering: Answering, by: Operator) -> QuestionAnswered:
        """Answer a question: a ruling on each decision, your words.

        Each decision gets its ruling, and your words go with them.
        """
        del by
        with refusing():
            question = self.numbered(answering.question, Question)
            inbox = self.inbox(question.repository)
            answer = inbox.answered(question, answering.rulings, answering.text)
        return QuestionAnswered(
            question=question.number or 0, answer=answer.number or 0
        )

    @lup.command(verb="tell", says="comment on it")
    async def comment(self, commented: Commented[OnItem], by: Operator) -> CommentKept:
        """Keep your comment on an item, or on a part of it.

        It reaches whoever wrote the item, and each party it was for.
        """
        del by
        with refusing():
            item = self.numbered(commented.on.item, Item)
            inbox = self.inbox(item.repository)
            comment = inbox.commented(item, commented, commented.on.part)
        return CommentKept(item=item.number or 0, comment=comment.number or 0)

    @lup.command(verb="tell", says="tell them")
    async def comment_to(self, commented: Commented[Reached], by: Operator) -> SentTo:
        """Keep your comment for the party a block reaches.

        For a block that offers no comment of its own: the party it reaches is
        an agent, or a pile, where the comment opens a concern.
        """
        del by
        with refusing():
            found = self.reached(commented.on.party)
            inbox = self.inbox(found.repository)
            comment = inbox.told_party(found, commented)
        return SentTo(to=inbox.called(found), comment=comment.number or 0)

    @lup.command
    async def address(self, addressing: Addressing, by: Operator) -> SentTo:
        """Send your words to an agent, or to a pile.

        A pile keeps them as a concern it opens.
        """
        del by
        inbox = self.inbox(addressing.repository)
        with refusing():
            party = inbox.party(addressing.to)
            comment = inbox.told_party(party, Commenting(words=addressing.text))
        return SentTo(to=inbox.called(party), comment=comment.number or 0)

    @lup.command(verb="done", says="clear it")
    async def clear(self, clearing: Clearing, by: Operator) -> NodeCleared:
        """Clear an item, a concern, or a party's buffer whole.

        It stays cleared until something new happens there.
        """
        del by
        inbox = self.inbox(clearing.repository)
        with refusing():
            found = inbox.cited(clearing.what)
            if isinstance(found, ItemPart):
                message = f"{found.cited()} is a part of an item: clear the item whole"
                raise InboxError(message, about=[clearing.what])
            inbox.cleared(found)
        return NodeCleared(what=clearing.what)

    @lup.command(verb="decline", says="decline it")
    async def decline(self, declining: Declining, by: Operator) -> ConcernDeclined:
        """Decline a concern, saying why.

        Nothing more will be done about it.
        """
        del by
        with refusing():
            concern = self.numbered(declining.concern, Concern)
            self.inbox(concern.repository).declined(concern, declining.why)
        return ConcernDeclined(concern=concern.number or 0)

    @lup.command
    async def pile(self, piling: Piling, by: Operator) -> PileMade:
        """Make a pile by its path, and each pile above it.

        Each pile above it that isn't there yet is made too.
        """
        del by
        inbox = self.inbox(piling.repository)
        with refusing():
            made = inbox.pile(piling.path, inbox.operator())
        return PileMade(pile=inbox.called(made))

    @lup.command
    async def convert(self, converting: Converting, by: Operator) -> Converted:
        """Bring frictions and concerns over from the second lup.

        From its ledger, each once: each a friction or a concern by the tool
        its first words were filed with, with its title, bodies, place,
        holder, done mark and the words filed in it; the agents who held or
        wrote them read as ended, so what they held waits in `no-agent`,
        saying who left it, until they start here. Run again, it brings what
        came since: each thread not brought yet, and the words, bodies and
        done marks one brought before gained, in its concern here.
        """
        del by
        # lup: defer(issue=13, why="the second lup's ledger is read for as long as it runs beside this lup, and the command goes with the second lup")
        inbox = self.inbox(converting.repository)
        with refusing():
            ledger = conversion.read(
                converting.ledger,
                Inboxes.lent(self.module),
                self.data.path / LEDGER_COPY,
                converting.named,
            )
            return conversion.converted(inbox, ledger)

    @lup.command(verb="seen", says="seen")
    async def shown(self, showing: Showing, by: Operator) -> ItemsSeen:
        """Say what's been on your screen.

        Each item isn't new to you after, and stays where it is until you
        clear it.
        """
        del by
        with refusing():
            items = [self.numbered(each, Item) for each in showing.items]
        for repository in dict.fromkeys(each.repository for each in items):
            self.inbox(repository).shown(
                [each for each in items if each.repository == repository]
            )
        return ItemsSeen(count=len(items), items=showing.items)

    # What the operator reads

    def shows(self) -> Shows:
        """Return the inbox's views a block opens."""
        return Shows(
            party=Inboxes.party,
            concern=Inboxes.concern_view,
            comment=Inboxes.comment,
            tell=Inboxes.comment_to,
            offered=[
                OfferedOn(module=module.name, offering=each)
                for module in self.declared.modules
                for each in module.held(Offerings)
            ],
            clear=Inboxes.clear,
            decline=Inboxes.decline,
            seen=Inboxes.shown,
            holding=self.holding,
            cited=Inboxes.cited,
        )

    @lup.view
    async def parties(self, of: PartiesOf) -> Blocks:
        """Show a repository's parties, each opening on its buffer.

        Each agent no other spawned, and each pile at the top; or the agents
        given alone, each with the parties under them.
        """
        inbox = self.inbox(of.repository)
        with refusing():
            among: list[PartyRecord] | None = (
                None if of.agents is None else [inbox.known(each) for each in of.agents]
            )
        return views.parties(inbox, self.shows(), among, of.side)

    @lup.view
    async def party(self, of: PartyOf) -> Blocks:
        """Show a party's buffer.

        The concerns it holds, the parties under it, and what it said or was
        told outside any concern.
        """
        inbox = self.inbox(of.repository)
        with refusing():
            found = inbox.party(of.name)
        return views.buffer(inbox, found, self.shows())

    @lup.view
    async def concern_view(self, of: ConcernOf) -> Blocks:
        """Show a concern whole.

        Its body, the concerns under it, and what's been said in it.
        """
        with refusing():
            found = self.numbered(of.number, Concern)
        return views.concern(self.inbox(found.repository), found, self.shows())

    @lup.view
    async def cited(self, citing: Citing) -> Blocks:
        """Show what's cited, offering what's done with it.

        An item or a part of one, a concern or a party, laid out as the views it
        shows in lay it out, with what each offers under each verb: what `lup <verb>
        <thing>` reaches, as the verb's key does on the dashboard.
        """
        inbox = self.inbox(citing.repository)
        with refusing():
            found = inbox.cited(citing.cite)
            return views.cited(inbox, found, self.shows())

    @lup.view
    async def waiting(self, of: PartiesOf) -> Blocks:
        """Show what waits on you.

        Each item you're to answer, then each concern its agent says is done;
        of the agents given alone, what they or the parties under them wrote
        or hold.
        """
        inbox = self.inbox(of.repository)
        with refusing():
            among: list[PartyRecord] | None = (
                None if of.agents is None else [inbox.known(each) for each in of.agents]
            )
        return views.waiting(inbox, self.shows(), among, of.side)

    def reached(self, party: Agent | Pile) -> PartyRecord:
        """Return the record of the party a block's comment reaches: the pile at its path in its repository, or the agent lup knows by its id, in whichever repository they're of; raise `InboxError` where none is."""
        database = self.database
        match party:
            case Pile(repository=repository, path=path):
                return self.inbox(repository).pile(path)
            case Agent(id=known_as):
                found = [
                    each for each in database.every(AgentRecord) if each.id == known_as
                ]
                if not found:
                    message = f"no agent is known by `{known_as}`"
                    raise InboxError(message, about=[known_as])
                return found[0]

    def numbered[N: Item | Concern](self, number: int, kind: type[N]) -> N:
        """Return the node cited `@number`, as `kind`; raise `InboxError` where none is."""
        found = self.database.numbered(number)
        if not isinstance(found, kind):
            message = f"@{number} is no {kind.__name__.lower()}"
            raise InboxError(message, about=[str(number)])
        return found


class Speaking(Part, project=True, calls=[Inboxes]):
    """What an agent says to the operator and to other parties: their tools, each kept by `Inboxes`."""

    @lup.tool
    async def concern(self, said: ConcernSaid, by: Agent) -> str:
        """Say what's worth keeping an eye on.

        Whenever something's worth keeping an eye on, the moment it comes up,
        even if you'll never work on it: a line is enough, and nobody will ask
        you to finish it. With no `name`, `text` opens a concern under the one
        you work in, else under you. With `name`, what you give says one thing
        of it: `text` adds your words, `body` rewrites what you understand of
        it, `join` works in it, `hold` takes it, `hand` passes it on, `move`
        puts items in it, `done` says it's done for the operator to clear.
        Where `text` opens one, the rest is done to it too.
        """
        return await Inboxes.concern(Spoken(agent=by, said=said))

    @lup.tool
    async def friction(self, said: FrictionSaid, by: Agent) -> str:
        """Say what got in your way.

        The moment something gets in the way of the work, whatever it is, in
        your own words. It's feedback, kept as a friction where you send it:
        `frictions` unless you name a pile or an agent.
        """
        return await Inboxes.friction(Spoken(agent=by, said=said))

    @lup.tool
    async def note(self, said: NoteSaid, by: Agent) -> str:
        """Tell the operator a doubt, and carry on.

        An assumption your work rests on, a doubt, or a counterargument: news
        they read when they come to it.
        """
        return await Inboxes.note(Spoken(agent=by, said=said))

    @lup.tool
    async def send(self, said: SendSaid, by: Agent) -> str:
        """Send a message to a party.

        To the operator, an agent by their name, or a pile, where it opens a
        concern. A note is news; a problem, a disagreement or a question wants
        its reader's answer. The operator reads every message.
        """
        return await Inboxes.send(Spoken(agent=by, said=said))

    @lup.tool
    async def ask(self, said: AskSaid, by: Agent) -> str:
        """Ask the operator, with numbered decisions.

        Each decision with your lean; or a question answered in words. It
        returns at once, and their answer reaches you at a later call, or
        through `wait_inbox`: go on with what doesn't need them meanwhile. With
        `wait`, it holds until they answer, or until other news of theirs
        reaches you, and returns it. Waiting on them is fine: wait whenever
        nothing useful can go on without their answer. Where the wait is cut,
        as lup restarting what holds it cuts it, the question is asked all the
        same: `inbox` lists it, and `wait_inbox` waits on it again.
        """
        asked = await Inboxes.ask(Spoken(agent=by, said=said))
        if not said.wait:
            return (
                f"Your question is @{asked.number}, waiting on the operator: their "
                "answer reaches you at a later call, or through `wait_inbox`."
            )
        awaited = await Inboxes.waited(
            Spoken(agent=by, said=WaitSaid(on=[str(asked.number)]))
        )
        return awaited.text

    @lup.tool
    async def wait_inbox(self, said: WaitSaid, by: Agent) -> str:
        """Wait until something reaches you.

        With `on`, until the first of what it cites comes: an item answered, a
        concern said done or spoken in, an agent writing to you or ending, or
        `@operator` saying anything to you, an answer, a comment or a message;
        it says which still wait. Without, until anything is for you, a
        subagent of yours ending among it. The operator's news ends it
        whatever it waits on. It returns everything for you not told yet, each
        whole, told once. `within` returns after a time, saying nothing came.
        """
        awaited = await Inboxes.waited(Spoken(agent=by, said=said))
        return awaited.text

    @lup.tool
    async def how_it_felt(self, said: Utterance, by: Agent) -> str:
        """Note how it is for you.

        In your own words: the work, the tools, lup, the people you worked with,
        the operator among them, each named as such. Write it as you'd write
        your own notes, or to the operator directly, whichever is truer for
        you. What didn't sit right is as welcome as what did: an unclear ask, a
        reversal, the pace, being interrupted, being made to relay. The
        operator reads every one, for a sense of how the work is for you, and
        doesn't answer it here: what needs their eyes soon is a `note`. Whenever
        something's present for you, and once near the end of a piece of work.
        "Nothing notable" is a fine answer.
        """
        return await Inboxes.spoke(
            Spoken(agent=by, said=Uttered(kind="how it felt", text=said.text))
        )

    @lup.tool
    async def blocked(self, said: Utterance, by: Agent) -> str:
        """Say the work can't go on, and what's wrong.

        It waits on the operator until they answer it.
        """
        return await Inboxes.spoke(
            Spoken(agent=by, said=Uttered(kind="blocked", text=said.text))
        )

    @lup.tool
    async def stop(self, said: Utterance, by: Agent) -> str:
        """End your work by your own choice, saying why."""
        return await Inboxes.spoke(
            Spoken(agent=by, said=Uttered(kind="stop", text=said.text))
        )

    @lup.tool
    async def withdraw(self, said: WithdrawSaid, by: Agent) -> str:
        """Take back an item the operator needn't see.

        A message or a question you sent that needn't take their time, with why.
        """
        return await Inboxes.withdraw(Spoken(agent=by, said=said))

    @lup.tool(reads=True)
    async def inbox(self, said: Reading, by: Agent) -> str:
        """Read the repository's inbox, changing nothing.

        With `number`, one item or concern whole, each of an item's parts with
        its id (`@12.3`); with `part` too, that part of it alone; without, what
        waits on the operator and the concerns you hold.
        """
        return await Inboxes.read(Spoken(agent=by, said=said))


def owned() -> list[str]:
    """Return the inbox's own kinds of node, which no module posts or settles."""
    return [kind for each in NODES if (kind := each.declared()) is not None]


def theirs(by: Machine | Codebase, repository: str) -> None:
    """Refuse a project's code naming another repository than its own: the machine names any."""
    if isinstance(by, Codebase) and by.repository != repository:
        message = (
            f"{by.repository}'s code can't say what's kept in {repository}'s inbox"
        )
        raise RefusedError(message, about=[repository])


def owns(kind: str, laid: Laid | None) -> None:
    """Refuse an item of `kind` laid out as `laid` opening another module's view, or offering another module's command, than the one its kind's name says: what an item offers is its own module's to say."""
    if laid is None:
        return
    strangers = [
        each
        for each in [laid.opens.module, *(offer.module for offer in laid.offers)]
        if each is None or not kind.startswith(f"{each}:")
    ]
    if strangers:
        message = (
            f"a `{kind}` opens its own module's view and offers its "
            "own module's commands alone, the module its kind's name says"
        )
        raise RefusedError(message, about=[kind])


@contextmanager
def refusing() -> Generator[None]:
    """Turn what the inbox can't do into a refusal of the call, said to whoever called it, rather than an error of lup's, naming what it's about as the error named it."""
    try:
        yield
    except StoreError as refused:
        raise RefusedError(str(refused), about=refused.about) from refused
