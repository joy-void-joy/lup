"""The command line's promises: what someone typing on it, the operator in their terminal or an agent in their room, can count on.

Each is checked through the harness over the example modules defined here,
words typed as a party types them (`Started.typed`), what it did read from
what it answers: what its help listed, the call it made, what it printed and
how it ended, never the words of its help or of a refusal (`README.md` here,
*Promises*).
"""

import json
from pathlib import Path
from typing import Annotated, ClassVar, Literal

from pydantic import Field

import lup
from lup import (
    Agent,
    Blocks,
    Common,
    Declaration,
    Done,
    Line,
    Model,
    Module,
    Modules,
    Operator,
    Part,
    Parts,
    Project,
    ProjectError,
    Repository,
    Verb,
    Verbs,
)
from lup.core.testing import (
    Accepted,
    Answering,
    Answers,
    Scripted,
    Started,
    Testing,
    TypedIn,
    raises,
)
from lup.inbox import Inboxed, Nothing
lazy from lup import Core


class Jotted(Done):
    """A jot, as it's typed: its text an argument, the rest options; and as it's answered, what was jotted."""

    line: ClassVar[str] = "jotted {text}"
    text: str
    loud: bool = False
    tags: list[str] = []
    shade: Literal["dark", "light"] = "dark"
    times: int = Field(default=1, ge=1, le=9)


class PileOf(Model):
    """Which pile of jots to show."""

    pile: str


class Count(Model):
    """How many jots were made."""

    jotted: int


class Asking(Model):
    """Nothing to give."""


class Clearing(Model):
    """Which jot to clear."""

    number: int = Field(ge=0, le=99)


class Cleared(Done):
    """A jot cleared."""

    line: ClassVar[str] = "cleared {number}"
    number: int


class Sealed(Done):
    """A jot sealed."""

    line: ClassVar[str] = "sealed {number}"
    number: int


class Stamped(Done):
    """A jot stamped."""

    line: ClassVar[str] = "stamped {number}"
    number: int


class Posting(Done):
    """A jot posted to a repository's board, kept where git keeps the repository, by its declaration: each filled from where it's typed, where it's left out."""

    line: ClassVar[str] = "posted {text} to {repository}"
    text: str
    repository: Repository
    common: Common
    declaration: Declaration = Path("lup_project.py")


type Named = Literal["harmon", "lup-next.git", "story_2"]
"""A repository's name, as lup takes one."""


class Typing(Model):
    """Where a promise types: in a repository's worktree, or outside any, and another repository it names."""

    within: Named | None
    other: Named
    """Another repository, which `-r` names."""


class Noting(Model):
    """A note to keep, each field asked at a terminal where it's left out."""

    title: Annotated[str, lup.Ask("What's it about?", hint="a few words")]
    shade: Annotated[
        Literal["dark", "light"],
        lup.Ask("Which shade?", choices={"dark": "for nights", "light": "for days"}),
    ] = "dark"
    tags: Annotated[
        list[Literal["work", "home"]],
        lup.Ask("Which tags?", when={"shade": "light"}),
    ] = []
    code: lup.Hidden = ""
    """Its code, hidden."""


class Noted(Done):
    """A note kept."""

    line: ClassVar[str] = "noted {title}"
    title: str
    shade: str
    tags: list[str]


class Jotting(Part, project=True):
    """Jots, made by the operator or an agent, cleared by the operator alone."""

    jotted: int = 0

    @lup.command
    async def jot_down(self, jotted: Jotted, by: Agent | Operator) -> Jotted:
        """Jot something down, answering what was jotted."""
        self.jotted += 1
        return jotted

    @lup.command
    async def clear(self, clearing: Clearing, by: Operator) -> Cleared:
        """Clear a jot."""
        return Cleared(number=clearing.number)

    @lup.command
    async def post(self, posting: Posting, by: Operator) -> Posting:
        """Post a jot to a repository's board."""
        return posting

    @lup.command
    async def note(self, noting: Noting, by: Agent | Operator) -> Noted:
        """Keep a note, asked for what's left out at a terminal."""
        return Noted(title=noting.title, shade=noting.shade, tags=list(noting.tags))

    @lup.tool(reads=True)
    async def count(self, _asking: Asking) -> Count:
        """Say how many jots were made."""
        return Count(jotted=self.jotted)

    @lup.view
    async def pile(self, of: PileOf) -> Blocks:
        """Show a pile of jots."""
        return Blocks.of(Line.of("1", of.pile), Line.of("2", "the end"))


class Jot(Module):
    """Jots in piles, typed at by the command line's promises."""

    name = "jot"
    parts: Parts = Parts.of(Jotting)


class Sealing(Part, project=True):
    """What only the operator runs."""

    @lup.command
    async def seal(self, clearing: Clearing, by: Operator) -> Sealed:
        """Seal a jot."""
        return Sealed(number=clearing.number)


class Seal(Module):
    """Sealing jots: a module with nothing an agent may run."""

    name = "seal"
    parts: Parts = Parts.of(Sealing)


class Stamping(Part, project=True):
    """A command a project adds to the core, as the core's own are typed: at `lup`'s top level."""

    @lup.command
    async def stamp(self, clearing: Clearing, by: Operator) -> Stamped:
        """Stamp a jot."""
        return Stamped(number=clearing.number)


class Stamp(Module):
    """A module named as a command of the core's is typed."""

    name = "stamp"


class Tallied(Done):
    """Which lup answered a tally, and who it was for."""

    line: ClassVar[str] = "tallied where {where}, for {by}"
    where: str
    by: str


class Tallying(Part, project=True):
    """Tallies, one run where it's typed and one carried to where the project runs."""

    module: Tally

    @lup.command(here=True)
    async def tally(self, _asking: Asking, by: Agent | Operator) -> Tallied:
        """Tally the worktree it's typed in."""
        return Tallied(where=self.module.where, by=type(by).__name__)

    @lup.command
    async def peek(self, _asking: Asking, by: Agent | Operator) -> Tallied:
        """Peek at the tally where the project runs."""
        return Tallied(where=self.module.where, by=type(by).__name__)


class Tally(Module):
    """Tallying, where it's typed and where the project runs.

    A module with a command run where it's typed, saying which lup answers.
    """

    name = "tally"
    where: str = "machine"
    """Which lup this is, as its tallies say."""
    parts: Parts = Parts.of(Tallying)


class Recounted(Done):
    """The jots counted again."""

    line: ClassVar[str] = "counted {count} again"
    count: int


class Recounting(Part, project=True):
    """A verb of the module's own, run with nothing cited."""

    @lup.command(verb="recount", says="count them again", alone=True)
    async def recount(self, _asking: Asking, by: Agent | Operator) -> Recounted:
        """Count the jots again."""
        return Recounted(count=0)


class Recount(Module):
    """Recounting: a module declaring a verb of its own."""

    name = "recounting"
    verbs: Verbs = Verbs.of(Verb(name="recount", says="Count the jots again."))
    parts: Parts = Parts.of(Recounting)


class Unheard(Part, project=True):
    """A command offered under a verb nobody declares."""

    @lup.command(verb="unheard", says="do it")
    async def unheard(self, _asking: Asking, by: Operator) -> Recounted:
        """Do what nobody declares."""
        return Recounted(count=0)


class Unheards(Module):
    """A module whose command names a verb no module declares."""

    name = "unheards"
    parts: Parts = Parts.of(Unheard)


class Twice(Module):
    """A second module running `recount` with nothing cited."""

    name = "twice"
    parts: Parts = Parts.of(Recounting)


class Finished(Module):
    """A module named as one of the core's verbs."""

    name = "done"


class Inking(Model):
    """A note to press."""

    text: Literal["proof", "final"] = "proof"


class Inked(Done):
    """A note pressed."""

    line: ClassVar[str] = "pressed {text}"
    text: str


class Pressing(Part, project=True):
    """A press, run as a program, its steps said as it works."""

    press: lup.Program = lup.Program(name="press")

    @lup.command
    async def press_note(self, inking: Inking, by: Agent | Operator) -> Inked:
        """Press a note, saying each step as it goes."""
        await lup.saying("inking")
        await self.press.ran(inking.text, relayed=True)
        await lup.saying("drying")
        return Inked(text=inking.text)


class Pressroom(Module):
    """A press saying its steps as it works."""

    name = "pressroom"
    parts: Parts = Parts.of(Pressing)


PRESS = Scripted(answers=[Answering(output="one\ntwo\n")])
"""The press, as a promise stands it in: two lines printed."""


def jotting() -> Project:
    """Return a project of lup's default modules, the jots and the seal."""
    return Project(modules=Modules.default().add(Jot(), Seal()))


def stamping() -> Project:
    """Return a project of lup's default modules, the core given a command of the project's own, the jots and the seal."""
    return Project(
        modules=Modules.default()
        .edit(Core(parts=Parts().add(Stamping)), why="a command typed at the top")
        .add(Jot(), Seal())
    )


def words(jotted: Jotted, *, data: bool = False) -> list[str]:
    """Return the words that type `jotted` for `jot down`, each option given its value in its own word, and the text after `--`, so no value reads as an option; with `data`, asking for what it answers as JSON."""
    return [
        "jot",
        "jot-down",
        *(["--json"] if data else []),
        *(["--loud"] if jotted.loud else []),
        *(f"--tags={each}" for each in jotted.tags),
        f"--shade={jotted.shade}",
        f"--times={jotted.times}",
        "--",
        jotted.text,
    ]


async def placed(started: Started) -> Inboxed:
    """Read the harness's project's inbox, as its own code does."""
    read = await started.serve(
        "standing", Nothing(), lup.Codebase(repository=started.repository)
    )
    assert isinstance(read, Accepted)
    return Inboxed.model_validate_json(read.answer())


class Quoted(Model):
    """The lines a comment quotes, as it's sent, and where they start among the block's, from 0."""

    lines: list[str] = []
    line: int = 0


class Telling(Model):
    """What a promise tells a pile, what it answers to a line of that, and why it declines what it opened."""

    words: Literal["an idea", "two ideas,\none a line"] = "an idea"
    reply: str = Field(min_length=1)
    why: str = Field(min_length=1)


class CommandLinePromises(Part):
    """What someone typing on the command line can count on."""

    @lup.scenario
    async def a_verb_runs_what_the_cited_block_offers(self, by: Testing) -> None:
        """`lup <verb> <thing>` runs what the thing's block offers under the verb, given what the block gives it and the words said with it: telling a pile opens a concern in it, and declining that concern declines it, the words its reason; a verb the block offers nothing under, or words a command takes none of, are refused, and nothing runs. `show` reads the view the block opens."""
        telling = by.any(Telling)
        started = await by.started(jotting())
        piled = await started.run(
            "inbox",
            "pile",
            {"repository": started.repository, "path": "ideas"},
            Operator(),
        )
        assert isinstance(piled, Accepted), piled
        told = await started.typed(
            ["tell", "@ideas", "--json", "--", telling.words], Operator()
        )
        assert told.status == 0, told.error
        item = json.loads(told.output)["comment"]
        lines = telling.words.splitlines()
        quoting = await started.typed(
            ["tell", f"@{item}", f"--lines={len(lines)}", "--", telling.reply],
            Operator(),
        )
        assert quoting.status == 0, quoting.error
        assert quoting.call is not None
        quoted = Quoted.model_validate(quoting.call.given)
        assert quoted.lines == [lines[-1]]
        assert quoted.line == len(lines) - 1
        shown = await started.typed(["show", "@ideas"], Operator())
        assert shown.status == 0, shown.error
        assert shown.call is not None
        assert shown.call.kind == "view"
        concerns = (await placed(started)).concerns
        [concern] = [each for each in concerns if each.holder == "@ideas"]
        cited = f"@{concern.number}"
        unoffered = await started.typed(["toggle", cited], Operator())
        wordy = await started.typed(["done", cited, "--", telling.why], Operator())
        assert unoffered.status != 0
        assert wordy.status != 0
        [still] = [
            each
            for each in (await placed(started)).concerns
            if each.number == concern.number
        ]
        assert not still.cleared
        assert not still.declined
        declined = await started.typed(
            ["decline", cited, "--", telling.why], Operator()
        )
        assert declined.status == 0, declined.error
        [after] = [
            each
            for each in (await placed(started)).concerns
            if each.number == concern.number
        ]
        assert after.declined

    @lup.scenario
    async def a_verb_with_nothing_cited_runs_its_command_alone(
        self, by: Testing
    ) -> None:
        """A verb typed with nothing cited runs the command it runs alone, which a module declaring its own verb may give; one with none such is refused, and nothing runs."""
        started = await by.started(
            Project(modules=Modules.default().add(Jot(), Recount()))
        )
        party = by.any(Agent) if by.any(bool) else Operator()
        top = await started.typed(["--help"], party)
        assert top.listed is not None
        assert "recount" in top.listed
        recounted = await started.typed(["recount", "--json"], party)
        assert recounted.status == 0, recounted.error
        assert recounted.call is not None
        assert recounted.call.kind == "command"
        assert Recounted.model_validate_json(recounted.output).count == 0
        uncited = await started.typed(["done"], Operator())
        assert uncited.status != 0

    @lup.scenario
    async def a_verb_is_declared_and_typed_alone(self, by: Testing) -> None:
        """A command's verb is one a module declares, at most one command of a project is what a verb runs with nothing cited, and no module is named as a verb is typed: each else is refused as the declaration resolves, naming it."""
        for modules, about in [
            (Modules.default().add(Unheards()), "unheard"),
            (Modules.default().add(Recount(), Twice()), "recount"),
            (Modules.default().add(Finished()), "done"),
        ]:
            with raises(ProjectError) as refused:
                await by.started(Project(modules=modules))
            assert about in refused.raised().about

    @lup.scenario
    async def an_offering_names_the_party_its_command_takes(self, by: Testing) -> None:
        """A command a module offers on another module's block is offered on the party its model takes, in its one field typed as one; a command taking none, or not given a verb, is refused as the offering is made."""
        del by
        with raises(lup.DoorError):
            lup.Offering.of(Recounting.recount)
        with raises(lup.DoorError):
            lup.Offering.of(Jotting.jot_down)

    @lup.scenario
    async def what_words_leave_out_is_asked_at_a_terminal(self, by: Testing) -> None:
        """Where someone at a terminal can answer, each field left out that's marked to be asked is asked in its model's order, by its question, but one asked only after an answer another field wasn't given; the call carries the answers. Typed in full, nothing is asked. With nobody to ask, as an agent's or a script's typing, a field the command needs is refused as the words are read, and nothing runs."""
        light = by.any(bool)
        started = await by.started(jotting())
        answers = Answers(
            answers={
                "What's it about?": "milk",
                "Which shade?": "light" if light else "dark",
                "Which tags?": ["home"],
                "Its code, hidden.": "1234",
            }
        )
        asked = await started.typed(["jot", "note"], Operator(), answers=answers)
        assert asked.status == 0, asked.error
        questions = [each.question for each in answers.asked_questions]
        expected = [
            "What's it about?",
            "Which shade?",
            *(["Which tags?"] if light else []),
            "Its code, hidden.",
        ]
        assert questions == expected
        assert asked.call is not None
        noted = Noting.model_validate(asked.call.given)
        assert noted.title == "milk"
        assert noted.tags == (["home"] if light else [])
        whole = Answers()
        typed = await started.typed(
            ["jot", "note", "--json", "--shade=dark", "milk"], Operator(), answers=whole
        )
        assert typed.status == 0, typed.error
        assert not whole.asked_questions
        nobody = await started.typed(["jot", "note"], by.any(Agent))
        assert nobody.call is None
        assert nobody.status != 0

    @lup.scenario
    async def tools_are_typed_under_tool(self, by: Testing) -> None:
        """A tool is typed under `tool`, by whoever may call it, never at the top level nor under its module's name."""
        started = await by.started(jotting())
        agent = by.any(Agent)
        top = await started.typed(["--help"], agent)
        tools = await started.typed(["tool", "--help"], agent)
        jot = await started.typed(["jot", "--help"], agent)
        assert top.listed is not None
        assert tools.listed is not None
        assert jot.listed is not None
        assert "tool" in top.listed
        assert "count" in tools.listed
        assert "count" not in top.listed
        assert "count" not in jot.listed

    @lup.scenario
    async def help_lists_only_what_the_party_may_run(self, by: Testing) -> None:
        """The help lists the modules with something the party typing may run by its name, and, under a module, its commands and views their `by` admits: the operator's commands for the operator, an agent's for an agent, a view for both."""
        started = await by.started(jotting())
        agent = by.any(Agent)
        top = await started.typed(["--help"], Operator())
        assert top.listed is not None
        assert all(each in top.listed for each in ["jot", "seal"])
        theirs = await started.typed(["--help"], agent)
        assert theirs.listed is not None
        assert "jot" in theirs.listed
        assert "seal" not in theirs.listed
        operators = await started.typed(["jot", "--help"], Operator())
        agents = await started.typed(["jot"], agent)
        assert operators.listed is not None
        assert agents.listed is not None
        assert all(each in operators.listed for each in ["jot-down", "clear", "pile"])
        assert "count" not in operators.listed
        assert all(each in agents.listed for each in ["jot-down", "pile"])
        assert "clear" not in agents.listed
        assert all(each.status == 0 and each.call is None for each in [top, agents])

    @lup.scenario
    async def an_agent_cant_run_the_operators_command(self, by: Testing) -> None:
        """A command for the operator alone, typed by an agent in their room, isn't run: nothing is called, and the line ends failed; typed by the operator, it runs."""
        number = by.any(Clearing).number
        started = await by.started(jotting())
        refused = await started.typed(["jot", "clear", str(number)], by.any(Agent))
        assert refused.call is None
        assert refused.status != 0
        sealed = await started.typed(["seal", "seal", str(number)], by.any(Agent))
        assert sealed.call is None
        ran = await started.typed(["jot", "clear", str(number)], Operator())
        assert ran.call is not None
        assert ran.status == 0

    @lup.scenario
    async def a_missing_argument_is_refused_with_nothing_run(self, by: Testing) -> None:
        """A command typed without an argument it needs is refused as the words are read: nothing is called, nothing changes, nothing is asked for, and the line ends failed."""
        started = await by.started(jotting())
        party = by.any(Agent) if by.any(bool) else Operator()
        typed = await started.typed(["jot", "jot-down"], party)
        assert typed.call is None
        assert typed.status != 0
        counted = await started.call("count", Asking(), by.any(Agent))
        assert isinstance(counted, Accepted)
        assert counted.output == Count(jotted=0)

    @lup.scenario
    async def a_command_prints_what_it_answers(self, by: Testing) -> None:
        """A command's fields are its arguments and options, a flag a `bool`'s and a repeated option a `list`'s, and what it answers is printed: its line, or, with `--json`, its data."""
        jotted = by.any(Jotted)
        agent = by.any(Agent)
        started = await by.started(jotting())
        data = await started.typed(words(jotted, data=True), agent)
        assert data.status == 0
        assert json.loads(data.output) == jotted.model_dump(mode="json")
        number = by.any(Clearing).number
        cleared = await started.typed(["jot", "clear", str(number)], Operator())
        answered = await started.run(
            "jot", "clear", Clearing(number=number), Operator()
        )
        assert isinstance(answered, Accepted)
        assert isinstance(answered.output, Cleared)
        shown = answered.output.shown().text()
        assert cleared.output.splitlines() == shown.splitlines()

    @lup.scenario
    async def a_repository_left_out_is_the_one_typed_in(self, by: Testing) -> None:
        """A field naming a repository, where git keeps it, or its declaration, left out, is the one of the worktree the command line is typed in, and `-r` names another repository; typed outside any worktree, it's refused unless named, and nothing runs."""
        typing = by.any(Typing)
        started = await by.started(jotting())
        within = typing.within
        where = TypedIn(
            directory=Path("/srv/work"),
            repository=within,
            common=None if within is None else Path("/srv") / f"{within}.git",
            declaration=None if within is None else Path(f"{within}_declaration.py"),
        )
        other = Path("/srv") / f"{typing.other}.git"
        left = await started.typed(
            ["jot", "post", "--json", "hi"], Operator(), typed_in=where
        )
        named = await started.typed(
            [
                "jot",
                "post",
                "--json",
                "-r",
                typing.other,
                f"--common={other}",
                "--declaration=lup_declaration.py",
                "hi",
            ],
            Operator(),
            typed_in=where,
        )
        assert named.status == 0
        posted = Posting.model_validate_json(named.output)
        assert (posted.repository, posted.common) == (typing.other, other)
        assert posted.declaration == Path("lup_declaration.py")
        if within is None:
            assert left.call is None
            assert left.status != 0
        else:
            assert left.status == 0
            filled = Posting.model_validate_json(left.output)
            assert (filled.repository, filled.common) == (within, where.common)
            assert filled.declaration == where.declaration

    @lup.scenario
    async def a_view_prints_its_text(self, by: Testing) -> None:
        """A view typed by whoever may read it prints its text, what the operator sees said in lines (`Blocks.text`)."""
        pile = by.any(PileOf)
        started = await by.started(jotting())
        reader = by.any(Agent) if by.any(bool) else Operator()
        typed = await started.typed(["jot", "pile", "--", pile.pile], reader)
        viewed = await started.view("jot", "pile", pile, reader)
        assert isinstance(viewed, Accepted)
        assert isinstance(viewed.output, Blocks)
        assert typed.status == 0
        assert typed.output.splitlines() == viewed.output.text().splitlines()

    @lup.scenario
    async def the_cores_methods_are_typed_at_the_top(self, by: Testing) -> None:
        """The core's tools, commands and views are typed at `lup`'s top level, without its name, and listed there beside the other modules, each typed by its name; the core is never typed by its own."""
        number = by.any(Clearing).number
        started = await by.started(stamping())
        top = await started.typed(["--help"], Operator())
        assert top.listed is not None
        assert all(each in top.listed for each in ["stamp", "jot", "seal"])
        assert "core" not in top.listed
        stamped = await started.typed(["stamp", str(number)], Operator())
        assert stamped.call is not None
        assert stamped.status == 0
        named = await started.typed(["core", "stamp", str(number)], Operator())
        assert named.call is None
        assert named.status != 0
        cleared = await started.typed(["jot", "clear", str(number)], Operator())
        assert cleared.call is not None

    @lup.scenario
    async def a_module_named_as_the_cores_methods_is_refused(self, by: Testing) -> None:
        """A module whose name is typed as one of the core's tools, commands or views is refused as the declaration resolves, naming it: at `lup`'s top level, both would be typed alike."""
        shadowing = stamping().modules.add(Stamp())
        with raises(ProjectError) as refused:
            await by.started(Project(modules=shadowing))
        assert "stamp" in refused.raised().about

    @lup.scenario
    async def what_a_command_says_as_it_works_comes_before_its_answer(
        self, by: Testing
    ) -> None:
        """What a command's method says as it works is said on standard error as it comes, a step a line after the command line's name, its answer after it on standard output; piped, the lines of a program it relays are left out, as a terminal's window leaves them, and with `--json` nothing is said."""
        data = by.any(bool)
        inking = by.any(Inking)
        started = await by.started(
            Project(modules=Modules.default().add(Pressroom())),
            programs={"press": PRESS},
        )
        typed = await started.typed(
            [
                "pressroom",
                "press-note",
                f"--text={inking.text}",
                *(["--json"] if data else []),
            ],
            by.any(Agent) if by.any(bool) else Operator(),
        )
        assert typed.status == 0
        assert typed.error == ("" if data else "lup: inking\nlup: drying\n")
        assert inking.text in typed.output

    @lup.scenario
    async def a_command_marked_here_runs_in_the_worktree_typed_in(
        self, by: Testing
    ) -> None:
        """A command marked to run where it's typed is answered over the declaration of the worktree it's typed in, by the party lup's program on the operator's machine names, while every other call still goes through that program."""
        machine = await by.started(Project(modules=Modules.default().add(Tally())))
        worktree = await by.started(
            Project(modules=Modules.default().add(Tally(where="worktree")))
        )
        party = by.any(Agent) if by.any(bool) else Operator()
        here = await machine.typed(["tally", "tally", "--json"], party, here=worktree)
        through = await machine.typed(["tally", "peek", "--json"], party, here=worktree)
        assert here.status == 0
        assert through.status == 0
        tallied = Tallied.model_validate_json(here.output)
        peeked = Tallied.model_validate_json(through.output)
        assert tallied == Tallied(where="worktree", by=type(party).__name__)
        assert peeked == Tallied(where="machine", by=type(party).__name__)

    @lup.scenario
    async def a_projects_command_offers_its_modules_alone(self, by: Testing) -> None:
        """A project's own command offers the methods of the modules it's given alone, the first's at its top level and the others' typed by their names, never the core's, which are lup's development side."""
        number = by.any(Clearing).number
        started = await by.started(stamping())
        command = ["jot", "seal"]
        top = await started.typed(["--help"], Operator(), command)
        assert top.listed is not None
        assert all(each in top.listed for each in ["jot-down", "clear", "seal"])
        assert all(each not in top.listed for each in ["stamp", "jot", "core"])
        cleared = await started.typed(["clear", str(number)], Operator(), command)
        assert cleared.call is not None
        assert cleared.status == 0
        sealed = await started.typed(["seal", "seal", str(number)], Operator(), command)
        assert sealed.call is not None
        stamped = await started.typed(["stamp", str(number)], Operator(), command)
        assert stamped.call is None
        assert stamped.status != 0
