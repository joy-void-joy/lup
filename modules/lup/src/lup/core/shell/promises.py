"""The shell's promises on its Python side: what a module's views and their readers can count on.

Each is checked through the harness over an example module defined here, a
pile of notes, started as a project's declaration starts it and its views read
as a party reads them. The page's own laws, about its cursor, its modes and its
folds, are the page's, in TypeScript (`README.md` here, *Promises*).
"""

import asyncio
import csv
import json
import tempfile
from pathlib import Path
from typing import ClassVar, Literal, get_args

from pydantic import Field, ValidationError

import lup
from lup import (
    Agent,
    Anchor,
    Blocks,
    Column,
    Commented,
    Done,
    Fold,
    FoldKind,
    Folds,
    Following,
    Layout,
    Layouts,
    Line,
    Markdown,
    Model,
    Module,
    Modules,
    Offer,
    Operator,
    Outlining,
    Part,
    Parts,
    Placing,
    Placings,
    Project,
    ProjectError,
    Span,
    Tone,
    Tones,
    Verb,
    Verbs,
    Viewed,
    Viewing,
)
from lup.core.testing import (
    Accepted,
    Answered,
    Answering,
    Comment,
    Delivered,
    Draft,
    Drafted,
    Hello,
    Mark,
    Marked,
    Opened,
    Page,
    Quote,
    Refused,
    Repository,
    Responding,
    Reviewed,
    Seen,
    Send,
    Started,
    Testing,
    Told,
    Unanswered,
    Watch,
    Within,
    Write,
    raises,
)
from lup.inbox import PartyOf, Pile


class PileOf(Model):
    """Which pile of notes to show."""

    pile: str


class NoteOf(Model):
    """Which note to show whole."""

    number: int


class CitedText(Model):
    """A text, a line at a time, and the lines of it something cites, from 0."""

    lines: list[Literal["a", "- b", ""]] = Field(min_length=1, max_length=6)
    cited: list[Literal[0, 1, 2, 3, 4, 5]] = Field(max_length=4)

    def said(self) -> list[str]:
        """Return its lines, the last saying something."""
        return [*self.lines, "the end"]

    def apart(self) -> list[int]:
        """Return the lines cited, each once, in order."""
        return sorted(dict.fromkeys(self.cited))


class Clearing(Model):
    """The note to clear."""

    number: int


class Dropping(Model):
    """The note to drop, and why."""

    number: int
    why: lup.Words = ""


class NoteDone(Done):
    """A note acted on: seen, cleared, or commented on."""

    line: ClassVar[str] = "note {number}"
    number: int


class Released(Done):
    """A pile's comments let through."""

    line: ClassVar[str] = "{pile}: comments let through"
    pile: str


class NotesPart(Part, project=True):
    """A pile of notes, each a fold under its title, its text read as it opens, and the comments it took."""

    module: Notes
    heard: list[str] = []
    """What each comment it took said, in the order they came."""
    cleared: list[int] = []
    """The number of each note cleared, in the order they were."""
    dropped: list[Dropping] = []
    """Each note dropped, and why, in the order they were."""
    sighted: list[int] = []
    """The number of each note that's been on the operator's screen, in the
    order they were."""
    released: asyncio.Event = Field(default_factory=asyncio.Event)
    """Set once the comments it holds may go through, where its module holds
    them (`Notes.holding`)."""
    reads: int = 0
    """How many times `counted` has been read."""

    @lup.view
    async def pile(self, of: PileOf) -> Blocks:
        """Show a pile's notes, each under its title."""
        return Blocks.of(
            *(
                Fold(
                    id=f"note-{number}",
                    kind="note",
                    summary=[Span(text=title, tone="title")],
                    content=Viewing.of(NotesPart.note, NoteOf(number=number)),
                    beside=Viewing.of(NotesPart.note, NoteOf(number=number)),
                    reaches=Pile(repository="harness", path=f"notes/note-{number}"),
                    sighted=Offer.of(NotesPart.see, Clearing(number=number)),
                    offers=[
                        Offer.of(NotesPart.clear, Clearing(number=number)),
                        Offer.of(NotesPart.drop, Dropping(number=number)),
                        Offer.of(NotesPart.comment, NoteOf(number=number)),
                    ],
                )
                for number, title in enumerate(self.titles(), start=1)
            ),
            summary=[Span(text=f"{of.pile} · {len(self.titles())} notes")],
        )

    @lup.view
    async def held(self, of: PileOf) -> Blocks:
        """Show a pile's notes, once its comments are let through.

        As `pile` shows them, once the pile is released (`release`): a view
        slow to answer, holding up whatever reads it until then.
        """
        await self.released.wait()
        return await self.pile(of)

    @lup.view
    async def counted(self, of: PileOf) -> Blocks:
        """Show how many times it's been read: each read is new."""
        self.reads += 1
        return Blocks.of(
            Line(id="reads", spans=[Span(text=f"{of.pile} read {self.reads} times")])
        )

    @lup.view
    async def note(self, of: NoteOf) -> Blocks:
        """Show a note's text."""
        return Blocks.of(Markdown(id=f"text-{of.number}", text=f"note {of.number}"))

    @lup.view
    async def cited(self, of: CitedText) -> Blocks:
        """Show a text, some of its lines cited."""
        anchors = [
            Anchor(line=line, cited=f"@7.{place}")
            for place, line in enumerate(of.apart(), start=1)
        ]
        return Blocks.of(
            Markdown(id="cited", text="\n".join(of.said()), anchors=anchors)
        )

    @lup.view
    async def unknown(self, of: PileOf) -> Blocks:
        """Show a line in a tone nobody declares."""
        return Blocks.of(Line(id="1", spans=[Span(text=of.pile, tone="neon")]))

    @lup.view
    async def reaching(self, of: PileOf) -> Blocks:
        """Show a line reaching the pile's pile, and one reaching none.

        One line reaches the pile's own pile in the inbox, and one no party,
        neither offering a comment of its own.
        """
        return Blocks.of(
            Line(
                id="reaches",
                spans=[Span(text=f"what {of.pile} reaches")],
                reaches=Pile(repository="harness", path=f"notes/{of.pile}"),
            ),
            Line(id="alone", spans=[Span(text="what reaches no one")]),
        )

    @lup.view
    async def taken(self, of: PileOf) -> Blocks:
        """Show what each comment the pile took said, a line each.

        In the order they came.
        """
        return Blocks.of(
            *(
                Line(id=str(at), spans=[Span(text=words)])
                for at, words in enumerate(self.heard)
            ),
            summary=[Span(text=f"{of.pile} · {len(self.heard)} comments")],
        )

    @lup.view
    async def gone(self, of: PileOf) -> Blocks:
        """Show each note cleared, a line each, in the order they were."""
        return Blocks.of(
            *(
                Line(id=str(at), spans=[Span(text=str(number))])
                for at, number in enumerate(self.cleared)
            ),
            summary=[Span(text=f"{of.pile} · {len(self.cleared)} cleared")],
        )

    def titles(self) -> list[str]:
        """Return the notes' titles, in order."""
        return [
            f"{self.module.titled} {number}"
            for number in range(1, self.module.notes + 1)
        ]

    @lup.command(verb="seen", says="seen")
    async def see(self, seeing: Clearing, by: lup.Operator) -> NoteDone:
        """Say a note's been on the operator's screen."""
        self.sighted.append(seeing.number)
        return NoteDone(number=seeing.number)

    @lup.view
    async def seen(self, of: PileOf) -> Blocks:
        """Show each note that's been on your screen, a line each.

        In the order they were.
        """
        return Blocks.of(
            *(
                Line(id=str(at), spans=[Span(text=str(number))])
                for at, number in enumerate(self.sighted)
            ),
            summary=[Span(text=f"{of.pile} · {len(self.sighted)} seen")],
        )

    @lup.command(verb="done", says="clear it")
    async def clear(self, clearing: Clearing, by: lup.Operator) -> NoteDone:
        """Clear a note."""
        self.cleared.append(clearing.number)
        return NoteDone(number=clearing.number)

    @lup.command(verb="decline", says="drop it")
    async def drop(self, dropping: Dropping, by: lup.Operator) -> NoteDone:
        """Drop a note, saying why."""
        del by
        self.dropped.append(dropping)
        return NoteDone(number=dropping.number)

    @lup.view
    async def drops(self, of: PileOf) -> Blocks:
        """Show each note dropped and why, a line each, in order."""
        return Blocks.of(
            *(
                Line(id=str(at), spans=[Span(text=f"{each.number}: {each.why}")])
                for at, each in enumerate(self.dropped)
            ),
            summary=[Span(text=f"{of.pile} · {len(self.dropped)} dropped")],
        )

    @lup.command(verb="tell", says="comment on it")
    async def comment(self, commented: Commented[NoteOf], by: lup.Operator) -> NoteDone:
        """Take a comment on a note, once the pile lets it through.

        Where the pile holds the comments it takes, until it's released.
        """
        del by
        if self.module.holding:
            await self.released.wait()
        self.heard.append(commented.words)
        return NoteDone(number=commented.on.number)

    @lup.command(verb="release", says="let the comments held through")
    async def release(self, of: PileOf, by: lup.Operator) -> Released:
        """Let every comment held, and every one after, through."""
        del by
        self.released.set()
        return Released(pile=of.pile)


class Notes(Module):
    """Notes in a pile, whose views the shell's promises read."""

    name = "notes"
    notes: int = 0
    """How many notes the pile holds, each titled by its number."""
    titled: str = "note"
    """What each note's title says before its number."""
    holding: bool = False
    """Whether a comment waits to be taken until the pile releases them
    (`release`): what keeps a send running while a promise writes beside it."""
    folds: Folds = Folds.of(FoldKind(name="note", letter="n", called="note", level=1))
    tones: Tones = Tones.of(Tone(name="title", like="strong"))
    layouts: Layouts = Layouts.of(
        Layout(
            name="notes",
            columns=[
                Column(
                    panes=[
                        Viewed(
                            name="pile",
                            shows=Viewing(
                                module="notes", view="pile", given={"pile": "p"}
                            ),
                        )
                    ]
                ),
                Column(panes=[Following(name="note", follows="pile")]),
            ],
        )
    )
    verbs: Verbs = Verbs.of(
        Verb(name="release", letter="r", says="Let the comments held through.")
    )
    parts: Parts = Parts.of(NotesPart)


class Echoes(Module):
    """A fold kind on a letter the notes' takes."""

    name = "echoes"
    folds: Folds = Folds.of(FoldKind(name="echo", letter="n", called="echo"))


class Shadow(Module):
    """A layout of the name the notes' takes."""

    name = "shadow"
    layouts: Layouts = Layouts.of(
        Layout(name="notes", columns=[Column(panes=[Viewed(name="document")])])
    )


OWN = "lup"
"""The name of lup's own layout, the core's: the outline beside the document."""


class Shown(Model):
    """The project a pane placed in lup's own layout shows, filled where it's shown."""

    repository: lup.Repository


class CornerPart(Part, project=True):
    """What a pane placed in lup's own layout shows: the repository it's shown for."""

    @lup.view
    async def where(self, of: Shown) -> Blocks:
        """Show the repository the pane is shown for."""
        return Blocks.of(Line(id="where", spans=[Span(text=of.repository)]))


CORNER = Viewed(name="where", shows=Viewing.shown(CornerPart.where))
"""The corner's pane: the repository it's shown for, its view naming no module,
so the corner's."""


class Corner(Module):
    """A pane under lup's own document, saying its repository.

    It shows the repository of the project whose dashboard it's on.
    """

    name = "corner"
    panes: Placings = Placings.of(Placing(layout=OWN, column=1, pane=CORNER))
    parts: Parts = Parts.of(CornerPart)


class Astray(Module):
    """A pane placed in a layout no module declares."""

    name = "astray"
    panes: Placings = Placings.of(Placing(layout="nowhere", column=0, pane=CORNER))


class Beyond(Module):
    """A pane placed under a column lup's own layout hasn't."""

    name = "beyond"
    panes: Placings = Placings.of(Placing(layout=OWN, column=7, pane=CORNER))


class Twin(Module):
    """A pane placed in lup's own layout, named as its document."""

    name = "twin"
    panes: Placings = Placings.of(
        Placing(layout=OWN, column=0, pane=Viewed(name="document"))
    )


def noted(notes: int, *, holding: bool = False, titled: str = "note") -> Project:
    """Return a project of lup's default modules and a pile of `notes` notes titled `titled` and their number, the dashboard's document its pile, holding the comments it takes until released where `holding`.

    `lup.Core` is read as it's called, not imported with the module: the core
    lists these promises, so it's still being made as this module is.
    """
    document = Viewing(module="notes", view="pile", given={"pile": "p"})
    return Project(
        modules=Modules.default()
        .edit(lup.Core(document=document))
        .add(Notes(notes=notes, holding=holding, titled=titled))
    )


class Drawn(Model):
    """How many notes a pile holds, as a promise draws it."""

    notes: int = Field(ge=0, le=20)


class ShellPromises(Part):
    """What a module's views and their readers can count on of the shell's Python side."""

    @lup.scenario
    async def a_view_answers_its_blocks_to_whoever_may_read_it(
        self, by: Testing
    ) -> None:
        """A view read by the operator or an agent answers its blocks, each fold of a kind and offering what the module offers on it."""
        notes = by.any(Drawn).notes
        started = await by.started(noted(notes))
        for reader in [Operator(), by.any(Agent)]:
            answered = await started.view("notes", "pile", PileOf(pile="p"), reader)
            assert isinstance(answered, Accepted)
            assert isinstance(answered.output, Blocks)
            folds = [each for each in answered.output.blocks if isinstance(each, Fold)]
            assert len(folds) == notes
            assert all(fold.kind == "note" for fold in folds)
            assert all(
                any(
                    offer.verb == "done" and offer.command == "clear"
                    for offer in fold.offers
                )
                for fold in folds
            )

    @lup.scenario
    async def a_text_says_what_cites_its_lines(self, by: Testing) -> None:
        """A Markdown block's text form says each of its lines, and after each line something cites from there on, what cites it, and after no other."""
        of = by.any(CitedText)
        started = await by.started(noted(0))
        answered = await started.view("notes", "cited", of, Operator())
        assert isinstance(answered, Accepted)
        assert isinstance(answered.output, Blocks)
        text = answered.output.text().splitlines()
        assert len(text) == len(of.said())
        for at, (line, shown) in enumerate(zip(of.said(), text, strict=True)):
            assert shown.startswith(line)
            assert ("@7." in shown) == (at in of.apart())

    @lup.scenario
    async def a_view_says_in_text_what_the_operator_sees(self, by: Testing) -> None:
        """A view's text form says its summary, then each block, a fold read as it opens as its summary with the view that shows what's under it."""
        notes = by.any(Drawn).notes
        started = await by.started(noted(notes))
        answered = await started.view("notes", "pile", PileOf(pile="p"), Operator())
        assert isinstance(answered, Accepted)
        assert isinstance(answered.output, Blocks)
        text = answered.output.text().splitlines()
        views = [
            each.content
            for each in answered.output.blocks
            if isinstance(each, Fold) and isinstance(each.content, Viewing)
        ]
        assert len(text) == 1 + notes
        assert len(views) == notes
        assert all(
            view.said() in line for view, line in zip(views, text[1:], strict=True)
        )

    @lup.scenario
    async def a_view_naming_a_kind_nobody_declares_fails(self, by: Testing) -> None:
        """A view whose blocks name a tone, a fold kind or a mark kind neither the core nor its module declares fails as it's answered, naming its module, rather than drawing wrong."""
        started = await by.started(noted(1))
        with raises(lup.BlockError) as failed:
            await started.view("notes", "unknown", PileOf(pile="p"), Operator())
        assert "notes" in failed.raised().about

    @lup.scenario
    async def what_a_view_doesnt_take_is_refused(self, by: Testing) -> None:
        """A view read with what it doesn't take, or one no module serves, is refused with what was sent, rather than answered."""
        started = await by.started(noted(1))
        sent = {"pile": 1, "extra": True}
        wrong = await started.view("notes", "pile", sent, Operator())
        assert isinstance(wrong, Refused)
        assert wrong.rejection.submitted == sent
        nothing = await started.view("notes", "elsewhere", {}, Operator())
        assert isinstance(nothing, Refused)

    @lup.scenario
    async def two_modules_cant_take_one_fold_letter(self, by: Testing) -> None:
        """Two modules' fold kinds taking one letter fail the declaration as it starts, naming both modules: the page has one set of keys."""
        project = Project(modules=Modules.default().add(Notes(), Echoes()))
        with raises(ProjectError) as clash:
            await by.started(project)
        assert all(name in clash.raised().about for name in ["notes", "echoes"])

    @lup.scenario
    async def a_layout_joins_only_its_own_panes(self, by: Testing) -> None:
        """A layout naming two panes alike, or a pane following or outlining one it hasn't that shows a view, fails as it's declared; two modules' layouts of one name fail the declaration as it starts, naming both, since a layout's address is its name."""
        with raises(ValidationError):
            Layout(
                name="x",
                columns=[Column(panes=[Viewed(name="a"), Viewed(name="a")])],
            )
        with raises(ValidationError):
            Layout(
                name="x",
                columns=[Column(panes=[Following(name="a", follows="b")])],
            )
        with raises(ValidationError):
            Layout(
                name="x",
                columns=[
                    Column(
                        panes=[
                            Outlining(name="a", outlines="b"),
                            Outlining(name="b", outlines="a"),
                        ]
                    )
                ],
            )
        project = Project(modules=Modules.default().add(Notes(), Shadow()))
        with raises(ProjectError) as clash:
            await by.started(project)
        assert all(name in clash.raised().about for name in ["notes", "shadow"])

    @lup.scenario
    async def a_page_is_told_each_layout_its_modules_declare(self, by: Testing) -> None:
        """A page that has said its token is told every layout the project's modules declare, lup's own first, which the page draws as its address names one, and the project's repository, which a layout's address names."""
        started = await by.started(noted(1))
        page = await started.dashboard()
        await page.say(Hello(token=page.token))
        opened = await heard(page)
        assert isinstance(opened, Opened)
        named = [(each.module, each.kind.name) for each in opened.looks.layouts]
        assert named[0] == ("core", "lup")
        assert ("notes", "notes") in named
        await page.leave()

    @lup.scenario
    async def a_pane_placed_in_anothers_layout_shows_there_for_its_project(
        self, by: Testing
    ) -> None:
        """A pane a module places in another module's layout is drawn under the column it names, after the layout's own, its view the placing module's where it names none, and read given the repository of the project whose dashboard shows it; one placed in a layout no module declares, under a column the layout hasn't, or named as a pane it has, fails the declaration as it starts, naming its module."""
        started = await by.started(Project(modules=Modules.default().add(Corner())))
        page = await started.dashboard()
        await page.say(Hello(token=page.token))
        told = await heard(page)
        assert isinstance(told, Opened)
        [own] = [each.kind for each in told.looks.layouts if each.kind.name == OWN]
        placed = own.columns[1].panes[-1]
        assert isinstance(placed, Viewed)
        assert placed.name == CORNER.name
        assert placed.shows is not None
        assert placed.shows.module == Corner.name
        assert own.columns[1].panes[0].name == "document"
        assert isinstance(await heard(page), Drafted)
        await page.say(Watch(watch=1, viewing=placed.shows))
        answered = await heard(page)
        assert isinstance(answered, Answered), answered
        [where] = answered.blocks.blocks
        assert isinstance(where, Line)
        assert [each.text for each in where.spans] == [told.repository]
        await page.leave()
        for astray, named in [
            (Astray(), "astray"),
            (Beyond(), "beyond"),
            (Twin(), "twin"),
        ]:
            with raises(ProjectError) as wrong:
                await by.started(Project(modules=Modules.default().add(astray)))
            assert named in wrong.raised().about

    @lup.scenario
    async def a_block_offers_only_a_command_with_a_key(self, by: Testing) -> None:
        """A block offering a method that isn't a command given a verb, or reading a method that isn't a view, fails as it's laid out, naming the method."""
        del by
        with raises(lup.BlockError) as offered:
            Offer.of(NotesPart.pile, PileOf(pile="p"))
        assert "NotesPart.pile" in offered.raised().about
        with raises(lup.BlockError) as read:
            Viewing.of(NotesPart.clear, Clearing(number=1))
        assert "NotesPart.clear" in read.raised().about

    @lup.scenario
    async def the_dashboard_answers_nothing_before_its_token(self, by: Testing) -> None:
        """The dashboard answers no view until the page has said its token, and closes a page that says another, since rooms reach every port on the operator's machine."""
        started = await by.started(noted(1))
        page = await started.dashboard()
        await page.say(
            Watch(
                watch=1,
                viewing=Viewing(module="notes", view="pile", given={"pile": "p"}),
            )
        )
        refused = await heard(page)
        assert isinstance(refused, Unanswered)
        assert refused.watch is None
        await page.say(Hello(token=f"not-{page.token}"))
        assert await heard(page) is None

    @lup.scenario
    async def a_page_watching_a_view_is_told_its_blocks(self, by: Testing) -> None:
        """A page that has said its token is told the document's root view and the project's kinds, and each view it watches is answered under the number it picked, with the view's blocks as the operator reads them."""
        notes = by.any(Drawn).notes
        watch = by.any(Picked).watch
        started = await by.started(noted(notes))
        page = await started.dashboard()
        await page.say(Hello(token=page.token))
        opened = await heard(page)
        assert isinstance(opened, Opened)
        assert opened.root is not None
        assert any(each.kind.name == "note" for each in opened.looks.folds)
        assert isinstance(await heard(page), Drafted)
        await page.say(Watch(watch=watch, viewing=opened.root))
        answered = await heard(page)
        assert isinstance(answered, Answered)
        assert answered.watch == watch
        assert len(answered.blocks.blocks) == notes
        await page.leave()

    @lup.scenario
    async def a_view_watched_is_told_again_once_it_changes(self, by: Testing) -> None:
        """A view a page watches is told again once what it shows changes, without the page asking again: a comment the pile takes shows among what it took."""
        words = f"said {by.any(Words).words}".strip()
        started = await by.started(noted(1))
        page = await opened(started)
        taking = Viewing(module="notes", view="taken", given={"pile": "p"})
        await page.say(Watch(watch=3, viewing=taking))
        first = await heard(page)
        assert isinstance(first, Answered)
        assert first.blocks.blocks == []
        await page.say(Write(comment=Comment(id="c", on=quoted("note-1"), words=words)))
        await page.say(Send())
        while not isinstance(told := await heard(page), Answered):
            assert told is not None, "the page was told nothing more of what it watches"
        assert told.watch == 3
        said = [
            "".join(span.text for span in each.spans)
            for each in told.blocks.blocks
            if isinstance(each, Line)
        ]
        assert said == [words]
        await page.leave()

    @lup.scenario
    async def pages_watching_one_view_share_its_reads(self, by: Testing) -> None:
        """Pages watching one view share its reads: it's read once for all of them, each told every answer under its own number, a page joining told the last at once; and once one page goes, the others go on being told."""
        started = await by.started(noted(1))
        first = await opened(started)
        second = await opened(started)
        counting = Viewing(module="notes", view="counted", given={"pile": "p"})

        async def counts(page: Page, watch: int, many: int) -> list[int]:
            """Return how many reads each of the next `many` answers `page` is told says, each told under `watch`."""

            async def count() -> int:
                """Return how many reads the next answer `page` is told says."""
                told = await heard(page)
                assert isinstance(told, Answered), told
                assert told.watch == watch
                line = told.blocks.blocks[0]
                assert isinstance(line, Line)
                return int(line.spans[0].text.split()[2])

            return [await count() for _ in range(many)]

        await first.say(Watch(watch=1, viewing=counting))
        assert await counts(first, 1, 1) == [1]
        await second.say(Watch(watch=2, viewing=counting))
        # Read once for both, each read is told to both: neither misses one, as
        # each would were it read for each page apart.
        joined = await counts(second, 2, 3)
        assert joined == list(range(joined[0], joined[0] + 3))
        assert await counts(first, 1, joined[-1] - 1) == list(range(2, joined[-1] + 1))
        await first.leave()
        assert await counts(second, 2, 2) == [joined[-1] + 1, joined[-1] + 2]
        await second.leave()

    @lup.scenario
    async def what_changes_elsewhere_shows_on_its_own(self, by: Testing) -> None:
        """A view a page watches is told again once what it shows changes by another's hand, the page doing nothing: what the pile takes from elsewhere shows within the longest wait between reads."""
        words = f"said {by.any(Words).words}".strip()
        started = await by.started(noted(1))
        page = await opened(started)
        taking = Viewing(module="notes", view="taken", given={"pile": "p"})
        await page.say(Watch(watch=4, viewing=taking))
        assert isinstance(await heard(page), Answered)
        commented = Commented[NoteOf](words=words, on=NoteOf(number=1))
        taken = await started.run("notes", "comment", commented, Operator())
        assert isinstance(taken, Accepted)
        told = await heard(page)
        assert isinstance(told, Answered)
        assert told.watch == 4
        assert len(told.blocks.blocks) == 1
        await page.leave()

    @lup.scenario
    async def a_frame_the_server_cant_read_is_refused_alone(self, by: Testing) -> None:
        """A frame the dashboard can't read is refused on its own, and the page's socket keeps answering what comes after it."""
        garbage = by.any(Garbage).text
        started = await by.started(noted(1))
        page = await started.dashboard()
        await page.say(Hello(token=page.token))
        assert isinstance(await heard(page), Opened)
        assert isinstance(await heard(page), Drafted)
        await page.say(f"not a frame: {garbage}")
        refused = await heard(page)
        assert isinstance(refused, Unanswered)
        await page.say(
            Watch(
                watch=7,
                viewing=Viewing(module="notes", view="pile", given={"pile": "p"}),
            )
        )
        answered = await heard(page)
        assert isinstance(answered, Answered)
        assert answered.watch == 7
        await page.leave()

    @lup.scenario
    async def every_page_shows_the_same_draft(self, by: Testing) -> None:
        """Every other page open on the dashboard is told the draft as one changes it, so a comment written in one shows in the other, and a closed tab loses nothing; the page that wrote it holds it already, and isn't told it back over what's typed since."""
        words = f"said {by.any(Words).words}"
        started = await by.started(noted(1))
        first = await opened(started)
        second = await opened(started)
        await first.say(
            Write(comment=Comment(id="c1", on=quoted("note-1"), words=words))
        )
        drafted = await heard(second)
        assert isinstance(drafted, Drafted)
        assert [each.words for each in drafted.draft.comments] == [words]
        await first.leave()
        third = await opened(started, drafted=False)
        drafted = await heard(third)
        assert isinstance(drafted, Drafted)
        assert [each.id for each in drafted.draft.comments] == ["c1"]
        await second.leave()
        await third.leave()

    @lup.scenario
    async def sending_sends_each_part_on_its_own(self, by: Testing) -> None:
        """Sending the draft sends each comment on its own: one whose block takes comments goes, and leaves the draft; one whose block takes none stays in it, saying why, and holds up nothing else."""
        words = f"said {by.any(Words).words}"
        started = await by.started(noted(1))
        page = await opened(started)
        going = Comment(id="going", on=quoted("note-1"), words=words)
        staying = Comment(id="staying", on=quoted("nowhere"), words=words)
        for comment in [going, staying]:
            await page.say(Write(comment=comment))
        await page.say(Send())
        sent = await ended(page)
        assert "going" in sent.delivered.went
        assert "staying" in sent.delivered.stayed
        assert [each.id for each in sent.drafted.comments] == ["staying"]
        assert all(each.reason for each in sent.drafted.comments)
        await page.leave()

    @lup.scenario
    async def a_mark_sent_runs_what_its_block_offers_once(self, by: Testing) -> None:
        """A verb marked on a block shows in the review as what it does, and the send runs the action the block offers under it once, the mark leaving the draft; one held back runs nothing and stays."""
        notes = by.any(Counted).count
        started = await by.started(noted(notes))
        page = await opened(started)
        marks = [
            Marked(
                id=f"m{number}",
                on=quoted(f"note-{number}"),
                offer=Offer.of(NotesPart.clear, Clearing(number=number)),
                held=number == notes,
            )
            for number in range(1, notes + 1)
        ]
        review = Blocks()
        for mark in marks:
            await page.say(Mark(marked=mark))
            review = await reviewed(page)
        going = [each.id for each in marks if not each.held]
        assert list(parts_in(review).values()) == [[each.id for each in marks]]
        await page.say(Send())
        sent = await ended(page, Draft(marks=marks))
        assert sorted(sent.delivered.went) == sorted(going)
        assert [each.id for each in sent.drafted.marks] == [f"m{notes}"]
        assert sorted(await gone(started)) == list(range(1, notes))
        await page.leave()

    @lup.scenario
    async def a_block_seen_runs_what_being_seen_does(self, by: Testing) -> None:
        """A block the page says has been on the operator's screen runs what being seen does, as the block offers it when the server reads it, and the views the page watches are read again; a block that's gone runs nothing."""
        notes = by.any(Counted).count
        started = await by.started(noted(notes))
        page = await opened(started)
        seeing = Viewing(module="notes", view="seen", given={"pile": "p"})
        await page.say(Watch(watch=5, viewing=seeing))
        told = await heard(page)
        assert isinstance(told, Answered)
        assert told.blocks.blocks == []
        await page.say(Seen(viewing=pile_of("p"), block="gone"))
        for number in range(1, notes + 1):
            await page.say(Seen(viewing=pile_of("p"), block=f"note-{number}"))
        while len(told.blocks.blocks) < notes:
            told = await heard(page)
            assert isinstance(told, Answered), told
        assert sorted(await looked(started)) == list(range(1, notes + 1))
        await page.leave()

    @lup.scenario
    async def a_comment_on_a_block_marked_goes_as_the_marks_words(
        self, by: Testing
    ) -> None:
        """A comment written on a block marked with a verb whose command takes words said with it goes as those words, a decline's reason, rather than on its own; the review says it goes with the mark, and a comment kept back goes on its own later."""
        words = f"said {by.any(Words).words}".strip()
        started = await by.started(noted(2))
        page = await opened(started)
        said = [
            Write(comment=Comment(id="why", on=quoted("note-1"), words=words)),
            Write(
                comment=Comment(id="kept", on=quoted("note-2"), words=words, held=True)
            ),
            *(
                Mark(
                    marked=Marked(
                        id=f"m{number}",
                        on=quoted(f"note-{number}"),
                        offer=Offer.of(NotesPart.drop, Dropping(number=number)),
                    )
                )
                for number in [1, 2]
            ),
        ]
        review = Blocks()
        for each in said:
            await page.say(each)
            review = await reviewed(page)
        assert ("to with drop it", ["why"]) in parts_in(review).items()
        await page.say(Send())
        sent = await delivered(page)
        assert sorted(sent.went) == ["m1", "m2", "why"]
        assert await taken(started) == []
        assert sorted(await dropped(started)) == sorted([f"1: {words}", "2: "])
        await page.leave()

    @lup.scenario
    async def a_block_offers_one_action_under_each_verb(self, by: Testing) -> None:
        """A block offering two actions under one verb fails as it's made, naming the verb, since Space and the verb's key does one thing on it."""
        del by
        with raises(lup.BlockError) as twice:
            Line(
                id="1",
                offers=[
                    Offer.of(NotesPart.clear, Clearing(number=1)),
                    Offer.of(NotesPart.clear, Clearing(number=2)),
                ],
            )
        assert "done" in twice.raised().about

    @lup.scenario
    async def a_comment_that_says_nothing_is_never_sent(self, by: Testing) -> None:
        """A comment that says nothing, blank or only spaces, is dropped at the send rather than sent: what it's on never hears of it, and it leaves the draft, while what was said goes trimmed."""
        blank = by.any(Blank).text()
        words = f" said {by.any(Words).words} "
        started = await by.started(noted(1))
        page = await opened(started)
        for comment in [
            Comment(id="blank", on=quoted("note-1"), words=blank),
            Comment(id="said", on=quoted("note-1"), words=words),
        ]:
            await page.say(Write(comment=comment))
        await page.say(Send())
        sent = await ended(page)
        assert sent.delivered.went == ["said"]
        assert sent.delivered.stayed == []
        assert sent.drafted.comments == []
        assert await taken(started) == [words.strip()]
        await page.leave()

    @lup.scenario
    async def a_part_sent_leaves_the_draft_as_it_goes_whatever_is_slow(
        self, by: Testing
    ) -> None:
        """Each part of a send leaves the draft each page holds as soon as it went, a slow part (a comment the pile holds until it's released) holding up no other: a note cleared shows as cleared while the comment still waits."""
        words = by.any(Words).words
        started = await by.started(noted(2, holding=True))
        page = await opened(started)
        await page.say(
            Write(
                comment=Comment(id="slow", on=quoted("note-1"), words=f"said {words}")
            )
        )
        clearing = Clearing(number=2)
        await page.say(
            Mark(
                marked=Marked(
                    id="fast",
                    on=quoted("note-2"),
                    offer=Offer.of(NotesPart.clear, clearing),
                )
            )
        )
        await page.say(Send())
        while not isinstance(told := await heard(page), Drafted) or any(
            each.id == "fast" for each in told.draft.marks
        ):
            assert not isinstance(told, Delivered), "the send ended before the mark"
        assert [each.id for each in told.draft.comments] == ["slow"]
        assert await gone(started) == [2]
        released = await started.run("notes", "release", PileOf(pile="p"), Operator())
        assert isinstance(released, Accepted)
        sent = await delivered(page)
        assert sorted(sent.went) == ["fast", "slow"]
        await page.leave()

    @lup.scenario
    async def each_comment_is_taken_once_however_sends_and_writes_meet(
        self, by: Testing
    ) -> None:
        """A comment written while a send runs stays in the draft for the next send rather than being lost, and two pages sending at once send each comment once."""
        words = by.any(Words).words
        started = await by.started(noted(1, holding=True))
        first = await opened(started)
        second = await opened(started)
        await first.say(
            Write(
                comment=Comment(id="sent", on=quoted("note-1"), words=f"first {words}")
            )
        )
        await first.say(Send())
        await second.say(
            Write(
                comment=Comment(
                    id="later", on=quoted("note-1"), words=f"second {words}"
                )
            )
        )
        await second.say(Send())
        released = await started.run("notes", "release", PileOf(pile="p"), Operator())
        assert isinstance(released, Accepted)
        sends = [await delivered(first), await delivered(second)]
        assert sorted(part for each in sends for part in each.went) == ["later", "sent"]
        assert all(each.stayed == [] for each in sends)
        assert sorted(await taken(started)) == sorted(
            [f"first {words}".strip(), f"second {words}".strip()]
        )
        third = await opened(started, drafted=False)
        drafted = await heard(third)
        assert isinstance(drafted, Drafted)
        assert drafted.draft.comments == []
        for page in [first, second, third]:
            await page.leave()

    @lup.scenario
    async def a_comment_on_what_changed_goes_at_the_second_send(
        self, by: Testing
    ) -> None:
        """A comment on a block whose version changed since it was written stays at the first send, saying so, while the rest goes; sent again as it is, it goes."""
        words = f"said {by.any(Words).words}"
        started = await by.started(noted(1))
        page = await opened(started)
        stale = quoted("note-1").model_copy(update={"version": "as it was"})
        await page.say(Write(comment=Comment(id="stale", on=stale, words=words)))
        await page.say(Send())
        first = await ended(page)
        assert first.delivered.stayed == ["stale"]
        assert [each.warned for each in first.drafted.comments] == [True]
        assert await taken(started) == []
        await page.say(Send())
        second = await ended(page)
        assert second.delivered.went == ["stale"]
        assert second.drafted.comments == []
        assert await taken(started) == [words.strip()]
        await page.leave()

    @lup.scenario
    async def a_part_held_back_stays_through_sends_and_goes_once_let_go(
        self, by: Testing
    ) -> None:
        """A comment the operator holds back stays in the draft as it is through every send, while the rest goes; let go, it goes at the next."""
        words = f"said {by.any(Words).words}"
        sends = by.any(Drawn).notes % 3 + 1
        started = await by.started(noted(1))
        page = await opened(started)
        held = Comment(id="held", on=quoted("note-1"), words=words, held=True)
        await page.say(Write(comment=held))
        for _ in range(sends):
            await page.say(Send())
            sent = await ended(page, Draft(comments=[held]))
            assert sent.delivered.held == ["held"]
            assert sent.drafted.comments == [held]
        assert await taken(started) == []
        await page.say(Write(comment=held.model_copy(update={"held": False})))
        await page.say(Send())
        sent = await ended(page)
        assert sent.delivered.went == ["held"]
        assert await taken(started) == [words.strip()]
        await page.leave()

    @lup.scenario
    async def every_block_answered_carries_a_version_of_what_it_shows(
        self, by: Testing
    ) -> None:
        """Every block a view answers carries a version, the core working one out where the module gives none: the same while the block shows the same, another once it shows something else."""
        notes = by.any(Drawn).notes
        started = await by.started(noted(notes))
        renamed = await by.started(noted(notes, titled="memo"))
        versions = [await versioned(each) for each in [started, started, renamed]]
        assert all(version is not None for version in versions[0])
        assert versions[0] == versions[1]
        assert all(
            one != other for one, other in zip(versions[0], versions[2], strict=True)
        )

    @lup.scenario
    async def a_comment_reaches_its_party_whoever_takes_it(self, by: Testing) -> None:
        """A comment on a block offering none of its own goes through the inbox to the party the block reaches, or the fold its view was read under does, or to the No agent pile where none does; one the operator sent elsewhere goes there instead of to what its block offers."""
        words = f"said {by.any(Words).words}".strip()
        started = await by.started(noted(1))
        page = await opened(started)
        reaching = Viewing(module="notes", view="reaching", given={"pile": "p"})
        comments = [
            Comment(
                id="reaches",
                on=Quote(viewing=reaching, block="reaches", lines=["what p reaches"]),
                words=f"{words} 1",
            ),
            Comment(
                id="alone",
                on=Quote(
                    viewing=reaching, block="alone", lines=["what reaches no one"]
                ),
                words=f"{words} 2",
            ),
            Comment(
                id="under",
                on=Quote(
                    viewing=Viewing(module="notes", view="note", given={"number": 1}),
                    block="text-1",
                    lines=["note 1"],
                    within=[Within(viewing=pile_of("p"), block="note-1")],
                ),
                words=f"{words} 4",
            ),
            Comment(
                id="chosen",
                on=quoted("note-1"),
                words=f"{words} 3",
                to=Pile(repository="harness", path="chosen").model_dump(mode="json"),
            ),
        ]
        for comment in comments:
            await page.say(Write(comment=comment))
        await page.say(Send())
        sent = await delivered(page)
        assert sorted(sent.went) == ["alone", "chosen", "reaches", "under"]
        assert await taken(started) == []
        for pile, said in [
            ("notes/p", "1"),
            ("no-agent", "2"),
            ("chosen", "3"),
            ("notes/note-1", "4"),
        ]:
            answered = await started.view(
                "inbox", "party", PartyOf(repository="harness", name=pile), Operator()
            )
            assert isinstance(answered, Accepted)
            assert isinstance(answered.output, Blocks)
            assert any(
                isinstance(each, Markdown) and each.text == f"{words} {said}"
                for each in answered.output.every()
            )
        await page.leave()

    @lup.scenario
    async def every_page_is_told_the_review_as_the_draft_changes(
        self, by: Testing
    ) -> None:
        """Every page open, the one that changed the draft among them, is told the review as the draft changes: a fold for each place its parts go, a part held back staying in its place, unticked."""
        words = f"said {by.any(Words).words}".strip()
        started = await by.started(noted(1))
        first = await opened(started)
        second = await opened(started)
        comment = Comment(id="c", on=quoted("note-1"), words=words)
        await first.say(Write(comment=comment))
        for page in [first, second]:
            review = await reviewed(page)
            assert list(parts_in(review).values()) == [["c"]]
        await first.say(Write(comment=comment.model_copy(update={"held": True})))
        for page in [first, second]:
            review = await reviewed(page)
            assert list(parts_in(review).values()) == [["c"]]
        await first.leave()
        await second.leave()

    @lup.scenario
    async def a_page_is_answered_while_the_draft_is_reviewed(self, by: Testing) -> None:
        """A page is told the draft, and answered each view it watches, while the draft's review is still being laid out, as the draft changes and as the page opens; the review follows once it's laid out: a mark on a view slow to answer holds up its review alone."""
        started = await by.started(noted(1))
        marking = await opened(started)
        watching = await opened(started)
        held = Viewing(module="notes", view="held", given={"pile": "p"})
        mark = Marked(
            id="m",
            on=Quote(viewing=held, block="note-1", lines=["note 1"]),
            offer=Offer.of(NotesPart.clear, Clearing(number=1)),
        )
        await marking.say(Mark(marked=mark))
        drafted = await heard(watching)
        assert isinstance(drafted, Drafted)
        assert [each.id for each in drafted.draft.marks] == ["m"]
        opening = await started.dashboard()
        await opening.say(Hello(token=opening.token))
        assert isinstance(await heard(opening), Opened)
        drafted = await heard(opening)
        assert isinstance(drafted, Drafted)
        assert [each.id for each in drafted.draft.marks] == ["m"]
        for page in [watching, opening]:
            await page.say(Watch(watch=1, viewing=pile_of("p")))
            answered = await page.told()
            assert isinstance(answered, Answered), answered
            assert answered.watch == 1
        released = await started.run("notes", "release", PileOf(pile="p"), Operator())
        assert isinstance(released, Accepted)
        for page in [watching, opening]:
            review = await reviewed(page)
            assert list(parts_in(review).values()) == [["m"]]
        for page in [marking, watching, opening]:
            await page.leave()


class Picked(Model):
    """A number the page picks to watch a view under."""

    watch: int


class Garbage(Model):
    """Text a page might send, which, said after words that aren't JSON, no frame reads as."""

    text: str


class Counted(Model):
    """How many notes the pile holds, the last one's mark held back."""

    count: int = Field(ge=1, le=4)


class Words(Model):
    """What a comment says."""

    words: str


class Blank(Model):
    """A comment that says nothing: so many line breaks, then so many spaces."""

    breaks: int = Field(ge=0, le=3)
    spaces: int = Field(ge=0, le=5)

    def text(self) -> str:
        """Return the comment's text."""
        return "\n" * self.breaks + " " * self.spaces


async def opened(started: Started, *, drafted: bool = True) -> Page:
    """Open a page of `started`'s dashboard, its token said, told it's opened, and, where `drafted`, the draft and its review too."""
    page = await started.dashboard()
    await page.say(Hello(token=page.token))
    assert isinstance(await heard(page), Opened)
    if drafted:
        assert isinstance(await page.told(), Drafted)
        assert isinstance(await page.told(), Reviewed)
    return page


async def heard(page: Page) -> Told | None:
    """Return what `page` is told next but a review, which every change of the draft tells it; none once it's gone."""
    while isinstance(told := await page.told(), Reviewed):
        pass
    return told


async def reviewed(page: Page) -> Blocks:
    """Read what `page` is told until it's told the review, and return it."""
    while not isinstance(told := await page.told(), Reviewed):
        assert told is not None, "the page was told nothing more before the review"
    return told.review


def parts_in(review: Blocks) -> dict[str, list[str]]:
    """Return the parts a review shows, by the id of the fold of where they go: each part's id, in order."""
    places = review.blocks
    return {
        place.id: [
            each.id
            for each in (place.content if isinstance(place.content, list) else [])
        ]
        for place in places
        if isinstance(place, Fold)
    }


class Ended(Model):
    """What a page is told of a send until it ends: the draft as the send left it, and what came of the send."""

    drafted: Draft
    delivered: Delivered


async def ended(page: Page, before: Draft | None = None) -> Ended:
    """Read what `page` is told until its send is delivered, and return what came of it and the draft the last part sent left, else, where no part went, `before`, the draft the page held before."""
    drafted = Draft() if before is None else before
    while not isinstance(told := await heard(page), Delivered):
        assert told is not None, "the page was told nothing more before its send ended"
        if isinstance(told, Drafted):
            drafted = told.draft
    return Ended(drafted=drafted, delivered=told)


async def delivered(page: Page) -> Delivered:
    """Read what `page` is told until its send is delivered, and return what was."""
    while not isinstance(told := await heard(page), Delivered):
        assert told is not None, (
            "the page was told nothing more before its send was delivered"
        )
    return told


async def taken(started: Started) -> list[str]:
    """Return what each comment the pile took said, as its `taken` view shows it."""
    answered = await started.view("notes", "taken", PileOf(pile="p"), Operator())
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Blocks)
    return [
        "".join(span.text for span in each.spans)
        for each in answered.output.blocks
        if isinstance(each, Line)
    ]


async def gone(started: Started) -> list[int]:
    """Return the number of each note the pile cleared, as its `gone` view shows it."""
    answered = await started.view("notes", "gone", PileOf(pile="p"), Operator())
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Blocks)
    return [
        int("".join(span.text for span in each.spans))
        for each in answered.output.blocks
        if isinstance(each, Line)
    ]


async def dropped(started: Started) -> list[str]:
    """Return each note the pile dropped and why, as its `drops` view shows it."""
    answered = await started.view("notes", "drops", PileOf(pile="p"), Operator())
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Blocks)
    return [
        "".join(span.text for span in each.spans)
        for each in answered.output.blocks
        if isinstance(each, Line)
    ]


async def looked(started: Started) -> list[int]:
    """Return the number of each note that's been on the operator's screen, as the pile's `seen` view shows it."""
    answered = await started.view("notes", "seen", PileOf(pile="p"), Operator())
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Blocks)
    return [
        int("".join(span.text for span in each.spans))
        for each in answered.output.blocks
        if isinstance(each, Line)
    ]


async def versioned(started: Started) -> list[str | None]:
    """Return the version of every block the pile's view answers, in the order they're shown."""
    answered = await started.view("notes", "pile", PileOf(pile="p"), Operator())
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Blocks)
    return [block.version for block in answered.output.every()]


def pile_of(pile: str) -> Viewing:
    """Return the view of the pile `pile`, the dashboard's document."""
    return Viewing(module="notes", view="pile", given={"pile": pile})


def quoted(block: str) -> Quote:
    """Return a quote of the block `block` of the pile's view."""
    pile = Viewing(module="notes", view="pile", given={"pile": "p"})
    return Quote(viewing=pile, block=block, lines=["note 1"])


HOSTED = """
from lup import Modules, Project
from lup.machine.module import Hosting

project = Project(modules=Modules.default().add(Hosting()))
"""
"""The home repository's declaration, as lup's own declares it: the core and
the machine's hosting, whose `Containers` builds the page."""

type Stage = Literal["install", "generated", "build"]
"""A word of each of a page's build steps, as podman is asked to run it: pnpm
installing, the types generated, and vite writing the page."""


class Failing(Model):
    """The step of a page's build that fails."""

    stage: Stage


class Source(Model):
    """A page's source as a promise draws it: its `package.json`, and some files, one in a directory."""

    files: list[str] = []
    nested: str = ""

    def written(self, root: Path) -> Path:
        """Write the source under `root`, and return where it is."""
        (root / "src").mkdir(parents=True)
        (root / "package.json").write_text('{"name": "page"}')
        for number, text in enumerate(self.files):
            (root / f"file-{number}.ts").write_text(text)
        (root / "src" / "main.ts").write_text(self.nested)
        return root


class Mount(Model, extra="ignore"):
    """A directory of the machine's a container mounts, as podman is asked."""

    source: Path
    destination: Path


def mounts(command: list[str]) -> list[Mount]:
    """Return what a run of podman mounts, each `--mount` read as podman reads it: one CSV record of `key=value` fields, the first after the option's own name."""
    return [
        Mount.model_validate(
            {
                pair[-2]: pair[-1]
                for field in next(csv.reader([argument]))
                for pair in [next(csv.reader([field], delimiter="="))]
                if len(pair) >= 2
            }
        )
        for argument in command
        if argument.startswith("--mount=type=bind")
    ]


def mounted(command: list[str], destination: Path) -> Path:
    """Return the directory of the machine's a run of podman mounts at `destination`."""
    return next(
        each.source for each in mounts(command) if each.destination == destination
    )


def runs(started: Started) -> list[list[str]]:
    """Return each run of a container podman was asked for."""
    return [each for each in started.ran("podman") if each and each[0] == "run"]


class Building(lup.MutableModel, Responding):
    """podman as a promise stands it in for a page's build: the image there or not, each step run, the page written where the last step writes it, and one step failing where `failing` names it."""

    there: bool = False
    failing: Stage | None = None

    def answered(self, arguments: list[str], given: bytes | None) -> Answering | None:
        """Answer each run as podman would, a step by what it runs."""
        del given
        match arguments:
            case ["version", *_]:
                return Answering(output="6.1.0\n")
            case ["image", "exists", *_]:
                return Answering(status=0 if self.there else 1)
            case ["pull", *_] | ["build", *_]:
                return Answering()
            case ["run", *_]:
                return self.stepped(arguments)
            case _:
                return None

    def stepped(self, arguments: list[str]) -> Answering:
        """Answer one step run in a container: failed where it's the one `failing` names, the page written by the last."""
        stage = next(each for each in get_args(Stage.__value__) if each in arguments)
        if stage == self.failing:
            return Answering(status=1, output="ERR_PNPM step failed\n")
        if stage == "build":
            out = mounted(arguments, Path("/var/lup/out"))
            (out / "index.html").write_text("<!doctype html>")
            (out / "assets").mkdir()
        return Answering(output=f"{stage} done\n")


async def page_of(started: Started, source: Path) -> Accepted | Refused:
    """Ask the machine's `Pages` for the page built from `source`."""
    return await started.serve(
        "page",
        {"source": str(source), "described": "{}"},
        lup.Machine(),
    )


def built_at(answered: Accepted) -> Path:
    """Return where the page `Pages` answered is."""
    return Path(json.loads(answered.answer())["path"])


class PagesPromises(Part):
    """What the operator can count on of the dashboard's page, as the machine builds it."""

    @lup.scenario
    async def a_page_is_built_once_for_what_it_is_built_from(self, by: Testing) -> None:
        """A page is built once for what it's built from: asked again for the same source, the page already built is answered and nothing runs; a file of the source changed, it's built again, elsewhere."""
        drawn = by.any(Source)
        started = await by.started(
            Repository(declaration=HOSTED),
            programs={"podman": Building(there=by.any(bool))},
            machine=True,
        )
        with tempfile.TemporaryDirectory() as scratch:
            source = drawn.written(Path(scratch) / "page")
            first = await page_of(started, source)
            assert isinstance(first, Accepted)
            built = built_at(first)
            assert (built / "index.html").is_file()
            ran = len(runs(started))
            again = await page_of(started, source)
            assert isinstance(again, Accepted)
            assert built_at(again) == built
            assert len(runs(started)) == ran
            (source / "src" / "main.ts").write_text(f"{drawn.nested}, changed")
            changed = await page_of(started, source)
            assert isinstance(changed, Accepted)
            assert built_at(changed) != built
            assert (built_at(changed) / "index.html").is_file()
            assert (built / "index.html").is_file()

    @lup.scenario
    async def a_failed_step_leaves_no_page_and_says_where_its_log_is(
        self, by: Testing
    ) -> None:
        """Where a step of the build fails, no page is left, nor what the build worked in, and the refusal names the step and the log holding everything it said."""
        failing = by.any(Failing).stage
        started = await by.started(
            Repository(declaration=HOSTED),
            programs={"podman": Building(failing=failing)},
            machine=True,
        )
        with tempfile.TemporaryDirectory() as scratch:
            source = by.any(Source).written(Path(scratch) / "page")
            refused = await page_of(started, source)
        assert isinstance(refused, Refused)
        reason = refused.rejection.reason
        assert failing in reason
        log = mounted(runs(started)[-1], Path("/var/lup/page")).with_suffix(".log")
        assert str(log) in reason
        assert "ERR_PNPM step failed" in log.read_text()
        assert [each.name for each in log.parent.iterdir()] == [log.name]

    @lup.scenario
    async def a_build_mounts_only_what_it_works_in(self, by: Testing) -> None:
        """A build's containers mount only directories of its own, its copy of the source among them, never the source itself nor anything else of the machine's."""
        started = await by.started(
            Repository(declaration=HOSTED),
            programs={"podman": Building()},
            machine=True,
        )
        with tempfile.TemporaryDirectory() as scratch:
            source = by.any(Source).written(Path(scratch) / "page")
            built = await page_of(started, source)
        assert isinstance(built, Accepted)
        own = built_at(built).parent.parent
        mounted_from = [each.source for run in runs(started) for each in mounts(run)]
        assert mounted_from
        assert all(each.is_relative_to(own) for each in mounted_from)
        assert all(not each.is_relative_to(source) for each in mounted_from)

    @lup.scenario
    async def a_source_without_a_package_builds_nothing(self, by: Testing) -> None:
        """A source holding no `package.json` is refused, and podman never runs a build."""
        started = await by.started(
            Repository(declaration=HOSTED),
            programs={"podman": Building()},
            machine=True,
        )
        with tempfile.TemporaryDirectory() as scratch:
            refused = await page_of(started, Path(scratch))
        assert isinstance(refused, Refused)
        assert runs(started) == []
