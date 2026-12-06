"""What transcripts shows, as the shell's blocks: the conversations kept, a conversation's steps, what a search found, and the second lup's items, threads and exchanges, read whole.

Each view is a method of the part holding the index; what it lays out is made
here, from what the index answered, the view a block opens handed in. A block
keeps an id naming what it shows (`hit-412`, `step-412`, `conversation-…`), so
it stays put from one answer to the next. Every view is a command too, which
prints these blocks as text: what an agent in a room reads.
"""

import itertools
import shlex
from datetime import datetime

from lup.core.doors.door import Method
from lup.core.shell.blocks import (
    Block,
    Blocks,
    Fold,
    Line,
    Markdown,
    Span,
    Viewing,
    When,
    counted,
)
from lup.core.shell.kinds import FoldKind
from lup.core.types import Model
from lup.transcripts.index import (
    Conversation,
    Exchanged,
    Hit,
    Listed,
    Searched,
    Showing,
    Shown,
    Stepping,
)
from lup.transcripts.items import Numbered, Stood, Thread, Threaded, Threading, Whole
from lup.transcripts.ledger import Item, Party

FOLDS = [
    FoldKind(
        name="hit",
        letter="h",
        called="hit",
        level=1,
        starts_open=True,
        colour="info",
    ),
    FoldKind(
        name="conversation",
        letter="v",
        called="conversation",
        level=1,
        colour="cyan",
        outlined=True,
    ),
    FoldKind(name="calls", letter="k", called="calls", level=3),
    FoldKind(
        name="ledger-item",
        letter="m",
        called="item of the second lup's",
        level=2,
        starts_open=True,
        colour="info",
        outlined=True,
    ),
]
"""The fold kinds transcripts' views name: a search's hit, open, a conversation
listed, read as it opens, a run of calls, closed, and an item of the second
lup's, open."""


class Opens(Model, arbitrary_types_allowed=True):
    """The views a block opens: a conversation's steps, and an item or a thread of the second lup's whole."""

    show: Method
    item: Method
    thread: Method


def heard(by: str | None) -> str:
    """Say who said a step's words, as a line heading them reads."""
    match by:
        case "operator":
            return "you"
        case "agent":
            return "the agent"
        case "lup":
            return "lup"
        case "conversation":
            return "another conversation"
        case _:
            return "the runtime"


def moment(at: str | None, after: str = "") -> list[Span]:
    """Return a moment the index keeps as a span of its own, set back, which the page says in the operator's own zone, then `after`; none where it keeps none."""
    if at is None:
        return []
    return [
        Span.at(
            When(at=datetime.fromisoformat(at), says="moment", after=after),
            tone="muted",
            apart=True,
        )
    ]


def first_line(text: str) -> str:
    """Return the first line of `text` that says something, marked where more follows."""
    lines = [each for each in text.splitlines() if each.strip()]
    if not lines:
        return ""
    return lines[0] if len(lines) == 1 else f"{lines[0]} …"


def where(conversation: Conversation | Hit) -> str:
    """Say where a conversation is: its runtime and session, its subagent's id where it's one, and the directory it ran in, or its repository."""
    subagent = f" subagent {conversation.subagent}" if conversation.subagent else ""
    ran = (
        f" in {conversation.directory}"
        if conversation.directory
        else f" of {conversation.repository}"
        if isinstance(conversation, Hit) and conversation.repository
        else ""
    )
    return f"{conversation.runtime or ''} {conversation.session or ''}{subagent}{ran}".strip()


def searched_blocks(searched: Searched, opens: Opens, *, whole: bool) -> Blocks:
    """Return a search's hits, the latest first, each its words whole under the start of what they answered, or all of it where `whole`; then how many more it found."""
    hits: list[Block] = [hit_fold(each, opens, whole=whole) for each in searched.hits]
    if not hits:
        hits = [Line(id="nothing", spans=[Span(text="Nothing found.", tone="muted")])]
    more = (
        [
            Line(
                id="more",
                spans=[
                    Span(
                        text=f"{searched.more} more found: a larger `--limit` lists them, "
                        "or narrow the search (`--under`, `--since`, `--until`).",
                        tone="muted",
                    )
                ],
            )
        ]
        if searched.more
        else []
    )
    return Blocks.of(*hits, *more)


def hit_fold(hit: Hit, opens: Opens, *, whole: bool) -> Fold:
    """Return a hit as a fold: when and where, what it answered, its words, and, for a record's step, the view showing the conversation around it."""
    name = hit.step if hit.step is not None else f"{hit.source}-{hit.number}"
    title = hit.title or "untitled"
    item = f"@{hit.number} " if hit.number is not None else ""
    answering = f"on @{hit.on}: " if hit.on is not None else "answering: "
    answered = (
        [
            Line(id=f"hit-{name}-answered", spans=[Span(text=answering, tone="muted")]),
            Markdown(
                id=f"hit-{name}-answered-text",
                text=hit.answered if whole else first_line(hit.answered),
                tone="muted",
            ),
        ]
        if hit.answered
        else (
            [
                Line(
                    id=f"hit-{name}-on",
                    spans=[Span(text=f"on @{hit.on}", tone="muted")],
                )
            ]
            if hit.on is not None
            else []
        )
    )
    said = (
        heard(hit.by)
        if hit.kind == "said" or hit.source != "record"
        else hit.tool or hit.kind
    )
    kind = f" ({hit.kind})" if hit.source != "record" else ""
    around = (
        [
            Line(
                id=f"hit-{name}-around",
                spans=[
                    Span(text="around it: ", tone="muted"),
                    Span(
                        text=f"step {hit.step}",
                        refers=Viewing.of(
                            opens.show,
                            Showing(
                                session=hit.session, subagent=hit.subagent, at=hit.step
                            ),
                        ),
                    ),
                ],
            )
        ]
        if hit.step is not None and hit.session is not None
        else []
    )
    return Fold(
        id=f"hit-{name}",
        kind="hit",
        summary=[
            Span(text=f"{item}{title}", tone="strong"),
            *moment(hit.at),
            Span(
                text=f"{where(hit)}, from {hit.whose or hit.source}",
                tone="muted",
                apart=True,
            ),
        ],
        content=[
            *answered,
            Line(
                id=f"hit-{name}-by", spans=[Span(text=f"{said}{kind}:", tone="muted")]
            ),
            Markdown(
                id=f"hit-{name}-text",
                text=hit.text,
                tone="operator" if hit.by == "operator" else "plain",
            ),
            *around,
        ],
    )


def showing_command(session: str, subagent: str | None, step: int) -> str:
    """Return the command showing a conversation around a step, as an agent types it."""
    words = ["lup", "transcripts", "show", session, "--at", str(step)]
    return shlex.join([*words, *(["--subagent", subagent] if subagent else [])])


def listed_blocks(listed: Listed, opens: Opens) -> Blocks:
    """Return the conversations listed, the latest first, each a fold showing its steps as it opens; then how many more there are."""
    folds: list[Block] = [
        conversation_fold(each, opens) for each in listed.conversations
    ]
    if not folds:
        folds = [
            Line(id="nothing", spans=[Span(text="No conversation kept.", tone="muted")])
        ]
    more = (
        [
            Line(
                id="more",
                spans=[
                    Span(
                        text=f"{listed.more} more: a larger `--limit` lists them.",
                        tone="muted",
                    )
                ],
            )
        ]
        if listed.more
        else []
    )
    return Blocks.of(*folds, *more)


def conversation_fold(conversation: Conversation, opens: Opens) -> Fold:
    """Return a conversation as a fold: its name, when it last moved, where it ran, how many times the operator spoke in it; its steps read as it opens."""
    spoke = (
        f"{conversation.spoken} from you" if conversation.spoken else "nothing from you"
    )
    return Fold(
        id=f"conversation-{conversation.runtime}-{conversation.session}-{conversation.subagent or ''}",
        kind="conversation",
        summary=[
            Span(text=conversation.title or "untitled", tone="strong"),
            *moment(conversation.last),
            Span(
                text=f"{where(conversation)}, {spoke}, kept from {conversation.whose}",
                apart=True,
                tone="muted",
            ),
        ],
        content=Viewing.of(
            opens.show,
            Showing(session=conversation.session, subagent=conversation.subagent),
        ),
    )


def shown_blocks(shown: Shown, showing: Showing) -> Blocks:
    """Return a conversation's steps as `showing` asked: its words each under who said them, each run of calls a fold of its own, or the operator's words each under what they answered."""
    if showing.at is None and not showing.whole:
        return Blocks.of(
            *(block for each in shown.steps for block in answered_blocks(each))
        )
    before = (
        [
            Line(
                id="before",
                spans=[
                    Span(text=f"{counted(shown.before, 'step')} before", tone="muted")
                ],
            )
        ]
        if shown.before
        else []
    )
    after = (
        [
            Line(
                id="after",
                spans=[
                    Span(text=f"{counted(shown.after, 'step')} after", tone="muted")
                ],
            )
        ]
        if shown.after
        else []
    )
    return Blocks.of(
        *before,
        *(block for run in runs(shown.steps) for block in run_blocks(run)),
        *after,
    )


def named_step(step: Stepping) -> str:
    """Return a step's id among blocks: its place in the record, or the item it is."""
    return (
        f"step-{step.step}"
        if step.step is not None
        else f"item-{step.number}-{step.at}"
    )


def answered_blocks(step: Stepping, named: str | None = None) -> list[Block]:
    """Return the operator's words under what they answered: the agent's last words before them, or the passage of the item they're on; their blocks named `named` where it's given, as where one item holds several of their words, else by the step (`named_step`)."""
    name = named or named_step(step)
    answering = f"on @{step.on}:" if step.on is not None else "the agent:"
    answered = (
        [
            Line(id=f"{name}-answered", spans=[Span(text=answering, tone="muted")]),
            Markdown(id=f"{name}-answered-text", text=step.answered, tone="muted"),
        ]
        if step.answered
        else [
            Line(
                id=f"{name}-first", spans=[Span(text="(nothing before)", tone="muted")]
            )
        ]
    )
    through = f" ({step.item} @{step.number})" if step.number is not None else ""
    return [
        *answered,
        Line(
            id=f"{name}-by",
            spans=[Span(text=f"you{through}", tone="muted"), *moment(step.at, ":")],
        ),
        Markdown(id=name, text=step.text, tone="operator"),
    ]


def runs(steps: list[Stepping]) -> list[list[Stepping]]:
    """Return `steps` in runs: each step said alone, each run of calls and results together."""
    return [
        run
        for calls, grouped in itertools.groupby(
            steps, key=lambda each: each.kind != "said"
        )
        for run in ([list(grouped)] if calls else [[each] for each in grouped])
    ]


def run_blocks(run: list[Stepping]) -> list[Block]:
    """Return a run of steps: words under who said them, or calls as one fold naming each tool, a line each under it."""
    first = run[0]
    if first.kind == "said":
        name = named_step(first)
        through = f" ({first.item} @{first.number})" if first.number is not None else ""
        return [
            Line(
                id=f"{name}-by",
                spans=[
                    Span(text=f"{heard(first.by)}{through}", tone="muted"),
                    *moment(first.at, ":"),
                ],
            ),
            Markdown(
                id=name,
                text=first.text,
                tone="operator" if first.by == "operator" else "plain",
            ),
        ]
    tools = [each.tool for each in run if each.tool]
    counted = {tool: tools.count(tool) for tool in tools}
    named = ", ".join(
        tool if count == 1 else f"{tool} x{count}" for tool, count in counted.items()
    )
    return [
        Fold(
            id=f"calls-{named_step(first)}",
            kind="calls",
            summary=[Span(text=f"· called {named or 'nothing named'}", tone="muted")],
            content=[
                Line(
                    id=named_step(each),
                    spans=[
                        Span(text=f"{each.tool or 'returned'}: ", tone="muted"),
                        Span(text=first_line(each.text)),
                    ],
                )
                for each in run
            ],
        )
    ]


def ledger_item_blocks(
    whole: Whole, said: list[Stepping], titles: dict[str, str], opens: Opens
) -> Blocks:
    """Return an item of the second lup's whole: who sent it to whom, when, the thread it's in and where it stands, its words, then the operator's words on it, each under the passage they quote."""
    return Blocks.of(item_fold(whole, said, titles, opens))


def ledger_thread_blocks(
    threaded: Threaded,
    said: dict[int, list[Stepping]],
    titles: dict[str, str],
    opens: Opens,
) -> Blocks:
    """Return a thread of the second lup's whole: its title, who holds it, the thread it's under and where it stands, its body, the threads under it, then its items, each whole, the operator's words on each under it."""
    thread = threaded.thread
    holder = f", held by {party_named(thread.holder, titles)}" if thread.holder else ""
    stood = threaded.stood
    standing = (
        [Span(text="open")]
        if stood is None or stood.standing == "reopened"
        else stood_said(stood, titles)
    )
    heading = Line(
        id=f"thread-{thread.number}",
        spans=[
            Span(text=f"@{thread.name or thread.number}", tone="strong"),
            Span(text=f" (@{thread.number}) {thread.title}{holder}: "),
            *standing,
        ],
    )
    parent = (
        [
            Line(
                id=f"thread-{thread.number}-parent",
                spans=[
                    Span(text="under ", tone="muted"),
                    thread_span(threaded.parent, opens),
                ],
            )
        ]
        if threaded.parent is not None
        else []
    )
    body = (
        [
            Line(
                id=f"thread-{thread.number}-body-by",
                spans=[
                    Span(
                        text=f"its body, by {party_named(threaded.body.by, titles)}",
                        tone="muted",
                    ),
                    *moment(threaded.body.at.isoformat(), ":"),
                ],
            ),
            Markdown(id=f"thread-{thread.number}-body", text=threaded.body.text),
        ]
        if threaded.body is not None
        else []
    )
    under = (
        [
            Line(
                id=f"thread-{thread.number}-under",
                spans=[Span(text="under it:", tone="muted")],
            ),
            *(
                Line(
                    id=f"thread-{each.number}-listed",
                    spans=[
                        Span(text="- "),
                        thread_span(each, opens),
                        Span(text=f" {each.title}", tone="muted"),
                    ],
                )
                for each in threaded.under
            ),
        ]
        if threaded.under
        else []
    )
    earlier = (
        [
            Line(
                id=f"thread-{thread.number}-earlier",
                spans=[
                    Span(
                        text=f"{threaded.earlier} earlier items in it: a larger "
                        "`--limit` reads them.",
                        tone="muted",
                    )
                ],
            )
        ]
        if threaded.earlier
        else []
    )
    items = [
        item_fold(each, said.get(each.item.number, []), titles, opens, within=thread)
        for each in threaded.items
    ]
    nothing = (
        []
        if items
        else [Line(id="nothing", spans=[Span(text="No item in it.", tone="muted")])]
    )
    return Blocks.of(heading, *parent, *body, *under, *earlier, *items, *nothing)


def exchange_blocks(exchanged: Exchanged) -> Blocks:
    """Return a conversation's exchange through the second lup, oldest first: who it is, then each item they sent and each word the operator told them, whole, the operator's under the passage they're on."""
    subagent = f" subagent {exchanged.subagent}" if exchanged.subagent else ""
    named = f"`{exchanged.title}` " if exchanged.title else ""
    heading = Line(
        id="exchange",
        spans=[
            Span(
                text=f"The exchange of {named}({exchanged.runtime or ''} session "
                f"{exchanged.session}{subagent}) through the second lup, oldest first.",
                tone="strong",
            )
        ],
    )
    earlier = (
        [
            Line(
                id="earlier",
                spans=[
                    Span(
                        text=f"{exchanged.earlier} earlier: a larger `--limit` reads "
                        "them, or `--since` and `--until` narrow it.",
                        tone="muted",
                    )
                ],
            )
        ]
        if exchanged.earlier
        else []
    )
    said = [
        block
        for place, each in enumerate(exchanged.said)
        for block in words_blocks(each, f"said-{place}")
    ]
    nothing = (
        []
        if said
        else [Line(id="nothing", spans=[Span(text="Nothing said.", tone="muted")])]
    )
    return Blocks.of(heading, *earlier, *said, *nothing)


def item_fold(
    whole: Whole,
    said: list[Stepping],
    titles: dict[str, str],
    opens: Opens,
    *,
    within: Thread | None = None,
) -> Fold:
    """Return an item of the second lup's as a fold: who sent it to whom and when as its summary; the thread it's in, but where it's read `within` that thread, where it stands, its words, and the operator's words on it under it."""
    item = whole.item
    name = f"ledger-{item.number}"
    to = f" to {party_named(item.recipient, titles)}" if item.recipient else ""
    part = f" (its part {whole.part})" if whole.part is not None else ""
    thread = (
        [
            Line(
                id=f"{name}-thread",
                spans=[
                    Span(text="in ", tone="muted"),
                    thread_span(whole.thread, opens),
                ],
            )
        ]
        if whole.thread is not None
        and (within is None or whole.thread.number != within.number)
        else []
    )
    stood = [
        Line(
            id=f"{name}-stood-{place}",
            spans=stood_spans(each, titles, opens),
        )
        for place, each in enumerate(whole.stood)
    ]
    on = [
        block
        for place, each in enumerate(said)
        for block in words_blocks(each, f"{name}-said-{place}")
    ]
    return Fold(
        id=name,
        kind="ledger-item",
        summary=[
            Span(text=f"@{item.number}{part}", tone="strong"),
            Span(
                text=f"{called(item)} from {party_named(item.by, titles)}{to}",
                tone="muted",
                apart=True,
            ),
            *moment(item.made.isoformat()),
        ],
        content=[
            *thread,
            *stood,
            Markdown(
                id=f"{name}-text",
                text=worded(item, titles),
                tone="operator" if item.by.party == "operator" else "plain",
            ),
            *(
                [
                    Line(
                        id=f"{name}-said-on",
                        spans=[Span(text="your words on it:", tone="muted")],
                    ),
                    *on,
                ]
                if on
                else []
            ),
        ],
    )


def words_blocks(step: Stepping, name: str) -> list[Block]:
    """Return words said through the second lup, their blocks named `name`: the operator's under the passage they're on, where they're on one; anyone's else under who said them."""
    if step.by == "operator" and (step.answered or step.on is not None):
        return answered_blocks(step, name)
    through = f" ({step.item} @{step.number})" if step.number is not None else ""
    return [
        Line(
            id=f"{name}-by",
            spans=[
                Span(text=f"{heard(step.by)}{through}", tone="muted"),
                *moment(step.at, ":"),
            ],
        ),
        Markdown(
            id=name,
            text=step.text,
            tone="operator" if step.by == "operator" else "plain",
        ),
    ]


def thread_span(thread: Thread, opens: Opens) -> Span:
    """Return a span naming a thread of the second lup's, which opens it whole."""
    return Span(
        text=f"@{thread.name or thread.number}",
        refers=Viewing.of(
            opens.thread, Threading(thread=thread.name or str(thread.number))
        ),
    )


def item_span(number: int, opens: Opens) -> Span:
    """Return a span naming an item of the second lup's, which opens it whole."""
    return Span(
        text=f"@{number}", refers=Viewing.of(opens.item, Numbered(number=number))
    )


def stood_spans(stood: Stood, titles: dict[str, str], opens: Opens) -> list[Span]:
    """Return where an item stood from a moment, the item it points at opening it."""
    pointed = (
        [Span(text=" by ", tone="muted"), item_span(stood.item, opens)]
        if stood.item is not None
        else []
    )
    words = [Span(text=f": {stood.words}", tone="muted")] if stood.words else []
    return [*stood_said(stood, titles), *pointed, *words]


def stood_said(stood: Stood, titles: dict[str, str]) -> list[Span]:
    """Say where an item or a thread stood from a moment, and by whom, set back, the moment a span of its own."""
    by = f" by {party_named(stood.by, titles)}" if stood.by is not None else ""
    match stood.standing:
        case "decided" if stood.approved is not None:
            said = f"{'approved' if stood.approved else 'refused'}{by}"
        case "answered" | "superseded":
            said = stood.standing
        case other:
            said = f"{other}{by}"
    return [Span(text=said, tone="muted"), *moment(stood.at.isoformat())]


def called(item: Item) -> str:
    """Say what an item of the second lup's is: its reason, a message's kind, a turn's end."""
    reason = item.reason
    match reason.reason:
        case "message" if reason.ending:
            return "a turn's end"
        case "message":
            return f"a {reason.kind or 'message'}"
        case "flagged":
            return "a flagged write"
        case "held":
            return "a held change"
        case "ended":
            return "an end"
        case "how it felt":
            return "how it felt"
        case "answer" | "approval":
            return f"an {reason.reason}"
        case other:
            return f"a {other}"


def worded(item: Item, titles: dict[str, str]) -> str:
    """Return an item of the second lup's words whole, as Markdown: a question's decisions each with its lean, a review's comments each under the passage it quotes, an answer's rulings, the judge's findings."""
    reason = item.reason
    match reason.reason:
        case "question":
            decided = [
                f"{number}. {each.text}\n   Its lean: {each.lean}"
                for number, each in enumerate(reason.decisions, start=1)
            ]
            return "\n\n".join([reason.text, *decided]) if decided else reason.text
        case "review":
            comments = [
                f"On @{each.item}"
                + (
                    ", quoting:\n" + quoted(each.quote.text)
                    if each.quote and each.quote.text
                    else ":"
                )
                + f"\n\n{each.text}"
                for each in reason.comments
            ]
            letters = [
                f"To {party_named(each.to, titles)}:\n\n{each.text}"
                for each in [*reason.letters, *reason.remarks]
            ]
            return "\n\n".join([*comments, *letters])
        case "answer":
            ruled = [
                " ".join(
                    each
                    for each in [
                        f"{ruling.decision}.",
                        ruling.verdict or "",
                        ruling.comment,
                    ]
                    if each
                )
                for ruling in reason.rulings
            ]
            return "\n".join([*ruled, *([reason.comment] if reason.comment else [])])
        case "friction":
            return "\n\n".join(
                each for each in [reason.title or "", reason.text] if each
            )
        case "stop":
            return reason.why or ""
        case "ended":
            return "\n\n".join(
                each
                for each in [f"{reason.name or 'a subagent'} ended.", reason.said]
                if each
            )
        case _:
            return "\n\n".join(each for each in [reason.text, reason.summary] if each)


def quoted(text: str) -> str:
    """Return `text` as a Markdown quote, each of its lines quoted."""
    return "\n".join(f"> {line}" for line in text.splitlines())


def party_named(party: Party | None, titles: dict[str, str]) -> str:
    """Name a party of the second lup's: you, lup, or a conversation by its name where the index knows it, else its runtime and its session's id, its subagent's id after."""
    if party is None:
        return "nobody"
    match party.party:
        case "operator":
            return "you"
        case "conversation":
            session = party.session or ""
            named = titles.get(session) or f"{party.runtime or ''} {session}".strip()
            return f"`{named}`" + (f"/{party.agent}" if party.agent else "")
        case other:
            return other
