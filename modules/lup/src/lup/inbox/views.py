"""What the inbox shows the operator, as the shell's blocks: the list of parties, a party's buffer, a concern, and what waits on them.

Each view is a method of `Inboxes`, which holds the store; what it lays out is
made here, from one repository's inbox, the views it opens next handed in as
`Shows`. A block keeps an id that stays put as the inbox changes (`party-3`,
`concern-12`, `item-40`), and a comment on it reaches the party it's about:
whoever wrote an item, whoever holds a concern, the party a buffer is
(`README.md` here, *What the operator sees*).
"""

from collections.abc import Sequence
from typing import Literal

from lup.core.declaration.rooms import Room
from lup.core.doors.door import Method
from lup.core.doors.parties import Agent
from lup.core.shell.blocks import (
    Anchor,
    Block,
    Blocks,
    Fold,
    Line,
    Markdown,
    Offer,
    Referred,
    Span,
    Viewing,
    When,
    counted,
)
from lup.core.shell.kinds import Offering
from lup.core.store.records import Node
from lup.core.types import Model
from lup.inbox import citations
from lup.inbox.parts import ItemPart, stretches
from lup.inbox.records import (
    AgentRecord,
    AgentState,
    Comment,
    Concern,
    Item,
    PartyRecord,
    PileRecord,
)
from lup.inbox.said import (
    Citing,
    Clearing,
    ConcernOf,
    Declining,
    OnItem,
    PartyOf,
    Pile,
    Reached,
    Showing,
)
lazy from lup.inbox.inbox import Inbox, InboxError


class OfferedOn(Model):
    """A command another module offers on a thing the inbox's blocks show: the module, and what it offers (`lup.Offering`)."""

    module: str
    offering: Offering


class Shows(Model, arbitrary_types_allowed=True):
    """The inbox's views a block opens, and the actions its blocks offer: commenting on an item, clearing, declining, and saying what's been seen."""

    party: Method
    concern: Method
    comment: Method
    tell: Method
    """Telling a party what's said on a block that offers no comment of its
    own: an agent, or a pile, where it opens a concern."""
    clear: Method
    decline: Method
    seen: Method
    offered: list[OfferedOn] = []
    """What other modules offer on the things the inbox's blocks show, as
    each module declares it (`Offerings`): stopping an agent's session."""
    holding: list[int] = []
    """The keys of the agents holding on the operator, a wait of theirs under
    way: shown as waiting on them."""
    cited: Method | None = None
    """The view showing what's cited, which a block's text says where `gd`
    goes from what it cites; none where it isn't served."""


def found_at(found: Node | ItemPart) -> str | None:
    """Return the id of the block a buffer or a concern shows `found` as: an item's fold, for a part of one too; a concern's fold; a party's fold; none for anything else."""
    match found:
        case ItemPart():
            return f"item-{found.item.number}"
        case Item() | Concern():
            return f"{'item' if isinstance(found, Item) else 'concern'}-{found.number}"
        case PartyRecord():
            return f"party-{found.key}"
        case _:
            return None


def referring(inbox: Inbox, text: str, shows: Shows) -> list[Referred]:
    """Return what `text` cites that the inbox holds, each as the text says it, the view showing it and its block's id where a buffer or a concern shows it: where `gd` goes from it."""
    view = shows.cited
    if view is None:
        return []

    def resolved(said: str) -> Referred | None:
        """Return where `said`, as `text` cites it, goes; none where the inbox holds nothing it names."""
        try:
            found = inbox.cited(said)
        except InboxError:
            return None
        citing = Citing(cite=said, repository=inbox.repository)
        return Referred(
            said=said,
            viewing=Viewing.of(view, citing),
            block=found_at(found),
        )

    return [
        each for said in citations.cited(text) if (each := resolved(said)) is not None
    ]


def home_of(inbox: Inbox, node: Node, shows: Shows) -> Referred | None:
    """Return where `node` lives, one level up, as `gd` goes there with nothing cited under the cursor: an item's concern, else its writer's buffer; a concern's parent, else its holder's buffer; a party's, the party it's under."""
    match node:
        case Item():
            within = inbox.concern_of(node)
            if within is not None:
                return Referred(
                    viewing=Viewing.of(
                        shows.concern, ConcernOf(number=within.number or 0)
                    ),
                    block=found_at(within),
                )
            writer = inbox.by(node)
            return party_home(inbox, writer, shows)
        case Concern():
            above = inbox.under(node)
            if isinstance(above, Concern):
                return Referred(
                    viewing=Viewing.of(
                        shows.concern, ConcernOf(number=above.number or 0)
                    ),
                    block=found_at(above),
                )
            holder = inbox.standing(node).holder
            return party_home(inbox, holder, shows)
        case PartyRecord():
            above = inbox.under(node)
            return (
                party_home(inbox, above, shows)
                if isinstance(above, PartyRecord)
                else None
            )
        case _:
            return None


def party_home(inbox: Inbox, party: PartyRecord, shows: Shows) -> Referred:
    """Return where `party`'s fold is: in the list of parties, or the buffer of the party it's under, its fold's id."""
    return Referred(
        viewing=Viewing.of(
            shows.party,
            PartyOf(repository=inbox.repository, name=inbox.called(party)),
        ),
        block=found_at(party),
    )


class Stood(Model):
    """How an agent stands as their line says it, in the inbox's tone `agent-` and the state's name: the glyph leading the line, and the word after their name."""

    glyph: str
    """None where they wait on the operator, which the line's standing says already."""
    word: str


def stood(state: AgentState) -> Stood:
    """Say how an agent stands as their line says it."""
    match state:
        case "running":
            return Stood(glyph="▶ ", word="running")
        case "waiting":
            return Stood(glyph="", word="waiting on you")
        case "idle":
            return Stood(glyph="○ ", word="idle")
        case "interrupted":
            return Stood(glyph="‖ ", word="interrupted")
        case "ended":
            return Stood(glyph="✕ ", word="ended")


def reached(inbox: Inbox, party: PartyRecord) -> Agent | Pile | None:
    """Return the party a comment on `party`'s blocks reaches: the agent, or the pile, which keeps it; none for the operator, whose own they are."""
    match party:
        case AgentRecord():
            return party.caller()
        case PileRecord():
            return Pile(repository=inbox.repository, path=party.name or "")
        case _:
            return None


def party_fold(inbox: Inbox, party: PartyRecord, shows: Shows) -> Fold:
    """Return `party` as a fold of a list: its name, how many concerns it holds that aren't cleared, and what of it is new or waits; its buffer read as it opens, offering to tell it something, where it's an agent or a pile, to clear it, and what other modules offer on a party of its class, until it has ended.

    Clearing it is offered whatever it is and however it stands, so Space d on
    its line, as `lup done` on it, clears its buffer whole (`Inbox.cleared`):
    an agent with something said to the operator open, or interrupted, reads
    idle after, or ended, nothing of theirs new, until something new happens
    there; one holding a wait on the operator reads waiting while it holds.
    """
    reaches = reached(inbox, party)
    held = [each for each in inbox.holding(party) if not settled(inbox, each)]
    new = len(inbox.new_involving(party))
    done = sum(1 for each in held if inbox.standing(each).waits())
    counts = [
        counted(len(held), "concern") if held else "",
        f"{new} new" if new else "",
        f"{done} done, to clear" if done else "",
    ]
    said = ", ".join(each for each in counts if each)
    state = (
        inbox.state(party, shows.holding) if isinstance(party, AgentRecord) else None
    )
    said_of = None if state is None else stood(state)
    return Fold(
        id=f"party-{party.key}",
        kind="party",
        standing="waiting" if state == "waiting" else None,
        summary=[
            # How an agent stands leads their line, as the second lup's list had it, so whether they run reads at a glance.
            *(
                []
                if said_of is None
                else [Span(text=said_of.glyph, tone=f"agent-{state}")]
            ),
            Span(text=inbox.called(party), tone="strong"),
            *(
                []
                if said_of is None
                else [Span(text=said_of.word, tone=f"agent-{state}", apart=True)]
            ),
            Span(text=said, tone="muted", apart=True),
        ],
        content=Viewing.of(
            shows.party,
            PartyOf(repository=inbox.repository, name=inbox.called(party)),
        ),
        reaches=reaches,
        home=home_of(inbox, party, shows),
        offers=[
            *(
                []
                if reaches is None
                else [Offer.of(shows.tell, Reached(party=reaches))]
            ),
            Offer.of(
                shows.clear,
                Clearing(repository=inbox.repository, what=inbox.called(party)),
            ),
            *(
                Offer(
                    command=each.offering.command,
                    module=each.module,
                    given={each.offering.field: reaches.model_dump(mode="json")},
                    verb=each.offering.verb,
                    says=each.offering.says,
                )
                for each in shows.offered
                if reaches is not None
                and type(reaches).__name__ == each.offering.party
                and not (isinstance(party, AgentRecord) and inbox.ended(party))
            ),
        ],
    )


def concern_fold(inbox: Inbox, concern: Concern, shows: Shows) -> Fold:
    """Return `concern` as a fold of its kind, a friction's own where it is one: its title alone, and aside its @name, who left it and whether it was declined; under it what it holds, given whole.

    What it holds is given rather than read as it opens, so a search on the
    page finds what's said in a concern while its fold is closed, as vim's
    finds what any closed fold holds.

    It waits on the operator where its agent says it's done, or where
    something said in it, or in a concern under it, waits on them, as a
    question an agent asks there does; else it's new where something in it
    hasn't been on their screen. Either opens it, so what's asked or said in a
    concern is seen without opening anything by hand, each item in it marked
    waiting or new as one in a party's buffer is.
    """
    standing = inbox.standing(concern)
    marks = [
        inbox.called(concern),
        f"left by {inbox.called(standing.left_by)}" if standing.left_by else "",
        "declined" if standing.declined is not None else "",
    ]
    stands = (
        "done"
        if standing.cleared or standing.declined is not None
        else "waiting"
        if standing.done is not None or inbox.asking(concern)
        else "new"
        if inbox.fresh(concern)
        else None
    )
    opens = stands == "waiting" or stands == "new"
    return Fold(
        id=f"concern-{concern.number}",
        kind="friction" if concern.kind == "inbox:friction" else "concern",
        standing=stands,
        open=True if opens else None,
        summary=[Span(text=concern.title, tone="concern")],
        aside=[Span(text=each, tone="muted") for each in marks if each],
        content=held_in(inbox, concern, shows),
        home=home_of(inbox, concern, shows),
        reaches=reached(inbox, standing.holder),
        offers=[
            Offer.of(
                shows.clear,
                Clearing(repository=inbox.repository, what=str(concern.number)),
            ),
            Offer.of(shows.decline, Declining(concern=concern.number or 0)),
        ],
    )


def item_blocks(
    inbox: Inbox,
    item: Item,
    shows: Shows,
    replies: Sequence[Item] = (),
    *,
    nested: bool = False,
    among: PartyRecord | None = None,
) -> list[Block]:
    """Return `item` as a fold of the `item` kind, as the second lup headed one: its summary its number and kind, then who wrote it where it isn't `among`, the party whose buffer it's in; aside what it's on; standing new or waiting; under it its words, then, for a module's own kind of item, the fold its kind lays out, opening on the module's view; then each of `replies`, the operator's comments on it, `nested`.

    A module's own kind of item is laid out as the last of what came of it
    says, where one says how from then on (`Inbox.laid`), so what it offers
    follows what can be done with it.

    Nested in the item it's on, an item shows closed, its summary who wrote it
    and its first line, aside its kind and number, and says what it quoted
    before its words.

    Its text is one block, each of its parts anchored at its line by its id;
    what it says beyond its text, a question's decisions or an answer's
    rulings, is a block each. The fold and each of its blocks offer a comment
    on it, or on the part the block is alone, and what its kind offers beside;
    clearing it where its kind offers nothing under that verb, so Space d on an
    item clears the item, never the concern around it.
    """
    new = inbox.unseen(item)
    waits = item in inbox.waits_on_operator()
    number = item.number or 0
    laid = inbox.laid(item)
    kind = [] if laid is None else laid.offers
    # Replying to an item clears it, unless the operator unticks that in the review.
    clearing = Offer.of(
        shows.clear,
        Clearing(repository=inbox.repository, what=str(number)),
        replied=True,
    )
    beside = [
        *([] if any(each.verb == clearing.verb for each in kind) else [clearing]),
        *kind,
    ]

    def offered(part: int | None) -> list[Offer]:
        """Return what a block of the item offers: a comment on it, or on the part the block is alone, and what each of its blocks does."""
        return [Offer.of(shows.comment, OnItem(item=number, part=part)), *beside]

    on = inbox.on(item)
    named = None if on is None else on.named()
    offers = offered(None)
    folded: list[Block] = (
        []
        if laid is None
        else [
            Fold(
                id=f"item-{item.number}-laid",
                kind=laid.fold,
                summary=[Span(text=laid.summary)],
                content=laid.opens,
                offers=offers,
            )
        ]
    )
    quoted = (
        []
        if on is None or not nested
        else [
            Markdown(
                id=f"item-{item.number}-on",
                text=quote(on.quote or on.opening or ""),
                tone="muted",
                offers=offers,
            )
        ]
    )
    first = next(iter(item.words().strip().splitlines()), "") if nested else ""
    # How long it's waited on the operator, where it waits; else how long ago it came.
    when = (
        When(at=item.at, before="waiting ") if waits else When(at=item.at, after=" ago")
    )
    return [
        Fold(
            id=f"item-{item.number}",
            kind="item",
            open=False if nested else None,
            summary=(
                [
                    Span(text=inbox.writer(item), tone="strong"),
                    Span(text=first, tone="operator", apart=True),
                ]
                if nested
                else inbox.heading(item, writing=among is None or item.by != among.key)
            ),
            aside=[
                *(
                    [
                        Span(text=item.kind.removeprefix("inbox:"), tone="muted"),
                        Span(text=f"@{item.number}", tone="muted"),
                    ]
                    if nested
                    else []
                ),
                *([] if named is None else [Span(text=f"on @{named}", tone="muted")]),
                Span.at(when, inbox.now(), "muted"),
            ],
            standing="waiting" if waits else "new" if new else None,
            offers=offers,
            sighted=Offer.of(shows.seen, Showing(items=[number])),
            home=home_of(inbox, item, shows),
            content=[
                *quoted,
                *(
                    (block := each.block()).model_copy(
                        update={
                            "tone": tone(inbox, item),
                            "offers": offered(each.alone),
                            "refers": referring(inbox, block.text, shows),
                        }
                    )
                    for each in stretches(item)
                ),
                *folded,
                *(
                    block
                    for reply in replies
                    for block in item_blocks(inbox, reply, shows, nested=True)
                ),
            ],
        )
    ]


def tone(inbox: Inbox, item: Item) -> str:
    """Return the tone an item's words are drawn in: the operator's own, or plain."""
    return "operator" if inbox.by(item).key == inbox.operator().key else "plain"


def quote(text: str) -> str:
    r"""Return `text` as a Markdown quote, each of its lines after `> `.

    >>> quote("one\ntwo")
    '> one\n> two'
    """
    return "\n".join(f"> {each}" for each in text.splitlines())


def part_blocks(inbox: Inbox, found: ItemPart, shows: Shows) -> list[Block]:
    """Return a part of an item alone, as `@12.3` shows it: whose item it's of, then the part's words under its id, each offering a comment on the part and nothing else, since what's done to an item is done to it whole."""
    number = found.item.number or 0
    place = found.part.place
    offers = [Offer.of(shows.comment, OnItem(item=number, part=place))]
    return [
        Line(
            id=f"item-{number}",
            spans=[Span(text=inbox.writer(found.item), tone="strong")],
            aside=[
                Span(text=found.item.kind.removeprefix("inbox:"), tone="muted"),
                Span(text=f"@{number}", tone="muted"),
            ],
            offers=offers,
        ),
        Markdown(
            id=f"item-{number}-part-{place}",
            text=found.part.text(),
            anchors=[Anchor(line=0, cited=found.cited())],
            offers=offers,
        ),
    ]


def side_of(party: PartyRecord) -> Literal["dev", "project"]:
    """Return the side of the project `party` is on: an agent's, its session's room's, a session in no room the dev side's; a pile's, the dev side, where the operator keeps what they think."""
    if isinstance(party, AgentRecord) and party.room is not None:
        return Room(name=party.room).side()
    return "dev"


def parties(
    inbox: Inbox,
    shows: Shows,
    among: list[PartyRecord] | None = None,
    side: Literal["dev", "project"] | None = None,
) -> Blocks:
    """Return the list of parties: each at the top, an agent no other spawned or a pile under none, or each of `among` alone where it's given, of `side` alone where it's given, each opening on its buffer.

    Where no side is given, the project side's agents are set aside after the
    dev side's, in one fold of the `cleared` kind saying how many, closed, so
    the runs of a project's own dashboard never crowd the work on its code. An
    agent who reads ended, with nothing open for the operator or never run by
    lup, and a pile holding nothing (`empty`), are set aside at the end, in
    one fold of the same kind saying how many of each, closed, which something
    of theirs opening, or a comment starting an agent again, brings them back
    out of. A pile set aside there takes no line of its own, and the picker
    and a search still find it, as they do whatever a closed fold holds: so a
    pile the operator made and wrote nothing in yet is one key away.
    """
    top = inbox.top() if among is None else among
    shown = [each for each in top if side is None or side_of(each) == side]
    apart = [each for each in shown if side is None and side_of(each) == "project"]
    gone = [each for each in shown if each not in apart and aside(inbox, each, shows)]
    live = [
        party_fold(inbox, each, shows)
        for each in shown
        if each not in gone and each not in apart
    ]
    project = Fold(
        id="project-side",
        kind="cleared",
        summary=[Span(text=f"project side: {len(apart)}", tone="muted")],
        content=[party_fold(inbox, each, shows) for each in apart],
    )
    agents = sum(isinstance(each, AgentRecord) for each in gone)
    counts = [
        f"ended: {agents}" if agents else "",
        f"empty: {len(gone) - agents}" if len(gone) > agents else "",
    ]
    ended = Fold(
        id="ended",
        kind="cleared",
        summary=[Span(text=", ".join(each for each in counts if each), tone="muted")],
        content=[party_fold(inbox, each, shows) for each in gone],
    )
    return Blocks.of(*live, *([project] if apart else []), *([ended] if gone else []))


def aside(inbox: Inbox, party: PartyRecord, shows: Shows) -> bool:
    """Say whether `party`'s line is set aside at the end of the list of parties: an agent who reads ended, or a pile holding nothing (`empty`)."""
    match party:
        case AgentRecord():
            return inbox.state(party, shows.holding) == "ended"
        case PileRecord():
            return empty(inbox, party)
        case _:
            return False


def empty(inbox: Inbox, pile: PileRecord) -> bool:
    """Say whether `pile` holds nothing for the operator: every concern it holds cleared or declined, everything said to it cleared, and each party under it a pile as empty."""
    return (
        all(settled(inbox, each) for each in inbox.holding(pile))
        and all(inbox.is_cleared(each) for each in inbox.involving(pile))
        and all(
            isinstance(each, PileRecord) and empty(inbox, each)
            for each in inbox.beneath(pile)
        )
    )


def settled(inbox: Inbox, concern: Concern) -> bool:
    """Say whether `concern` is done with: cleared, or declined, with nothing newer in it since."""
    standing = inbox.standing(concern)
    return standing.cleared or standing.declined is not None


def laid_out(
    inbox: Inbox,
    key: str,
    concerns: list[Concern],
    parties: list[PartyRecord],
    items: list[Item],
    shows: Shows,
    among: PartyRecord | None = None,
) -> list[Block]:
    """Return `concerns`, `parties` and `items` as a buffer or a concern lays them out, in that order: but what's been cleared or declined set aside at the end, in a fold of the `cleared` kind saying how many, closed, of id `key`; something new in one brings it back out, since what has something newer than its clearing isn't cleared.

    So what the operator clears leaves where it was as soon as its view is read
    again, and stays one key away.
    """
    concern_blocks = {each.key: concern_fold(inbox, each, shows) for each in concerns}
    done = [each for each in concerns if settled(inbox, each)]
    # The operator's comment on an item laid out here goes in that item, after
    # its words, rather than standing apart: what it answers above it, the
    # agent's next words after it.
    replies = {
        each.key: [
            reply
            for reply in items
            if isinstance(reply, Comment) and reply.on == each.key
        ]
        for each in items
    }
    standing = [
        each for each in items if not (isinstance(each, Comment) and each.on in replies)
    ]
    gone = [each for each in standing if inbox.is_cleared(each)]
    live: list[Block] = [
        *(concern_blocks[each.key] for each in concerns if each not in done),
        *(party_fold(inbox, each, shows) for each in parties),
        *(
            block
            for item in standing
            if item not in gone
            for block in item_blocks(inbox, item, shows, replies[item.key], among=among)
        ),
    ]
    aside: list[Block] = [
        *(concern_blocks[each.key] for each in done),
        *(
            block
            for item in gone
            for block in item_blocks(inbox, item, shows, replies[item.key], among=among)
        ),
    ]
    if not aside:
        return live
    cleared = Fold(
        id=key,
        kind="cleared",
        summary=[Span(text=f"cleared: {len(done) + len(gone)}", tone="muted")],
        content=aside,
    )
    return [*live, cleared]


def buffer(inbox: Inbox, party: PartyRecord, shows: Shows) -> Blocks:
    """Return `party`'s buffer: the concerns it holds, the parties under it, then what it said or was told outside any concern; what's been cleared of them at the end, set aside."""
    return Blocks.of(
        *laid_out(
            inbox,
            f"party-{party.key}-cleared",
            inbox.holding(party),
            inbox.beneath(party),
            inbox.loose(party),
            shows,
            party,
        )
    )


def concern(inbox: Inbox, concern: Concern, shows: Shows) -> Blocks:
    """Return `concern` whole: its body, the concerns under it, then what's been said in it; what's been cleared of them at the end, set aside."""
    return Blocks.of(*held_in(inbox, concern, shows))


def held_in(inbox: Inbox, concern: Concern, shows: Shows) -> list[Block]:
    """Return what `concern` holds, as its view and its fold lay it out: its body, the concerns under it, then what's been said in it; what's been cleared of them at the end, set aside."""
    body = (
        [Markdown(id=f"concern-{concern.number}-body", text=concern.body, tone="muted")]
        if concern.body
        else []
    )
    return [
        *body,
        *laid_out(
            inbox,
            f"concern-{concern.number}-cleared",
            inbox.nested(concern),
            [],
            inbox.said_in(concern),
            shows,
            inbox.holder(concern),
        ),
    ]


def cited(inbox: Inbox, found: Node | ItemPart, shows: Shows) -> Blocks:
    """Return what's cited, as the views it shows in lay it out, offering what's done with it: an item's blocks, or a part of one alone, a concern's fold, a party's fold."""
    match found:
        case ItemPart():
            return Blocks.of(*part_blocks(inbox, found, shows))
        case Item():
            return Blocks.of(*item_blocks(inbox, found, shows))
        case Concern():
            return Blocks.of(concern_fold(inbox, found, shows))
        case PartyRecord():
            return Blocks.of(party_fold(inbox, found, shows))
        case _:
            message = f"{inbox.called(found)} is no item, concern nor party"
            raise InboxError(message, about=[inbox.called(found)])


def waiting(
    inbox: Inbox,
    shows: Shows,
    among: list[PartyRecord] | None = None,
    side: Literal["dev", "project"] | None = None,
) -> Blocks:
    """Return what waits on the operator, oldest first: each item they're to answer, then each concern its agent says is done; where `among` is given, only what one of them or a party under one wrote or holds; where `side` is, only what a party of that side wrote or holds."""
    keys = None if among is None else [each.key for each in inbox.with_beneath(among)]

    def kept(party: PartyRecord) -> bool:
        """Say whether what `party` wrote or holds is shown."""
        return (keys is None or party.key in keys) and (
            side is None or side_of(party) == side
        )

    waits = inbox.waits_on_operator()
    blocks: list[Block] = [
        block
        for each in waits
        if isinstance(each, Item) and kept(inbox.by(each))
        for block in item_blocks(inbox, each, shows)
    ]
    concerns = [
        concern_fold(inbox, each, shows)
        for each in waits
        if isinstance(each, Concern) and kept(inbox.holder(each))
    ]
    return Blocks.of(*blocks, *concerns)
