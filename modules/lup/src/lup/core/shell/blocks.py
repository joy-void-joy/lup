"""The blocks a module's views are laid out from, and what a view answers: `Blocks`.

A module's Python lays out each of its views from these, and the dashboard's page
only draws them: so a module needs no TypeScript for what it shows, every view is
drawn, folded and commented on the same way, and a view's text form, which its
command prints and agents read, comes from the same blocks (`Blocks.text`), so an
agent reads what the operator saw (`README.md` here, *Blocks*).

They hold nothing of any module: a span that names something another view
shows refers to that view (`Viewing`), a mark on a file's lines is of a kind its
module declares (`MarkKind`), and who a comment on a block reaches is a party
(`Shown.reaches`).
"""

import hashlib
import io
from collections import Counter
from datetime import datetime
from difflib import SequenceMatcher
from typing import TYPE_CHECKING, Annotated, ClassVar, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    JsonValue,
    SerializeAsAny,
    model_validator,
)

from lup.core.doors.command import CommandDoor
from lup.core.doors.door import Annotation, is_model
from lup.core.doors.parties import Party
from lup.core.errors import LupError
from lup.core.types import Model

if TYPE_CHECKING:
    from collections.abc import Iterator

    from lup.core.doors.door import Method

lazy from lup.core.command_line.filled import marked
lazy from lup.core.shell.draft import Commenting
lazy from lup.core.shell.view import ViewDoor


class BlockError(LupError):
    """A block can't say what it was asked to: it offers what isn't a command the dashboard offers, or reads what isn't a view, or not with what it takes."""


class When(Model):
    """A moment a span says as its reader would, said again as time passes: the time since it (`waiting 19m`, `5m ago`), or the moment itself (`Dec 1, 09:00`).

    It says the time between what goes before it and what goes after it, joined
    as they are, so Python and the page say it alike with nothing to fill in.
    The page says it in the operator's own time zone and language, so no module
    formats a time itself; the text form, in the machine's.
    """

    at: datetime
    says: Literal["since", "moment"] = "since"
    """What it says of the moment: the time since it, or the moment itself."""
    before: str = ""
    """What it says before the time: `waiting `."""
    after: str = ""
    """What it says after the time: ` ago`."""
    first: str | None = None
    """What it says instead for the first minute since it, where that's other:
    `just in`."""

    def saying(self, now: datetime) -> str:
        """Return what it says at `now`, as the page says it then (`page/src/shell/when.ts`), in the machine's time zone: what it says for its first minute where it says other, else the time since its moment, or the moment, between what goes before and after it.

        >>> from datetime import UTC, timedelta
        >>> at = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
        >>> When(at=at, before="waiting ").saying(at + timedelta(minutes=19))
        'waiting 19m'
        >>> When(at=at, says="moment").saying(at) == f"{at.astimezone():%b} 1, {at.astimezone():%H:%M}"
        True
        """
        seconds = (now - self.at).total_seconds()
        if self.first is not None and seconds < 60:
            return self.first
        if self.says == "moment":
            local = self.at.astimezone()
            return f"{self.before}{local:%b} {local.day}, {local:%H:%M}{self.after}"
        return f"{self.before}{passed(seconds)}{self.after}"


def passed(seconds: float) -> str:
    """Say how long `seconds` is, as the page says a time since a moment: `3s`, `5m`, `2h`, `4d`.

    >>> [passed(each) for each in [3, 300, 7200, 345600]]
    ['3s', '5m', '2h', '4d']
    """
    whole = max(0, int(seconds))
    if whole < 60:
        return f"{whole}s"
    if whole < 3600:
        return f"{whole // 60}m"
    if whole < 86400:
        return f"{whole // 3600}h"
    return f"{whole // 86400}d"


class Gauge(Model):
    """How full what a span measures is: how much of it is used, of how much there is, as a context's tokens of its window."""

    used: int
    of: int | None = None
    """How much there is; none where it isn't known."""


class Viewing(Model):
    """A view, and what it's given: what a span refers to, and what a fold reads as it opens.

    The shell knows nothing of what a view shows: following a span that names
    a concern, an agent or a file opens the view that shows it.
    """

    module: str | None = None
    """The module serving the view, by its name; none for the module whose view
    names it."""
    view: str
    """The view's name: its method's."""
    given: dict[str, JsonValue] = {}
    """What the view takes, as JSON."""
    filled: list[str] = []
    """The fields of what the view takes that `given` leaves out, each typed
    `lup.Repository`, which the dashboard gives the repository of the project
    it shows the view for, as the command line fills one from where it's
    typed: a pane's view a module declares once for every project (`shown`)."""

    @classmethod
    def shown(cls, view: Method, *, module: str | None = None) -> Viewing:
        """Return `view`, a view read through its class, given nothing but the repository of the project whose dashboard shows it, in each field typed `lup.Repository`: what a pane a module declares for every project shows.

        Raise `BlockError` where `view` isn't a view, or takes a field with no
        default that isn't a repository, which nothing would give it there.
        """
        if not isinstance(view.door, ViewDoor):
            message = f"a block reads `{view.taken.name}`, which isn't a view"
            raise BlockError(message, about=[view.taken.qualified])
        taken = view.taken.given().annotation
        filled = marked(taken, "repository") if is_model(taken) else []
        unfilled = [
            name
            for name, field in (taken.model_fields if is_model(taken) else {}).items()
            if field.is_required() and name not in filled
        ]
        if unfilled:
            message = (
                f"a pane shows `{view.taken.name}` given only the repository it's "
                f"shown for, and it takes {', '.join(f'`{each}`' for each in unfilled)}"
            )
            raise BlockError(message, about=[view.taken.qualified])
        return cls(module=module, view=view.taken.name, filled=filled)

    def where(self, repository: str | None) -> Viewing:
        """Return it given `repository`, the project's whose dashboard shows it, in each field it leaves to be filled there (`filled`); as it is where there's none.

        >>> Viewing(view="trial", filled=["repository"]).where("harmon").given
        {'repository': 'harmon'}
        """
        if repository is None or not self.filled:
            return self
        return self.model_copy(
            update={
                "given": {
                    **dict.fromkeys(self.filled, repository),
                    **self.given,
                }
            }
        )

    @classmethod
    def of(
        cls, view: Method, given: BaseModel, *, module: str | None = None
    ) -> Viewing:
        """Return `view`, a view read through its class, given `given`; of the module named `module`, where it's another's than the view naming it.

        Raise `BlockError` where `view` isn't a view, or doesn't take `given`'s type.
        """
        if not isinstance(view.door, ViewDoor):
            message = f"a block reads `{view.taken.name}`, which isn't a view"
            raise BlockError(message, about=[view.taken.qualified])
        taken = view.taken.given().annotation
        if not (is_model(taken) and isinstance(given, taken)):
            message = (
                f"a block reads `{view.taken.name}` with a `{type(given).__name__}`, "
                "which it doesn't take"
            )
            raise BlockError(message, about=[view.taken.qualified])
        return cls(
            module=module, view=view.taken.name, given=given.model_dump(mode="json")
        )

    def said(self) -> str:
        """Say the view and what it's given, as a fold read as it opens says them, so a reader knows which view's command shows it.

        >>> Viewing(module="piles", view="concern", given={"number": 12}).said()
        'piles concern number=12'
        """
        given = " ".join(
            f"{key}={value}" for key, value in self.given.items() if value is not None
        )
        return " ".join(part for part in [self.module, self.view, given] if part)


class Span(Model):
    """A run of a line's text, in a tone, and what it says beyond its text, where it does: a time, a measure, or a view it refers to."""

    text: str
    tone: str = "plain"
    """One of the shell's tones (`SHELL_TONES`), or one its module declares."""
    when: When | None = None
    """The moment it says: its text is what it said as the view was answered
    (`When.saying`), and the page says it again as the time passes, in the
    operator's own zone, so nothing is answered again for a clock."""
    gauge: Gauge | None = None
    """What it measures, as a context's tokens of its window: its text says
    it, and the page may draw it."""
    refers: Viewing | None = None
    """The view its text names, which following it opens: a concern, an agent,
    a file."""
    apart: bool = False
    """Whether it's a part of its own, set apart from what its line says before
    it by the shell's one separator (`SEPARATOR`), rather than by spaces or
    marks in its text, so every module's lines read alike."""

    @classmethod
    def at(
        cls,
        when: When,
        now: datetime | None = None,
        tone: str = "plain",
        *,
        apart: bool = False,
    ) -> Span:
        """Return a span saying `when`, its text what it says at `now`, in `tone`: the time it's said at, which a moment needs only for its first minute.

        >>> from datetime import UTC
        >>> at = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
        >>> Span.at(When(at=at, after=" ago"), at).text
        '0s ago'
        """
        return cls(
            text=when.saying(when.at if now is None else now),
            tone=tone,
            when=when,
            apart=apart,
        )


SEPARATOR = " · "
"""What sets a part of its own (`Span.apart`) apart from what its line says
before it, set back: in the text form and on the page alike."""


def parted(spans: list[Span]) -> list[Span]:
    """Return `spans` with the separator, set back, before each that's a part of its own, says something and follows one saying something; each such span unmarked, so it's set apart once however often it's read.

    >>> [each.text for each in parted([Span(text="a"), Span(text="b", apart=True)])]
    ['a', ' · ', 'b']
    >>> [each.text for each in parted([Span(text=""), Span(text="b", apart=True)])]
    ['', 'b']
    >>> [each.text for each in parted([Span(text="a"), Span(text="", apart=True)])]
    ['a', '']
    """

    def each_with_its_separator() -> Iterator[Span]:
        said = False
        for each in spans:
            says = each.text != "" or each.when is not None
            if each.apart and said and says:
                yield Span(text=SEPARATOR, tone="muted")
            said = said or says
            yield each.model_copy(update={"apart": False}) if each.apart else each

    return list(each_with_its_separator())


type Parts = Annotated[list[Span], AfterValidator(parted)]
"""A line's spans, each part of its own set apart from what comes before it."""


def counted(count: int, one: str, many: str | None = None) -> str:
    """Say how many of a thing there are, as every view says a count: `1 step`, `3 steps`; `many` where its plural isn't `one` and an s.

    >>> counted(1, "step"), counted(3, "step"), counted(2, "reply", "replies")
    ('1 step', '3 steps', '2 replies')
    """
    return f"{count} {one if count == 1 else many or f'{one}s'}"


class Offer(Model):
    """What a block offers the operator to do with what it shows: one of its module's commands, what it's given, and the verb whose key reaches it.

    A verb's key, Space and its letter, does what the innermost block under the
    cursor offering that verb offers, so one key marks a file reviewed or clears
    a concern, as the block it's on says.
    """

    command: str
    """The command, by its method's name."""
    module: str | None = None
    """The module serving it, by its name; none for the module whose view
    offers it."""
    given: dict[str, JsonValue] = {}
    """What the command is given, as JSON."""
    verb: str
    """The verb whose key reaches it: the command's own."""
    says: str
    """What it does, as the line of keys says it after its key: `clear it`."""
    draws: str | None = None
    """What the first characters of its block's line read while it's marked,
    in place of what they read: a box ticked (`[x]`) rather than a line struck
    through; none draws the mark as its verb's."""
    replied: bool = False
    """Whether a comment written on its block marks it too, where the block
    holds no mark yet: as a reply clears the item it answers. The mark shows in
    the review as any does, to untick, and goes with the comment where the
    comment is taken out."""

    @classmethod
    def of(
        cls,
        command: Method,
        given: BaseModel,
        *,
        says: str | None = None,
        draws: str | None = None,
        module: str | None = None,
        replied: bool = False,
    ) -> Offer:
        """Return the offer of `command`, a command read through its class, given `given`: its verb and what it does are the command's own, what the block offering it says closer to what it's on (`says`), and what its line reads marked (`draws`); of the module named `module`, where it's another's than the view offering it.

        A command taking `Commented[G]`, as one offered under the `tell` verb
        does, is given a `G`, the comment written with it as it's sent. Raise
        `BlockError` where `command` isn't a command with a verb, or doesn't take
        `given`'s type.
        """
        match command.door:
            case CommandDoor(verb=str() as verb, says=str() as said):
                pass
            case _:
                message = (
                    f"a block offers `{command.taken.name}`, which isn't a command "
                    "the dashboard offers: one given the `verb` whose key reaches it"
                )
                raise BlockError(message, about=[command.taken.qualified])
        one = commented_on(command.taken.one())
        if not (is_model(one) and isinstance(given, one)):
            message = (
                f"a block offers `{command.taken.name}` with a "
                f"`{type(given).__name__}`, which it doesn't take"
            )
            raise BlockError(message, about=[command.taken.qualified])
        return cls(
            command=command.taken.name,
            module=module,
            given=given.model_dump(mode="json"),
            verb=verb,
            says=said if says is None else says,
            draws=draws,
            replied=replied,
        )


def commented_on(taken: Annotation) -> Annotation:
    """Return what a command taking `taken` is offered with: `G` for `Commented[G]`, as a comment command takes, else `taken` itself.

    >>> from lup.core.types import Model
    >>> class OnItem(Model):
    ...     item: int
    >>> from lup.core.shell.draft import Commented
    >>> commented_on(Commented[OnItem]) is OnItem, commented_on(OnItem) is OnItem
    (True, True)
    """
    match taken:
        case type() if issubclass(taken, Commenting):
            given: type[BaseModel] = taken.__pydantic_generic_metadata__["args"][0]
            return given
        case _:
            return taken


type Standing = Literal["new", "waiting", "done", "held"]
"""How a block stands for the operator, the same for every module: new to them,
waiting on them, done, or held back from a send."""


class Run(Model):
    """A run of a block's text form, and what draws it: a span's tone, how its block stands, or its fold's kind, each in its colour where the text form is drawn in colour, as the command line's is in a terminal; none of them for text the shell adds plain."""

    text: str
    tone: str | None = None
    """The tone of the span it says: one of the shell's, or one its module
    declares."""
    standing: Standing | None = None
    """How its block stands, where it says that."""
    kind: str | None = None
    """The fold kind whose marker it is, where it's a fold's or a file's."""


def joined(runs: list[Run]) -> str:
    """Say a line of runs as plain text.

    >>> joined([Run(text="a"), Run(text="b", tone="strong")])
    'ab'
    """
    return "".join(each.text for each in runs)


def spoken(spans: list[Span]) -> list[Run]:
    """Return `spans` as runs, each in its span's tone."""
    return [Run(text=each.text, tone=each.tone) for each in spans]


class Referred(Model):
    """Something a block's text cites, or where the block lives: how its text says it, the view showing it, and its block's id there, by which the page finds it where the document shows it (`gd`)."""

    said: str = ""
    """How the block's text cites it, `@12`; empty for where the block lives."""
    viewing: Viewing
    """The view showing it, which the page opens in its window where the
    document doesn't show the block."""
    block: str | None = None
    """Its block's id in that view, which the page goes to where the document
    shows it; none for the view whole."""


class Shown(Model):
    """What every block has: the id its module keeps from one answer to the next, the version of what it shows, what it offers, and who a comment on it reaches.

    The page keeps a fold open, the cursor and a comment where they were by the
    block's id, so a module chooses one that stays put as its view changes, as
    a step's number or a call's id.
    """

    id: str
    version: str | None = None
    """The version of what it shows, which a comment written on it records, so
    its party is told what changed since: a file's as git names its content.
    Where a module gives none, the core works one out from what the block shows
    itself as it answers (`Blocks.versioned`), so a comment or a mark on it can
    always tell it changed."""
    offers: list[Offer] = []
    """What it offers the operator to do with what it shows, each under its
    verb's key: one under each verb at most, so a key does one thing on it."""
    reaches: SerializeAsAny[Party] | None = None
    """The party a comment on it reaches; none for whoever the block it's in
    says, and none at all where nothing does, so it takes no comment."""
    sighted: Offer | None = None
    """What being seen does: a command the page runs once the block has been on
    the operator's screen long enough, as marking an item read; none where
    being seen does nothing."""
    standing: Standing | None = None
    """How it stands for the operator: new to them, waiting on them, done, or
    held back from a send; none where there's nothing to say. Drawn alike
    wherever it shows, a glyph in its own colour, and said in its text form."""
    aside: list[Span] = []
    """What's said of it apart from its line, which the page's header says
    while the cursor is in it: what names it and what it is, as a concern's
    @name or an item's number and kind, so its line says what it says alone.
    Its text form says it after its line."""
    home: Referred | None = None
    """Where it lives, one level up, which `gd` goes to with nothing cited
    under the cursor: an item's concern, a concern's holder; none where it
    lives nowhere else."""
    beside: Viewing | None = None
    """The view shown beside it while the cursor is in it, in a pane of a
    layout following the one it's in (`lup.core.shell.layouts.Following`): a
    run's paper beside the run; none where it shows nothing beside it, and the
    pane goes on showing what the block holding it does."""
    shows: ClassVar[dict[str, bool]] = {}
    """The fields saying what the block shows itself, apart from what's under
    it, each marked to include, which the version the core works out is a
    digest of."""

    @model_validator(mode="after")
    def keyed_once(self) -> Self:
        """Refuse two offers under one verb: Space and the verb's key does one thing on a block, never a choice the page would make."""
        counted = Counter(each.verb for each in self.offers)
        twice = sorted(verb for verb, offers in counted.items() if offers > 1)
        if twice:
            said = ", ".join(f"`{each}`" for each in twice)
            message = (
                f"block `{self.id}` offers more than one action under {said}: a "
                "verb's key does one thing on a block"
            )
            raise BlockError(message, about=[self.id, *twice])
        return self

    def aside_said(self) -> str:
        """Say what's said of it apart from its line, as its text form adds it after the line: nothing where nothing is.

        >>> Line(id="1", aside=[Span(text="note"), Span(text="@12")]).aside_said()
        '  · note · @12'
        """
        return joined(self.aside_runs())

    def aside_runs(self) -> list[Run]:
        """Return what's said of it apart from its line as runs, set back: none where nothing is."""
        said = SEPARATOR.join(span.text for span in self.aside if span.text)
        return [Run(text=f"  · {said}", tone="muted")] if said else []

    def standing_runs(self) -> list[Run]:
        """Return how it stands, as its text form says it after its line, in brackets: none where there's nothing to say."""
        if self.standing is None:
            return []
        return [Run(text=f"  [{self.standing}]", standing=self.standing)]

    def own_version(self) -> str:
        """Return a version of what the block shows itself: a digest of the fields saying it, which changes as they do."""
        said = self.model_dump_json(include=self.shows)
        return hashlib.blake2b(said.encode(), digest_size=8).hexdigest()


class Line(Shown):
    """One line of text, in spans."""

    block: Literal["line"] = "line"
    spans: Parts = []
    shows: ClassVar[dict[str, bool]] = {"spans": True}

    @classmethod
    def of(cls, key: str, text: str, tone: str = "plain") -> Line:
        """Return a line of `text` in one tone, its id `key`.

        >>> Line.of("1", "hello").said()
        'hello'
        """
        return cls(id=key, spans=[Span(text=text, tone=tone)])

    def said(self) -> str:
        """Say the line as text."""
        return "".join(span.text for span in self.spans)

    def runs(self, indent: str = "") -> list[Run]:
        """Return its text form after `indent` as runs: its spans, how it stands, and what's said of it apart."""
        return [
            *([Run(text=indent)] if indent else []),
            *spoken(self.spans),
            *self.standing_runs(),
            *self.aside_runs(),
        ]


def broken(text: str) -> list[str]:
    r"""Return `text`'s lines, broken where the page and a Markdown parser break them: at `\r\n`, `\r` and `\n` alike, and nowhere else.

    >>> broken("a\r\nb\rc\x0cd\n")
    ['a', 'b', 'c\x0cd']
    """
    return [line.removesuffix("\n") for line in io.StringIO(text, newline=None)]


class Anchor(Model):
    """What a `Markdown` block's lines are cited by from one of them on, to the next anchor's: as `@12.3` cites an item's third part."""

    line: int
    """The first line it cites, from 0, of the block's own."""
    cited: str
    """What cites them, as a reader writes it: `@12.3`."""


class Markdown(Shown):
    """Text the page shows as Markdown, in a tone; its text form is the Markdown itself, what cites its lines after each anchor's."""

    block: Literal["markdown"] = "markdown"
    text: str
    tone: str = "plain"
    anchors: list[Anchor] = []
    """What its lines are cited by, in order: the page's header says the one
    the cursor's line is under, and its text form says each after its line. A
    comment says which of the block's lines it's on (`Commenting.line`), so its
    module knows what's cited there. None for a text cited whole."""
    refers: list[Referred] = []
    """What its text cites, each as it's written there, which `gd` follows from
    a line saying it: an item, a concern, an agent."""
    macros: dict[str, str] = {}
    """The TeX macros its maths is drawn with, each name (`\\R`) to what it
    stands for (`\\mathbb{R}`), as a paper's preamble defines them; a comment
    under it draws its maths with them too. Its text keeps each as written, so
    a comment quotes what the text says."""
    shows: ClassVar[dict[str, bool]] = {"text": True}

    def runs(self, indent: str = "") -> list[list[Run]]:
        r"""Return its text form as lines of runs, each after `indent` but a blank one: its Markdown in its tone, and, set back after the line each anchor is at, what cites it from there.

        >>> text = Markdown(id="1", text="One.\n\n- two", anchors=[Anchor(line=2, cited="@1.2")])
        >>> [joined(each) for each in text.runs()]
        ['One.', '', '- two  · @1.2']
        """
        cited = {each.line: each.cited for each in self.anchors}

        def said(at: int, line: str) -> list[Run]:
            """Return the line at `at` as runs, what cites it after it."""
            return [
                *([Run(text=f"{indent}{line}", tone=self.tone)] if line else []),
                *([Run(text=f"  · {cited[at]}", tone="muted")] if at in cited else []),
            ]

        return [said(at, line) for at, line in enumerate(broken(self.text))]


class Fold(Shown):
    """A summary line, and what folds under it, of a fold kind: its content given, or read from a view as it opens.

    Whether it starts open is its kind's (`FoldKind.starts_open`), but where its
    view says otherwise, as a call that failed opened by its module.
    """

    block: Literal["fold"] = "fold"
    kind: str
    """A fold kind, by its name: one of the shell's (`SHELL_FOLDS`), or one its
    module declares."""
    summary: Parts
    open: bool | None = None
    """Whether it's open; none for as its kind says."""
    content: list[Block] | Viewing = []
    """What's under it: given, or read from a view as it opens, so a long view
    sends only what's open."""
    shows: ClassVar[dict[str, bool]] = {"kind": True, "summary": True}

    def said(self, indent: str = "", *, opened: bool) -> list[str]:
        """Say the fold as text, each line after `indent`: its summary, marked open or closed, then, open, its content, indented further.

        Content read as it opens isn't said: its summary is, with the view it
        reads, so a reader knows which view's command shows it.

        >>> loaded = Viewing(view="call", given={"call": "c1"})
        >>> Fold(id="1", kind="call", summary=[Span(text="Bash: ls")], content=loaded).said(opened=False)
        ['▸ Bash: ls  [call call=c1]']
        """
        return [joined(each) for each in self.runs(indent, opened=opened)]

    def runs(self, indent: str = "", *, opened: bool) -> list[list[Run]]:
        """Return its text form as lines of runs, as `said` says it: its marker in its kind, its summary in its spans' tones, how it stands, what's said of it apart, and, open, its content."""
        loaded = isinstance(self.content, Viewing)
        marker = "▾ " if opened and not loaded else "▸ "
        summary = [
            *([Run(text=indent)] if indent else []),
            Run(text=marker, kind=self.kind),
            *spoken(self.summary),
            *self.standing_runs(),
            *self.aside_runs(),
        ]
        match self.content:
            case Viewing() as viewing:
                return [[*summary, Run(text=f"  [{viewing.said()}]", tone="muted")]]
            case list() as content if opened:
                return [summary, *runs(content, f"{indent}  ")]
            case list():
                return [summary]


class FileText(Model):
    """A side of a file, as text."""

    kind: Literal["text"] = "text"
    text: str


class FileBytes(Model):
    """A side of a file that isn't text, which isn't shown: its size alone."""

    kind: Literal["binary"] = "binary"
    size: int
    """In bytes."""


type FileContent = Annotated[FileText | FileBytes, Field(discriminator="kind")]
"""What one side of a file holds, as a `Diff` shows it."""


class Mark(Model):
    """A stretch of a file's lines that matters, of a mark kind its module declares, and what it says: said at the end of its first line, each of its lines barred in its kind's colour."""

    kind: str
    """A mark kind its module declares (`MarkKind`), by its name."""
    says: str
    """What it says after its kind's word at its first line's end: `adds an ignore`."""
    side: Literal["before", "after"] = "after"
    """Which side of a `Diff` its lines are counted in: what the file becomes,
    or, for lines the change removes, what it was."""
    first: int
    """Its first line, counted from 1 on its side."""
    last: int | None = None
    """Its last line, where it marks a stretch; none for its first line alone."""


class Row(Model):
    """One line of a file as a `Diff` or a `Code` shows it: how the change takes it, the side it's counted in, its number there from 1, and its text."""

    change: Literal["added", "removed", "same"]
    side: Literal["before", "after"]
    number: int
    text: str

    def noted(self, marks: list[Mark]) -> str:
        """Say, at the row's end, what the marks starting on it say, each after its kind; nothing where none starts there."""
        said = SEPARATOR.join(
            f"{mark.kind}: {mark.says}"
            for mark in marks
            if mark.first == self.number
            and mark.side == self.side
            and (mark.side == "after" or self.change == "removed")
        )
        return f"  ◂ {said}" if said else ""


def sides(side: FileContent | None) -> list[str]:
    """Return the lines of a side of a file shown as text; none where it isn't there, or isn't text."""
    return side.text.splitlines() if isinstance(side, FileText) else []


class Code(Shown):
    """A file shown whole as it stands, under a fold of the shell's `file` kind: each function's and class's body folding under the line declaring it, in the shell's `body` kind, and what matters marked (`Mark`)."""

    block: Literal["code"] = "code"
    path: str
    """From the root of the worktree or the repository it's in."""
    text: str
    says: list[str] = []
    """What its header says after how many lines the file has."""
    marks: list[Mark] = []
    open: bool | None = None
    """Whether it's open under its header; none for as the `file` kind says."""
    shows: ClassVar[dict[str, bool]] = {"path": True, "text": True}

    def said(self, indent: str = "", *, opened: bool) -> list[str]:
        r"""Say the file as text, each line after `indent`: its header, marked open or closed, then, open, each of its lines, what its marks say at their first line's end.

        >>> print("\n".join(Code(id="a", path="a.py", text="a = 1\n").said(opened=True)))
        ▾ a.py · 1 line
            a = 1
        """
        rows = [
            Row(change="same", side="after", number=at + 1, text=text)
            for at, text in enumerate(self.text.splitlines())
        ]
        header = SEPARATOR.join([self.path, counted(len(rows), "line"), *self.says])
        if not opened:
            return [f"{indent}▸ {header}"]
        return [
            f"{indent}▾ {header}",
            *(f"{indent}    {row.text}{row.noted(self.marks)}" for row in rows),
        ]


class Diff(Shown):
    """A file's change, shown whole under a fold of the shell's `file` kind: what it becomes, each line it removes in place, the runs of unchanged lines far from a change folding in the shell's `lines` kind, each body in its `body` kind, and what matters marked (`Mark`)."""

    block: Literal["diff"] = "diff"
    path: str
    """From the root of the worktree or the repository it's in."""
    before: FileContent | None = None
    """What it held; none for a file the change creates."""
    after: FileContent | None = None
    """What it holds once changed; none for a file the change deletes."""
    says: list[str] = []
    """What its header says after what the change did to it."""
    marks: list[Mark] = []
    context: int = 3
    """How many unchanged lines stay shown either side of each line the change
    adds or removes, or a mark covers: a run of the others folds in the shell's
    `lines` kind where it's at least this long, and two lines long at least."""
    open: bool | None = None
    """Whether it's open under its header; none for as the `file` kind says."""
    shows: ClassVar[dict[str, bool]] = {"path": True, "before": True, "after": True}

    def rows(self) -> list[Row]:
        r"""Return its lines as the page shows them: what it becomes, each line it removes in place before those replacing it.

        >>> diff = Diff(id="a.py", path="a.py", before=FileText(text="a\nb\n"),
        ...     after=FileText(text="a\nc\n"))
        >>> [(row.change, row.text) for row in diff.rows()]
        [('same', 'a'), ('removed', 'b'), ('added', 'c')]
        """
        before = sides(self.before)
        after = sides(self.after)
        matched = SequenceMatcher(a=before, b=after, autojunk=False)

        def shown() -> Iterator[Row]:
            for tag, i, j, k, m in matched.get_opcodes():
                if tag == "equal":
                    yield from (
                        Row(change="same", side="after", number=at + 1, text=after[at])
                        for at in range(k, m)
                    )
                    continue
                yield from (
                    Row(change="removed", side="before", number=at + 1, text=before[at])
                    for at in range(i, j)
                )
                yield from (
                    Row(change="added", side="after", number=at + 1, text=after[at])
                    for at in range(k, m)
                )

        return list(shown())

    def header(self) -> str:
        r"""Say its header: the file's path, what the change did to it, then what it says.

        >>> Diff(id="a", path="a.py", after=FileText(text="x\n"), says=["new file"]).header()
        'a.py · created · 1 line · new file'
        >>> Diff(id="b", path="b.png", before=FileBytes(size=1200),
        ...     after=FileBytes(size=1300)).header()
        'b.png · changed · binary, not shown · 1,200 bytes → 1,300 bytes'
        """

        def sized(side: FileContent | None) -> str:
            return f"{side.size:,} bytes" if isinstance(side, FileBytes) else "none"

        def told(rows: list[Row]) -> str:
            match self.before, self.after:
                case FileBytes(), None:
                    return f"deleted · binary, not shown · {sized(self.before)}"
                case None, FileBytes():
                    return f"created · binary, not shown · {sized(self.after)}"
                case (FileBytes(), _) | (_, FileBytes()):
                    sizes = f"{sized(self.before)} → {sized(self.after)}"
                    return f"changed · binary, not shown · {sizes}"
                case None, _:
                    return f"created · {counted(len(rows), 'line')}"
                case _, None:
                    return f"deleted · {counted(len(rows), 'line')}"
                case _:
                    added = sum(row.change == "added" for row in rows)
                    removed = sum(row.change == "removed" for row in rows)
                    if added + removed == 0:
                        return "changed · no line differs"
                    return f"changed · +{added} \N{MINUS SIGN}{removed}"

        return " · ".join([f"{self.path} · {told(self.rows())}", *self.says])

    def said(self, indent: str = "", *, opened: bool) -> list[str]:
        r"""Say the change as text, each line after `indent`: its header, marked open or closed, then, open, each of its lines after how the change takes it, what its marks say at their first line's end.

        >>> diff = Diff(id="a.py", path="a.py", after=FileText(text="a\nb\n"),
        ...     marks=[Mark(kind="held", says="adds an ignore", first=2)])
        >>> print("\n".join(diff.said(opened=True)))
        ▾ a.py · created · 2 lines
          + a
          + b  ◂ held: adds an ignore
        """
        if not opened:
            return [f"{indent}▸ {self.header()}"]
        signs = {"added": "+", "removed": "-", "same": " "}
        return [
            f"{indent}▾ {self.header()}",
            *(
                f"{indent}  {signs[row.change]} {row.text}{row.noted(self.marks)}"
                for row in self.rows()
            ),
        ]


type Block = Annotated[
    Line | Markdown | Fold | Code | Diff, Field(discriminator="block")
]
"""One of the blocks."""


def lines(blocks: list[Block], indent: str = "") -> list[str]:
    """Say `blocks` as lines of text, each after `indent` but a blank one, a fold whose open state its view leaves to its kind said open."""
    return [joined(each) for each in runs(blocks, indent)]


def runs(blocks: list[Block], indent: str = "") -> list[list[Run]]:
    """Return `blocks` as lines of runs, as `lines` says them: each run in what draws it, a file's header in the shell's `file` kind."""

    def said(block: Block) -> list[list[Run]]:
        match block:
            case Line():
                return [block.runs(indent)]
            case Markdown():
                return block.runs(indent)
            case Fold():
                return block.runs(indent, opened=block.open is not False)
            case Code() | Diff():
                said = block.said(indent, opened=block.open is not False)
                return [
                    [Run(text=line, kind="file" if at == 0 else None)]
                    for at, line in enumerate(said)
                ]

    return [line for block in blocks for line in said(block)]


class Blocks(Model):
    """What a view answers: its blocks, the summary line said of it where it's folded or listed, and what it offers as a whole."""

    blocks: list[Block] = []
    summary: Parts = []
    """What's said of the view where it's folded or listed, as in the outline;
    none where it's never said in a line."""
    offers: list[Offer] = []
    """What the view offers as a whole: what a verb's key does where no block
    within offers it."""

    @classmethod
    def of(cls, *blocks: Block, summary: list[Span] | None = None) -> Blocks:
        """Return a view of `blocks`, said in `summary` where it's folded or listed.

        >>> len(Blocks.of(Line.of("1", "a"), Line.of("2", "b")).blocks)
        2
        """
        return cls(blocks=list(blocks), summary=summary or [])

    def text(self) -> str:
        """Say the view as text, as its command prints it and an agent reads it: its summary, then its blocks, a fold closed as its view says as its summary line.

        >>> view = Blocks(summary=[Span(text="conversation · 2 steps")],
        ...     blocks=[Line.of("1", "you: hi"),
        ...         Fold(id="2", kind="calls", summary=[Span(text="called Bash, Read")],
        ...             open=False, content=[Line.of("3", "Bash: ls")])])
        >>> print(view.text())
        conversation · 2 steps
        you: hi
        ▸ called Bash, Read
        """
        return "\n".join(joined(each) for each in self.runs())

    def runs(self) -> list[list[Run]]:
        """Return the view's text form as lines of runs, as `text` says it: its summary, then its blocks."""
        summary = spoken(self.summary)
        return [*([summary] if joined(summary) else []), *runs(self.blocks)]

    def versioned(self) -> Blocks:
        """Return the view with a version on every block that gives none, worked out from what it shows itself (`Shown.own_version`), a fold's given content among them."""

        def given(block: Block) -> Block:
            match block:
                case Fold(content=list() as content):
                    block = block.model_copy(
                        update={"content": [given(each) for each in content]}
                    )
                case _:
                    pass
            if block.version is not None:
                return block
            return block.model_copy(update={"version": block.own_version()})

        return self.model_copy(update={"blocks": [given(each) for each in self.blocks]})

    def every(self) -> list[Block]:
        """Return every block the view holds, a fold's given content among them, in the order they're shown."""

        def within(block: Block) -> list[Block]:
            match block:
                case Fold(content=list() as content):
                    return [block, *(each for one in content for each in within(one))]
                case _:
                    return [block]

        return [each for block in self.blocks for each in within(block)]
