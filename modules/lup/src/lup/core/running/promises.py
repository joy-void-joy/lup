"""How lup runs a project's modules, its promises: what the program on the operator's machine can count on of a plan, and of a container answering what crosses to it.

Each is checked through the harness over the example module defined here: its
plan as lup reads a declaration's, and a message crossing to its parts as a
container's socket would get it (`README.md` here, *Promises*).
"""

import asyncio
import json
from typing import ClassVar, Literal

from pydantic import Field, JsonValue

import lup
from lup import (
    Agent,
    Blocks,
    Codebase,
    Data,
    Line,
    Machine,
    Model,
    Module,
    Modules,
    Operator,
    Part,
    Parts,
    Project,
    Runtime,
    Secret,
    Span,
)
from lup.core.testing import Accepted, Answering, Refused, Scripted, Testing


class Note(Model):
    """Something to note."""

    text: str = Field(max_length=40)


class Noted(Model):
    """What was noted."""

    text: str


class Nothing(Model):
    """Nothing: what reading what's held takes."""


class Held(Model):
    """The notes calls hold, while each is held."""

    notes: list[str] = []


class Vault(Part):
    """The courier's part holding a secret: it runs apart, from approved code."""

    key: Secret

    @lup.service
    async def sealed(self, note: Note, by: Codebase | Machine) -> Noted:
        """Seal a note with the key, for the project's code or the machine's own parts."""
        del by
        return Noted(text=f"{note.text}:{len(self.key.value)}")


class Ledger(Part, project=True, calls=[Vault]):
    """The courier's part holding nothing: it runs in the project's own container."""

    holding: list[str] = []
    """The note each call holding one holds, while it's held."""

    @lup.tool
    async def jot(self, note: Note) -> Noted:
        """Note something."""
        return Noted(text=note.text)

    @lup.tool
    async def hold(self, note: Note) -> Noted:
        """Hold a note until the call's cut.

        As a wait on the operator holds its agent's call.
        """
        self.holding = [*self.holding, note.text]
        try:
            await asyncio.Event().wait()
        finally:
            at = self.holding.index(note.text)
            self.holding = [*self.holding[:at], *self.holding[at + 1 :]]
        return Noted(text=note.text)

    @lup.tool(reads=True)
    async def held(self, nothing: Nothing) -> Held:
        """Say which notes calls hold."""
        del nothing
        return Held(notes=self.holding)

    @lup.tool
    async def forwarded(self, note: Note) -> Noted:
        """Seal a note through another project's vault."""
        with lup.within("story"):
            return await Vault.sealed(note)

    @lup.view
    async def noting(self, note: Note) -> Blocks:
        """Show a note as a line."""
        return Blocks.of(Line.of("note", note.text))

    @lup.view
    async def smudged(self, note: Note) -> Blocks:
        """Show a note in a tone nobody declares."""
        return Blocks.of(Line(id="note", spans=[Span(text=note.text, tone="smudge")]))


class Archive(Part, shared=True):
    """The courier's part one for the whole machine, keeping what it's given."""

    shelf: Data
    desk: Runtime

    @lup.service
    async def shelved(self, note: Note, by: Codebase) -> Noted:
        """Keep a note on the shelf, under the project asking."""
        (self.shelf.path / by.repository).write_text(note.text)
        return Noted(text=note.text)

    @lup.service
    async def pinned(self, note: Note, by: Codebase) -> Noted:
        """Pin a note on the desk while the archive runs, under the project asking, and read back what's pinned, on the desk and not the shelf."""
        (self.desk.path / by.repository).write_text(note.text, newline="")
        shelved = (self.shelf.path / by.repository).exists()
        pinned = (self.desk.path / by.repository).read_text(newline="")
        return Noted(text=pinned if not shelved else "")


class Courier(Module):
    """Noting things, sealing them, and keeping them."""

    name = "courier"
    parts: Parts = Parts.of(Ledger, Vault, Archive)
    secret_files: lup.SecretFiles = lup.SecretFiles.of(
        lup.SecretFile(pattern="config/seal.toml", why="the seal's key")
    )


class Printing(Model):
    """A note to print."""

    text: Literal["proof", "final"] = "proof"


class Printed(lup.Done):
    """A note printed."""

    line: ClassVar[str] = "printed {text}"
    text: str


class Printer(Part, project=True):
    """A printer, run as a program, its steps said as it works."""

    printer: lup.Program = lup.Program(name="printer")

    @lup.command
    async def print_note(self, printing: Printing, by: Agent | Operator) -> Printed:
        """Print a note, saying each step as it goes."""
        del by
        await lup.saying("inking")
        await self.printer.ran(printing.text, relayed=True)
        await lup.saying("drying")
        return Printed(text=printing.text)


class Printshop(Module):
    """A printer saying its steps as it works."""

    name = "printshop"
    parts: Parts = Parts.of(Printer)


class Heard(Model):
    """What's said as a call is answered, as a promise reads it crossing before the reply."""

    kind: Literal["said"]
    text: str
    relayed: bool


def couriered() -> Project:
    """Return a project of lup's default modules and the courier."""
    return Project(modules=Modules.default().add(Courier()))


class Reply(Model):
    """A container's answer, as a promise reads it: answered or refused, and what it answered."""

    kind: str
    output: JsonValue = None


class Repository(Model):
    """A repository whose code calls a shared part."""

    name: Literal["harmon", "story", "lup"]


class Sending(Model):
    """A message crossing to a container: a call, one of another version of its shape, one no one vouched for, or none at all."""

    sent: Literal["a call", "another version", "unvouched", "no call"]
    version: int = Field(ge=2, le=9)


class RunningPromises(Part):
    """What the program on the operator's machine can count on of a declaration's plan, and of a container answering what crosses to it."""

    @lup.scenario
    async def a_part_runs_apart_exactly_where_it_holds_something(
        self, by: Testing
    ) -> None:
        """A plan runs a part apart, from approved code, exactly where it holds something (a secret, the machine, what only approved code may, or the whole machine's share); the rest run together in the project's own container."""
        started = await by.started(couriered(), secrets={"key": by.any(str)})
        apart = [each.part for each in started.plan.parts if each.apart()]
        assert "Ledger" not in apart
        assert "Vault" in apart
        assert "Archive" in apart
        assert all(each.apart() == each.holds.anything() for each in started.plan.parts)

    @lup.scenario
    async def a_plan_names_the_files_its_modules_keep_secrets_in(
        self, by: Testing
    ) -> None:
        """A plan names the files every module of the project keeps secrets in, which its sessions' rooms hide: lup's own, by the names tools give them, and a module's own beside them; one a layer drops isn't named."""
        dropped = by.any(bool)
        project = couriered()
        if dropped:
            project = Project(
                modules=Modules.default().add(
                    Courier(secret_files=lup.SecretFiles().drop("config/seal.toml"))
                )
            )
        started = await by.started(project, secrets={"key": by.any(str)})
        named = [each.pattern for each in started.plan.secret_files]
        assert "**/.env*" in named
        assert ("config/seal.toml" in named) != dropped

    @lup.scenario
    async def a_plan_routes_every_call_a_party_makes(self, by: Testing) -> None:
        """A plan names, for each method a party calls, its door, its name, who may call it and the fields of what it takes, so the program routes a call, and the command line offers it, without running the declaration; hooks and promises, which no party calls, aren't among them."""
        started = await by.started(couriered(), secrets={"key": by.any(str)})
        noting = started.plan.serving("tool", "jot")
        assert noting is not None
        assert noting.part == "Ledger"
        assert started.plan.serving("view", "noting", "courier") is not None
        sealing = started.plan.serving("service", "sealed")
        assert sealing is not None
        [way] = [each for each in sealing.doorways if each.name == "sealed"]
        assert "Codebase" in way.parties
        ways = [way for each in started.plan.parts for way in each.doorways]
        assert all(way.door in ("tool", "service", "command", "view") for way in ways)
        couriers = [
            way
            for each in started.plan.parts
            if each.module == "courier"
            for way in each.doorways
        ]
        assert all(
            "text" in json.dumps(way.input_schema)
            for way in couriers
            if way.name in ("note", "noting", "sealed")
        )
        assert "courier" in [each.name for each in started.plan.modules]

    @lup.scenario
    async def a_call_crossing_is_answered_as_through_its_door(
        self, by: Testing
    ) -> None:
        """A call crossing to a container is answered as its door answers it: what the method answered, as JSON."""
        note = by.any(Note)
        agent = by.any(Agent)
        started = await by.started(couriered(), secrets={"key": by.any(str)})
        sent = {
            "format": 1,
            "kind": "tool",
            "tool": "jot",
            "given": note.model_dump(mode="json"),
            "by": agent.model_dump(mode="json"),
        }
        reply = Reply.model_validate_json(
            await started.crossed(json.dumps(sent).encode())
        )
        assert reply.kind == "answered"
        assert Noted.model_validate(reply.output) == Noted(text=note.text)

    @lup.scenario
    async def a_view_crossing_is_answered_with_its_blocks(self, by: Testing) -> None:
        """A view read across to a container is answered with its blocks, as JSON; one whose blocks name a kind nobody declares is refused, the container going on."""
        note = by.any(Note)
        started = await by.started(couriered(), secrets={"key": by.any(str)})

        def read(view: str) -> bytes:
            sent = {
                "format": 1,
                "kind": "view",
                "module": "courier",
                "view": view,
                "given": note.model_dump(mode="json"),
                "by": by.any(Agent).model_dump(mode="json"),
            }
            return json.dumps(sent).encode()

        shown = Reply.model_validate_json(await started.crossed(read("noting")))
        assert shown.kind == "answered"
        assert Blocks.model_validate(shown.output).text() == note.text
        smudged = Reply.model_validate_json(await started.crossed(read("smudged")))
        assert smudged.kind == "refused"

    @lup.scenario
    async def what_a_call_says_crosses_before_its_reply_where_it_asks(
        self, by: Testing
    ) -> None:
        """A call that asks to be heard gets what's said as it's answered before its reply, a line each, in the order said, the lines a program relays among them under their step; one that doesn't, as an agent's tool call never does, gets its reply alone."""
        hearing = by.any(bool)
        printing = by.any(Printing)
        started = await by.started(
            Project(modules=Modules.default().add(Printshop())),
            programs={"printer": Scripted(answers=[Answering(output="one\ntwo\n")])},
        )
        sent = {
            "format": 1,
            "kind": "command",
            "module": "printshop",
            "command": "print_note",
            "given": printing.model_dump(mode="json"),
            "by": by.any(Agent).model_dump(mode="json"),
            "hearing": hearing,
        }
        *said, reply = (await started.crossed(json.dumps(sent).encode())).splitlines()
        assert Reply.model_validate_json(reply).kind == "answered"
        heard = [Heard.model_validate_json(each) for each in said]
        assert [(each.text, each.relayed) for each in heard] == (
            [("inking", False), ("one", True), ("two", True), ("drying", False)]
            if hearing
            else []
        )

    @lup.scenario
    async def a_held_call_ends_as_its_caller_hangs_up(self, by: Testing) -> None:
        """A call held however long, as a wait on the operator is, ends as soon as its caller hangs up, as a session stopping under it does: what it held is let go then, rather than when it would have answered, and nothing's written to a caller gone."""
        note = by.any(Note)
        agent = by.any(Agent)
        started = await by.started(couriered(), secrets={"key": by.any(str)})
        sent = {
            "format": 1,
            "kind": "tool",
            "tool": "hold",
            "given": note.model_dump(mode="json"),
            "by": agent.model_dump(mode="json"),
        }
        hung_up = asyncio.Event()
        call = asyncio.ensure_future(
            started.crossed(json.dumps(sent).encode(), hung_up)
        )

        async def held() -> list[str]:
            read = await started.call("held", Nothing(), agent)
            assert isinstance(read, Accepted), read
            assert isinstance(read.output, Held)
            return read.output.notes

        while note.text not in await held() and not call.done():
            await asyncio.wait([call], timeout=60)
        assert not call.done()
        hung_up.set()
        written = await call
        assert not written
        assert note.text not in await held()

    @lup.scenario
    async def nothing_crossing_makes_a_container_fail(self, by: Testing) -> None:
        """Whatever crosses to a container, a call, one of another version of its shape, one saying no one's `by`, or something that's no call, is answered: run, or refused, never failing the container; and a call reaches a part only as the program on the operator's machine vouched for it."""
        sending = by.any(Sending)
        started = await by.started(couriered(), secrets={"key": by.any(str)})
        call: dict[str, JsonValue] = {
            "kind": "tool",
            "tool": "jot",
            "given": {"text": "x"},
            "by": {"party": "agent", "id": "a", "session": "a"},
        }
        match sending.sent:
            case "a call":
                sent: dict[str, JsonValue] = {"format": 1, **call}
            case "another version":
                sent = {"format": sending.version, **call}
            case "unvouched":
                sent = {"format": 1, **call, "by": None}
            case "no call":
                sent = {"format": 1, "kind": "letter"}
        reply = Reply.model_validate_json(
            await started.crossed(json.dumps(sent).encode())
        )
        assert reply.kind == ("answered" if sending.sent == "a call" else "refused")

    @lup.scenario
    async def a_part_keeping_data_keeps_it_in_a_directory_of_its_own(
        self, by: Testing
    ) -> None:
        """A part with a field typed `Data` is given a directory of its own where it runs, there to write in, and a shared part serving several projects is told which one calls by its `Codebase`."""
        note = by.any(Note)
        repository = by.any(Repository).name
        started = await by.started(
            couriered(), secrets={"key": by.any(str)}, repository=repository
        )
        shelved = await started.serve("shelved", note, Codebase(repository=repository))
        assert isinstance(shelved, Accepted)
        assert shelved.output == Noted(text=note.text)

    @lup.scenario
    async def a_part_keeping_what_lasts_while_it_runs_has_a_directory_apart(
        self, by: Testing
    ) -> None:
        """A part with a field typed `Runtime` is given a directory of its own where it runs, apart from its `Data`, there to write what lasts only while it runs."""
        note = by.any(Note)
        repository = by.any(Repository).name
        started = await by.started(
            couriered(), secrets={"key": by.any(str)}, repository=repository
        )
        pinned = await started.serve("pinned", note, Codebase(repository=repository))
        assert isinstance(pinned, Accepted)
        assert pinned.output == Noted(text=note.text)


class Naming(Model):
    """Whose code a promise runs a part's tool as: a project's, or the machine's own."""

    machine: bool


class WithinPromises(Part):
    """What a project can count on of a call naming another project: only the machine's own parts may."""

    @lup.scenario
    async def only_the_machines_code_names_a_project(self, by: Testing) -> None:
        """A service call made within a project another than the caller's own (`lup.within`) is refused where a project's code makes it, and carried where the machine's own parts make it: a project's code calls its own project's parts alone."""
        naming = by.any(Naming)
        note = by.any(Note)
        started = await by.started(
            couriered(), secrets={"key": by.any(str)}, machine=naming.machine
        )
        called = await started.call("forwarded", note, by.any(Agent))
        assert isinstance(called, Accepted) == naming.machine
        if isinstance(called, Refused):
            assert "Vault.sealed" in called.rejection.about
