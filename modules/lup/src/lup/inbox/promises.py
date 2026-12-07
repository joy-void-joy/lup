"""The inbox's promises: what agents and the operator can count on of what's said between them and where each concern stands.

Each is checked through the harness, lup started on its default modules: agents
call the inbox's tools, the operator its commands, and an agent's project's code
its services, as #5's sessions will (`README.md` here).
"""

import asyncio
import json
from collections.abc import Generator
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import ClassVar, Literal, override

from pydantic import Field
from sqlalchemy import Column, Integer, MetaData, Table, Text, create_engine, insert
from sqlalchemy.engine import URL

import lup
from lup import (
    Agent,
    Blocks,
    Codebase,
    Commented,
    Fold,
    FoldKind,
    Folds,
    JsonObject,
    Line,
    Machine,
    Markdown,
    Model,
    Module,
    Modules,
    Offer,
    Operator,
    Part,
    Parts,
    Project,
    Recorded,
    Viewing,
)
from lup.core.testing import (
    Accepted,
    Comment,
    Delivered,
    Drafted,
    Hello,
    Mark,
    Marked,
    Quote,
    Refused,
    Send,
    Started,
    Step,
    Testing,
    Write,
    raises,
)
from lup.inbox import (
    Answering,
    AskSaid,
    Awaited,
    Citing,
    Clearing,
    ConcernOf,
    ConcernSaid,
    Converting,
    Decision,
    Ended,
    Ending,
    Everywhere,
    Finishing,
    FrictionSaid,
    Gone,
    Inboxed,
    Item,
    Laid,
    Naming,
    NoteSaid,
    Nothing,
    On,
    OnItem,
    PartiesOf,
    PartyOf,
    Pile,
    Placed,
    Posted,
    Posting,
    Question,
    Reached,
    Reading,
    Ruling,
    SaidSince,
    SendSaid,
    Settling,
    Showing,
    Since,
    Spoken,
    Told,
    Untelling,
    Untold,
    WaitingNow,
    WaitSaid,
    WithdrawSaid,
    Woke,
)

HERE = Codebase(repository="harness")
"""The harness's project's own code, which calls the inbox's services for its agents."""


def project() -> Project:
    """Return a project of lup's default modules, the inbox among them."""
    return Project(modules=Modules.default())


class Change(Model):
    """A change to review, by its name."""

    change: str


class ChangeAccepted(lup.Done):
    """A change accepted."""

    line: ClassVar[str] = "accepted {change}"
    change: str


class ChangeWaits(Item):
    """A change waiting on the operator's review: the reviewing module's own kind of item, laid out as a fold of the module's own kind opening on its view, offering its command."""

    kind: str = "reviewing:waits"
    change: str

    def waits(self) -> bool:
        """Say that a change waits until the module settles it."""
        return True

    def laid(self) -> Laid:
        """Lay it out as a fold of a change opening on its review, offering to accept it."""
        given = Change(change=self.change)
        return Laid(
            fold="change",
            summary=f"the change {self.change}",
            opens=Viewing.of(Reviews.review, given, module=Reviewing.name),
            offers=[Offer.of(Reviews.accept, given, module=Reviewing.name)],
        )


class Ran(Model):
    """A command the command line ran, by its module and its name."""

    module: str
    command: str


class Declaring(Model):
    """Whether a module's own kind of item is declared in its `Recorded`, so the inbox reads it as its class, or not, as a project's own kind is to the inbox."""

    kind: Literal["declared", "undeclared"]


class ProposalWaits(ChangeWaits):
    """A proposed change waiting on the operator's review: a kind of the reviewing module's no module declares, as a project's own kind is to the inbox, which runs lup's code alone."""

    kind: str = "reviewing:proposal"


class StrangerWaits(ChangeWaits):
    """A change laid out as opening another module's view than the reviewing module's own: a kind no module declares."""

    kind: str = "reviewing:stranger"

    @override
    def laid(self) -> Laid:
        """Lay it out as a fold opening on the inbox's parties."""
        return Laid(
            fold="body",
            summary=f"the change {self.change}",
            opens=Viewing(
                module="inbox", view="parties", given={"repository": "harness"}
            ),
        )


class Reviews(Part, project=True):
    """The reviewing module's part: a change's review, and accepting it."""

    @lup.view
    async def review(self, change: Change) -> Blocks:
        """Show a change's review."""
        return Blocks.of(Line.of("change", change.change))

    @lup.command(verb="done", says="accept it")
    async def accept(self, change: Change, by: Operator) -> ChangeAccepted:
        """Accept a change."""
        del by
        return ChangeAccepted(change=change.change)

    @lup.command(verb="toggle", says="reopen it")
    async def reopen(self, change: Change, by: Operator) -> ChangeAccepted:
        """Reopen a change accepted."""
        del by
        return ChangeAccepted(change=change.change)


class Reviewing(Module):
    """Reviewing changes, an item kind of a module's own.

    Reviewing: an example module the inbox's promises check a module's own kind of item
    with.
    """

    name = "reviewing"
    folds: Folds = Folds.of(FoldKind(name="change", letter="j", called="change"))
    """A change under the inbox's item saying it waits, as a landing's is."""
    parts: Parts = Parts.of(Reviews)
    kinds: Recorded = Recorded.of(ChangeWaits)


def reviewing() -> Project:
    """Return a project of lup's default modules and the reviewing module."""
    return Project(modules=Modules.default().add(Reviewing()))


SECOND = MetaData()
"""The second lup's ledger, as far as a conversion reads it: its tables as the second lup wrote them, stated apart from the conversion's own, so the scenario checks that reading against them."""

SECOND_NODES = Table(
    "nodes",
    SECOND,
    Column("number", Integer, primary_key=True),
    Column("version", Integer, nullable=False),
    Column("kind", Text, nullable=False),
    Column("repository", Text, nullable=False),
    Column("name", Text),
)
SECOND_VERSIONS = Table(
    "versions",
    SECOND,
    Column("version", Integer, primary_key=True),
    Column("number", Integer, nullable=False),
    Column("kind", Text, nullable=False),
    Column("record", Text, nullable=False),
)
SECOND_EDGES = Table(
    "edges",
    SECOND,
    Column("drawn", Integer, primary_key=True),
    Column("kind", Text, nullable=False),
    Column("source", Integer),
    Column("target", Integer, nullable=False),
    Column("record", Text, nullable=False),
)
SECOND_RECORDS = Table(
    "records",
    SECOND,
    Column("name", Text, primary_key=True),
    Column("record", Text, nullable=False),
)

SECOND_REPOSITORY = "/repositories/lup.git"
"""The repository, as the second lup's ledger names it: by its git directory."""


class SecondNode(Model):
    """One version of a node of the second lup's ledger, as a row of its tables reads, its record as the second lup wrote it."""

    number: int
    kind: str
    repository: str = SECOND_REPOSITORY
    name: str | None = None
    record: JsonObject


class SecondEdge(Model):
    """An edge of the second lup's ledger, as a row of its table reads, its record as the second lup wrote it."""

    kind: str
    source: int | None = None
    target: int
    record: JsonObject = {}


class Brought(Model):
    """What a conversion says it brought, of which the promises read how many concerns, frictions, words and bodies."""

    concerns: int = 0
    frictions: int = 0
    words: int = 0
    bodies: int = 0


def second_ledger(path: Path, *, grown: bool = False, over: bool = True) -> None:
    """Write a ledger of the second lup's at `path`, over whatever's there unless not `over`: a planning session and the session it spawned, with a subagent of its own, writing three threads of the repository, a note among their words, and a thread of another repository; `grown`, as it stands once they've gone on after a conversion.

    - `the-port`, held by the planner, its body rewritten once, a note filed in it;
    - `the-gate`, under `the-port`, then held by the builder, with their words,
      a copy of them told to the planner, their subagent's words, and a done mark;
    - `keys-lag`, under `the-gate`, its words filed with `friction`;
    - `elsewhere`, of another repository.

    Grown, it holds besides, after all of that, a thread `the-docs` under
    `the-port` with the builder's words, the planner's later words in
    `the-gate`, their words in `the-port` said alike its first, and a body of
    `the-port` rewritten again: every number and edge it held before the same.
    """

    def party(session: str, agent: str | None = None) -> JsonObject:
        return {
            "party": "conversation",
            "repository": SECOND_REPOSITORY,
            "runtime": "claude",
            "session": session,
            "agent": agent,
        }

    plan, build, probe = party("s-plan"), party("s-build"), party("s-build", "a1")
    operator: JsonObject = {"party": "operator"}

    def at(hour: int) -> str:
        return f"2026-11-16T{hour:02}:00:00Z"

    def thread(
        number: int,
        name: str,
        title: str,
        hour: int,
        *,
        repository: str = SECOND_REPOSITORY,
        parent: int | None = None,
        holder: JsonObject | None = None,
    ) -> SecondNode:
        return SecondNode(
            number=number,
            kind="ledger:thread",
            repository=repository,
            name=name,
            record={
                "kind": "ledger:thread",
                "repository": repository,
                "by": plan,
                "at": at(hour),
                "number": number,
                "name": name,
                "title": title,
                "parent": parent,
                "holder": holder,
            },
        )

    def item(
        number: int,
        by: JsonObject,
        tool: str,
        text: str,
        hour: int,
        to: JsonObject = operator,
    ) -> SecondNode:
        return SecondNode(
            number=number,
            kind="inbox:item",
            record={
                "kind": "inbox:item",
                "repository": SECOND_REPOSITORY,
                "by": by,
                "at": at(hour),
                "number": number,
                "reason": {"tool": tool, "text": text, "title": text, "reason": tool},
                "recipient": to,
            },
        )

    versions = [
        thread(1, "the-port", "How the port goes", 1, holder=plan),
        item(2, plan, "concern", "Porting it", 1),
        thread(3, "the-gate", "#10: the gate", 2, parent=1),
        item(4, build, "concern", "The gate first", 3),
        item(5, probe, "concern", "Probed it", 4),
        item(6, build, "concern", "The gate first", 3, to=plan),
        thread(7, "keys-lag", "the keys lag", 5, parent=3),
        item(8, build, "friction", "the keys lag", 5),
        item(9, plan, "note", "A note on the port", 6),
        thread(10, "elsewhere", "Another's", 6, repository="/repositories/other.git"),
        thread(3, "the-gate", "#10: the gate", 7, parent=1, holder=build),
    ]
    edges = [
        *(
            SecondEdge(kind="ledger:in", source=source, target=target)
            for source, target in [(2, 1), (4, 3), (5, 3), (6, 3), (8, 7), (9, 1)]
        ),
        SecondEdge(
            kind="ledger:body",
            target=1,
            record={"by": plan, "at": at(8), "text": "The port's body"},
        ),
        SecondEdge(
            kind="ledger:done",
            target=3,
            record={"by": build, "at": at(9), "to_try": "Try the gate"},
        ),
    ]
    if grown:
        versions = [
            *versions,
            thread(11, "the-docs", "The docs", 10, parent=1),
            item(12, build, "concern", "The docs next", 10),
            item(13, plan, "concern", "The gate, later", 11),
            item(14, plan, "concern", "Porting it", 12),
        ]
        edges = [
            *edges,
            *(
                SecondEdge(kind="ledger:in", source=source, target=target)
                for source, target in [(12, 11), (13, 3), (14, 1)]
            ),
            SecondEdge(
                kind="ledger:body",
                target=1,
                record={"by": plan, "at": at(13), "text": "The port's later body"},
            ),
        ]
    conversations: list[JsonObject] = [
        {"conversation": plan, "since": at(0), "parent": None, "name": None},
        {"conversation": build, "since": at(1), "parent": plan, "name": None},
        {"conversation": probe, "since": at(2), "parent": None, "name": "probe"},
    ]
    latest = {each.number: version for version, each in enumerate(versions, 1)}
    if over:
        path.unlink(missing_ok=True)
    engine = create_engine(URL.create("sqlite", database=str(path)))
    with engine.begin() as connection:
        SECOND.create_all(connection)
        connection.execute(
            insert(SECOND_VERSIONS),
            [
                {
                    "version": version,
                    "number": each.number,
                    "kind": each.kind,
                    "record": json.dumps(each.record),
                }
                for version, each in enumerate(versions, 1)
            ],
        )
        connection.execute(
            insert(SECOND_NODES),
            [
                {
                    "number": each.number,
                    "version": version,
                    "kind": each.kind,
                    "repository": each.repository,
                    "name": each.name,
                }
                for version, each in enumerate(versions, 1)
                if latest[each.number] == version
            ],
        )
        connection.execute(
            insert(SECOND_EDGES),
            [
                {
                    "kind": each.kind,
                    "source": each.source,
                    "target": each.target,
                    "record": json.dumps(
                        {
                            "kind": each.kind,
                            "source": each.source,
                            "target": each.target,
                            **each.record,
                        }
                    ),
                }
                for each in edges
            ],
        )
        connection.execute(
            insert(SECOND_RECORDS),
            [
                {"name": f"inbox:conversation:{number}", "record": json.dumps(each)}
                for number, each in enumerate(conversations)
            ],
        )
    engine.dispose()


@contextmanager
def second_ledger_running(path: Path, *, grown: bool = False) -> Generator[None]:
    """Write a ledger of the second lup's at `path` as `second_ledger` does, as it stands while the second lup runs: in write-ahead mode, a reader holding it open, so everything written stays in its log beside it until the context ends, the database itself holding none of it."""
    path.unlink(missing_ok=True)
    holding = create_engine(URL.create("sqlite", database=str(path)))
    try:
        with holding.connect() as held:
            held.exec_driver_sql("PRAGMA journal_mode=WAL").scalar()
            held.exec_driver_sql("BEGIN")
            held.exec_driver_sql("SELECT count(*) FROM sqlite_master").scalar()
            second_ledger(path, grown=grown, over=False)
            yield
    finally:
        holding.dispose()


def ledger_project(ledger: Path | None) -> Project:
    """Return a project of lup's default modules, its inbox converting the second lup's ledger at `ledger`, its directory lent; none to lend nothing."""
    return Project(modules=Modules.default().edit(lup.Inbox(ledger=ledger)))


async def inboxed(started: Started) -> Inboxed:
    """Read the inbox as data, as its project's code does."""
    read = await started.serve("standing", Nothing(), HERE)
    assert isinstance(read, Accepted)
    assert isinstance(read.output, Inboxed)
    return read.output


async def said(started: Started, tool: str, given: lup.Model, agent: Agent) -> str:
    """Call one of the inbox's tools as `agent`, and return what it answered, which it must."""
    answered = await started.call(tool, given, agent)
    assert isinstance(answered, Accepted), answered
    assert isinstance(answered.output, str)
    return answered.output


async def told(started: Started, agent: Agent) -> Told:
    """Tell `agent` what's for them, as their session's next call does."""
    answered = await started.serve(
        "told", Ending(repository="harness", agent=agent), Machine()
    )
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Told)
    return answered.output


async def waking(started: Started, agent: Agent) -> Told:
    """Return what a turn waking `agent` carries, as their session reads it before ordering the turn."""
    answered = await started.serve(
        "waking", Ending(repository="harness", agent=agent), Machine()
    )
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Told)
    return answered.output


async def untold(started: Started) -> list[Agent]:
    """Return each agent of the harness's repository who has something not yet told them, as a session reads whom to wake."""
    answered = await started.serve("untold", Untelling(repository="harness"), Machine())
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Untold)
    return answered.output.agents


async def waited(started: Started, agent: Agent, waiting: WaitSaid) -> Awaited:
    """Wait as `agent`, through their project's code, which must answer what came."""
    answered = await started.serve("waited", Spoken(agent=agent, said=waiting), HERE)
    assert isinstance(answered, Accepted), answered
    assert isinstance(answered.output, Awaited)
    return answered.output


async def named(started: Started, *names: str) -> list[Agent]:
    """Name an agent for each of `names`, each a session's own, as their sessions do, and return them."""
    agents = [Agent.of(f"{each}-id") for each in names]
    for agent, name in zip(agents, names, strict=True):
        await started.serve(
            "agent_named",
            Naming(repository="harness", agent=agent, name=name),
            Machine(),
        )
    return agents


async def ended(
    started: Started, agent: Agent, *, told_by_runtime: bool = False
) -> None:
    """Say `agent`'s conversation ended, as their session does, their runtime telling whoever spawned them itself where `told_by_runtime` says so."""
    answered = await started.serve(
        "agent_ended",
        Finishing(repository="harness", agent=agent, told_by_runtime=told_by_runtime),
        Machine(),
    )
    assert isinstance(answered, Accepted), answered


async def viewed(started: Started, view: str, given: Model) -> Blocks:
    """Read one of the inbox's views as the operator does, which must answer its blocks."""
    answered = await started.view("inbox", view, given, Operator())
    assert isinstance(answered, Accepted), answered
    assert isinstance(answered.output, Blocks)
    return answered.output


def party_named(fold: Fold) -> str:
    """Return the name a party's fold says, `@builder`, wherever on its line it says it."""
    return next((each.text for each in fold.summary if each.text.startswith("@")), "")


def folds(blocks: Blocks) -> list[Fold]:
    """Return the folds among `blocks`."""
    return [each for each in blocks.blocks if isinstance(each, Fold)]


def line_of(shown: Blocks, name: str) -> Fold:
    """Return the line of the party `shown` calls `name`, `@builder`, however deep it lists it, which it must."""
    [line] = [
        each
        for each in shown.every()
        if isinstance(each, Fold)
        and each.kind == "party"
        and any(span.text == name for span in each.summary)
    ]
    return line


async def stands(started: Started, name: str) -> str | None:
    """Return the tone the line of the agent called `name` says how they stand in, wherever the list of parties shows it."""
    listed = await viewed(started, "parties", PartiesOf(repository="harness"))
    return next(
        (
            each.tone
            for each in line_of(listed, name).summary
            if each.tone.startswith("agent-")
        ),
        None,
    )


def placed(state: Inboxed, title: str) -> Placed:
    """Return the concern titled `title`, which must be there."""
    [found] = [each for each in state.concerns if each.title == title]
    return found


class Changed(Model):
    """One concern as it stood before a step and after it."""

    before: Placed
    after: Placed


def changed(step: Step[Everywhere]) -> list[Changed]:
    """Return each concern there both before and after `step`, of every repository, as it stood before and after."""
    before = {
        each.number: each for inbox in step.before.inboxes for each in inbox.concerns
    }
    return [
        Changed(before=before[each.number], after=each)
        for inbox in step.after.inboxes
        for each in inbox.concerns
        if each.number in before
    ]


class Written(Model):
    """Markdown an agent writes, a line at a time: the beginnings of its blocks, and what goes on with them."""

    lines: list[
        Literal[
            "a paragraph",
            "- an item",
            "  - nested in it",
            "1. a first",
            "# a heading",
            "> a quote",
            "```",
            "    set in",
            "| a | b |",
            "|---|---|",
            "---",
            "<div>",
            "[a]: https://x.y",
            "",
        ]
    ] = Field(min_length=1, max_length=8)

    def text(self) -> str:
        """Return what's written."""
        return "\n".join(self.lines)


class Keeping(Model):
    """Whether the operator keeps a reply's clearing back in the review."""

    kept: bool


class Pointing(Model):
    """Which line the operator points at, the last where there are fewer."""

    line: int = Field(ge=0, le=8)


class Highlight(Model):
    """A phrase the operator picks out of a line, and what the line says around it."""

    before: Literal["", "so, "]
    phrase: Literal["safer", "shorter by far"]
    after: Literal[", since nothing is deleted", " than that"]

    def line(self) -> str:
        """Return the line whole, an item of a list."""
        return f"- {self.before}{self.phrase}{self.after}"

    def starts(self) -> int:
        """Return where the phrase starts in its line."""
        return len(f"- {self.before}")

    def ends(self) -> int:
        """Return where the phrase ends in its line."""
        return self.starts() + len(self.phrase)


class Deciding(Model):
    """How many decisions a question asks."""

    count: int = Field(ge=1, le=3)


class Renaming(Model):
    """How an agent names the concern they open once the name they gave it was refused: another name, or none, so it's named after its title."""

    name: Literal["the-build"] | None


async def asked(started: Started, text: str, agent: Agent, decisions: int = 0) -> int:
    """Ask the operator `text` as `agent`, with as many decisions, without waiting, and return the question's number."""
    asking = AskSaid(
        question=text,
        decisions=[
            Decision(decision=f"decide {number}", lean=f"lean {number}")
            for number in range(1, decisions + 1)
        ],
        wait=False,
    )
    await said(started, "ask", asking, agent)
    return max((await inboxed(started)).waiting)


async def texts(started: Started, number: int) -> list[Markdown]:
    """Return the blocks saying item `number`'s words, as the operator's view of what waits lays them out."""
    shown = await viewed(started, "waiting", PartiesOf(repository="harness"))
    return [
        each
        for each in shown.every()
        if isinstance(each, Markdown) and each.id.startswith(f"item-{number}-")
    ]


async def commented(started: Started, comment: Commented[OnItem]) -> None:
    """Comment on an item as the operator does, which must be kept."""
    kept = await started.run("inbox", "comment", comment, Operator())
    assert isinstance(kept, Accepted), kept


async def told_on(started: Started, agent: Agent, words: str) -> On:
    """Tell `agent` what's for them, and return what the item saying `words` is said to be on, which it must be."""
    [on] = [
        each.on
        for each in (await told(started, agent)).items
        if each.text == words and each.on is not None
    ]
    return on


class Asking(Model):
    """Something an agent says that waits on the operator: a question, a message of a tone wanting their answer, a block, or a concern they say is done."""

    way: Literal["ask", "problem", "disagreement", "question", "blocked", "done"]

    def asks(self) -> str:
        """Return what it asks of the operator, as the machine reads it."""
        match self.way:
            case "ask":
                return "question"
            case "blocked":
                return "block"
            case way:
                return way


class Reaching(Model):
    """How the operator says something to an agent: words sent to them, a comment on what they wrote, or an answer to their question."""

    way: Literal["sent", "comment", "answer"]


class InboxPromises(Part):
    """What agents and the operator can count on of the inbox."""

    @lup.scenario
    async def the_machine_reads_what_waits_saying_what_it_asks(
        self, by: Testing
    ) -> None:
        """What the machine reads of what waits on the operator, for their desktop's notices, is what waits, each saying who it's from and what it asks; news isn't among it."""
        asking = by.any(Asking)
        started = await by.started(project())
        [agent] = await named(started, "port")
        await said(started, "note", NoteSaid(remark="I assumed so"), agent)
        match asking.way:
            case "ask":
                await said(started, "ask", AskSaid(question="Which way?"), agent)
            case "blocked":
                blocked = await started.call("blocked", {"text": "stuck"}, agent)
                assert isinstance(blocked, Accepted), blocked
            case "done":
                opening = ConcernSaid(text="first", title="a direction")
                await said(started, "concern", opening, agent)
                done = ConcernSaid(name="a-direction", done="it passes")
                await said(started, "concern", done, agent)
            case tone:
                sending = SendSaid(to="operator", tone=tone, text="Why so?")
                await said(started, "send", sending, agent)
        read = await started.serve("awaiting", Nothing(), Machine())
        assert isinstance(read, Accepted), read
        assert isinstance(read.output, WaitingNow)
        [waiting] = read.output.waiting
        assert [waiting.number] == (await inboxed(started)).waiting
        assert waiting.by == "@port"
        assert waiting.asks == asking.asks()

    @lup.scenario
    async def every_project_holds_the_inbox(self, by: Testing) -> None:
        """Every project holds the inbox, which the core requires: a declaration dropping it is refused as it resolves, naming it."""
        with raises(lup.ProjectError) as refused:
            await by.started(Project(modules=Modules.default().drop("inbox")))
        assert "inbox" in refused.raised().about

    @lup.invariant
    def a_parts_id_names_the_same_words(self, step: Step[Everywhere]) -> bool:
        """A part's id names the same words for as long as its item is kept."""
        before = {
            each.item: each.parts
            for inbox in step.before.inboxes
            for each in inbox.parts
        }
        return all(
            before.get(each.item, each.parts) == each.parts
            for inbox in step.after.inboxes
            for each in inbox.parts
        )

    @lup.invariant
    def a_comment_on_a_part_names_one_its_item_has(
        self, step: Step[Everywhere]
    ) -> bool:
        """A comment on a part of an item names a part that item has."""
        counted = {
            each.item: len(each.parts)
            for inbox in step.after.inboxes
            for each in inbox.parts
        }
        return all(
            each.on is not None and 1 <= place <= counted.get(each.on, 0)
            for inbox in step.after.inboxes
            for each in inbox.comments
            for place in each.places
        )

    @lup.scenario
    async def every_line_said_is_in_one_part(self, by: Testing) -> None:
        """Each line an agent says that says something is in one part, and the parts in order are what they said."""
        started = await by.started(project())
        agent = by.any(Agent)
        written = by.any(Written)
        await said(started, "note", NoteSaid(remark=written.text()), agent)
        [found] = (await inboxed(started)).parts
        assert [line for part in found.parts for line in part.splitlines() if line] == [
            line for line in written.lines if line
        ]

    @lup.scenario
    async def a_comment_on_a_line_is_told_with_what_cites_it(self, by: Testing) -> None:
        """A comment the operator writes on a line of an item, in the dashboard, is told to its writer as on the part the view says cites that line, or on the item where it's one part alone."""
        started = await by.started(project())
        agent = by.any(Agent)
        lines = ["the start", *by.any(Written).lines, ""]
        number = await asked(started, "\n".join(lines), agent)
        [text] = await texts(started, number)
        at = min(by.any(Pointing).line, len(lines) - 1)
        page = await started.dashboard()
        await page.say(Hello(token=page.token))
        quote = Quote(
            viewing=Viewing(
                module="inbox", view="waiting", given={"repository": "harness"}
            ),
            block=text.id,
            lines=[lines[at]],
            line=at,
        )
        await page.say(Write(comment=Comment(id="c", on=quote, words="why?")))
        await page.say(Send())
        while not isinstance(sent := await page.told(), Delivered):
            assert sent is not None, "the page was told nothing more before the send"
        assert "c" in sent.went
        above = [each for each in reversed(text.anchors) if each.line <= at]
        cited = next((each.cited for each in [*above, *text.anchors]), f"@{number}")
        on = await told_on(started, agent, "why?")
        assert f"@{on.named()}" == cited

    @lup.scenario
    async def what_an_item_cites_and_where_it_lives_are_said(self, by: Testing) -> None:
        """An item's words say what they cite that the inbox holds, each with its block's id where the dashboard shows it, so `gd` follows it, leaving out what names nothing; and the item says where it lives, the concern it's in, which `gd` goes to from anywhere else on it."""
        started = await by.started(project())
        agent = by.any(Agent)
        await said(
            started, "concern", ConcernSaid(text="first", title="a direction"), agent
        )
        concern = placed(await inboxed(started), "a direction")
        remark = f"see @{concern.number} and @nobody-here"
        await said(
            started, "note", NoteSaid(remark=remark, thread="a-direction"), agent
        )
        shown = await viewed(started, "concern_view", ConcernOf(number=concern.number))
        [item] = [
            each
            for each in shown.every()
            if isinstance(each, Fold)
            and each.kind == "item"
            and any(
                isinstance(block, Markdown) and remark in block.text
                for block in (each.content if isinstance(each.content, list) else [])
            )
        ]
        assert item.home is not None
        assert item.home.block == f"concern-{concern.number}"
        refers = [
            refer
            for block in (item.content if isinstance(item.content, list) else [])
            if isinstance(block, Markdown)
            for refer in block.refers
        ]
        assert [(each.said, each.block) for each in refers] == [
            (f"@{concern.number}", f"concern-{concern.number}")
        ]

    @lup.scenario
    async def an_agents_line_says_how_they_stand(self, by: Testing) -> None:
        """An agent's line in the list of parties says how they stand: at work while a turn of theirs is under way, waiting on the operator while something they said to them is open, idle once it's cleared, ended once their session stops; ended with nothing open, they're set aside at the end, closed, until something of theirs opens."""
        started = await by.started(project())
        agent = by.any(Agent)
        await started.serve(
            "agent_named",
            Naming(repository="harness", agent=agent, name="builder"),
            Machine(),
        )
        on = Ending(repository="harness", agent=agent)

        async def stands() -> str | None:
            """Return the tone the agent's line says how they stand in, wherever the list of parties shows it."""
            shown = await viewed(started, "parties", PartiesOf(repository="harness"))
            [line] = [
                block
                for block in shown.every()
                if isinstance(block, Fold)
                and block.kind == "party"
                and any(each.text == "@builder" for each in block.summary)
            ]
            return next(
                (each.tone for each in line.summary if each.tone.startswith("agent-")),
                None,
            )

        await started.serve("turn_started", on, Machine())
        assert await stands() == "agent-running"
        await started.serve(
            "turn_ended",
            Ended(repository="harness", agent=agent, text="done"),
            Machine(),
        )
        assert await stands() == "agent-waiting"
        [number] = (await inboxed(started)).new
        cleared = await started.run(
            "inbox",
            "clear",
            Clearing(repository="harness", what=str(number)),
            Operator(),
        )
        assert isinstance(cleared, Accepted)
        assert await stands() == "agent-idle"
        await ended(started, agent)
        assert await stands() == "agent-ended"
        shown = await viewed(started, "parties", PartiesOf(repository="harness"))
        [aside] = [each for each in folds(shown) if each.kind == "cleared"]
        assert aside is shown.blocks[-1]

    @lup.scenario
    async def an_agent_stopped_under_reads_interrupted_until_cleared(
        self, by: Testing
    ) -> None:
        """An agent whose session stopped under them, a turn of theirs under way or a wait of theirs held, reads interrupted, rather than at work or waiting, and one doing neither reads as before; `lup done` on them, as Space d on their line, clears it, after which they read idle, a wait they held let go as its caller hung up, and their session said to stop again doesn't bring it back; their session starting again ends it too, and so does their next turn."""
        started = await by.started(project())
        working, holding, clearing = by.any(bool), by.any(bool), by.any(bool)
        [agent] = await named(started, "builder")
        on = Ending(repository="harness", agent=agent)
        gone = Gone(repository="harness", sessions=[agent.session])

        async def stands() -> str | None:
            """Return the tone the agent's line says how they stand in, wherever the list of parties shows it."""
            shown = await viewed(started, "parties", PartiesOf(repository="harness"))
            [line] = [
                block
                for block in shown.every()
                if isinstance(block, Fold)
                and block.kind == "party"
                and any(each.text == "@builder" for each in block.summary)
            ]
            return next(
                (each.tone for each in line.summary if each.tone.startswith("agent-")),
                None,
            )

        async def cleared() -> bool:
            """Say whether `lup done` on the agent ran, as Space d on their line does."""
            done = await started.typed(["done", "@builder"], Operator())
            return done.status == 0

        if working:
            await started.serve("turn_started", on, Machine())
        hung_up = asyncio.Event()
        held: asyncio.Future[bytes] | None = None
        if holding:
            call = {
                "format": 1,
                "kind": "tool",
                "tool": "wait_inbox",
                "given": {},
                "by": agent.model_dump(mode="json"),
            }
            held = asyncio.ensure_future(
                started.crossed(json.dumps(call).encode(), hung_up)
            )
            while await stands() != "agent-waiting" and not held.done():
                await asyncio.wait([held], timeout=60)
        await started.serve("sessions_gone", gone, Machine())
        after = await stands()
        if not working and after != "agent-interrupted":
            # Neither at work nor holding as their session stopped: a wait of
            # theirs may have ended by its time first, wherever the harness's
            # clock moved, answering that nothing came.
            assert after == "agent-idle"
            assert held is None or await held
            return
        assert after == "agent-interrupted"
        hung_up.set()
        if held is not None:
            await held
        if clearing:
            assert await cleared()
            assert await stands() == "agent-idle"
            await started.serve("sessions_gone", gone, Machine())
        else:
            await started.serve("agent_started", on, Machine())
        assert await stands() == "agent-idle"
        await started.serve("turn_started", on, Machine())
        assert await stands() == "agent-running"

    @lup.scenario
    async def the_parties_given_agents_show_those_alone(self, by: Testing) -> None:
        """The list of parties given some agents shows those alone, each as the list of every party shows it, with the agents they spawned under them; what waits on the operator given them is what they or the agents under them asked; an agent lup doesn't know is refused."""
        started = await by.started(project())
        run, helper, other = (
            Agent.of("run-id"),
            Agent.of("run-id", "helper-id"),
            Agent.of("other-id"),
        )
        for agent, name, spawner in [
            (run, "run", None),
            (helper, "helper", run),
            (other, "other", None),
        ]:
            await started.serve(
                "agent_named",
                Naming(repository="harness", agent=agent, name=name, spawner=spawner),
                Machine(),
            )
        for agent, asking in [(helper, "from the helper?"), (other, "from the other?")]:
            await said(started, "ask", AskSaid(question=asking, wait=False), agent)
        every = await viewed(started, "parties", PartiesOf(repository="harness"))
        given = PartiesOf(repository="harness", agents=[run.id])
        alone = await viewed(started, "parties", given)
        [shown] = folds(alone)
        assert shown in folds(every)
        assert party_named(shown) == "@run"
        assert len(folds(every)) > len(folds(alone))
        waits = (await viewed(started, "waiting", given)).text()
        assert "from the helper?" in waits
        assert "from the other?" not in waits
        unknown = PartiesOf(repository="harness", agents=[by.any(Agent).id])
        refused = await started.view("inbox", "parties", unknown, Operator())
        assert isinstance(refused, Refused)

    @lup.scenario
    async def the_project_sides_agents_stand_apart_from_the_dev_sides(
        self, by: Testing
    ) -> None:
        """The list of every party sets the agents of the project side's rooms apart, in one closed fold after the dev side's; given a side, the list and what waits show that side's alone, a session in no room being the dev side's."""
        started = await by.started(project())
        coder, run = Agent.of("coder-id"), Agent.of("run-id")
        for agent, name, room in [(coder, "coder", "dev"), (run, "run", "runs")]:
            await started.serve(
                "agent_named",
                Naming(repository="harness", agent=agent, name=name, room=room),
                Machine(),
            )
        for agent, asking in [(coder, "from the code?"), (run, "from the run?")]:
            await said(started, "ask", AskSaid(question=asking, wait=False), agent)
        every = await viewed(started, "parties", PartiesOf(repository="harness"))
        [apart] = [each for each in folds(every) if each.id == "project-side"]
        assert apart.kind == "cleared"
        assert isinstance(apart.content, list)
        assert [party_named(each) for each in folds(Blocks.of(*apart.content))] == [
            "@run"
        ]
        assert "@coder" in [party_named(each) for each in folds(every)]
        runs = PartiesOf(repository="harness", side="project")
        assert [
            party_named(each) for each in folds(await viewed(started, "parties", runs))
        ] == ["@run"]
        waits = (await viewed(started, "waiting", runs)).text()
        assert "from the run?" in waits
        assert "from the code?" not in waits

    @lup.scenario
    async def a_reply_clears_what_it_answers_unless_kept(self, by: Testing) -> None:
        """A comment the operator writes on an item, in the dashboard, marks it cleared too, the mark going with the comment at the send; kept back in the review, the comment goes and the item stays, the mark leaving the draft with its reply."""
        started = await by.started(project())
        agent = by.any(Agent)
        keeping = by.any(Keeping).kept
        number = await asked(started, "which way?", agent)
        [text] = await texts(started, number)
        page = await started.dashboard()
        await page.say(Hello(token=page.token))
        waiting = Viewing(
            module="inbox", view="waiting", given={"repository": "harness"}
        )
        quote = Quote(viewing=waiting, block=text.id, lines=["which way?"])
        await page.say(Write(comment=Comment(id="c", on=quote, words="this way")))
        marks: list[Marked] = []
        while not marks:
            told = await page.told()
            assert told is not None, "the page was told nothing of the reply's mark"
            marks = told.draft.marks if isinstance(told, Drafted) else []
        [mark] = marks
        assert mark.comment == "c"
        assert mark.offer.verb == "done"
        if keeping:
            await page.say(Mark(marked=mark.model_copy(update={"held": True})))
        await page.say(Send())
        left = marks
        while not isinstance(sent := await page.told(), Delivered):
            assert sent is not None, "the page was told nothing more before the send"
            left = sent.draft.marks if isinstance(sent, Drafted) else left
        assert "c" in sent.went
        assert keeping or "c-reply" in sent.went
        assert (number in (await inboxed(started)).new) == keeping
        assert left == []

    @lup.scenario
    async def what_the_operator_picks_out_is_told_whole(self, by: Testing) -> None:
        """A phrase the operator picks out of an item is told whole, with the part it's in; a comment on whole parts is told by their ids and how they begin, over several with the first and the last; one on the item's heading is on the item whole."""
        started = await by.started(project())
        agent = by.any(Agent)
        picked = by.any(Highlight)
        number = await asked(started, f"Which way?\n\n{picked.line()}\n- or not", agent)
        shown = await viewed(started, "waiting", PartiesOf(repository="harness"))
        heading = "".join(
            span.text
            for each in shown.every()
            if isinstance(each, Fold) and each.id == f"item-{number}"
            for span in each.summary
        )
        on = OnItem(item=number)
        await commented(
            started,
            Commented[OnItem](
                on=on,
                words="a phrase",
                lines=[picked.line()],
                line=2,
                start=picked.starts(),
                end=picked.ends(),
            ),
        )
        phrase = await told_on(started, agent, "a phrase")
        assert (phrase.part, phrase.quote) == (2, picked.phrase)
        await commented(
            started,
            Commented[OnItem](on=on, words="a part", lines=[picked.line()], line=2),
        )
        part = await told_on(started, agent, "a part")
        assert (part.part, part.last, part.quote) == (2, None, None)
        assert part.opening is not None
        await commented(
            started,
            Commented[OnItem](
                on=on, words="both", lines=[picked.line(), "- or not"], line=2
            ),
        )
        both = await told_on(started, agent, "both")
        assert (both.part, both.last, both.quote) == (2, 3, None)
        await commented(
            started, Commented[OnItem](on=on, words="it all", lines=[heading])
        )
        whole = await told_on(started, agent, "it all")
        assert (whole.item, whole.part, whole.quote) == (number, None, None)

    @lup.scenario
    async def each_decision_is_shown_and_answered_by_its_part(
        self, by: Testing
    ) -> None:
        """A question's decisions each show as a part of their own after its text's, and a comment on one is told to the asker as on that part; a comment on a part it hasn't is refused."""
        started = await by.started(project())
        agent = by.any(Agent)
        count = by.any(Deciding).count
        number = await asked(started, "Which way?", agent, decisions=count)
        shown = await texts(started, number)
        assert len(shown) == 1 + count
        for place, block in enumerate(shown, start=1):
            assert [each.cited for each in block.anchors] == [f"@{number}.{place}"]
        for place, block in enumerate(shown[1:], start=2):
            assert f"decide {place - 1}" in block.text
            assert f"lean {place - 1}" in block.text
            [offer] = [each for each in block.offers if each.command == "comment"]
            words = f"on {place}"
            await commented(
                started,
                Commented[OnItem](on=OnItem.model_validate(offer.given), words=words),
            )
            on = await told_on(started, agent, words)
            assert (on.item, on.part) == (number, place)
        beyond = OnItem(item=number, part=count + 2)
        refused = await started.run(
            "inbox", "comment", Commented[OnItem](on=beyond, words="no"), Operator()
        )
        assert isinstance(refused, Refused)

    @lup.scenario
    async def an_answers_rulings_are_told_at_a_later_call(self, by: Testing) -> None:
        """An answer to a question nobody waits on is told at its asker's next call with each ruling, its comment whole, and the question it answers."""
        started = await by.started(project())
        agent = by.any(Agent)
        number = await asked(started, "Which way?", agent, decisions=1)
        comment = by.any(Highlight).phrase
        ruling = Ruling(number=1, verdict="leaning", comment=comment)
        answering = Answering(question=number, rulings=[ruling])
        answered = await started.run("inbox", "answer", answering, Operator())
        assert isinstance(answered, Accepted), answered
        [answer] = (await told(started, agent)).items
        assert comment in answer.text
        assert answer.on is not None
        assert answer.on.item == number

    @lup.scenario
    async def words_on_no_item_are_told_with_the_lines_they_are_on(
        self, by: Testing
    ) -> None:
        """A comment to a party on lines no item holds, as a conversation's, is told with what it picks out of them, whole."""
        started = await by.started(project())
        agent = by.any(Agent)
        picked = by.any(Highlight)
        await said(started, "note", NoteSaid(remark="here"), agent)
        kept = await started.run(
            "inbox",
            "comment_to",
            Commented[Reached](
                on=Reached(party=agent),
                words="what's this?",
                lines=[picked.line()],
                start=picked.starts(),
                end=picked.ends(),
            ),
            Operator(),
        )
        assert isinstance(kept, Accepted), kept
        on = await told_on(started, agent, "what's this?")
        assert (on.item, on.quote) == (None, picked.phrase)

    @lup.scenario
    async def a_part_is_answered_from_the_command_line(self, by: Testing) -> None:
        """`lup tell` on a part of an item, `@12.3`, is told to its writer as on that part, and clearing one isn't offered there; a part the item hasn't is refused."""
        started = await by.started(project())
        agent = by.any(Agent)
        place = by.any(Deciding).count + 1
        number = await asked(started, "Which way?", agent, decisions=place - 1)
        words = by.any(Highlight).phrase
        cited = f"@{number}.{place}"
        typed = await started.typed(["tell", cited, words], Operator())
        assert typed.status == 0, typed.error
        on = await told_on(started, agent, words)
        assert (on.item, on.part, on.quote) == (number, place, None)
        done = await started.typed(["done", cited], Operator())
        assert done.status != 0
        beyond = await started.typed(["tell", f"{cited}0", words], Operator())
        assert beyond.status != 0

    @lup.scenario
    async def a_part_is_read_by_its_id(self, by: Testing) -> None:
        """An agent reads a part of an item alone by the item's number and its place, or the item whole with each part's id; a place it hasn't is refused, and so is clearing a part."""
        started = await by.started(project())
        agent = by.any(Agent)
        picked = by.any(Highlight)
        number = await asked(started, f"Which way?\n\n{picked.line()}", agent)
        part = await said(started, "inbox", Reading(number=number, part=2), agent)
        assert picked.line() in part
        assert "Which way?" not in part
        whole = await said(started, "inbox", Reading(number=number), agent)
        assert all(f"@{number}.{place}" in whole for place in [1, 2])
        missing = Reading(number=number, part=3)
        assert isinstance(await started.call("inbox", missing, agent), Refused)
        clearing = Clearing(repository="harness", what=f"{number}.2")
        cleared = await started.run("inbox", "clear", clearing, Operator())
        assert isinstance(cleared, Refused)

    @lup.invariant
    def nothing_is_told_twice(self, step: Step[Everywhere]) -> bool:
        """Nothing is told to a party twice."""
        return all(
            each.times <= 1 for inbox in step.after.inboxes for each in inbox.told
        )

    @lup.invariant
    def every_comment_reaches_a_party(self, step: Step[Everywhere]) -> bool:
        """Every comment of the operator's reaches at least one party."""
        return all(
            each.reaches >= 1 for inbox in step.after.inboxes for each in inbox.comments
        )

    @lup.invariant
    def a_cleared_item_never_waits(self, step: Step[Everywhere]) -> bool:
        """An item cleared waits on the operator no more: Space d, or `lup done`, on it ends its wait, whatever it is."""
        return all(
            each not in inbox.waiting
            for inbox in step.after.inboxes
            for each in inbox.cleared
        )

    @lup.invariant
    def a_settled_item_is_cleared(self, step: Step[Everywhere]) -> bool:
        """An item of a module's own kind that what came of it answered is cleared: the module's command Space d runs on it, a yes or an accept, clears it where it doesn't refuse."""
        return all(
            each in inbox.cleared
            for inbox in step.after.inboxes
            for each in inbox.settled
        )

    @lup.invariant
    def clearing_is_the_operators(self, step: Step[Everywhere]) -> bool:
        """A concern is cleared by the operator's act alone, never by anything an agent says or does."""
        return isinstance(step.by(), Operator) or all(
            each.after.cleared <= each.before.cleared for each in changed(step)
        )

    @lup.invariant
    def what_is_cleared_comes_back_only_with_something_new(
        self, step: Step[Everywhere]
    ) -> bool:
        """A cleared concern comes back only when something new is said in it."""
        return all(
            each.after.cleared
            or not each.before.cleared
            or each.after.said > each.before.said
            for each in changed(step)
        )

    @lup.scenario
    async def a_friction_lands_where_its_agent_sends_it(self, by: Testing) -> None:
        """A friction sent to a pile's path not there yet makes the pile, each pile above it too, and reads there as a friction, not a concern."""
        started = await by.started(project())
        agent = by.any(Agent)
        await said(
            started,
            "friction",
            FrictionSaid(text="the keys lag", under="frictions/dashboard/keys"),
            agent,
        )
        found = placed(await inboxed(started), "the keys lag")
        assert found.kind == "inbox:friction"
        assert found.holder == "@frictions/dashboard/keys"

    @lup.scenario
    async def an_agent_opens_their_concern_under_another_name_than_theirs(
        self, by: Testing
    ) -> None:
        """A concern can't take a party's name: an agent opening one under their own name is refused, the refusal saying an agent holds it, keeping nothing, and joining one by that name is refused alike, so neither refusal sends them to the other; opened under another name, or none, with `join`, it's theirs and they work in it."""
        started = await by.started(project())
        [agent] = await named(started, "builder")
        about: list[list[str]] = []
        for opening in [
            ConcernSaid(name="builder", text="the build", join=True),
            ConcernSaid(name="builder", join=True),
        ]:
            spoken = Spoken(agent=agent, said=opening)
            refused = await started.serve("concern", spoken, HERE)
            assert isinstance(refused, Refused), refused
            about.append(refused.rejection.about)
        assert "inbox:agent" in about[0]
        assert about[1] == about[0]
        assert not (await inboxed(started)).concerns
        renamed = by.any(Renaming).name
        opening = ConcernSaid(
            name=renamed, text="the build", title="the build", join=True
        )
        await said(started, "concern", opening, agent)
        await said(started, "note", NoteSaid(remark="a doubt"), agent)
        work = placed(await inboxed(started), "the build")
        assert work.holder == "@builder"
        assert work.said == 2

    @lup.scenario
    async def an_ended_agents_concerns_wait_in_no_agent(self, by: Testing) -> None:
        """What an ended agent held reads as in `no-agent`, saying who left it, and is theirs again when they start again."""
        started = await by.started(project())
        agent = by.any(Agent)
        await said(
            started,
            "concern",
            ConcernSaid(text="watch the gate", title="the gate"),
            agent,
        )
        await ended(started, agent)
        left = placed(await inboxed(started), "the gate")
        assert left.holder == "@no-agent"
        assert left.left_by is not None
        await started.serve(
            "agent_started", Ending(repository="harness", agent=agent), Machine()
        )
        back = placed(await inboxed(started), "the gate")
        assert back.holder == left.left_by
        assert back.left_by is None

    @lup.scenario
    async def a_question_waits_until_answered(self, by: Testing) -> None:
        """A question waits on the operator until they answer it, and a note never does."""
        started = await by.started(project())
        agent = by.any(Agent)
        await said(started, "ask", AskSaid(question="which way?", wait=False), agent)
        await said(started, "note", NoteSaid(remark="a doubt"), agent)
        [question] = (await inboxed(started)).waiting
        answered = await started.run(
            "inbox", "answer", Answering(question=question, text="this way"), Operator()
        )
        assert isinstance(answered, Accepted)
        assert not (await inboxed(started)).waiting
        assert any(
            each.kind == "inbox:answer" for each in (await told(started, agent)).items
        )

    @lup.scenario
    async def what_was_said_reads_once_with_what_it_answered(self, by: Testing) -> None:
        """Every item said reads once from a read of what's been said since, each with its words whole and what it's on: a question with each decision and its lean, an answer with the question and the decisions it rules on, a comment with the item and the lines it quotes."""
        started = await by.started(project())
        agent = by.any(Agent)
        reader = Machine()
        await said(
            started,
            "ask",
            AskSaid(
                question="which way?",
                decisions=[Decision(decision="go left", lean="yes, it's shorter")],
                wait=False,
            ),
            agent,
        )
        [question] = (await inboxed(started)).waiting
        await started.run(
            "inbox",
            "answer",
            Answering(question=question, rulings=[Ruling(number=1, verdict="leaning")]),
            Operator(),
        )
        await said(started, "note", NoteSaid(remark="a doubt\n\nand why"), agent)
        note = max((await inboxed(started)).new)
        await started.run(
            "inbox",
            "comment",
            Commented[OnItem](
                on=OnItem(item=note), words="answered", lines=["and why"]
            ),
            Operator(),
        )
        first = await started.serve("said", Since(), reader)
        assert isinstance(first, Accepted)
        assert isinstance(first.output, SaidSince)
        items = first.output.items
        asked = next(each for each in items if each.number == question)
        assert "go left" in asked.text
        assert "yes, it's shorter" in asked.text
        ruled = next(each for each in items if each.kind == "inbox:answer")
        assert ruled.on == question
        assert ruled.quoted is not None
        assert "go left" in ruled.quoted
        commented = next(each for each in items if each.text == "answered")
        assert commented.on == note
        assert commented.quoted == "and why"
        assert commented.agent is None
        assert len(dict.fromkeys(each.key for each in items)) == len(items)
        again = await started.serve("said", Since(after=first.output.last), reader)
        assert isinstance(again, Accepted)
        assert isinstance(again.output, SaidSince)
        assert again.output.items == []

    @lup.scenario
    async def a_withdrawn_question_waits_on_nobody(self, by: Testing) -> None:
        """A question its agent withdraws waits on nobody after."""
        started = await by.started(project())
        agent = by.any(Agent)
        await said(started, "ask", AskSaid(question="still needed?", wait=False), agent)
        [question] = (await inboxed(started)).waiting
        await said(
            started, "withdraw", WithdrawSaid(item=question, why="settled"), agent
        )
        assert not (await inboxed(started)).waiting

    @lup.scenario
    async def news_stays_until_cleared(self, by: Testing) -> None:
        """News stays new until the operator clears it; clearing a concern clears the news in it, until something newer is said there."""
        started = await by.started(project())
        agent = by.any(Agent)
        await said(
            started, "concern", ConcernSaid(text="first", title="a direction"), agent
        )
        await said(
            started, "note", NoteSaid(remark="a doubt", thread="a-direction"), agent
        )
        state = await inboxed(started)
        assert state.new
        concern = placed(state, "a direction")
        cleared = await started.run(
            "inbox",
            "clear",
            Clearing(repository="harness", what=str(concern.number)),
            Operator(),
        )
        assert isinstance(cleared, Accepted)
        after = await inboxed(started)
        assert not after.new
        assert placed(after, "a direction").cleared
        await said(
            started, "note", NoteSaid(remark="another", thread="a-direction"), agent
        )
        again = await inboxed(started)
        assert again.new
        assert not placed(again, "a direction").cleared

    @lup.scenario
    async def what_is_cleared_is_set_aside_in_its_buffer(self, by: Testing) -> None:
        """What the operator clears leaves its place in the agent's buffer for one closed fold at its end, counting it; something new said in a concern cleared brings it back out."""
        started = await by.started(project())
        agent = by.any(Agent)
        await started.serve(
            "agent_named",
            Naming(repository="harness", agent=agent, name="builder"),
            Machine(),
        )
        await said(
            started, "concern", ConcernSaid(text="first", title="a direction"), agent
        )
        await said(started, "note", NoteSaid(remark="a doubt"), agent)
        buffer = PartyOf(repository="harness", name="builder")
        state = await inboxed(started)
        concern = placed(state, "a direction")
        for what in [str(concern.number), *(str(each) for each in state.new)]:
            cleared = await started.run(
                "inbox",
                "clear",
                Clearing(repository="harness", what=what),
                Operator(),
            )
            assert isinstance(cleared, Accepted)
        shown = await viewed(started, "party", buffer)
        [aside] = [each for each in folds(shown) if each.kind == "cleared"]
        assert aside is shown.blocks[-1]
        assert aside.open is not True
        assert isinstance(aside.content, list)
        assert f"concern-{concern.number}" in [each.id for each in aside.content]
        assert not [each for each in folds(shown) if each.kind == "concern"]
        await said(
            started, "note", NoteSaid(remark="another", thread="a-direction"), agent
        )
        again = await viewed(started, "party", buffer)
        assert f"concern-{concern.number}" in [each.id for each in folds(again)]

    @lup.scenario
    async def a_comment_on_agents_exchange_reaches_both(self, by: Testing) -> None:
        """The operator's comment on a message one agent sent another reaches both: whoever wrote it, and whoever it was for."""
        started = await by.started(project())
        writer, reader = Agent.of("writer-id"), Agent.of("reader-id")
        await started.serve(
            "agent_named",
            Naming(repository="harness", agent=writer, name="writer"),
            Machine(),
        )
        await started.serve(
            "agent_named",
            Naming(repository="harness", agent=reader, name="reader"),
            Machine(),
        )
        await said(started, "send", SendSaid(to="reader", text="over to you"), writer)
        message = max((await inboxed(started)).new)
        commented = await started.run(
            "inbox",
            "comment",
            Commented[OnItem](on=OnItem(item=message), words="noted"),
            Operator(),
        )
        assert isinstance(commented, Accepted)
        for agent in [writer, reader]:
            assert any(
                each.text == "noted" for each in (await told(started, agent)).items
            )

    @lup.scenario
    async def an_agent_is_untold_until_what_is_theirs_is_told(
        self, by: Testing
    ) -> None:
        """An agent something was sent to is among those a session wakes until it's told them, and not after."""
        started = await by.started(project())
        writer, reader = Agent.of("writer-id"), Agent.of("reader-id")
        for agent, name in [(writer, "writer"), (reader, "reader")]:
            await started.serve(
                "agent_named",
                Naming(repository="harness", agent=agent, name=name),
                Machine(),
            )
        await said(started, "send", SendSaid(to="reader", text="over to you"), writer)
        assert await untold(started) == [reader]
        await told(started, reader)
        assert await untold(started) == []

    @lup.scenario
    async def what_a_waking_turn_carries_is_told_once_its_ordered(
        self, by: Testing
    ) -> None:
        """What a turn waking an agent carries is told them only once the turn's ordered: reading it tells nothing, so they're still among those a session wakes, and saying the turn carried it tells what it carried alone, once."""
        started = await by.started(project())
        writer, reader = Agent.of("writer-id"), Agent.of("reader-id")
        for agent, name in [(writer, "writer"), (reader, "reader")]:
            await started.serve(
                "agent_named",
                Naming(repository="harness", agent=agent, name=name),
                Machine(),
            )
        await said(started, "send", SendSaid(to="reader", text="over to you"), writer)
        carried = [each.number for each in (await waking(started, reader)).items]
        assert carried
        assert await untold(started) == [reader]
        await said(started, "send", SendSaid(to="reader", text="and this"), writer)
        ordered = Woke(repository="harness", agent=reader, items=carried)
        assert isinstance(await started.serve("woke", ordered, Machine()), Accepted)
        later = [each.number for each in (await told(started, reader)).items]
        assert later
        assert not any(each in carried for each in later)

    @lup.scenario
    async def the_operator_finds_each_concern_from_the_list_of_parties(
        self, by: Testing
    ) -> None:
        """Every concern an agent opens is found from the list of parties, under the party holding it, and opens on what was said in it; a comment on it reaches its holder."""
        started = await by.started(project())
        agent = by.any(Agent)
        await started.serve(
            "agent_named",
            Naming(repository="harness", agent=agent, name="builder"),
            Machine(),
        )
        await said(
            started,
            "concern",
            ConcernSaid(text="it hung twice", title="the gate hangs"),
            agent,
        )
        await said(
            started,
            "friction",
            FrictionSaid(text="slow keys", under="frictions/keys"),
            agent,
        )
        listed = folds(
            await viewed(started, "parties", PartiesOf(repository="harness"))
        )
        assert listed
        assert all(each.kind == "party" for each in listed)
        builder = folds(
            await viewed(
                started, "party", PartyOf(repository="harness", name="builder")
            )
        )
        [gate] = [each for each in builder if each.kind == "concern"]
        assert gate.reaches == agent
        keys = folds(
            await viewed(
                started, "party", PartyOf(repository="harness", name="frictions/keys")
            )
        )
        [slow] = [each for each in keys if each.kind == "friction"]
        assert slow.reaches == Pile(repository="harness", path="frictions/keys")
        number = int(gate.id.removeprefix("concern-"))
        words = await viewed(started, "concern_view", ConcernOf(number=number))
        assert any("it hung twice" in line for line in words.text().splitlines())

    @lup.scenario
    async def a_party_opens_as_the_list_calls_it(self, by: Testing) -> None:
        """Each party opens as the list of parties calls it, an agent lup hasn't named yet among them: their line opens on their buffer, holding what they said, and so does `lup inbox party` given what the line says, and `lup tell` given it reaches them."""
        started = await by.started(project())
        agent = by.any(Agent)
        await said(started, "note", NoteSaid(remark="before my name"), agent)
        [number] = (await inboxed(started)).new
        listed = folds(
            await viewed(started, "parties", PartiesOf(repository="harness"))
        )
        [line] = [each for each in listed if each.reaches == agent]
        assert isinstance(line.content, Viewing)
        opened = await started.view(
            "inbox", line.content.view, line.content.given, Operator()
        )
        assert isinstance(opened, Accepted), opened
        assert isinstance(opened.output, Blocks)
        assert f"item-{number}" in [each.id for each in opened.output.every()]
        # Their name, set forward, whatever leads their line.
        [called] = [each.text for each in line.summary if each.tone == "strong"]
        typed = await started.typed(["inbox", "party", called], Operator())
        assert typed.status == 0, typed.error
        told_them = await started.typed(["tell", called, "and now?"], Operator())
        assert told_them.status == 0, told_them.error
        assert "and now?" in [each.text for each in (await told(started, agent)).items]

    @lup.scenario
    async def what_waits_is_shown_as_waiting(self, by: Testing) -> None:
        """What waits on the operator is in their view of what waits, and leaves it once they answer it."""
        started = await by.started(project())
        agent = by.any(Agent)
        await said(started, "ask", AskSaid(question="which way?", wait=False), agent)
        assert (
            "which way?"
            in (
                await viewed(started, "waiting", PartiesOf(repository="harness"))
            ).text()
        )
        [question] = (await inboxed(started)).waiting
        await started.run(
            "inbox", "answer", Answering(question=question, text="this way"), Operator()
        )
        assert (
            "which way?"
            not in (
                await viewed(started, "waiting", PartiesOf(repository="harness"))
            ).text()
        )

    @lup.scenario
    async def a_friction_about_another_repository_lands_in_its_pile(
        self, by: Testing
    ) -> None:
        """A friction an agent of one project sends to another repository's pile lands there, made if it isn't, and not in their own."""
        started = await by.started(project())
        lup_agent, project_agent = by.any(Agent), Agent.of("downstream")
        await said(started, "note", NoteSaid(remark="here first"), lup_agent)
        elsewhere = Codebase(repository="downstream")
        sent = await started.serve(
            "friction",
            {
                "agent": project_agent.model_dump(),
                "said": FrictionSaid(
                    text="lup's keys lag", under="frictions/keys", repository="harness"
                ).model_dump(),
            },
            elsewhere,
        )
        assert isinstance(sent, Accepted), sent
        found = placed(await inboxed(started), "lup's keys lag")
        assert found.holder == "@frictions/keys"
        assert found.kind == "inbox:friction"

    @lup.scenario
    async def a_comment_on_a_pile_opens_a_concern_there(self, by: Testing) -> None:
        """A comment the operator writes on a block whose party is a pile opens a concern in that pile, holding their words."""
        started = await by.started(project())
        agent = by.any(Agent)
        await said(
            started,
            "friction",
            FrictionSaid(text="first sighting", under="frictions/keys"),
            agent,
        )
        pile = Pile(repository="harness", path="frictions/keys")
        commented = await started.run(
            "inbox",
            "comment_to",
            Commented[Reached](on=Reached(party=pile), words="group these"),
            Operator(),
        )
        assert isinstance(commented, Accepted), commented
        found = placed(await inboxed(started), "group these")
        assert found.holder == "@frictions/keys"

    @lup.scenario
    async def a_modules_own_item_waits_until_the_module_settles_it(
        self, by: Testing
    ) -> None:
        """An item of a module's own kind, declared or, as a project's own is to the inbox, not, posted for an agent or for lup itself, waits on the operator, laid out as its kind says, in a fold of its own module's kind under the inbox's view, until the module settles it, which clears it and, where what came of it lays it out no other way, leaves it offering nothing of its kind's, so `lup done` on it clears it, and what came of it is told to the agent, never news to the operator; one lup itself posts is lup's, a party of the repository's; the inbox's own kinds can't be posted, nor an item opening another module's view."""
        started = await by.started(reviewing())
        agent = by.any(Agent)
        kind = by.any(Declaring).kind
        itself = by.any(bool)
        waits = Posting.of(
            ChangeWaits if kind == "declared" else ProposalWaits,
            Change(change="tidy"),
            by=None if itself else agent,
            repository="harness",
            text="it waits",
        )
        posted = await started.serve("post", waits, Machine())
        assert isinstance(posted, Accepted), posted
        assert isinstance(posted.output, Posted)
        number = posted.output.number
        assert number in (await inboxed(started)).waiting
        shown = await viewed(started, "waiting", PartiesOf(repository="harness"))
        [fold] = [
            each
            for each in shown.every()
            if isinstance(each, Fold) and each.id == f"item-{number}-laid"
        ]
        assert fold.content == Viewing(
            module="reviewing", view="review", given={"change": "tidy"}
        )
        assert [(each.module, each.command) for each in fold.offers[1:]] == [
            ("reviewing", "accept")
        ]
        listed = await viewed(started, "parties", PartiesOf(repository="harness"))
        parties = [
            PartyOf.model_validate(each.content.given).name.removeprefix("@")
            for each in folds(listed)
            if isinstance(each.content, Viewing) and each.content.view == "party"
        ]
        assert ("lup" in parties) == itself
        new = (await inboxed(started)).new
        settled = Settling(repository="harness", item=number, text="accepted")
        assert isinstance(await started.serve("settle", settled, HERE), Accepted)
        after = await inboxed(started)
        assert number not in after.waiting
        assert number in after.cleared
        assert after.new == [each for each in new if each != number]
        assert itself or any(
            each.text == "accepted" for each in (await told(started, agent)).items
        )
        done = await started.typed(["done", f"@{number}"], Operator())
        assert done.call is not None
        assert Ran.model_validate(done.call.model_dump()) == Ran(
            module="inbox", command="clear"
        )
        question = Posting.of(Question, by=agent, repository="harness", text="may I?")
        refused = await started.serve("post", question, Machine())
        assert isinstance(refused, Refused)
        stranger = Posting.of(
            StrangerWaits,
            Change(change="tidy"),
            by=agent,
            repository="harness",
            text="it waits elsewhere",
        )
        refused = await started.serve("post", stranger, Machine())
        assert isinstance(refused, Refused)

    @lup.scenario
    async def a_modules_item_offers_what_came_of_it_leaves_to_do(
        self, by: Testing
    ) -> None:
        """An item of a module's own kind is laid out as the last of what came of it says from then on, where the module says, so its key and `lup <verb>` on it do what can be done with it next: once it says nothing's left under a verb, the item is cleared under it, as one offering nothing there is; one laying it out opening another module's view or offering another's command is refused, and the item stays as it was."""
        started = await by.started(reviewing())
        agent = by.any(Agent)
        given = Change(change="tidy")
        waits = Posting.of(
            ChangeWaits, given, by=agent, repository="harness", text="it waits"
        )
        posted = await started.serve("post", waits, Machine())
        assert isinstance(posted, Accepted), posted
        assert isinstance(posted.output, Posted)
        cited = f"@{posted.output.number}"
        before = await started.typed(["done", cited], Operator())
        assert before.call is not None
        assert Ran.model_validate(before.call.model_dump()) == Ran(
            module="reviewing", command="accept"
        )
        stranger = Settling(
            repository="harness",
            item=posted.output.number,
            text="accepted elsewhere",
            laid=Laid(
                fold="body",
                summary="the change tidy, elsewhere",
                opens=Viewing(
                    module="inbox", view="parties", given={"repository": "harness"}
                ),
            ),
        )
        assert isinstance(await started.serve("settle", stranger, HERE), Refused)
        relaid = Settling(
            repository="harness",
            item=posted.output.number,
            text="accepted",
            laid=Laid(
                fold="change",
                summary="the change tidy, accepted",
                opens=Viewing.of(Reviews.review, given, module=Reviewing.name),
                offers=[Offer.of(Reviews.reopen, given, module=Reviewing.name)],
            ),
        )
        assert isinstance(await started.serve("settle", relaid, HERE), Accepted)
        shown = await viewed(started, "cited", Citing(cite=cited, repository="harness"))
        offers = [(each.module, each.command) for each in shown.blocks[0].offers]
        assert ("reviewing", "reopen") in offers
        assert ("reviewing", "accept") not in offers
        after = await started.typed(["done", cited], Operator())
        assert after.call is not None
        assert Ran.model_validate(after.call.model_dump()) == Ran(
            module="inbox", command="clear"
        )

    @lup.scenario
    async def the_second_lups_concerns_come_over_once(self, by: Testing) -> None:
        """A repository's threads in the second lup's ledger come over once, each a friction or a concern by the tool its first words were filed with, with its body, place, holder and done mark, and the words filed in it; the notes sent into one, another repository's threads, and a second run of the same ledger bring nothing."""
        with TemporaryDirectory() as directory:
            ledger = Path(directory) / "ledger.sqlite3"
            started = await by.started(ledger_project(ledger))
            second_ledger(ledger)
            converting = Converting(
                ledger=ledger, named=SECOND_REPOSITORY, repository="harness"
            )
            converted = await started.run("inbox", "convert", converting, Operator())
            assert isinstance(converted, Accepted), converted
            again = await started.run("inbox", "convert", converting, Operator())
            assert isinstance(again, Accepted), again
            assert Brought.model_validate_json(again.answer()) == Brought()
            missing = converting.model_copy(update={"ledger": Path(directory) / "no"})
            assert isinstance(
                await started.run("inbox", "convert", missing, Operator()), Refused
            )
        state = await inboxed(started)
        assert [each.title for each in state.concerns] == [
            "How the port goes",
            "#10: the gate",
            "the keys lag",
        ]
        port = placed(state, "How the port goes")
        gate = placed(state, "#10: the gate")
        keys = placed(state, "the keys lag")
        assert (port.holder, port.left_by, port.said) == (
            "@no-agent",
            "agent s-plan",
            1,
        )
        assert (gate.left_by, gate.said, gate.done) == ("agent s-build", 2, True)
        assert gate.number in state.waiting
        assert (keys.kind, keys.holder) == ("inbox:friction", "@frictions")
        assert not state.new
        body = await viewed(started, "concern_view", ConcernOf(number=port.number))
        assert any(
            isinstance(each, Markdown) and each.text == "The port's body"
            for each in body.blocks
        )
        probe = await started.view(
            "inbox", "party", PartyOf(repository="harness", name="probe"), Operator()
        )
        assert isinstance(probe, Accepted), probe

    @lup.scenario
    async def a_pile_holding_nothing_takes_no_line(self, by: Testing) -> None:
        """A pile holding nothing for the operator takes no line in the list of parties: one the operator makes and writes nothing in yet, or one whose concerns are all cleared, is set aside at its end with the ended agents, where it's still listed; something said in it brings it back."""
        started = await by.started(project())
        cleared_out = by.any(bool)
        if cleared_out:
            [agent] = await named(started, "builder")
            friction = FrictionSaid(text="the keys lag", under="ideas")
            await said(started, "friction", friction, agent)
            done = await started.typed(["done", "@ideas"], Operator())
            assert done.status == 0, done.error
        else:
            piling = {"repository": "harness", "path": "ideas"}
            made = await started.run("inbox", "pile", piling, Operator())
            assert isinstance(made, Accepted), made

        def at_top(listed: Blocks) -> bool:
            """Say whether the pile has a line of its own in `listed`."""
            return any(
                span.text == "@ideas" for each in folds(listed) for span in each.summary
            )

        listed = await viewed(started, "parties", PartiesOf(repository="harness"))
        assert not at_top(listed)
        [aside] = [each for each in folds(listed) if each.id == "ended"]
        assert aside.open is not True
        assert isinstance(aside.content, list)
        line_of(Blocks.of(*aside.content), "@ideas")
        pile = Pile(repository="harness", path="ideas")
        telling = Commented[Reached](on=Reached(party=pile), words="group these")
        told_it = await started.run("inbox", "comment_to", telling, Operator())
        assert isinstance(told_it, Accepted), told_it
        assert at_top(await viewed(started, "parties", PartiesOf(repository="harness")))

    @lup.scenario
    async def an_agent_lup_never_ran_reads_ended(self, by: Testing) -> None:
        """An agent whose session lup's machine holds no record of, as one a conversion brings over from the second lup, reads ended and is set aside with the ended, whatever they said to the operator that's open, while an agent of a session the machine names reads as before; once the machine says it holds their session, taking it over or telling it stopped, they read as any agent does."""
        taking_over = by.any(bool)
        with TemporaryDirectory() as directory:
            ledger = Path(directory) / "ledger.sqlite3"
            started = await by.started(ledger_project(ledger))
            second_ledger(ledger)
            converting = Converting(
                ledger=ledger, named=SECOND_REPOSITORY, repository="harness"
            )
            converted = await started.run("inbox", "convert", converting, Operator())
            assert isinstance(converted, Accepted), converted
        [ours] = await named(started, "ours")
        await said(started, "note", NoteSaid(remark="mine"), ours)
        planner = Agent.of("s-plan")
        listed = await viewed(started, "parties", PartiesOf(repository="harness"))
        assert ours in [each.reaches for each in folds(listed)]
        assert planner not in [each.reaches for each in folds(listed)]
        [aside] = [each for each in folds(listed) if each.id == "ended"]
        assert isinstance(aside.content, list)
        assert planner in [each.reaches for each in folds(Blocks.of(*aside.content))]
        assert await stands(started, "@ours") == "agent-waiting"
        assert await stands(started, f"agent {planner.id}") == "agent-ended"
        if taking_over:
            # As the machine names an agent of the second lup's whose
            # conversation it takes over.
            naming = Naming(repository="harness", agent=planner, name="planner")
            await started.serve("agent_named", naming, Machine())
        else:
            gone = Gone(repository="harness", sessions=[planner.session])
            await started.serve("sessions_gone", gone, Machine())
        called = "@planner" if taking_over else f"agent {planner.id}"
        assert await stands(started, called) == "agent-waiting"

    @lup.scenario
    async def a_later_conversion_brings_what_came_since(self, by: Testing) -> None:
        """Run again once the second lup has gone on, a conversion brings what came since and nothing twice: each thread not brought yet, under the concern it's under, and, in a concern brought before, the words filed, bodies written and marks said since, words said alike an earlier one among them, none of it news; a run after brings nothing."""
        with TemporaryDirectory() as directory:
            ledger = Path(directory) / "ledger.sqlite3"
            started = await by.started(ledger_project(ledger))
            second_ledger(ledger)
            converting = Converting(
                ledger=ledger, named=SECOND_REPOSITORY, repository="harness"
            )
            first = await started.run("inbox", "convert", converting, Operator())
            assert isinstance(first, Accepted), first
            before = await inboxed(started)
            second_ledger(ledger, grown=True)
            later = await started.run("inbox", "convert", converting, Operator())
            assert isinstance(later, Accepted), later
            after = await inboxed(started)
            last = await started.run("inbox", "convert", converting, Operator())
            assert isinstance(last, Accepted), last
            assert await inboxed(started) == after
        assert Brought.model_validate_json(later.answer()) == Brought(
            concerns=1, words=3, bodies=1
        )
        assert Brought.model_validate_json(last.answer()) == Brought()
        assert [each.title for each in after.concerns] == [
            *(each.title for each in before.concerns),
            "The docs",
        ]
        for title, more in [("How the port goes", 1), ("#10: the gate", 1)]:
            assert placed(after, title).said == placed(before, title).said + more
        assert placed(after, "The docs").said == 1
        assert not after.new
        port = placed(after, "How the port goes")
        body = await viewed(started, "concern_view", ConcernOf(number=port.number))
        assert any(
            isinstance(each, Markdown) and each.text == "The port's later body"
            for each in body.blocks
        )
        assert port.left_by is not None
        assert placed(after, "The docs").left_by == port.left_by

    @lup.scenario
    async def a_conversion_is_lent_the_ledgers_directory_and_reads_nothing_else(
        self, by: Testing
    ) -> None:
        """The inbox's part, which runs in the store's container, is lent the directory of the ledger it's set to read, read-only, and nothing where it's set to none; a conversion of a ledger outside what it's lent is refused, saying what it's lent, before it reads anything."""
        lends = by.any(bool)
        with TemporaryDirectory() as directory:
            lent = Path(directory) / "lent"
            elsewhere = Path(directory) / "elsewhere"
            lent.mkdir()
            elsewhere.mkdir()
            started = await by.started(
                ledger_project(lent / "ledger.sqlite3" if lends else None),
                machine=True,
            )
            [inboxes] = [
                each
                for each in started.plan.parts
                if each.module == "inbox" and each.holds.store
            ]
            outside = elsewhere / "ledger.sqlite3"
            second_ledger(outside)
            refused = await started.run(
                "inbox",
                "convert",
                Converting(
                    ledger=outside, named=SECOND_REPOSITORY, repository="harness"
                ),
                Operator(),
            )
            escaping = await started.run(
                "inbox",
                "convert",
                Converting(
                    ledger=lent / ".." / "elsewhere" / "ledger.sqlite3",
                    named=SECOND_REPOSITORY,
                    repository="harness",
                ),
                Operator(),
            )
        assert inboxes.lent == ([lent] if lends else [])
        assert isinstance(refused, Refused)
        assert isinstance(escaping, Refused)
        assert (await inboxed(started)).concerns == []

    @lup.scenario
    async def a_conversion_reads_the_ledger_as_the_second_lup_writes_it(
        self, by: Testing
    ) -> None:
        """A ledger the second lup holds open in write-ahead mode is read whole, what's only in its log beside it included, and left as it was: neither the ledger nor its log is written."""
        with TemporaryDirectory() as directory:
            ledger = Path(directory) / "ledger.sqlite3"
            log = ledger.with_name(f"{ledger.name}-wal")
            started = await by.started(ledger_project(ledger))
            with second_ledger_running(ledger):
                before = [ledger.read_bytes(), log.read_bytes()]
                converted = await started.run(
                    "inbox",
                    "convert",
                    Converting(
                        ledger=ledger, named=SECOND_REPOSITORY, repository="harness"
                    ),
                    Operator(),
                )
                after = [ledger.read_bytes(), log.read_bytes()]
        assert isinstance(converted, Accepted), converted
        assert before[1]
        assert after == before
        assert [each.title for each in (await inboxed(started)).concerns] == [
            "How the port goes",
            "#10: the gate",
            "the keys lag",
        ]

    @lup.scenario
    async def a_concerns_words_mark_it_rather_than_the_news(self, by: Testing) -> None:
        """Words filed in a concern aren't news: the concern's line is new until the operator has had what's in it on their screen, while a note in it is news."""
        started = await by.started(project())
        agent = by.any(Agent)
        await said(
            started, "concern", ConcernSaid(text="first", title="a direction"), agent
        )
        state = await inboxed(started)
        assert not state.new
        concern = placed(state, "a direction")
        assert concern.new
        opened = await viewed(started, "concern_view", ConcernOf(number=concern.number))
        for block in opened.blocks:
            if block.sighted is not None:
                seen = Showing.model_validate(block.sighted.given)
                shown = await started.run("inbox", "shown", seen, Operator())
                assert isinstance(shown, Accepted), shown
        assert not placed(await inboxed(started), "a direction").new
        await said(
            started, "note", NoteSaid(remark="a doubt", thread="a-direction"), agent
        )
        after = await inboxed(started)
        assert after.new
        assert placed(after, "a direction").new

    @lup.scenario
    async def a_question_in_a_concern_is_seen_without_opening_it(
        self, by: Testing
    ) -> None:
        """A question an agent asks in a concern, nested in another or not, is seen in their buffer without opening anything by hand: each concern around it opens on its own and waits, holding what's said in it whole, the question marked waiting; once it's answered, they wait no more."""
        started = await by.started(project())
        nested = by.any(bool)
        [agent] = await named(started, "builder")
        opening = ConcernSaid(text="first", title="a direction")
        await said(started, "concern", opening, agent)
        deeper = ConcernSaid(text="deeper", title="a detail", under="a-direction")
        if nested:
            await said(started, "concern", deeper, agent)
        thread = "a-detail" if nested else "a-direction"
        asking = AskSaid(question="which way?", thread=thread)
        await said(started, "ask", asking, agent)
        [number] = (await inboxed(started)).waiting
        buffer = PartyOf(repository="harness", name="builder")

        def around(shown: Blocks) -> list[Fold]:
            """Return each concern's fold `shown` holds, however deep."""
            return [
                each
                for each in shown.every()
                if isinstance(each, Fold) and each.kind == "concern"
            ]

        shown = await viewed(started, "party", buffer)
        concerns = around(shown)
        assert len(concerns) == (2 if nested else 1)
        assert all(each.open and each.standing == "waiting" for each in concerns)
        [question] = [
            each
            for each in shown.every()
            if isinstance(each, Fold) and each.id == f"item-{number}"
        ]
        assert question.standing == "waiting"
        answering = Answering(question=number, text="this way")
        answered = await started.run("inbox", "answer", answering, Operator())
        assert isinstance(answered, Accepted), answered
        after = around(await viewed(started, "party", buffer))
        assert not [each for each in after if each.standing == "waiting"]

    @lup.scenario
    async def clearing_a_partys_line_clears_what_it_holds(self, by: Testing) -> None:
        """`lup done` on any party, as Space d on its line, clears what it holds for the operator, however it stands: an agent waiting on them, or ended, reads idle after, or ended, nothing of theirs waiting nor new, the concern they said is done among it; a pile, each concern it holds; each comes back as something new happens in it."""
        started = await by.started(project())
        ending = by.any(bool)
        [agent] = await named(started, "builder")
        await said(started, "note", NoteSaid(remark="I assumed so"), agent)
        opening = ConcernSaid(text="first", title="a direction")
        await said(started, "concern", opening, agent)
        done = ConcernSaid(name="a-direction", done="it passes")
        await said(started, "concern", done, agent)
        friction = FrictionSaid(text="the keys lag", under="ideas")
        await said(started, "friction", friction, agent)
        if ending:
            await ended(started, agent)
        assert await stands(started, "@builder") == "agent-waiting"
        before = await inboxed(started)
        assert before.waiting
        assert before.new
        cleared = await started.typed(["done", "@builder"], Operator())
        assert cleared.status == 0, cleared.error
        assert await stands(started, "@builder") == (
            "agent-ended" if ending else "agent-idle"
        )
        after = await inboxed(started)
        direction = placed(after, "a direction")
        # Ended, they hold nothing: what they held reads as in `no-agent`.
        assert after.waiting == ([direction.number] if ending else [])
        assert direction.cleared != ending
        assert not after.new
        assert not placed(after, "the keys lag").cleared
        piled = await started.typed(["done", "@ideas"], Operator())
        assert piled.status == 0, piled.error
        assert placed(await inboxed(started), "the keys lag").cleared
        await said(started, "note", NoteSaid(remark="one more thing"), agent)
        assert await stands(started, "@builder") == "agent-waiting"
        more = NoteSaid(remark="and here", thread="the-keys-lag")
        await said(started, "note", more, agent)
        assert not placed(await inboxed(started), "the keys lag").cleared

    @lup.scenario
    async def a_subagents_friction_reaches_its_parent_as_a_line(
        self, by: Testing
    ) -> None:
        """A subagent's friction is told to the agent who spawned them once, as a line saying what and where, never whole and never waiting; their concern isn't told to them."""
        started = await by.started(project())
        lead, probe = Agent.of("lead-id"), Agent.of("lead-id", "probe-id")
        for agent, name, spawner in [(lead, "lead", None), (probe, "probe", lead)]:
            await started.serve(
                "agent_named",
                Naming(repository="harness", agent=agent, name=name, spawner=spawner),
                Machine(),
            )
        await said(
            started,
            "friction",
            FrictionSaid(text="the keys lag\n\nEach press waits a second."),
            probe,
        )
        await said(
            started, "concern", ConcernSaid(text="watch the keys", title="keys"), probe
        )
        [line] = (await told(started, lead)).items
        assert "the keys lag" in line.text
        assert "Each press" not in line.text
        assert not (await told(started, lead)).items
        assert not (await inboxed(started)).waiting

    @lup.scenario
    async def an_ask_holds_only_where_it_waits(self, by: Testing) -> None:
        """An agent's `ask` returns at once, its question waiting on the operator; with `wait`, it holds until they answer or its time passes, the answer told once, by the held call or at their next; waiting on the question again returns that answer at once."""
        started = await by.started(project())
        agent = by.any(Agent)
        await said(started, "ask", AskSaid(question="and then?"), agent)
        [first] = (await inboxed(started)).waiting
        held = asyncio.ensure_future(
            said(
                started,
                "ask",
                AskSaid(
                    question="which way?",
                    decisions=[Decision(decision="go left", lean="it's shorter")],
                    wait=True,
                ),
                agent,
            )
        )
        while len((await inboxed(started)).waiting) < 2 and not held.done():
            await asyncio.wait([held], timeout=60)
        question = max((await inboxed(started)).waiting)
        assert question != first
        answered = await started.run(
            "inbox",
            "answer",
            Answering(
                question=question,
                rulings=[Ruling(number=1, verdict="leaning", comment="go")],
                text="and quickly",
            ),
            Operator(),
        )
        assert isinstance(answered, Accepted), answered
        await held
        await told(started, agent)
        state = await inboxed(started)
        [answer] = [
            each
            for each in state.told
            if each.party != "@operator" and each.item > question
        ]
        assert answer.times == 1
        assert state.waiting == [first]
        again = await waited(started, agent, WaitSaid(on=[str(question)]))
        assert again.settled
        assert "and quickly" in again.text

    @lup.scenario
    async def a_wait_returns_what_reaches_you(self, by: Testing) -> None:
        """`wait_inbox` citing nothing holds until something's for the agent, or its time passes: what reaches them is told once, by the wait where it came in time, else at their next call."""
        started = await by.started(project())
        writer, reader = await named(started, "writer", "reader")
        held = asyncio.ensure_future(waited(started, reader, WaitSaid()))
        await asyncio.wait([held], timeout=60)
        await said(started, "send", SendSaid(to="reader", text="over to you"), writer)
        came = await held
        later = await told(started, reader)
        assert ("over to you" in came.text) == came.settled
        assert any(each.text == "over to you" for each in later.items) != came.settled

    @lup.scenario
    async def a_wait_on_a_message_ends_at_its_reply(self, by: Testing) -> None:
        """A wait on a message to an agent ends once that agent writes back to its writer, and the operator's news ends it before, saying it still waits; waiting on it again once answered returns the reply at once."""
        started = await by.started(project())
        writer, reader = await named(started, "writer", "reader")
        await said(started, "send", SendSaid(to="reader", text="over to you"), writer)
        message = max((await inboxed(started)).new)
        await said(started, "note", NoteSaid(remark="a doubt"), writer)
        note = max((await inboxed(started)).new)
        await commented(started, Commented[OnItem](on=OnItem(item=note), words="go on"))
        interrupted = await waited(started, writer, WaitSaid(on=[str(message)]))
        assert not interrupted.settled
        assert "go on" in interrupted.text
        held = asyncio.ensure_future(
            waited(started, writer, WaitSaid(on=[str(message)]))
        )
        await asyncio.wait([held], timeout=60)
        await said(started, "send", SendSaid(to="writer", text="done that"), reader)
        came = await held
        assert ("done that" in came.text) == came.settled
        again = await waited(started, writer, WaitSaid(on=[str(message)]))
        assert again.settled
        assert "done that" in again.text

    @lup.scenario
    async def a_wait_on_the_operator_ends_at_what_they_say(self, by: Testing) -> None:
        """A wait on the operator ends once they say something to the agent, words sent to them, a comment on what they wrote or an answer to their question, and returns it, or, where its time passed first, the next wait on them returns it at once; another agent writing to them meanwhile doesn't end it."""
        reaching = by.any(Reaching)
        started = await by.started(project())
        writer, reader = await named(started, "writer", "reader")
        question = await asked(started, "Which way?", reader)
        await said(started, "note", NoteSaid(remark="a doubt"), reader)
        note = max((await inboxed(started)).new)
        held = asyncio.ensure_future(
            waited(started, reader, WaitSaid(on=["@operator"]))
        )
        await asyncio.wait([held], timeout=60)
        await said(started, "send", SendSaid(to="reader", text="over to you"), writer)
        await asyncio.wait([held], timeout=60)
        # Before the operator says anything, only its time passing ends it.
        assert not held.done() or not held.result().settled
        match reaching.way:
            case "sent":
                sent = Commented[Reached](on=Reached(party=reader), words="go on")
                kept = await started.run("inbox", "comment_to", sent, Operator())
                assert isinstance(kept, Accepted), kept
            case "comment":
                on = OnItem(item=note)
                await commented(started, Commented[OnItem](on=on, words="go on"))
            case "answer":
                answering = Answering(question=question, text="go on")
                kept = await started.run("inbox", "answer", answering, Operator())
                assert isinstance(kept, Accepted), kept
        came = await held
        if not came.settled:
            came = await waited(started, reader, WaitSaid(on=["@operator"]))
        assert came.settled
        assert "go on" in came.text

    @lup.scenario
    async def a_wait_on_a_concern_ends_at_its_done(self, by: Testing) -> None:
        """A wait on a concern ends once another agent says it's done, and returns at once where they have; its holder's own done doesn't end theirs."""
        started = await by.started(project())
        lead, builder = await named(started, "lead", "builder")
        await said(
            started,
            "concern",
            ConcernSaid(name="the-gate", text="it hangs", title="the gate"),
            builder,
        )
        held = asyncio.ensure_future(waited(started, lead, WaitSaid(on=["the-gate"])))
        await asyncio.wait([held], timeout=60)
        await said(
            started, "concern", ConcernSaid(name="the-gate", done="try it"), builder
        )
        came = await held
        assert ("try it" in came.text) == came.settled
        again = await waited(started, lead, WaitSaid(on=["the-gate"]))
        assert again.settled
        assert "try it" in again.text
        own = await waited(
            started, builder, WaitSaid(on=["the-gate"], within=timedelta(minutes=10))
        )
        assert not own.settled

    @lup.scenario
    async def a_subagents_end_reaches_their_session(self, by: Testing) -> None:
        """A subagent's end is told to their session's own agent, ending a wait on the subagent or on anything, and isn't news to the operator. Where their runtime tells the session itself, it points at their last words and never wakes the session; where it doesn't, it carries the words whole and wakes them."""
        started = await by.started(project())
        [lead] = await named(started, "lead")
        probes = [Agent.of("lead-id", "probe-id"), Agent.of("lead-id", "scout-id")]
        names, words = ["probe", "scout"], ["probe found it", "scout found it"]
        for agent, name, last in zip(probes, names, words, strict=True):
            await started.serve(
                "agent_named",
                Naming(repository="harness", agent=agent, name=name),
                Machine(),
            )
            kept = await started.serve(
                "turn_ended",
                {
                    "repository": "harness",
                    "agent": agent.model_dump(mode="json"),
                    "text": last,
                },
                Machine(),
            )
            assert isinstance(kept, Accepted), kept
        await ended(started, probes[0], told_by_runtime=True)
        on = await waited(started, lead, WaitSaid(on=["probe"]))
        assert on.settled
        assert words[0] not in on.text
        before = await inboxed(started)
        await ended(started, probes[1], told_by_runtime=False)
        after = await inboxed(started)
        assert after.new == before.new
        assert lead in await untold(started)
        came = await waited(started, lead, WaitSaid())
        assert came.settled
        assert words[1] in came.text
        assert not (await told(started, lead)).items
        await ended(started, probes[0], told_by_runtime=True)
        assert lead not in await untold(started)

    @lup.scenario
    async def a_wait_says_when_nothing_came(self, by: Testing) -> None:
        """A wait holds at most its `within`, then says nothing came."""
        started = await by.started(project())
        agent = by.any(Agent)
        came = await waited(started, agent, WaitSaid(within=timedelta(minutes=10)))
        assert not came.settled

    @lup.scenario
    async def a_wait_cites_what_says_something(self, by: Testing) -> None:
        """A wait is refused on what says nothing to wait on, a pile, or on nothing of the repository's."""
        started = await by.started(project())
        agent = by.any(Agent)
        for cited in ["frictions", "@99999"]:
            refused = await started.serve(
                "waited", Spoken(agent=agent, said=WaitSaid(on=[cited])), HERE
            )
            assert isinstance(refused, Refused), refused
