"""What the inbox keeps in the store: parties, concerns, items, and the edges between them.

Every party is a node, named and never numbered, so making one never moves the
numbers the operator reads: the operator, each agent, each pile. Concerns and
items are numbered, cited `@12`. Where each is, what it answers and what's been
done with it are edges, so where something stands is read from them, never
stored (`README.md` here, *What's kept*).
"""

from typing import Annotated, ClassVar, Literal

from annotated_types import Ge, Lt

from lup.core.doors.parties import Agent
from lup.core.shell.blocks import Offer, Viewing
from lup.core.store.records import Edge, Kinds, Name, Node
from lup.core.types import Model

NO_AGENT = "no-agent"
"""The pile where what an ended agent held reads as being, each concern saying who left it."""

FRICTIONS = "frictions"
"""The pile a friction lands in where its agent names no other."""

# Parties


class PartyRecord(Node):
    """Someone or something that holds concerns and is sent to: the operator, an agent, or a pile.

    Named, its name unique in its repository and what `@` takes; never numbered.
    Where it sits among the repository's parties is an `Under` edge from it.
    """

    kind: str = "inbox:party"


class OperatorRecord(PartyRecord):
    """The operator, as a party of a repository: whom what asks them is for."""

    kind: str = "inbox:operator"
    name: Name | None = "operator"


class LupRecord(PartyRecord):
    """lup itself, as a party of a repository: who says what lup's own parts post for the operator, an approval waiting on them among it, rather than an agent."""

    kind: str = "inbox:lup"
    name: Name | None = "lup"


class AgentRecord(PartyRecord):
    """An agent: a session's own conversation, or one they spawned or started as a subagent.

    Known to lup's doors by `id` (`lup.Agent.id`), which stays put as they're
    renamed, in the session `session` names; named by their path,
    `port-plan/promise-door`. Whether they've ended is an `Ended` edge said of
    them, never a field.
    """

    kind: str = "inbox:agent"
    id: str
    """lup's id for the agent, which the doors hand a method as `by: Agent`."""
    session: str
    """lup's id for the session they're in (`lup.Agent.session`)."""
    room: str | None = None
    """The project's room their session runs in, by its name, as the machine
    said it starting the session (`lup.core.declaration.rooms`): none for a
    subagent, whose session's own agent says it, and for one started before
    rooms were."""

    def caller(self) -> Agent:
        """Return the agent as the doors hand them to a method: `by: Agent`."""
        return Agent(id=self.id, session=self.session)


class PileRecord(PartyRecord):
    """A party that holds concerns and does nothing else: made by the operator as they think, or by a friction sent to a path not there yet."""

    kind: str = "inbox:pile"


# Concerns


class Concern(Node):
    """Something to keep an eye on: a feature to build, a problem met, a direction to think about.

    Held by one party, or under another concern, by an `Under` edge from it,
    the latest drawn saying where it is. Its body is what whoever answers for
    it understands of it, rewritten whole as a later version.
    """

    kind: str = "inbox:concern"
    numbered: ClassVar[bool] = True
    title: str
    """A few words naming it, which the list of parties shows."""
    body: str = ""
    """What whoever answers for it understands of it, rewritten whole."""


class Friction(Concern):
    """What got in an agent's way, in their own words: feedback, held as a concern is, and shown as a friction."""

    kind: str = "inbox:friction"


# Items


class Laid(Model):
    """How the operator's views lay out an item of a module's own kind beyond its words: a fold under them, opening on one of the module's views, and what the item's blocks offer beside a comment."""

    fold: str
    """The fold's kind, by its name: one its module declares, or the shell's."""
    summary: str
    """The fold's summary line."""
    opens: Viewing
    """The module's view the fold reads as it opens, its `module` named, since
    the inbox's view lays it out."""
    offers: list[Offer] = []
    """What the item's blocks offer the operator, each the module's command
    under its verb's key, its `module` named."""


class Item(Node):
    """One thing a party said, to one or more others: numbered, kept whole, never cut.

    Who it's from is `by`; who it's for is `to`, by their keys. Whether it
    waits on whom it's for until they answer is its kind's (`waits`), and so is
    how it's laid out beyond its words (`laid`): a module's own kind of item, a
    project's among them, says both as its code posts one through
    `Inboxes.post`, and they're kept with it, so the inbox reads them where it
    has no class for its kind.
    """

    kind: str = "inbox:item"
    numbered: ClassVar[bool] = True
    to: list[int]
    """The keys of the parties it's for."""
    text: str
    """What was said, as written: Markdown, its blocks its parts, cited `@12.3`."""
    waits_until_answered: bool = False
    """Whether it waits on whom it's for until they answer it, as the module
    posting it said: what `waits` reads where its kind has no class of its own
    here."""
    layout: Laid | None = None
    """How the operator's views lay it out beyond its words, as the module
    posting it said: what `laid` reads where its kind has no class of its own
    here."""
    their_own: bool = False
    """Whether the operator's own act posted it, as the module posting it said,
    as `lup` asking for an approval at their terminal does: they know of it
    already, so no desktop notice tells them of it (`lup.notices`)."""

    def waits(self) -> bool:
        """Say whether it waits on whom it's for until they answer it: as the module posting it said; never, for the inbox's own base."""
        return self.waits_until_answered

    def laid(self) -> Laid | None:
        """Return how the operator's views lay it out beyond its words: as the module posting it said; none for its words alone, as every kind of the inbox's own is."""
        return self.layout

    def beyond(self) -> list[str]:
        """Return what it says beyond its text, as Markdown, each a part of its own after its text's: the base says nothing beyond it."""
        return []

    def words(self) -> str:
        """Return its words whole: its text, then what it says beyond it."""
        said = [self.text, "\n".join(self.beyond())]
        return "\n\n".join(each for each in said if each)


type Tone = Literal["note", "problem", "disagreement", "question"]
"""What a message is: news, or one of the three that want their reader's answer."""


class Message(Item):
    """A message of a tone, from one party to others: what `send` and `note` say, and a party's words in a concern."""

    kind: str = "inbox:message"
    tone: Tone = "note"

    def waits(self) -> bool:
        """Say whether it wants its reader's answer: a problem, a disagreement or a question does, a note is news."""
        return self.tone != "note"


class Decision(Model):
    """One decision a question asks, with the asker's lean."""

    decision: str
    lean: str


class Filed(Item):
    """Words filed in a concern with `concern`, opening it or adding to it: read with the concern, whose line is new to the operator until they've opened it, and never counted as news.

    Words filed in a friction are a `Message`, news as any note is.
    """

    kind: str = "inbox:filed"


class Question(Item):
    """A question for the operator, with numbered decisions, each with the asker's lean, or answered in words."""

    kind: str = "inbox:question"
    decisions: list[Decision] = []

    def waits(self) -> bool:
        """Say that a question waits until it's answered."""
        return True

    def beyond(self) -> list[str]:
        """Return its decisions, each numbered as its ruling names it, its lean on a line of its own."""
        return [
            f"{number}. {each.decision}\n   lean: {each.lean}"
            for number, each in enumerate(self.decisions, start=1)
        ]


type Verdict = Literal["leaning", "undecided", "leave open"]
"""What the operator says to one decision: go with the lean, not yet, or leave it open."""


class Ruling(Model):
    """The operator's word on one decision of a question, by its number from 1."""

    number: Annotated[int, Ge(1), Lt(2**63)]
    verdict: Verdict | None = None
    comment: str = ""


class Answer(Item):
    """The operator's answer to a question: a ruling on each decision, and their words."""

    kind: str = "inbox:answer"
    rulings: list[Ruling] = []

    def beyond(self) -> list[str]:
        """Return its rulings, each by its decision's number."""
        return [
            f"{each.number}. {each.verdict or 'no verdict'}"
            + (f": {each.comment}" if each.comment else "")
            for each in self.rulings
        ]


class Felt(Item):
    """How it is for an agent, in their own words: for the operator, news."""

    kind: str = "inbox:how-it-felt"


class Blocked(Item):
    """An agent's word that the work can't go on, and what's wrong: it waits on the operator."""

    kind: str = "inbox:blocked"

    def waits(self) -> bool:
        """Say that a block waits until the operator answers it."""
        return True


class Stopped(Item):
    """An agent's word that they ended their work by their own choice, and why: news."""

    kind: str = "inbox:stop"


class TurnEnd(Item):
    """An agent's last words of a turn: their answer to what the operator said since their last turn's end."""

    kind: str = "inbox:turn-end"


class AgentEnd(Item):
    """lup's word to an agent that one they spawned has ended: what a wait on them, or on anything, returns at.

    Never news to the operator, who has the ended agent's last words already.
    """

    kind: str = "inbox:agent-end"
    agent: int
    """The key of the agent who ended."""
    wakes: bool = True
    """Whether it wakes whoever it's for where they're idle: not where the
    ended agent's runtime tells them of the end itself."""


class Outcome(Item):
    """What came of an item of a module's own kind, said for the operator's act, as the module says it: told to whoever wrote the item, and answering it."""

    kind: str = "inbox:outcome"
    relaid: Laid | None = None
    """How the item it answers is laid out from then on, as the module says
    what came of it changes that: what the item offers follows what can be
    done with it; none to lay it out as its kind does, offering nothing
    (`Inbox.laid`)."""


class Comment(Item):
    """The operator's words on something said, or on a part of it, or to a party: what a reply is made of.

    One on an item reaches whoever wrote it, and each party it was for where
    an agent wrote it to another; one to a party alone reaches that party.
    """

    kind: str = "inbox:comment"
    on: int | None = None
    """The key of the item it's on; none for words to a party alone."""
    part: int | None = None
    """The part of that item it's on, from 1; none for the item whole."""
    last: int | None = None
    """The last part it's on, where it runs over several."""
    lines: list[str] = []
    """The block's lines it quotes, whole, as they read when it was written."""
    start: int = 0
    """Where the passage it's on starts in its lines, joined by newlines."""
    end: int | None = None
    """Where the passage ends; none for the lines whole."""
    version: str | None = None
    """The block's version as it was written."""

    def passage(self) -> str:
        """Return the passage it's on, as it read: of its lines, from `start` to `end`."""
        # lup: ignore("string-slice", why="the offsets are the ones the page counted in these very lines, kept beside them, so the passage is their own characters")
        return "\n".join(self.lines)[self.start : self.end]


# Edges


class Under(Edge):
    """Where a concern or a party is: held by a party, or under a concern or another party. The latest drawn from a node is where it is."""

    kind: str = "inbox:under"

    def replaces(self, earlier: Edge) -> bool:
        """Say that a later place takes the earlier one's: a node is in one place."""
        return isinstance(earlier, Under)


class In(Edge):
    """An item said in a concern: where it was said, or moved to. The latest drawn from an item is where it is."""

    kind: str = "inbox:in"

    def replaces(self, earlier: Edge) -> bool:
        """Say that a later concern takes the earlier one's: an item is in one concern."""
        return isinstance(earlier, In)


class WorksIn(Edge):
    """The concern an agent works in, from the agent: where what they say lands, until they work in another."""

    kind: str = "inbox:works-in"

    def replaces(self, earlier: Edge) -> bool:
        """Say that working in a concern ends working in the one before."""
        return isinstance(earlier, WorksIn)


class Answers(Edge):
    """An item answering another, or a part of it: a reply, an answer, a turn's end answering what was told since the last."""

    kind: str = "inbox:answers"
    part: int | None = None
    """The part answered, from 1; none for the item whole."""


class Told(Edge):
    """An item told to a party, from the party: told once, never again."""

    kind: str = "inbox:told"


class Shown(Edge):
    """Something that's been on the operator's screen, said of it: it isn't new to them after it."""

    kind: str = "inbox:shown"


class Cleared(Edge):
    """The operator clearing something, said of it: an item, a concern, or a party's buffer whole; or lup clearing an item of a module's own kind as it's settled, by nobody. It stays cleared until something new happens in it."""

    kind: str = "inbox:cleared"
    newest: int = 0
    """The key of the newest item in what it cleared, as it was cleared: an item newer than it brings what it cleared back."""


class Declined(Edge):
    """The operator declining a concern, said of it, and why: nothing more will be done about it."""

    kind: str = "inbox:declined"
    why: str = ""


class Done(Edge):
    """An agent saying a concern is done, from the agent: what's done, what isn't, and what to try, for the operator to clear."""

    kind: str = "inbox:done"
    said: str
    newest: int = 0
    """The key of the newest item in the concern as they said it: an item newer than it says the concern isn't done after all."""


class Withdrawn(Edge):
    """An agent taking back what they sent the operator, said of it, and why: it waits on nobody after it."""

    kind: str = "inbox:withdrawn"
    why: str


class Ended(Edge):
    """An agent's session ending, said of the agent: what they held reads as in `No agent`, each saying who left it, until they start again."""

    kind: str = "inbox:ended"


class Started(Edge):
    """An agent starting again after they ended, or after their session stopped under them, said of the agent: what they held is theirs again, and they read as interrupted no more."""

    kind: str = "inbox:started"


class Interrupted(Edge):
    """An agent's session stopping under them, said of the agent by lup: a turn of theirs under way, or a wait of theirs held, as their room or their session's holder went away, the machine's restart among it. They read as interrupted until the operator clears them, or they start or turn again."""

    kind: str = "inbox:interrupted"


type AgentState = Literal["running", "waiting", "idle", "interrupted", "ended"]
"""How an agent stands for the operator: at work, a turn under way; waiting on
them; idle, a turn ended with nothing open for them; interrupted, their session
stopped under them as they worked or waited, not cleared since; or ended,
their session stopped."""


class Turning(Edge):
    """A turn of an agent's starting, said of the agent: they're at work until the turn's end (`Turned`)."""

    kind: str = "inbox:turning"


class Turned(Edge):
    """A turn of an agent's ending, said of the agent, with or without last words."""

    kind: str = "inbox:turned"


class Hosted(Edge):
    """lup's machine holding an agent's session, said of the agent once, by lup: it started the session or took it over, and keeps it, ended or not. An agent none of whose session's agents has one, as one a conversion brought over from the second lup, reads as ended."""

    kind: str = "inbox:hosted"


NODES: list[type[Node]] = [
    PartyRecord,
    OperatorRecord,
    LupRecord,
    AgentRecord,
    PileRecord,
    Concern,
    Friction,
    Item,
    Message,
    Filed,
    Question,
    Answer,
    Felt,
    Blocked,
    Stopped,
    TurnEnd,
    AgentEnd,
    Outcome,
    Comment,
]
"""The inbox's kinds of node."""

EDGES: list[type[Edge]] = [
    Under,
    In,
    WorksIn,
    Answers,
    Told,
    Shown,
    Cleared,
    Declined,
    Done,
    Withdrawn,
    Ended,
    Started,
    Interrupted,
    Turning,
    Turned,
    Hosted,
]
"""The inbox's kinds of edge."""

KINDS = Kinds(nodes=NODES, edges=EDGES)
"""The classes the store reads the inbox's records as."""
