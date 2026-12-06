"""What a party says or does through the inbox's doors: each tool's, service's and command's model.

An agent's tool takes what they say (`ConcernSaid`, `SendSaid`…), which their
project's part hands `Inboxes` as `Spoken`, with who they are; the
operator's commands take what they do (`Answering`, `Clearing`…).
"""

from datetime import timedelta
from pathlib import Path
from typing import Annotated, ClassVar, Literal

from annotated_types import Ge, Lt
from pydantic import AwareDatetime, BaseModel, JsonValue

from lup.core.command_line.filled import Repository, Words
from lup.core.doors.done import Done
from lup.core.doors.parties import Agent, Party
from lup.core.types import Model
from lup.inbox.records import FRICTIONS, Decision, Item, Laid, Ruling, Tone

type Cited = Annotated[int, Ge(1), Lt(2**63)]
"""A number something is cited by, `@12`: from 1, and within what the store keeps a number as. Its bounds are annotated-types', which pydantic checks and hypothesis draws within, wherever the number sits."""

# What agents say


class Spoken[S: Model](Model):
    """What an agent said through one of their tools, for `Inboxes` to keep: the agent, as the doors handed them to the tool, and what they said."""

    agent: Agent
    said: S


class ConcernSaid(Model):
    """What an agent says of a concern: one to open, or one there already."""

    name: str | None = None
    """The concern: an existing one's name or number, or a name for one opened, which no party holds, yours among them. Left out, what's opened is named after its title."""
    text: str | None = None
    """Their words: with no `name`, or a `name` that isn't there, they open a concern; with one there, they go into it."""
    title: str = ""
    """A few words naming a concern opened. Left out, the first line of `text`."""
    under: str | None = None
    """Where one opened goes: a party by its name, or a concern. Left out, the concern they work in, else themselves."""
    body: str | None = None
    """Its body, rewritten whole: what they understand of it."""
    join: bool = False
    """Work in it from now on: what they say without naming another lands there."""
    hold: bool = False
    """Take it, and work in it."""
    hand: str | None = None
    """Pass it on to another agent, by their name: it's theirs after."""
    move: list[Cited] = []
    """Items to put in it, by their numbers."""
    done: str | None = None
    """Say it's done, for the operator to clear: what's done, what isn't, and what to try."""


class FrictionSaid(Model):
    """What got in an agent's way, at the moment it did, in their own words."""

    text: str
    title: str = ""
    """A few words naming it. Left out, its first line."""
    under: str = FRICTIONS
    """Where it goes: a pile by its path, made where it isn't there yet, or an agent by their name."""
    repository: str | None = None
    """Another repository it goes to, by the name lup knows it by, as a friction about lup met in a project's session goes to lup's. Left out, the agent's own."""


class NoteSaid(Model):
    """An assumption, a doubt or a counterargument for the operator to weigh."""

    remark: str
    thread: str | None = None
    """The concern it lands in. Left out, the one they work in."""


class SendSaid(Model):
    """A message of a tone to a party: the operator, an agent, or a pile, where it opens a concern."""

    to: str
    """The party, by its name: `operator`, an agent's name, or a pile's path."""
    repository: str | None = None
    """Another repository the party is of, by the name lup knows it by. Left out, the agent's own."""
    tone: Tone = "note"
    text: str
    thread: str | None = None
    """The concern it lands in. Left out, the one they work in."""


class AskSaid(Model):
    """A question for the operator, with numbered decisions, each with the asker's lean."""

    question: str
    decisions: list[Decision] = []
    thread: str | None = None
    """The concern it lands in. Left out, the one they work in."""
    wait: bool = False
    """Hold the call until the operator answers, or other news of theirs
    reaches you, and return it; left out, it returns at once, and their answer
    reaches you at a later call, or through `wait_inbox`."""


class Asked(Model):
    """A question kept: its number, which a held call waits on."""

    number: Cited


class WaitSaid(Model):
    """What an agent waits on, and how long at most."""

    on: list[str] = []
    """What to wait on, each cited as `@` cites it: an item (`@12`), a concern
    by its number or its name, an agent by their name, or `@operator`, for
    anything they say to you. The call returns at the first of them answered,
    saying which still wait. Left empty, it returns at anything told you."""
    within: timedelta | None = None
    """How long it may hold, as an ISO 8601 duration such as `PT10M`, after
    which it returns saying nothing came. Left out, until something comes."""


class Awaited(Model):
    """What came of a wait: whether what it waited on came, and, as the agent reads it, what answered each, which still wait, and everything else told them."""

    settled: bool
    """Whether something it waited on came, rather than `within` passing."""
    text: str


class Utterance(Model):
    """An agent's words, whole: how it felt, why the work can't go on, why they stop."""

    text: str


class WithdrawSaid(Model):
    """An item an agent sent the operator, taken back, and why."""

    item: Cited
    why: str


class Reading(Model):
    """What of the inbox to read: one item or concern whole, by its number, one part of an item, or what stands."""

    number: Cited | None = None
    part: Cited | None = None
    """One part of the item to read alone, by its place: 3 for `@12.3`."""


type Spoke = Literal["how it felt", "blocked", "stop", "turn's end"]
"""Which of an agent's own words, kept whole, `Inboxes.spoke` keeps."""


class Uttered(Model):
    """An agent's words of one kind: how it felt, a block, a stop, or a turn's end."""

    kind: Spoke
    text: str


# What the operator does


class Answering(Model):
    """The operator's answer to a question: a ruling on each decision, and their words."""

    question: Cited
    rulings: list[Ruling] = []
    text: str = ""


class Pile(Party):
    """A pile, as a party a comment reaches: it keeps what's sent to it, as a concern."""

    party: Literal["pile"] = "pile"
    """Which party it is, as a call across containers names it."""
    repository: str
    path: str


class OnItem(Model):
    """What an item's block gives the comment it offers: the item, by its number, and the part of it, where the block is one."""

    item: Cited
    part: Cited | None = None
    """The part's place in it, 3 for `@12.3`, where the block is that part
    alone; none for one saying the item's text, where the lines a comment
    quotes say which of its parts it's on."""


class Reached(Model):
    """The party a block's comment reaches, where the block offers no comment of its own: an agent, or a pile, which keeps it."""

    party: Agent | Pile


class Addressing(Model):
    """The operator's words to a party of a repository: an agent, or a pile, where they open a concern."""

    repository: Repository
    to: str
    text: str


class Clearing(Model):
    """What the operator clears: an item or a concern by its number, or a party's buffer as the list of parties calls it."""

    repository: Repository
    what: str


class Declining(Model):
    """A concern the operator declines, and why."""

    concern: Cited
    why: Words = ""
    """Why: what's said with the decline, typed after what's cited, or the
    comment written on the block it marks."""


class Piling(Model):
    """A pile the operator makes, by its path."""

    repository: Repository
    path: str


class Converting(Model):
    """A repository's frictions and concerns to bring over from the second lup's ledger, each once."""

    ledger: Path
    """The second lup's ledger: its SQLite file, read and never written."""
    named: str
    """The repository as the ledger names it: the path of its git directory."""
    repository: Repository
    """The repository as this lup names it, whose inbox they're brought into."""


class QuestionAnswered(Done):
    """A question the operator answered, and their answer."""

    line: ClassVar[str] = "answered @{question}, @{answer}"
    question: Cited
    answer: Cited


class CommentKept(Done):
    """The operator's comment kept on an item."""

    line: ClassVar[str] = "commented on @{item}, @{comment}"
    item: Cited
    comment: Cited


class SentTo(Done):
    """The operator's words sent to a party, kept as a comment."""

    line: ClassVar[str] = "sent to {to}, @{comment}"
    to: str
    """The party, as `@` cites it."""
    comment: Cited


class NodeCleared(Done):
    """An item, a concern or a party's buffer the operator cleared."""

    line: ClassVar[str] = "cleared {what}"
    what: str
    """What was cleared, as it was named."""


class ConcernDeclined(Done):
    """A concern the operator declined."""

    line: ClassVar[str] = "declined @{concern}"
    concern: Cited


class PileMade(Done):
    """A pile the operator made, with each above it not there before."""

    line: ClassVar[str] = "made {pile}"
    pile: str
    """The pile, as `@` cites it."""


class ItemsSeen(Done):
    """What's been on the operator's screen, by number, none of it new to them any more."""

    line: ClassVar[str] = "{count} seen"
    count: int
    items: list[Cited] = []


class Naming(Model):
    """An agent of a repository named, as their session says its name, under the agent who spawned them where one did, in the project's room their session runs in where it's said."""

    repository: str
    agent: Agent
    name: str
    spawner: Agent | None = None
    room: str | None = None
    """The project's room their session runs in, by its name: the dev side's
    `dev`, or one on the project side."""
    free: bool = False
    """Whether, where another party or a concern holds `name`, they take the
    first variant of it none holds (`name-2`), as a concern's title does,
    rather than be refused it: a session started under a name a concern took
    first starts all the same."""


class AgentNamed(Model):
    """An agent as the inbox named them: the name they have, and the concern holding the one asked for, where they took a variant of it since a concern held it."""

    name: str | None = None
    """Their name, as `@` cites it: the one asked for, or the first variant of
    it free (`Naming.free`)."""
    concern: int | None = None
    """The number of the concern holding the name asked for, where they took a
    variant of it since one does."""


class Ending(Model):
    """An agent of a repository: one whose session ended or started again, or who's told what's for them."""

    repository: str
    agent: Agent


class Finishing(Model):
    """An agent of a repository whose conversation ended, for whoever spawned them to be told."""

    repository: str
    agent: Agent
    told_by_runtime: bool = False
    """Whether their runtime tells whoever spawned them of the end itself,
    waking them with what they last said (`lup.core.runtimes.Runtime.tells_subagent_ends`):
    where it does, lup's word of it neither wakes them nor repeats the words."""


class Ended(Model):
    """An agent's turn ending, in a repository, and their last words of it; none where they said none."""

    repository: str
    agent: Agent
    text: str = ""


class Woke(Model):
    """A turn waking an agent of a repository, ordered: the items it carried, by their numbers, told them once it was."""

    repository: str
    agent: Agent
    items: list[int]


class Gone(Model):
    """Sessions of a repository that stopped under their agents, as a room or a holder going away stops one, the machine's restart among it: by lup's id for each (`lup.Agent.session`)."""

    repository: str
    sessions: list[str]


class Untelling(Model):
    """A repository whose agents to list, by what's untold for them."""

    repository: str


class Untold(Model):
    """Each agent with something for them not yet told them: whom a session wakes, or starts again."""

    agents: list[Agent] = []


# What modules say, in their own kinds of item


class Posting(Model):
    """An item of a module's own kind, said to the operator by an agent, in the concern the agent works in, or by lup itself: a branch that waits on the operator's review, as a landing says it, or a commit waiting on their approval."""

    by: Agent | None = None
    """The agent it's said by, in whose conversation it shows: the one whose
    call it came from; none for lup itself, as what lup's own parts post for
    the operator, under lup's own party (`lup`)."""
    repository: str
    """The repository whose inbox keeps it."""
    kind: str
    """Its kind, a module's own, never the inbox's."""
    ancestry: list[str] = []
    """The kinds its kind derives from, nearest first: `inbox:item` among them,
    which the inbox reads it as where it has no class for its kind."""
    text: str
    """Its words, as the operator reads them above what its kind lays out."""
    fields: dict[str, JsonValue] = {}
    """Its kind's own fields, as JSON; who it's by and for, when, and its
    number are the inbox's to say."""
    waits: bool = False
    """Whether it waits on the operator until they answer it, or the module
    settles it, as its kind says (`Item.waits`)."""
    laid: Laid | None = None
    """How the operator's views lay it out beyond its words, as its kind says
    (`Item.laid`): it opens its own module's view, and offers its own module's
    commands, alone."""
    their_own: bool = False
    """Whether the operator's own act posts it, as `lup` asking for an approval
    at their terminal does: they know of it already, so no desktop notice tells
    them of it (`Item.their_own`)."""

    @classmethod
    def of(
        cls,
        kind: type[Item],
        said: BaseModel | None = None,
        *,
        by: Agent | None = None,
        repository: str,
        text: str,
        their_own: bool = False,
    ) -> Posting:
        """Return an item of `kind`, its own fields `said`'s, said by `by`, lup itself where it's none, in `repository`'s inbox in `text`, posted by the operator's own act where `their_own` says so: whether it waits and how it's laid out as its kind says of it, which the inbox keeps with it, holding no class of a project's own kind.

        Raise `ValidationError` where `said` doesn't make an item of `kind`.
        """
        fields: dict[str, JsonValue] = (
            {} if said is None else said.model_dump(mode="json")
        )
        item = kind.model_validate(
            {**fields, "repository": repository, "to": [], "text": text}
        )
        return cls(
            by=by,
            repository=repository,
            kind=kind.declared() or "",
            ancestry=kind.lineage(),
            text=text,
            fields=fields,
            waits=item.waits(),
            laid=item.laid(),
            their_own=their_own,
        )


class Posted(Model):
    """The number an item of a module's own kind is kept under: what the module settles it by."""

    number: Cited


class Settling(Model):
    """What came of an item of a module's own kind, said for the operator's act or for what came after it: told to whoever wrote it, unless it says not to, answering it, so it waits no more, and clearing it."""

    repository: str
    item: Cited
    """The item, by its number."""
    text: str
    """What came of it, in words: `on trial at 4f2a1c0`, or the operator's own."""
    laid: Laid | None = None
    """How the item is laid out from then on, where what came of it leaves
    something to do with it, as a branch put on trial is accepted next: its
    fold's summary, the view it opens and what it offers, of its own module
    alone; none to lay it out as its kind does, offering nothing, since
    nothing's left to do on it (`Inbox.laid`)."""
    told: bool = True
    """Whether whoever wrote it is told what came of it; not where it's
    nothing for them, as a failure lup said in an agent's name, for the
    operator alone, which told them would wake them for nothing."""


# What stands, as data


class Nothing(Model):
    """Nothing: what reading what stands takes."""


class Placed(Model):
    """Where one concern stands, as data."""

    number: int
    name: str | None
    title: str
    kind: str
    """Its kind: `inbox:concern`, or `inbox:friction`."""
    holder: str
    """Who holds it, as `@` cites them: `@frictions`, `@no-agent`, an agent's name."""
    left_by: str | None = None
    """The ended agent who held it, as `@` cites them, where it reads as in `no-agent`."""
    said: int = 0
    """How many items are in it."""
    new: bool = False
    """Whether something in it hasn't been on the operator's screen: its line is
    new to them until they've opened it."""
    done: bool = False
    cleared: bool = False
    declined: bool = False


class Telling(Model):
    """How many times one item was told to one party."""

    item: int
    party: str
    times: int


class Comments(Model):
    """One of the operator's comments: how many parties it reaches, and what it's on."""

    item: int
    reaches: int
    on: int | None = None
    """The number of the item it's on; none where it's on none."""
    places: list[int] = []
    """The first part of it it's on, and the last where it's on several."""


class Parts(Model):
    """An item's parts, as data."""

    item: int
    parts: list[str] = []
    """Each part's words, in order: the first is `@12.1`."""


class Inboxed(Model):
    """A repository's inbox, as data: where each concern stands, what waits on the operator, what's new to them, which items are cleared and settled, what's been told, and the operator's comments."""

    repository: str
    concerns: list[Placed] = []
    waiting: list[int] = []
    """The numbers of what waits on the operator."""
    new: list[int] = []
    """The numbers of what's new to the operator."""
    cleared: list[int] = []
    """The numbers of the items cleared: by the operator, or as they were
    settled."""
    settled: list[int] = []
    """The numbers of the items of a module's own kind that what came of them
    answered."""
    told: list[Telling] = []
    comments: list[Comments] = []
    parts: list[Parts] = []
    """Every item's parts."""


class On(Model):
    """What an item told to an agent is on: an item or parts of it, and what it says there."""

    item: Cited | None = None
    """The item's number; none for words on what no item holds, as a line of a
    conversation."""
    part: Cited | None = None
    """The part of it, by its place; none for the item whole."""
    last: Cited | None = None
    """The last part, where it's on several."""
    quote: str | None = None
    """The passage picked out, whole, where it's on less than whole parts."""
    opening: str | None = None
    """How what it's on begins, where it's on it whole: its first line, cut,
    since its number says the rest."""

    def named(self) -> str | None:
        """Name what it's on as a tag does, `12`, `12.3` or `12.3-12.5`; none where no item holds it.

        >>> On(item=12, part=3, last=5).named()
        '12.3-12.5'
        """
        if self.item is None:
            return None
        places = [each for each in [self.part, self.last] if each is not None]
        return "-".join(f"{self.item}.{each}" for each in places) or str(self.item)


class ToldItem(Model):
    """One item told to an agent."""

    number: int
    by: str | None
    kind: str
    text: str
    on: On | None = None
    """What it's on, where it's on something."""

    def said(self) -> str:
        r"""Return it as it's told, a tag saying whose it is and what it's on: before its words, the passage picked out, or how what it's on whole begins.

        >>> print(ToldItem(number=12, by="operator", kind="message", text="Go on.").said())
        <item item="12" from="operator" kind="message">
        Go on.
        </item>
        >>> on = On(item=7, part=3, quote="safer")
        >>> print(ToldItem(number=12, by="operator", kind="comment", text="Why?", on=on).said())
        <item item="12" from="operator" kind="comment" on="7.3">
        <quote>safer</quote>
        Why?
        </item>
        """
        on = self.on or On()
        quote = [] if on.quote is None else [f"<quote>{on.quote}</quote>"]
        opening = [] if on.opening is None else [f"<opening>{on.opening}</opening>"]
        return "\n".join([self.tag(), *quote, *opening, self.text, "</item>"])

    def tag(self) -> str:
        """Return the tag it opens with as it's told: its number, whose it is, its kind, and what it's on.

        >>> ToldItem(number=12, by=None, kind="outcome", text="", on=On(item=7)).tag()
        '<item item="12" from="lup" kind="outcome" on="7">'
        """
        named = None if self.on is None else self.on.named()
        on = "" if named is None else f' on="{named}"'
        return f'<item item="{self.number}" from="{self.by or "lup"}" kind="{self.kind}"{on}>'


class Told(Model):
    """What's told to an agent, or what a turn waking them carries: each item for them not told before this, by its number, who wrote it, and its words."""

    items: list[ToldItem] = []


class Everywhere(Model):
    """Every repository's inbox the store holds, as data."""

    inboxes: list[Inboxed] = []


type Asks = Literal["question", "problem", "disagreement", "block", "done", "posted"]
"""What something waiting on the operator asks of them: a question's answer,
asked or sent as a message; a problem's or a disagreement's, each a message's
tone; a block's; a concern's clearing, its agent saying it's done; or what a
module's own kind of item waits for."""


class Waiting(Model):
    """One thing waiting on the operator, as a desktop notice tells of it: where it is, what makes it the one it is, who it's from, what it asks, and its first line."""

    repository: str
    number: Cited
    """Its number, `@12`: an item's, or a concern's."""
    since: Annotated[int, Ge(0), Lt(2**63)]
    """The store's key it came to wait at, which with its number makes it the
    one it is: an item's own; for a concern, its newest item's as its agent
    said it's done, so a concern said done again with nothing new in it is the
    same wait, and one said done after something new is another."""
    by: str
    """Who it's from, as `@` cites them, or `lup`: an item's writer, or the
    agent saying a concern is done."""
    asks: Asks
    line: str
    """Its first line: an item's words', a concern's title."""
    their_own: bool = False
    """Whether the operator's own act brought it (`Item.their_own`)."""


class WaitingNow(Model):
    """What waits on the operator, in every repository the store holds, as it stands: each repository's in turn, oldest first."""

    waiting: list[Waiting] = []


class Since(Model):
    """Which items to read: those the store kept after one of its keys, every repository's."""

    after: Annotated[int, Ge(0), Lt(2**63)] = 0
    """The store's key of the last item read before; 0 for every item."""


class SaidItem(Model):
    """One item as it reads in a search: who said it, when, its words whole, and what it's on, where it's on something."""

    key: int
    """The store's key for it, which the next read starts after."""
    number: int
    repository: str
    at: AwareDatetime
    kind: str
    by: str
    """Who said it, as `@` cites them: the operator, or an agent."""
    agent: Agent | None = None
    """The agent who said it, by lup's ids for them; none for the operator."""
    to: list[str] = []
    """Whom it was for, as `@` cites them."""
    text: str
    """Its words whole: a question's decisions after its text, each with its
    lean; an answer's rulings after its words, each by its decision's number."""
    on: int | None = None
    """The number of the item it's on, or answers; none where it's on
    nothing."""
    quoted: str | None = None
    """What of that item it's on: the lines of the passage a comment quotes,
    or the decisions an answer rules on; none where it's on the item whole."""


class SaidSince(Model):
    """The items kept since a read, every repository's, in the order kept, and the key to read after next."""

    items: list[SaidItem] = []
    last: int = 0


# What the operator reads


class PartiesOf(Model):
    """A repository whose parties to show: every one, or some agents alone, each with the parties under them, as a project's dashboard shows a run's session and its subagents."""

    repository: Repository
    agents: list[str] | None = None
    """The agents to show alone, by lup's id for each (`lup.Agent.id`), which
    stays put as they're renamed: each laid out as the list of every party
    lays it out, what's under them in it. None for every party."""
    side: Literal["dev", "project"] | None = None
    """Only the parties of one side: the agents whose sessions run in a room of
    that side (`lup.core.declaration.rooms`), a session in no room the dev
    side's, and on the dev side the piles too. None for both, the project
    side's agents set aside in one fold of their own after the dev side's."""


class PartyOf(Model):
    """A party whose buffer to show: a repository's, as the list of parties calls it: by its name, as `@` cites it, or an agent lup hasn't named yet as `agent <id>`."""

    repository: Repository
    name: str


class ConcernOf(Model):
    """A concern to show, by its number."""

    number: Cited


class Citing(Model):
    """Something cited in a repository: an item or a concern by its number, a part of an item by its place in it, a party or a concern by its name, or a party as the list of parties calls it."""

    cite: str
    """What's cited, as `@` cites it: `@12`, `@12.3`, `@dashboard-usable`,
    `@frictions/keys`; the `@` may be left out."""
    repository: Repository


class Showing(Model):
    """What's been on the operator's screen, by their numbers: each isn't new to them after."""

    items: list[Cited]
