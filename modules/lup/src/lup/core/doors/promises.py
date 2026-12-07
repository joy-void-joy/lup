"""The doors' promises: what a module's code and its callers can count on of the doors its methods are reached through.

Each is checked through the harness over example modules defined here: started
as a project's declaration starts them, and called as a party calls them. A door
wrong in a way pyright would refuse is written in a declaration's file, as a
project's code reaches lup where pyright doesn't hold it.
"""

import asyncio
from typing import ClassVar, Literal

from pydantic import Field

import lup
from lup import (
    Agent,
    Codebase,
    Declared,
    Model,
    Module,
    Modules,
    MutableModel,
    Operator,
    Part,
    Parts,
    Program,
    Project,
    ProjectError,
    Secret,
    Starting,
    Stopping,
    UncarriedError,
    UnrunError,
)
from lup.core.testing import (
    Accepted,
    Answering,
    Refused,
    Repository,
    Scripted,
    Testing,
    raises,
)


class Said(Model):
    """What to shout."""

    text: str


class Shouted(Model):
    """What was shouted, and for whom."""

    text: str
    caller: str


class Merging(Model):
    """A branch to merge."""

    branch: str


class Merged(lup.Done):
    """A branch merged."""

    line: ClassVar[str] = "merged {branch}"
    branch: str


class Greeting(Model):
    """Someone to greet."""

    name: str


class Greeted(lup.Done):
    """Someone greeted."""

    line: ClassVar[str] = "greeted {name}"
    name: str


class EchoPart(Part, project=True):
    """Echo's methods, one behind each door a party calls."""

    module: Echo

    @lup.tool(reads=True)
    async def shout(self, said: Said, by: Agent) -> Shouted:
        """Shout what you're told.

        As many times as the module's volume says.
        """
        return Shouted(text=said.text.upper() * self.module.volume, caller=by.id)

    @lup.command(verb="done", says="merge it")
    async def merge(self, merging: Merging, by: Operator) -> Merged:
        """Merge a branch, refusing `main`, which is merged into."""
        if merging.branch == "main":
            message = "`main` is merged into, never merged"
            raise lup.RefusedError(message, about=[merging.branch])
        return Merged(branch=merging.branch)

    @lup.command
    async def greet(self, greeting: Greeting, by: Operator) -> Greeted:
        """Greet someone, as the operator."""
        return Greeted(name=greeting.name)


class Echo(Module):
    """Shouting what it's told."""

    name = "echo"
    volume: int = 1
    parts: Parts = Parts.of(EchoPart)


class OtherPart(Part):
    """Another module's tool, named as echo's."""

    module: Other

    @lup.tool
    async def shout(self, said: Said) -> str:
        """Shout too."""
        return said.text


class Other(Module):
    """Shouting too."""

    name = "other"
    parts: Parts = Parts.of(OtherPart)


class Borrowing(Module):
    """Listing another module's methods as its own."""

    name = "borrowing"
    parts: Parts = Parts.of(EchoPart)


class Notes(lup.Named[str]):
    """Notes a module declares, which a part of another module reads."""


class Heard(Model):
    """Every module's notes, as a part reads them."""

    notes: list[str]


class ListeningPart(Part):
    """Reading what every module of the project declares."""

    declared: Declared

    @lup.tool(reads=True)
    async def heard(self, _asking: Asking, by: Agent) -> Heard:
        """Say every module's notes."""
        return Heard(notes=self.declared.held(Notes))


class Listening(Module):
    """Listening to what every module notes."""

    name = "listening"
    notes: Notes = Notes.of("own")
    parts: Parts = Parts.of(ListeningPart)


class Noted(Module):
    """Noting, and serving nothing."""

    name = "noted"
    notes: Notes = Notes.of("theirs")


def declared(*modules: Module) -> Project:
    """Return a project of lup's default modules and `modules`."""
    return Project(modules=Modules.default().add(*modules))


class Loudness(Model):
    """How loud echo shouts, within what a promise can run."""

    volume: int = Field(ge=1, le=5)


class Sending(Model):
    """Something a party sends through one of echo's doors, or one it doesn't have."""

    door: Literal["tool", "command"]
    name: Literal["shout", "merge", "greet", "whisper"]
    given: dict[str, str | int | None]
    by: Agent | Operator


def loud(methods: str) -> str:
    """Return a project's declaration whose module's part holds `methods`."""
    return f'''
from typing import TYPE_CHECKING, ClassVar

import lup

if TYPE_CHECKING:
    from lup import Operator


class Said(lup.Model):
    """What's said."""

    text: str


class Heard(lup.Done):
    """What's heard."""

    line: ClassVar[str] = "heard {{text}}"
    text: str


class LoudPart(lup.Part):
    """Loud's methods."""

    module: Loud
{methods}

class Loud(lup.Module):
    """Shouting."""

    name = "loud"
    parts: lup.Parts = lup.Parts.of(LoudPart)


project = lup.Project(modules=lup.Modules.default().add(Loud()))
'''


class Misshapen(Model):
    """A method that can't be behind its door, by what's wrong with it."""

    wrong: Literal[
        "not async",
        "two models",
        "by alone",
        "a tool answering a number",
        "a tool's summary too long",
        "no docstring",
        "by naming no party",
        "a command not saying who may run it",
        "a name defined for type checking alone",
        "two doors",
        "a command run where it's typed offered under a key",
        "a command answering words",
        "a command answering nothing",
        "a command's summary too long",
        "a view's summary too long",
    ]

    def methods(self) -> str:
        """Return the method, named `wrong`, as its class's body."""
        match self.wrong:
            case "not async":
                return '''
    @lup.tool
    def wrong(self, said: Said) -> str:
        """Not async."""
        return said.text
'''
            case "two models":
                return '''
    @lup.tool
    async def wrong(self, said: Said, more: Said) -> str:
        """Two models."""
        return said.text
'''
            case "by alone":
                return '''
    @lup.tool
    async def wrong(self, by: lup.Agent) -> str:
        """Who calls, and nothing else."""
        return by.id
'''
            case "a tool answering a number":
                return '''
    @lup.tool
    async def wrong(self, said: Said) -> int:
        """A number."""
        return 1
'''
            case "a tool's summary too long":
                return '''
    @lup.tool
    async def wrong(self, said: Said) -> str:
        """A summary line far longer than the fifty characters a summary may take."""
        return said.text
'''
            case "no docstring":
                return """
    @lup.tool
    async def wrong(self, said: Said) -> str:
        return said.text
"""
            case "by naming no party":
                return '''
    @lup.command
    async def wrong(self, said: Said, by: str) -> Heard:
        """A command whose caller isn't a party."""
        return Heard(text=said.text)
'''
            case "a command not saying who may run it":
                return '''
    @lup.command
    async def wrong(self, said: Said) -> Heard:
        """A command not saying who may run it."""
        return Heard(text=said.text)
'''
            case "a name defined for type checking alone":
                return '''
    @lup.command
    async def wrong(self, said: Said, by: Operator) -> Heard:
        """A command whose caller is imported for type checking alone."""
        return Heard(text=said.text)
'''
            case "two doors":
                return '''
    @lup.tool
    @lup.command
    async def wrong(self, said: Said, by: lup.Operator) -> str:
        """Two doors."""
        return said.text
'''
            case "a command run where it's typed offered under a key":
                return '''
    @lup.command(here=True, verb="done", says="do it")
    async def wrong(self, said: Said, by: lup.Operator) -> Heard:
        """A command the dashboard can't run where it's typed."""
        return Heard(text=said.text)
'''
            case "a command answering words":
                return '''
    @lup.command
    async def wrong(self, said: Said, by: lup.Operator) -> str:
        """A command answering words, not what it did."""
        return said.text
'''
            case "a command answering nothing":
                return '''
    @lup.command
    async def wrong(self, said: Said, by: lup.Operator) -> None:
        """A command answering nothing."""
'''
            case "a command's summary too long":
                return '''
    @lup.command
    async def wrong(self, said: Said, by: lup.Operator) -> Heard:
        """A summary line far longer than the sixty characters a command's may take."""
        return Heard(text=said.text)
'''
            case "a view's summary too long":
                return '''
    @lup.view
    async def wrong(self, said: Said) -> lup.Blocks:
        """A summary line far longer than the sixty characters a view's may take."""
        return lup.Blocks()
'''


class Lined(Model):
    """A `Done`'s line that can't be one, beside its field `text`: naming what isn't its field, or running onto a second line."""

    line: Literal["said {nothing}", "said {text}\nand more", "said {text"]


class Holding(Model):
    """A part holding what lup can't make it with."""

    held: Literal["a method named as a field", "a field with no default"]

    def methods(self) -> str:
        """Return the class's body, past its `module`."""
        match self.held:
            case "a method named as a field":
                return '''
    @lup.tool
    async def module(self, said: Said) -> str:
        """Hide the class's module."""
        return said.text
'''
            case "a field with no default":
                return """
    count: int
"""


class DoorsPromises(Part):
    """What a module's code and its callers can count on of the doors its methods are reached through."""

    @lup.scenario
    async def a_session_is_told_each_tool_its_modules_serve(self, by: Testing) -> None:
        """A session is told each tool its project's modules serve, by its name, its summary and its marks, with nothing called."""
        started = await by.started(declared(Echo()))
        [spec] = [each for each in started.tools() if each.name == "shout"]
        assert spec.summary == "Shout what you're told."
        assert spec.reads

    @lup.scenario
    async def a_call_runs_its_method_with_its_module_and_its_caller(
        self, by: Testing
    ) -> None:
        """A tool call runs its method with the module's settings, every layer applied, and hands it the agent calling."""
        volume = by.any(Loudness).volume
        agent = by.any(Agent)
        started = await by.started(declared(Echo(volume=volume)))
        answered = await started.call("shout", Said(text="hi"), agent)
        assert isinstance(answered, Accepted)
        assert answered.output == Shouted(text="HI" * volume, caller=agent.id)

    @lup.scenario
    async def nothing_sent_makes_a_call_raise(self, by: Testing) -> None:
        """Whatever a party sends through a door, and to whichever name, the call answers: run, or refused with what was sent."""
        sending = by.any(Sending)
        started = await by.started(declared(Echo()))
        match sending.door:
            case "tool":
                answered = await started.call(sending.name, sending.given, sending.by)
            case "command":
                answered = await started.run(
                    "echo", sending.name, sending.given, sending.by
                )
        assert isinstance(answered, Accepted | Refused)
        if isinstance(answered, Refused):
            assert answered.rejection.submitted == sending.given

    @lup.scenario
    async def what_a_tool_doesnt_take_is_refused(self, by: Testing) -> None:
        """A call whose arguments aren't what its tool takes, or to a tool no module serves, is refused with what was sent, rather than run."""
        agent = by.any(Agent)
        started = await by.started(declared(Echo()))
        sent = {"words": "hi"}
        wrong = await started.call("shout", sent, agent)
        assert isinstance(wrong, Refused)
        assert wrong.rejection.submitted == sent
        assert isinstance(await started.call("whisper", {}, agent), Refused)

    @lup.scenario
    async def a_method_answers_only_who_its_for(self, by: Testing) -> None:
        """A method runs only for the parties its `by` names, checked before each call: the operator's command refuses an agent."""
        started = await by.started(declared(Echo()))
        greeting = Greeting(name="kai")
        refused = await started.run("echo", "greet", greeting, by.any(Agent))
        assert isinstance(refused, Refused)
        accepted = await started.run("echo", "greet", greeting, Operator())
        assert isinstance(accepted, Accepted)

    @lup.scenario
    async def a_command_takes_everything_as_arguments(self, by: Testing) -> None:
        """A command run without an argument it needs is refused at once, never asking for it."""
        started = await by.started(declared(Echo()))
        assert isinstance(await started.run("echo", "greet", {}, Operator()), Refused)

    @lup.scenario
    async def a_method_refusing_is_answered_as_a_refusal(self, by: Testing) -> None:
        """A method refusing what it's asked, by raising `RefusedError`, answers a refusal; asked otherwise, it runs."""
        started = await by.started(declared(Echo()))
        main = await started.run("echo", "merge", Merging(branch="main"), Operator())
        assert isinstance(main, Refused)
        dev = await started.run("echo", "merge", Merging(branch="dev"), Operator())
        assert isinstance(dev, Accepted)

    @lup.scenario
    async def a_refusal_names_what_its_about(self, by: Testing) -> None:
        """A refusal names what it's about, as an error does, so a caller reads names rather than words: the method its caller may not call, a tool no module serves, or what the method refusing named."""
        started = await by.started(declared(Echo()))
        agent = by.any(Agent)
        greeted = await started.run("echo", "greet", Greeting(name="kai"), agent)
        whispered = await started.call("whisper", {}, agent)
        merged = await started.run("echo", "merge", Merging(branch="main"), Operator())
        assert isinstance(greeted, Refused)
        assert isinstance(whispered, Refused)
        assert isinstance(merged, Refused)
        assert "EchoPart.greet" in greeted.rejection.about
        assert "whisper" in whispered.rejection.about
        assert "main" in merged.rejection.about

    @lup.scenario
    async def a_method_read_through_an_instance_is_called_as_any(
        self, by: Testing
    ) -> None:
        """A module's method, read through an instance of its class, is called as any method, typed as written."""
        part = EchoPart(module=Echo(volume=2))
        shouted = await part.shout(Said(text="a"), by=by.any(Agent))
        assert shouted.text == "AA"

    @lup.scenario
    async def a_class_of_methods_is_dropped_by_its_name(self, by: Testing) -> None:
        """A project drops a part by its class's name, and nothing of it is served."""
        quiet = Echo(parts=Parts().drop("EchoPart"))
        started = await by.started(declared(quiet))
        assert all(each.name != "shout" for each in started.tools())

    @lup.scenario
    async def a_tool_two_modules_share_fails_the_load_naming_both(
        self, by: Testing
    ) -> None:
        """A tool's name is one method's across modules, so two modules sharing one fail to resolve, naming both; dropping one's class resolves."""
        with raises(ProjectError) as shared:
            await by.started(declared(Echo(), Other()))
        assert all(name in shared.raised().about for name in ["echo", "other"])
        quiet = Other(parts=Parts().drop("OtherPart"))
        started = await by.started(declared(Echo(), quiet))
        assert [each.name for each in started.tools()].count("shout") == 1

    @lup.scenario
    async def a_class_of_methods_is_made_with_the_module_listing_it(
        self, by: Testing
    ) -> None:
        """A module listing a class narrowed to another module's class fails to resolve, rather than serving it with the wrong settings."""
        with raises(ProjectError):
            await by.started(declared(Borrowing()))

    @lup.scenario
    async def a_method_that_cant_be_behind_its_door_fails_the_load_naming_it(
        self, by: Testing
    ) -> None:
        """A method that isn't what its door takes and returns, or doesn't say who may call it where its door has no default, fails the declaration's load, naming it, before anything calls it."""
        misshapen = by.any(Misshapen)
        with raises(ProjectError) as failed:
            await by.started(Repository(declaration=loud(misshapen.methods())))
        assert "LoudPart.wrong" in failed.raised().about

    @lup.scenario
    async def a_done_says_only_its_own_fields_in_one_line(self, by: Testing) -> None:
        """What a command answers, a `Done`, is refused as its class is defined where its line names something that isn't one of its fields, or runs onto a second line: the line says nothing its data doesn't hold, in one line."""
        wrong = by.any(Lined)
        with raises(lup.DoorError):
            type(
                "Wrong",
                (lup.Done,),
                {
                    "__annotations__": {"line": ClassVar[str], "text": str},
                    "line": wrong.line,
                    "__doc__": "A wrong line.",
                },
            )

    @lup.scenario
    async def a_door_outside_a_part_fails_the_load_naming_it(self, by: Testing) -> None:
        """A method behind a door in a class that isn't a part, which nothing would serve, fails the declaration's load, naming it, rather than going unserved, or unchecked where it's a promise."""
        declaration = f'''
{loud("")}

class Notes(lup.Model):
    """A model, which is no part."""

    @lup.tool
    async def jot(self, said: Said) -> str:
        """Jot what's said."""
        return said.text
'''
        with raises(ProjectError) as failed:
            await by.started(Repository(declaration=declaration))
        assert "Notes.jot" in failed.raised().about

    @lup.scenario
    async def a_door_reads_a_class_defined_further_down_its_file(
        self, by: Testing
    ) -> None:
        """A method may name a class its file defines further down, as Python allows: its door reads it once the declaration resolves."""
        methods = '''
    @lup.tool
    async def shout(self, heard: Heard) -> str:
        """Shout what's heard."""
        return heard.text


class Heard(lup.Model):
    """What's heard."""

    text: str
'''
        started = await by.started(Repository(declaration=loud(methods)))
        assert any(each.name == "shout" for each in started.tools())

    @lup.scenario
    async def a_class_of_methods_is_made_with_its_module_alone(
        self, by: Testing
    ) -> None:
        """lup makes a part with its module and its secrets alone: a field of its own with no default, or a method hiding its module, fails the load."""
        holding = by.any(Holding)
        with raises(ProjectError):
            await by.started(Repository(declaration=loud(holding.methods())))


class Adding(Model):
    """How much to add."""

    by: int = Field(ge=0, le=100)


class Tally(Model):
    """What's been added so far."""

    count: int


class Asking(Model):
    """Asking for something, giving nothing."""


class Tallied(Model):
    """What's been added so far, and whose code asked."""

    count: int
    repository: str


class Revealed(Model):
    """A secret's value, as a class holding it reads it."""

    value: str


class Events(MutableModel):
    """What a keeper's class saw of its own start and stop, in order: kept on its module, so a promise reads it once the class has stopped."""

    seen: list[str] = []


class KeeperPart(Part):
    """A keeper's class: it keeps a count while it runs, holds a token, serves code, and marks its own start and stop."""

    module: Keeper
    count: int = 0
    token: Secret

    @lup.on(Starting)
    async def kept_running(self, starting: Starting) -> None:
        """Run as long as the class runs, marking when it begins and when it's cancelled."""
        del starting
        self.module.events.seen.append("starting")
        try:
            await asyncio.Event().wait()
        finally:
            self.module.events.seen.append("cancelled")

    @lup.on(Stopping)
    async def stopping(self, stopping: Stopping) -> None:
        """Mark the class's stop, before what it started is cancelled."""
        del stopping
        self.module.events.seen.append("stopping")

    @lup.tool
    async def add(self, adding: Adding) -> Tally:
        """Add to the count.

        The class keeps the count while it runs.
        """
        self.count += adding.by
        return Tally(count=self.count)

    @lup.service
    async def tallied(self, asking: Asking, by: Codebase) -> Tallied:
        """Say the count, and whose code asked."""
        del asking
        return Tallied(count=self.count, repository=by.repository)

    @lup.service
    async def reveal(self, asking: Asking) -> Revealed:
        """Say the token's value, as the class holding it reads it."""
        del asking
        return Revealed(value=self.token.value)

    @lup.service
    async def refuse(self, asking: Asking) -> None:
        """Refuse whatever is asked."""
        del asking
        message = "asked of a keeper that keeps nothing for you"
        raise lup.RefusedError(message)


class AskingPart(Part, project=True, calls=[KeeperPart]):
    """Another class, whose tools call the keeper's services as plain calls."""

    @lup.tool
    async def query(self, asking: Asking) -> Tallied:
        """Ask the keeper for its count, as code."""
        return await KeeperPart.tallied(asking)

    @lup.tool
    async def ask_refused(self, asking: Asking) -> str:
        """Ask the keeper for what it refuses."""
        await KeeperPart.refuse(asking)
        return "answered"


class Listing(Model):
    """Names a directory holds, as a listing prints them."""

    names: list[Literal["notes", "src", "README.md", "a b"]] = Field(
        default=[], max_length=5
    )


class Listed(Model):
    """What a lister listed."""

    names: list[str]


class ListerPart(Part):
    """A lister's part, running `ls` through its field."""

    ls: Program = Program(name="ls")

    @lup.tool
    async def listed(self, asking: Asking) -> Listed:
        """List what the directory holds."""
        del asking
        finished = await self.ls.ran("-1")
        return Listed(names=finished.text().splitlines())

    @lup.tool
    async def missing(self, asking: Asking) -> Listed:
        """List what a program nobody scripted would say."""
        del asking
        try:
            await self.ls.ran("-a")
        except UnrunError as missing:
            raise lup.RefusedError(str(missing)) from missing
        return Listed(names=[])


class Lister(Module):
    """Listing a directory."""

    name = "lister"
    parts: Parts = Parts.of(ListerPart)


class Keeper(Module):
    """Keeping a count while it runs, behind a token."""

    name = "keeper"
    events: Events = Field(default_factory=Events)
    parts: Parts = Parts.of(KeeperPart, AskingPart)


class PartsPromises(Part):
    """What a module's code can count on of its classes made once where they run: what they keep, the services they serve, the secrets they hold, and their start and stop."""

    @lup.scenario
    async def a_class_keeps_what_it_holds_between_calls(self, by: Testing) -> None:
        """A part is made once where it runs, so what it keeps in its fields is there at its next call."""
        first, second = by.any(Adding), by.any(Adding)
        started = await by.started(declared(Keeper()))
        agent = by.any(Agent)
        await started.call("add", first, agent)
        added = await started.call("add", second, agent)
        assert isinstance(added, Accepted)
        assert added.output == Tally(count=first.by + second.by)

    @lup.scenario
    async def a_service_is_a_plain_call_by_the_projects_code(self, by: Testing) -> None:
        """A service read through its class is called as a plain call, carried to its class wherever it runs, and called by the project whose code made the call."""
        repository = by.any(str)
        started = await by.started(declared(Keeper()), repository=repository)
        asked = await started.call("query", Asking(), by.any(Agent))
        assert isinstance(asked, Accepted)
        assert isinstance(asked.output, Tallied)
        assert asked.output.repository == repository

    @lup.scenario
    async def a_refused_service_raises_at_its_caller(self, by: Testing) -> None:
        """A service refusing what it's asked raises `RefusedError` at the code that called it, as a plain call's failure would, so a tool calling it is refused in turn."""
        started = await by.started(declared(Keeper()))
        asked = await started.call("ask_refused", Asking(), by.any(Agent))
        assert isinstance(asked, Refused)

    @lup.scenario
    async def a_service_runs_only_where_lup_carries_it(self, by: Testing) -> None:
        """A service called where lup runs no module's code, as from a promise's own body, raises `UncarriedError` rather than running somewhere it shouldn't."""
        with raises(UncarriedError):
            await KeeperPart.tallied(Asking())

    @lup.scenario
    async def a_service_answers_only_who_its_for(self, by: Testing) -> None:
        """A service is the project's code's to call: an agent calling it by name is refused."""
        started = await by.started(declared(Keeper()))
        refused = await started.serve("tallied", Asking(), by.any(Agent))
        assert isinstance(refused, Refused)

    @lup.scenario
    async def a_class_reads_what_every_module_declares(self, by: Testing) -> None:
        """A class's field typed `Declared` holds the project's every module, every layer applied, so what another module declares reaches it, each module's in the declaration's order."""
        drawn = by.any(str)
        started = await by.started(
            declared(Listening(), Noted(notes=Notes.default().add(drawn)))
        )
        heard = await started.call("heard", Asking(), by.any(Agent))
        assert isinstance(heard, Accepted)
        assert isinstance(heard.output, Heard)
        notes = heard.output.notes
        assert all(each in notes for each in ["own", "theirs", drawn])
        assert notes.index("own") < notes.index("theirs")

    @lup.scenario
    async def a_class_holds_the_secret_stored_under_its_fields_name(
        self, by: Testing
    ) -> None:
        """A class holding a field typed `Secret` is filled, where it runs, with the value stored under the field's name, and says it holds it; a class whose secret nothing stored fails to start."""
        value = by.any(str)
        started = await by.started(declared(Keeper()), secrets={"token": value})
        revealed = await started.serve(
            "reveal", Asking(), Codebase(repository="harness")
        )
        assert isinstance(revealed, Accepted)
        assert revealed.output == Revealed(value=value)
        assert "token" in KeeperPart.holds().secrets
        assert KeeperPart.holds().anything()
        with raises(ProjectError):
            await by.started(declared(Keeper()), secrets={})

    @lup.scenario
    async def a_class_stops_what_it_started_after_its_stop(self, by: Testing) -> None:
        """What a class runs at `Starting` goes on as long as the class runs; as it stops, its methods run at `Stopping` first, then what it started is cancelled, wherever it had got to."""
        started = await by.started(declared(Keeper()))
        [keeper] = [each for each in started.modules if isinstance(each, Keeper)]
        await asyncio.sleep(0)
        await started.stopped()
        seen = keeper.events.seen
        assert "stopping" in seen
        assert ("starting" in seen) == ("cancelled" in seen)
        if "starting" in seen:
            assert seen.index("starting") < seen.index("stopping")
            assert seen.index("stopping") < seen.index("cancelled")

    @lup.scenario
    async def a_part_runs_the_programs_it_declares_through_their_fields(
        self, by: Testing
    ) -> None:
        """A part runs a program it declares as a field typed `Program` through that field, what runs it given where the part runs: in the harness, a stand-in answering as the promise scripts it, and failing as a program that isn't there where the script has no answer."""
        listing = by.any(Listing)
        scripted = Scripted(
            answers=[Answering(when=["-1"], output="\n".join(listing.names))]
        )
        started = await by.started(declared(Lister()), programs={"ls": scripted})
        listed = await started.call("listed", Asking(), by.any(Agent))
        assert isinstance(listed, Accepted)
        assert listed.output == Listed(names=list(listing.names))
        assert any("-1" in each for each in started.ran("ls"))
        missing = await started.call("missing", Asking(), by.any(Agent))
        assert isinstance(missing, Refused)


class Rang(lup.Event):
    """A bell rang, refused where it says so: an event its methods answer."""

    answered: ClassVar[bool] = True
    refuse: bool = False


class Tolled(lup.Event):
    """Another bell tolled: an event none of `Bells`' methods but one run at."""

    answered: ClassVar[bool] = True


class Bells(Part):
    """Methods run at a bell, answering words, blanks, nothing, or refusing."""

    @lup.on(Rang)
    async def first(self, rang: Rang) -> str | None:
        """Answer first."""
        del rang
        return "first"

    @lup.on(Rang)
    async def blank(self, rang: Rang) -> str | None:
        """Answer nothing but blanks."""
        del rang
        return "   "

    @lup.on(Rang)
    async def silent(self, rang: Rang) -> str | None:
        """Answer nothing."""
        del rang

    @lup.on(Tolled)
    async def tolled(self, tolled: Tolled) -> str | None:
        """Answer the other bell alone."""
        del tolled
        return "tolled"

    @lup.on(Rang)
    async def refusing(self, rang: Rang) -> str | None:
        """Refuse a bell that says to."""
        if rang.refuse:
            message = "refused"
            raise lup.RefusedError(message)
        return None

    @lup.on(Rang)
    async def after(self, rang: Rang) -> str | None:
        """Answer last."""
        del rang
        return "after"


class Belfry(Module):
    """Bells, rung."""

    name = "belfry"
    parts: Parts = Parts.of(Bells)


class Chimed(lup.Event):
    """A chime a part's own code fires, which its project's parts hear, failing where it says so."""

    answered: ClassVar[bool] = True
    fired: ClassVar[bool] = True
    failing: bool = False


class Chiming(Model):
    """A chime to fire, failing where it says so."""

    failing: bool = False


class Chimes(Model):
    """What came of a chime: whether it's refused, and the parts that didn't hear it, by name."""

    refused: bool
    unheard: list[str]


class Chimer(Part, project=True):
    """A part firing a chime."""

    @lup.tool
    async def chime(self, chiming: Chiming) -> Chimes:
        """Fire a chime, saying what came of it."""
        heeded = await lup.heeded(Chimed(failing=chiming.failing))
        return Chimes(
            refused=heeded.refused is not None,
            unheard=[each.part for each in heeded.unheard],
        )


class Listener(Part, project=True):
    """A part hearing a chime, failing where it says so."""

    @lup.on(Chimed)
    async def heard(self, chimed: Chimed) -> None:
        """Hear a chime, failing where it says so."""
        if chimed.failing:
            message = "the listener broke"
            raise ValueError(message)


class Belltower(Module):
    """A chime, and a part hearing it."""

    name = "belltower"
    parts: Parts = Parts.of(Chimer, Listener)


class ChimeHeard(Model):
    """How the part hearing a chime hears it: it isn't running, it fails, or it hears it."""

    how: Literal["down", "failing", "hearing"]


class EventsPromises(Part):
    """What a module can count on of an event its methods run at."""

    @lup.scenario
    async def an_event_is_answered_by_its_own_methods_in_order(
        self, by: Testing
    ) -> None:
        """An event runs the methods run at its class alone, one after another in their order, and answers each one's words, blanks and nothing left out; a method refusing it stops the rest, its words the refusal."""
        refuse = by.any(bool)
        started = await by.started(Project(modules=Modules.default().add(Belfry())))
        heeded = await started.happened(Rang(refuse=refuse))
        assert heeded.told == (["first"] if refuse else ["first", "after"])
        assert heeded.refused == ("refused" if refuse else None)

    @lup.scenario
    async def an_event_a_part_fires_goes_through_once_every_part_hearing_it_heard_it(
        self, by: Testing
    ) -> None:
        """An event a part's code fires goes through only where every part of its project hearing it heard it and none refused: one that isn't running, or fails as it hears it, refuses it, named among those that didn't hear it, since a check that didn't run lets nothing through."""
        how = by.any(ChimeHeard).how
        down = ["belltower.Listener"] if how == "down" else None
        started = await by.started(declared(Belltower()), down=down)
        chimed = await started.call(
            "chime", Chiming(failing=how == "failing"), by.any(Agent)
        )
        assert isinstance(chimed, Accepted), chimed
        heard = how == "hearing"
        assert chimed.output == Chimes(
            refused=not heard, unheard=[] if heard else ["belltower.Listener"]
        )


class Whom(Model):
    """Who called a service: the agent's id and their session's, or the repository whose code it is."""

    caller: str


class Rung(lup.Event):
    """A bell a part's own code rings: an event a part fires."""

    fired: ClassVar[bool] = True


class Desk(Part):
    """A desk in each session's room, saying who calls it."""

    @lup.service
    async def whom(self, asking: Asking, by: Agent | Codebase) -> Whom:
        """Say who calls."""
        del asking
        caller = by.id if isinstance(by, Agent) else by.repository
        return Whom(caller=caller)


class Archive(Part, project=True):
    """The project's own archive, saying who calls it."""

    @lup.service
    async def filed(self, asking: Asking, by: Agent | Codebase) -> Whom:
        """Say who calls."""
        del asking
        caller = by.id if isinstance(by, Agent) else by.repository
        return Whom(caller=caller)


class Registry(Part, project=True, calls=[Archive]):
    """The project's own registry, which a room's clerk calls, and which calls the archive in turn."""

    @lup.service
    async def registered(self, asking: Asking, by: Agent) -> Whom:
        """Ask the archive who's calling it."""
        del by
        return await Archive.filed(asking)


class Clerk(Part, calls=[Desk, Registry]):
    """A clerk in each session's room, calling the desk and the registry, which its header names."""

    @lup.tool
    async def asked(self, asking: Asking, by: Agent) -> Whom:
        """Ask the desk who's calling."""
        del by
        return await Desk.whom(asking)

    @lup.tool
    async def through(self, asking: Asking, by: Agent) -> Whom:
        """Ask the registry who its archive saw calling."""
        del by
        return await Registry.registered(asking)

    @lup.tool
    async def rung(self, asking: Asking, by: Agent) -> str:
        """Ring a bell from the room."""
        del asking, by
        await lup.heeded(Rung())
        return "rung"


class Stray(Part):
    """A part in each session's room calling the desk, which its header doesn't name."""

    @lup.tool
    async def strayed(self, asking: Asking, by: Agent) -> Whom:
        """Ask the desk, unannounced."""
        del by
        return await Desk.whom(asking)


class Desking(Module):
    """A desk, its clerk, and a stray."""

    name = "desking"
    parts: Parts = Parts.of(Desk, Archive, Registry, Clerk, Stray)


class Shown(Part):
    """A part showing a view the operator may read, which a room never answers."""

    @lup.view
    async def shown(self, asking: Asking) -> lup.Blocks:
        """Show nothing."""
        del asking
        return lup.Blocks()


class Offered(Part):
    """A part with a command offered under a verb, on blocks the dashboard shows."""

    @lup.command(verb="done", says="merge it")
    async def offered(self, merging: Merging, by: Agent | Operator) -> Merged:
        """Merge a branch."""
        del by
        return Merged(branch=merging.branch)


class Hearing(Part):
    """A part hearing an event a part fires."""

    @lup.on(Rung)
    async def heard(self, rung: Rung) -> None:
        """Hear the bell."""
        del rung


class Typed(Part):
    """A part with a view and a command answered where `lup` is typed, which run in that process wherever the part would."""

    @lup.view(here=True)
    async def typed(self, asking: Asking) -> lup.Blocks:
        """Show nothing, where typed."""
        del asking
        return lup.Blocks()


class ShownForTheProject(Shown, project=True):
    """The same view, on the project's own part."""


class OfferedForTheProject(Offered, project=True):
    """The same command, on the project's own part."""


class HearingForTheProject(Hearing, project=True):
    """The same hook, on the project's own part."""


class Unserved(Part, calls=[KeeperPart]):
    """A part saying it calls the keeper, which the project may not serve."""


class Placing(Module):
    """One part, as a promise places it."""

    name = "placing"
    parts: Parts = Parts()


class RoomsPromises(Part):
    """What a module's code can count on of where its parts run: each session's own room for a part holding nothing, the project's container for one that's its own, and the parts each may call."""

    @lup.scenario
    async def a_part_holding_nothing_runs_in_each_sessions_room(
        self, by: Testing
    ) -> None:
        """A part holding nothing runs in each session's own room; one that says it's the project's own runs once for the project, and one holding something runs apart, neither in a room."""
        assert Desk.holds().room
        assert not ShownForTheProject.holds().room
        assert ShownForTheProject.holds().project
        assert not KeeperPart.holds().room

    @lup.scenario
    async def a_room_part_calls_as_the_agent_answering(self, by: Testing) -> None:
        """In a session's room, a service a part's code calls is by the agent whose call it's answering, a subagent's where one called, since the room's code is theirs."""
        session, conversation = by.any(str), by.any(str) if by.any(bool) else None
        started = await by.started(declared(Desking()), room=session)
        agent = Agent.of(session, conversation)
        asked = await started.call("asked", Asking(), agent)
        assert isinstance(asked, Accepted)
        assert asked.output == Whom(caller=agent.id)

    @lup.scenario
    async def the_projects_own_part_calls_as_the_project_wherever_it_runs(
        self, by: Testing
    ) -> None:
        """Started as a session's room runs its parts, the project's own part, which its container runs, still calls as the project's code: a room's tool reaching it, and it reaching another, the second sees the project, not the agent."""
        session, repository = by.any(str), by.any(str)
        started = await by.started(
            declared(Desking()), repository=repository, room=session
        )
        through = await started.call("through", Asking(), Agent.of(session))
        assert isinstance(through, Accepted)
        assert through.output == Whom(caller=repository)

    @lup.scenario
    async def a_part_calls_only_the_parts_its_header_names(self, by: Testing) -> None:
        """A part's code calls a service of a part its header names (`calls=[…]`), and a call to any other part's is refused at the call, wherever it runs."""
        session = by.any(str)
        room = session if by.any(bool) else None
        started = await by.started(declared(Desking()), room=room)
        agent = Agent.of(session)
        named = await started.call("asked", Asking(), agent)
        unnamed = await started.call("strayed", Asking(), agent)
        assert isinstance(named, Accepted)
        assert isinstance(unnamed, Refused)

    @lup.scenario
    async def a_part_calling_a_part_nothing_serves_fails_the_load(
        self, by: Testing
    ) -> None:
        """A part saying it calls a part the project's modules don't serve fails the load, naming its module; with the module serving it, it loads."""
        with raises(ProjectError) as raised:
            await by.started(declared(Placing(parts=Parts.of(Unserved))))
        assert "placing" in raised.raised().about
        await by.started(declared(Placing(parts=Parts.of(Unserved)), Keeper()))

    @lup.scenario
    async def a_room_part_the_operator_would_reach_fails_the_load(
        self, by: Testing
    ) -> None:
        """A part in each session's room whose method the operator may call, that a verb offers on the dashboard's blocks, or that hears an event a part fires, fails the load, naming its module, since a room answers its agent alone; the same part, the project's own, loads, and so does one answered where `lup` is typed."""
        for unreached in [Shown, Offered, Hearing]:
            with raises(ProjectError) as raised:
                await by.started(declared(Placing(parts=Parts.of(unreached))))
            assert "placing" in raised.raised().about
        for reached in [
            ShownForTheProject,
            OfferedForTheProject,
            HearingForTheProject,
            Typed,
        ]:
            await by.started(declared(Placing(parts=Parts.of(reached))))

    @lup.scenario
    async def an_event_fired_in_a_room_is_refused(self, by: Testing) -> None:
        """A part's code in a session's room firing an event is refused: no part there hears one, and a room's code tells the project's parts through their services alone."""
        session = by.any(str)
        started = await by.started(declared(Desking()), room=session)
        rung = await started.call("rung", Asking(), Agent.of(session))
        assert isinstance(rung, Refused)
