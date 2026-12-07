"""Sessions' promises: what the operator, and a session's agent, can count on of the sessions lup starts and holds itself, each in a room of its own.

Each is checked through the harness, the machine's parts started as the
machine's own (`machine=True`), a project open, and every program they run
stood in for as the promise scripts it: podman, git's store, uv, curl fetching
each runtime's CLI, and each session's holder, run by the machine's own Python,
so the gate checks what lup asks of each without running any (`README.md` here,
*Promises*). A session's hooks reach the machine as its room's socket carries
them, by the session's agent, each payload as Claude Code gives it.

The machine's sweep runs beside each promise, on the harness's clock, its timer
firing wherever hypothesis picks: a promise holds whenever it looks.
"""

import asyncio
import csv
import fcntl
import hashlib
import io
import json
import os
import shlex
import sys
import tarfile
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Literal, get_args
lazy from collections.abc import AsyncGenerator, Coroutine

from pydantic import Field, JsonValue

import lup
import lup.core.testing
import lup.machine
from lup import Agent, Codebase, Machine, Model, MutableModel, Operator, Part
from lup.core.testing import (
    Accepted,
    Answering,
    Guidance,
    ProgramRun,
    RealGit,
    Refused,
    Responding,
    Scripted,
    Section,
    Started,
    Step,
    Testing,
    TypedIn,
)


def home(kept: Path, *settings: str) -> str:
    """Return the home repository's declaration, as lup's own declares it, its rooms keeping what they share across sessions in `kept`, the second lup's state read in `kept` too, never where the operator's is, the machine given `settings` beside it, each a field as a declaration writes it."""
    given = ", ".join(
        [
            f"rooms_keep=Path({str(kept)!r})",
            f"second_lup_state=Path({str(kept / SECOND_LUP)!r})",
            *settings,
        ]
    )
    return f"""
from datetime import timedelta
from pathlib import Path

from lup import Modules, Project
from lup.machine.module import Hosting

project = Project(modules=Modules.default().add(Hosting({given})))
"""


REPOSITORY = "harmon"
"""The project the promises open, which every session starts in."""

HOLDER = "lup.machine.environment.sessions.holder"
"""The holder's module, which the machine's Python runs."""

SECOND_LUP = "second-lup"
"""Where the second lup keeps its state, among what the promise's rooms keep."""


class Stored(Model):
    """An object of git's store: its id, and its content as git hashes it."""

    id: str
    content: bytes

    @classmethod
    def of(cls, kind: str, content: bytes) -> Stored:
        """Return the object of `kind` holding `content`, named by its id, as git names one in a repository of SHA-1."""
        framed = b"".join([f"{kind} {len(content)}".encode(), b"\0", content])
        return cls(
            id=hashlib.sha1(framed, usedforsecurity=False).hexdigest(),
            content=content,
        )


TREE = Stored.of("tree", b"")
"""An empty tree: the commit the operator approves holds no file."""

COMMIT = Stored.of(
    "commit",
    f"tree {TREE.id}\nauthor a <a> 0 +0000\ncommitter a <a> 0 +0000\n\nm\n".encode(),
)
"""The commit of the project the operator approves."""


class Store(Model, Responding):
    """git's object store as the promises stand it in, holding the approved commit: answering `git cat-file --batch=%(objectsize)` as git does."""

    objects: list[Stored] = [COMMIT, TREE]

    def answered(self, arguments: list[str], given: bytes | None) -> Answering | None:
        """Answer a `cat-file` run, each object asked on its own line: its size on a line, its content, then a newline; and a `config` run, as git does for a repository naming no remote: no value found, and each written."""
        if "config" in arguments:
            return Answering(status=1 if "get" in arguments else 0)
        if "cat-file" not in arguments or given is None:
            return None
        held = {each.id: each.content for each in self.objects}

        def told(asked: str) -> bytes:
            content = held.get(asked)
            if content is None:
                return f"{asked} missing\n".encode()
            return b"".join([f"{len(content)}\n".encode(), content, b"\n"])

        return Answering(
            output=b"".join(told(each) for each in given.decode().splitlines())
        )


PLAN: JsonValue = {"format": 1, "parts": [], "tools": [], "files": []}
"""The project's plan: no part of its own, so opening it starts no container,
and a room runs none of its parts."""

GUIDANCE = Guidance(
    sections=[Section(module="core", method="told", text="Work in your worktree.")]
)
"""What a session of the project is told at its start, as its declaration
renders it."""


class Podman(MutableModel, Responding, arbitrary_types_allowed=True):
    """podman as the promises stand it in: images there, the project's plan and guidance rendered, every start and stop succeeding, and each container asked to stop heard."""

    plan: JsonValue = PLAN
    """The project's plan, as planning its declaration prints it."""
    guidance: Guidance = GUIDANCE
    """What a session of the project is told at its start, as its declaration
    renders it."""
    stops: list[str] = []
    """Each container asked to stop, by its name, in order."""
    heard: asyncio.Event = Field(default_factory=asyncio.Event)
    """Set each time a container's asked to stop."""

    async def stopped(self, name: str) -> None:
        """Wait until the container named `name` is asked to stop."""
        while name not in self.stops:
            self.heard.clear()
            await self.heard.wait()

    def answered(self, arguments: list[str], given: bytes | None) -> Answering | None:
        """Answer each run as podman would."""
        del given
        match arguments:
            case ["version", *_]:
                return Answering(output="6.1.0\n")
            case ["image", "exists", *_]:
                return Answering()
            case ["run", "--interactive", *_] if (
                f"--name=lup-plan-{REPOSITORY}" in arguments
            ):
                return Answering(output=json.dumps(self.plan))
            case ["run", "--interactive", *_] if (
                f"--name=lup-told-{REPOSITORY}" in arguments
            ):
                return Answering(output=self.guidance.model_dump_json())
            case ["run", "--interactive", *_] if any(
                each.startswith(f"--name=lup-{REPOSITORY}-worktree-")
                for each in arguments
            ):
                return Answering()
            case ["run", "--detach", *_]:
                return Answering()
            case ["stop", *_, name]:
                self.stops = [*self.stops, name]
                self.heard.set()
                return Answering()
            case ["ps", *_]:
                return Answering(output="[]")
            case _:
                return None


UV = Scripted(answers=[Answering(when=["python", "dir"], output="/srv/python\n")])
"""uv as the promises stand it in: saying the machine keeps Python at
`/srv/python`."""


def packed(files: dict[str, bytes]) -> bytes:
    """Return a gzipped tar archive holding `files`, by their paths in it."""
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w:gz") as tar:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            member.mode = 0o755
            tar.addfile(member, io.BytesIO(content))
    return archive.getvalue()


class Vendors(Model):
    """What each runtime's vendor publishes, as the promises stand it in: one version of each CLI, its manifest or release saying its checksum."""

    claude: str = "https://downloads.claude.ai/claude-code-releases"
    claude_version: str = "2.1.300"
    claude_cli: bytes = b"#!/bin/sh\n"
    codex: str = "https://releases.openai.com/codex"
    codex_version: str = "0.200.0"
    codex_target: str = "x86_64-unknown-linux-musl"
    codex_archive: str = "https://example.invalid/codex-package.tar.gz"

    def codex_package(self) -> bytes:
        """Return Codex's package, its manifest and its program."""
        manifest = {
            "version": self.codex_version,
            "target": self.codex_target,
            "entrypoint": "bin/codex",
        }
        return packed(
            {
                "codex-package.json": json.dumps(manifest).encode(),
                "bin/codex": b"#!/bin/sh\n",
            }
        )

    def published(self) -> dict[str, bytes]:
        """Return what each URL answers: each runtime's newest version, its manifest or release, and its CLI."""
        package = self.codex_package()
        release = json.dumps(
            {
                "tag_name": f"rust-v{self.codex_version}",
                "assets": [
                    {
                        "name": f"codex-package-{self.codex_target}.tar.gz",
                        "browser_download_url": self.codex_archive,
                        "digest": f"sha256:{hashlib.sha256(package).hexdigest()}",
                    }
                ],
            }
        ).encode()
        manifest = json.dumps(
            {
                "platforms": {
                    "linux-x64": {
                        "checksum": hashlib.sha256(self.claude_cli).hexdigest()
                    }
                }
            }
        ).encode()
        claude = f"{self.claude}/{self.claude_version}"
        return {
            f"{self.claude}/latest": f"{self.claude_version}\n".encode(),
            f"{claude}/manifest.json": manifest,
            f"{claude}/linux-x64/claude": self.claude_cli,
            f"{self.codex}/channels/latest": release,
            f"{self.codex}/releases/{self.codex_version}/release.json": release,
            self.codex_archive: package,
        }


class Curl(Model, Responding):
    """curl as the promises stand it in: what a vendor publishes at the URL asked for written where it's asked to, any other URL failing as an HTTP error does."""

    published: dict[str, bytes] = Field(default_factory=lambda: Vendors().published())

    def answered(self, arguments: list[str], given: bytes | None) -> Answering | None:
        """Write what the URL asked for answers into the file `--output` names."""
        del given
        into = Path(arguments[arguments.index("--output") + 1])
        content = self.published.get(arguments[-1])
        if content is None:
            return Answering(status=22, error="The requested URL returned error: 404")
        into.write_bytes(content)
        return Answering()


class Beginning(Model):
    """How a holder begins its session's conversation, of which the promises read whether it's started or goes on, lup's id for it, and the runtime's it goes on with."""

    begun: str
    session: str
    known_as: str | None = None


class Holding(Model):
    """What a holder is started with, of which the promises read the socket it listens on for the room's first program, the worktree its session works in, and how it begins it."""

    room: Path
    worktree: Path
    begin: Beginning


def holds(run: ProgramRun) -> Holding | None:
    """Return what `run` started a holder with, where it started one."""
    if HOLDER not in run.arguments or "start" not in run.arguments:
        return None
    if run.given is None:
        return None
    return Holding.model_validate_json(run.given)


class Ordered(Model):
    """An order a holder is told, of which the promises read its kind and the words a turn starts on."""

    order: str
    text: str = ""


def ordered(run: ProgramRun, kind: str) -> bool:
    """Say whether `run` told a holder an order of `kind`."""
    return (
        HOLDER in run.arguments
        and "order" in run.arguments
        and run.given is not None
        and Ordered.model_validate_json(run.given).order == kind
    )


class Holder(MutableModel, Responding, arbitrary_types_allowed=True):
    """Each session's holder as the promises stand it in: it starts at once, answers every order with where its session stands, connected, ready and idle, and hears each order, in order."""

    holds: list[Holding] = []
    """What each holder started was given, in order."""
    orders: list[Ordered] = []
    """Each order told a holder, in order."""
    heard: asyncio.Event = Field(default_factory=asyncio.Event)
    """Set each time an order is told, or a holder started."""
    gone: list[str] = []
    """The sessions, by lup's id, whose holder is gone, as a machine's restart
    leaves one whose room it stopped: an order to it isn't answered, until a
    holder of the session's is started again."""

    def answered(self, arguments: list[str], given: bytes | None) -> Answering | None:
        """Answer a holder's start, or an order told one, saying where its session stands; an order to a holder gone, with a failure."""
        if HOLDER not in arguments or given is None:
            return None
        standing = json.dumps({"connected": True, "up": True, "busy": False})
        place = arguments.index(HOLDER) + 1
        match arguments[place]:
            case "start":
                holding = Holding.model_validate_json(given)
                self.holds = [*self.holds, holding]
                self.gone = [
                    each for each in self.gone if each != holding.begin.session
                ]
                self.heard.set()
                return Answering(output=standing)
            case "order" if Path(arguments[place + 1]).stem in self.gone:
                return Answering(status=1, error="no holder listens there")
            case "order":
                self.orders = [*self.orders, Ordered.model_validate_json(given)]
                self.heard.set()
                return Answering(output=standing)
            case _:
                return None

    async def resumed(self, session: str) -> Holding:
        """Wait until a holder is started resuming the session lup knows as `session`, and return what it was given."""
        while True:
            found = [
                each
                for each in self.holds
                if each.begin.begun == "resume" and each.begin.session == session
            ]
            if found:
                return found[0]
            self.heard.clear()
            await self.heard.wait()

    async def looked(self, times: int) -> None:
        """Wait until `times` more orders asking where a session stands are told, as as many sweeps over a running session tell them."""
        goal = self.kinds().count("standing") + times
        while self.kinds().count("standing") < goal:
            self.heard.clear()
            await self.heard.wait()

    def kinds(self) -> list[str]:
        """Return the kind of each order told, in order."""
        return [each.order for each in self.orders]

    async def told(self, kind: str) -> None:
        """Wait until a holder is told an order of `kind`."""
        while kind not in self.kinds():
            self.heard.clear()
            await self.heard.wait()


class Refusing(Holder):
    """Each session's holder as the promises stand it in, but refusing the next order of each kind it's set to, as one that doesn't answer does, then answering again."""

    refusing: list[str] = []
    """The kinds of order whose next a holder refuses, each once."""
    refused: list[Ordered] = []
    """Each order a holder refused, in order."""

    def answered(self, arguments: list[str], given: bytes | None) -> Answering | None:
        """Refuse an order of a kind it's set to refuse, once; answer anything else as `Holder` does."""
        ordering = (
            HOLDER in arguments and arguments[arguments.index(HOLDER) + 1] == "order"
        )
        if not ordering or given is None:
            return super().answered(arguments, given)
        order = Ordered.model_validate_json(given)
        if order.order not in self.refusing:
            return super().answered(arguments, given)
        self.refusing = [each for each in self.refusing if each != order.order]
        self.refused = [*self.refused, order]
        self.heard.set()
        return Answering(status=1, error="the holder didn't answer")

    async def refused_one(self, kind: str) -> None:
        """Wait until a holder refuses an order of `kind`."""
        while kind not in [each.order for each in self.refused]:
            self.heard.clear()
            await self.heard.wait()


class Listed(Model):
    """A session as the machine lists it, of which the promises read lup's id for it, its name and its room."""

    session: str
    name: str
    room: str


class Listing(Model):
    """Every session the machine lists."""

    sessions: list[Listed] = []


class CacheListed(Model):
    """A cache as `lup machine caches` lists it, of which the promises read its name and what it holds."""

    name: str
    bytes: int


class CachesListed(Model):
    """What `lup machine caches` lists, of which the promises read each cache a module declares."""

    caches: list[CacheListed] = []


class Tooled(Model):
    """A tool as an offer lists it, of which the promises read its name."""

    name: str


class Way(Model):
    """A method a part serves, as an offer lists it, of which the promises read its door, its name and who may call it."""

    door: str
    name: str
    parties: list[str] = []


class Served(Model):
    """A part as an offer lists it, of which the promises read the methods it serves."""

    doorways: list[Way] = []


class Tooling(Model):
    """A plan as an offer carries it, of which the promises read its tools and its parts."""

    tools: list[Tooled] = []
    parts: list[Served] = []


class Offered(Model):
    """What a caller may call, of which the promises read the tools offered."""

    plan: Tooling


class Vouched(Model):
    """A call as the machine carries it, of which the promises read whom it's by."""

    by: JsonValue


class Carried(Model):
    """Where a call come in on a socket goes, of which the promises read the call as carried."""

    call: Vouched


class Specific(Model):
    """What Claude Code reads of a hook's answer for its hook alone: what the agent's told beside it, and what a call's given in place of what it was."""

    told: str | None = Field(default=None, alias="additionalContext")
    updated: dict[str, JsonValue] | None = Field(default=None, alias="updatedInput")


class Printed(Model):
    """What a hook prints for Claude Code to read."""

    specific: Specific = Field(default_factory=Specific, alias="hookSpecificOutput")


class Spoken(Model):
    """What a hook answers its runtime: what it prints, and the status it ends with."""

    output: str
    status: int = 0

    def printed(self) -> Specific:
        """Return what it prints for its hook alone, as Claude Code reads it."""
        return Printed.model_validate_json(self.output).specific


class Telling(Model):
    """How many times one item was told to one party, as the inbox says it."""

    item: int
    party: str
    times: int


class Concerned(Model):
    """Where one concern stands, as the inbox says it: its title, and who holds it."""

    title: str
    holder: str


class Inboxed(Model):
    """The project's inbox as data, of which the promises read what waits on the operator, what's new to them, what's been settled, what's been told whom, and who holds each concern."""

    waiting: list[int] = []
    new: list[int] = []
    settled: list[int] = []
    told: list[Telling] = []
    concerns: list[Concerned] = []


class Untold(Model):
    """Each agent of the project with something not yet told them, as the inbox lists them for the sweep to wake."""

    agents: list[Agent] = []


class Inside(Model):
    """Where lup's things land in a room, as the promises check them."""

    sockets: Path = Path("/run/lup")
    """The room's directory of sockets."""


class Machined(Model, arbitrary_types_allowed=True):
    """The machine's parts as a promise starts them: a project open, each program stood in for, and where the project's git directory is."""

    started: Started
    podman: Podman
    holder: Holder
    common: Path
    """The project's common git directory on the machine."""
    kept: Path
    """Where the machine's rooms keep what they share across sessions, the
    second lup's state among it (`SECOND_LUP`)."""

    async def taken(
        self, name: str, known_as: str, worktree: Path, prompt: str | None = None
    ) -> Accepted | Refused:
        """Take over the conversation Claude Code calls `known_as`, run in `worktree`, as a session called `name`, its first turn `prompt` where given, as the operator does, and say what came of it."""
        return await self.started.run(
            "machine",
            "launch",
            {
                "repository": REPOSITORY,
                "name": name,
                "resume": known_as,
                "worktree": str(worktree),
                **({} if prompt is None else {"prompt": prompt}),
            },
            Operator(),
        )

    def recorded(self, known_as: str, worktree: Path) -> None:
        """Keep a record of the conversation Claude Code calls `known_as`, run in `worktree`, where the project's rooms keep their history, as Claude Code files one: in the folder named for the directory it ran in, each character but an ASCII letter or digit a `-`."""
        common = hashlib.sha256(str(self.common).encode()).hexdigest()
        folder = "".join(
            each if each.isascii() and each.isalnum() else "-" for each in str(worktree)
        )
        history = self.kept / "homes" / "projects" / common / "claude" / "projects"
        record = history / folder / f"{known_as}.jsonl"
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text('{"type": "user"}\n')

    def writer(self, known_as: str, launch: str) -> Path:
        """Return the lock the second lup's launch `launch` holds while it writes the conversation Claude Code calls `known_as`, as its state keeps it, made with the file naming the launch beside it."""
        writers = self.kept / SECOND_LUP / "writers" / "claude"
        writers.mkdir(parents=True, exist_ok=True)
        (writers / f"{known_as}.launch").write_text(launch)
        lock = writers / f"{known_as}.lock"
        lock.touch()
        return lock

    async def session(
        self,
        name: str,
        runtime: str = "claude",
        *,
        room: str | None = None,
        made: bool = False,
        start: str | None = None,
    ) -> Accepted | Refused:
        """Start a session called `name` on `runtime`, in a worktree of its own, made for it where `made`, as the operator does, in the project's room `room` where one's named, and say what came of it."""
        return await self.started.run(
            "machine",
            "launch",
            {
                "repository": REPOSITORY,
                "runtime": runtime,
                "name": name,
                **({} if made else {"worktree": str(self.common / "tree" / name)}),
                **({} if room is None else {"room": room}),
                **({} if start is None else {"start": start}),
            },
            Operator(),
        )

    async def begun(
        self, name: str, runtime: str = "claude", *, room: str | None = None
    ) -> str:
        """Start a session called `name` on `runtime`, in the project's room `room` where one's named, which must start, and return lup's id for it."""
        started = await self.session(name, runtime, room=room)
        assert isinstance(started, Accepted), started
        return await self.known(name)

    async def known(self, name: str) -> str:
        """Return lup's id for the session called `name`, which lup must know."""
        [session] = [
            each.session for each in (await self.listed()) if each.name == name
        ]
        return session

    async def listed(self) -> list[Listed]:
        """Return every session lup knows, as it lists them."""
        known = await self.started.serve("known", {}, Machine())
        assert isinstance(known, Accepted), known
        return Listing.model_validate_json(known.answer()).sessions

    def directory(self, session: str) -> Path:
        """Return the directory of sockets on the machine of the room of the session lup knows as `session`, which must have started once."""
        [sockets] = mounted(self.room(session), Inside().sockets)
        return source_of(sockets)

    async def called(self, session: str, tool: str) -> Accepted | Refused:
        """Carry a call to the tool named `tool` come in from the room of the session lup knows as `session`, as the machine does, and say where it goes."""
        call: JsonValue = {
            "format": 1,
            "kind": "tool",
            "tool": tool,
            "given": {},
            "by": {"party": "operator"},
        }
        return await self.started.serve(
            "routed",
            {"directory": str(self.directory(session)), "call": call},
            Machine(),
        )

    async def sizes(self) -> list[CacheListed]:
        """Return each cache the project's rooms keep, with what it holds, as `lup machine caches` lists them."""
        listed = await self.started.run(
            "machine", "caches", {"repository": REPOSITORY}, Operator()
        )
        assert isinstance(listed, Accepted), listed
        return CachesListed.model_validate_json(listed.answer()).caches

    async def offered(self, session: str) -> list[str]:
        """Return the tools the room of the session lup knows as `session` is offered, by name."""
        offered = await self.started.serve(
            "offered", {"directory": str(self.directory(session))}, Machine()
        )
        assert isinstance(offered, Accepted), offered
        return [
            each.name
            for each in Offered.model_validate_json(offered.answer()).plan.tools
        ]

    async def callable(self, session: str) -> list[str]:
        """Return the tools the room of the session lup knows as `session` is offered that its agent may call, by name."""
        offered = await self.started.serve(
            "offered", {"directory": str(self.directory(session))}, Machine()
        )
        assert isinstance(offered, Accepted), offered
        plan = Offered.model_validate_json(offered.answer()).plan
        theirs = [
            way.name
            for part in plan.parts
            for way in part.doorways
            if way.door == "tool" and Agent.__name__ in way.parties
        ]
        return [each.name for each in plan.tools if each.name in theirs]

    async def guided(self, session: str) -> str:
        """Return what the room of the session lup knows as `session`, on Claude Code, is told at its start, as its runtime reads it: lup's file of guidance among the session's own files."""
        variables = [each.removeprefix("--env=") for each in self.room(session)]
        [configuration] = [
            each.removeprefix("GIT_CONFIG_GLOBAL=")
            for each in variables
            if each.startswith("GIT_CONFIG_GLOBAL=")
        ]
        told = Path(configuration).with_name("guidance.md")
        return await asyncio.to_thread(told.read_text)

    def room(self, session: str) -> list[str]:
        """Return podman's arguments starting the room of the session lup knows as `session`, which must have started once."""
        [command] = [
            each
            for each in self.started.ran("podman")
            if "--detach" in each and f"--name=lup-{REPOSITORY}-{session}" in each
        ]
        return command

    async def hooked(
        self, session: str, hook: str, payload: dict[str, JsonValue]
    ) -> Accepted | Refused:
        """Send one of a Claude Code session's hooks from its room, as its hook command does, by the session's agent the room vouches for."""
        given: dict[str, JsonValue] = {
            "hook_event_name": hook,
            "session_id": session,
            "cwd": str(self.common / "tree"),
            **payload,
        }
        return await self.started.serve(
            "hooked",
            {"hook": hook, "payload": json.dumps(given)},
            Agent.of(session),
        )

    async def routed(self, directory: Path) -> Accepted | Refused:
        """Carry a call to one of lup's tools come in on the socket in `directory`, as the machine does, which says it's the operator's."""
        call: JsonValue = {
            "format": 1,
            "kind": "tool",
            "tool": "note",
            "given": {},
            "by": {"party": "operator"},
        }
        return await self.started.serve(
            "routed", {"directory": str(directory), "call": call}, Machine()
        )

    async def inboxed(self) -> Inboxed:
        """Return the project's inbox as data, as its code reads it."""
        read = await self.started.serve("standing", {}, Codebase(repository=REPOSITORY))
        assert isinstance(read, Accepted), read
        return Inboxed.model_validate_json(read.answer())

    async def told(self, name: str, text: str) -> int:
        """Tell the agent called `name` `text`, as the operator does, and return the number of the item it's told in."""
        before = await self.inboxed()
        sent = await self.started.run(
            "inbox",
            "address",
            {"repository": REPOSITORY, "to": name, "text": text},
            Operator(),
        )
        assert isinstance(sent, Accepted), sent
        after = await self.inboxed()
        known = [each.item for each in before.told]
        [number] = [
            each.item
            for each in after.told
            if each.party == f"@{name}" and each.item not in known
        ]
        return number

    async def holding(self, title: str) -> str:
        """Return who holds the concern titled `title`, as `@` cites them, which must be there."""
        [found] = [
            each for each in (await self.inboxed()).concerns if each.title == title
        ]
        return found.holder

    async def stands(self, name: str) -> str | None:
        """Return the tone the line of the agent called `name` says how they stand in, as the list of parties shows it."""
        shown = await self.started.view(
            "inbox", "parties", {"repository": REPOSITORY}, Operator()
        )
        assert isinstance(shown, Accepted), shown
        assert isinstance(shown.output, lup.Blocks)
        [line] = [
            block
            for block in shown.output.every()
            if isinstance(block, lup.Fold)
            and block.kind == "party"
            and any(each.text == f"@{name}" for each in block.summary)
        ]
        return next(
            (each.tone for each in line.summary if each.tone.startswith("agent-")),
            None,
        )

    async def untold(self) -> list[Agent]:
        """Return each agent of the project with something not yet told them, whom the sweep wakes."""
        listed = await self.started.serve(
            "untold", {"repository": REPOSITORY}, Machine()
        )
        assert isinstance(listed, Accepted), listed
        return Untold.model_validate_json(listed.answer()).agents

    async def times(self, name: str, item: int) -> int:
        """Return how many times the item numbered `item` was told to the agent called `name`."""
        inbox = await self.inboxed()
        return sum(
            each.times
            for each in inbox.told
            if each.party == f"@{name}" and each.item == item
        )


def placed(place: Path, real: RealGit | None = None, *, clone: bool = False) -> Path:
    """Make the project's common git directory in `place`, its configuration and its worktrees' directory, as a room mounts them, and return it: a bare repository's own directory, or a clone's `.git` where `clone`; a repository of `real` git's, bare, holding the commit the operator approves, where it's given."""
    common = place / REPOSITORY / ".git" if clone else place / f"{REPOSITORY}.git"
    if real is not None:
        real.made(common, bare=True)
        for kind, stored in [("tree", TREE), ("commit", COMMIT)]:
            real.git(
                "hash-object",
                "-t",
                kind,
                "-w",
                "--stdin",
                cwd=common,
                given=stored.content,
            )
    (common / "tree").mkdir(parents=True)
    (common / "config").touch()
    return common


async def machine_started(
    by: Testing,
    settings: list[str],
    kept: Path,
    podman: Podman,
    holder: Holder,
    real: RealGit | None = None,
) -> Started:
    """Start the machine's parts as the machine's own, the machine given `settings`, its rooms keeping what they share in `kept`, never where the operator's are, podman stood in for by `podman`, each session's holder by `holder`, and git by `real` git where it's given."""
    return await by.started(
        lup.core.testing.Repository(declaration=home(kept, *settings)),
        programs={
            "podman": podman,
            "git": Store() if real is None else real,
            "uv": UV,
            "curl": Curl(),
            sys.executable: holder,
        },
        machine=True,
    )


@asynccontextmanager
async def machined(
    by: Testing,
    *settings: str,
    real: RealGit | None = None,
    plan: JsonValue = PLAN,
    clone: bool = False,
    layers: dict[str, str] | None = None,
    holder: Holder | None = None,
) -> AsyncGenerator[Machined]:
    """Start the machine's parts as the machine's own, the machine given `settings`, and open the project the operator approved a commit of, its plan `plan`, in a directory of the promise's own, removed once the parts have stopped: its repository `real` git's where it's given; the operator's configuration a directory of the promise's own too, holding `layers`, each file's text by its path there, never the operator's own; each session's holder stood in for by `holder` where it's given."""
    with tempfile.TemporaryDirectory(prefix="lup-sessions-") as directory:
        place = await asyncio.to_thread(Path(directory).resolve)
        common = await asyncio.to_thread(placed, place, real, clone=clone)
        configuration = place / "configuration"
        for path, text in (layers or {}).items():
            await asyncio.to_thread(written, configuration / path, text)
        podman = Podman(plan=plan)
        holder = Holder() if holder is None else holder
        started = await machine_started(
            by,
            [*settings, f"configuration=Path({str(configuration)!r})"],
            place / "kept",
            podman,
            holder,
            real,
        )
        approved = await started.run(
            "machine",
            "approve",
            {"repository": REPOSITORY, "common": str(common), "commit": COMMIT.id},
            Operator(),
        )
        assert isinstance(approved, Accepted), approved
        opened = await started.serve(
            "opened", {"repository": REPOSITORY, "common": str(common)}, Machine()
        )
        assert isinstance(opened, Accepted), opened
        try:
            yield Machined(
                started=started,
                podman=podman,
                holder=holder,
                common=common,
                kept=place / "kept",
            )
        finally:
            await started.stopped()


def written(path: Path, text: str) -> None:
    """Write `text` to the file at `path`, the directories holding it made first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def mounts(command: list[str]) -> list[list[str]]:
    """Return each mount among podman's arguments `command`, as its fields."""
    return [
        next(csv.reader([each.removeprefix("--mount=")]))
        for each in command
        if each.startswith("--mount=")
    ]


def mounted(command: list[str], destination: Path) -> list[list[str]]:
    """Return each mount among podman's arguments `command` landing at `destination`, as its fields."""
    return [each for each in mounts(command) if f"destination={destination}" in each]


def destination_of(mount: list[str]) -> Path:
    """Return where in the container a mount's fields say it lands."""
    [destination] = [
        each.removeprefix("destination=")
        for each in mount
        if each.startswith("destination=")
    ]
    return Path(destination)


def source_of(mount: list[str]) -> Path:
    """Return the directory of the machine's a mount's fields say it mounts."""
    [source] = [
        each.removeprefix("source=") for each in mount if each.startswith("source=")
    ]
    return Path(source)


def spoken(answered: Accepted | Refused) -> Specific:
    """Return what a hook's answer has Claude Code read for its hook alone, which the hook must have answered."""
    assert isinstance(answered, Accepted), answered
    return Spoken.model_validate_json(answered.answer()).printed()


type Wall = Literal[
    "--rm",
    "--init",
    "--pull=never",
    "--userns=keep-id",
    "--cap-drop=all",
    "--security-opt=no-new-privileges",
]
"""What every container lup starts stands behind, as podman's options."""


GIT = RealGit()
"""git, run for real, for the promises whose room hides what's in the repository."""


class Planted(Model):
    """What a promise plants in a worktree of the project before a room starts, each of it there or not, and whether the project's plan names its own files that hold secrets in place of lup's."""

    committed: bool = False
    """`.env`, as committed."""
    changed: bool = False
    """`config/.env`, committed, then changed to content git never held."""
    untracked: bool = False
    """`.env.local`, never committed."""
    nested: bool = False
    """`tmp/clone/.env`, as `.env` is committed, in a repository of its own."""
    large: bool = False
    """`big.pem`, over a mebibyte, never committed."""
    locked: bool = False
    """`locked/`, a directory nobody may list."""
    environments: bool = False
    """`.venv/` at the worktree's root, and `tools/.venv/` below it."""
    own: bool = False
    """`config/bot.toml`, never committed, which the plan names alone where it
    names its own."""
    declared: bool = False
    """Whether the plan names `config/bot.toml` alone, in place of lup's own
    names."""

    def plan(self) -> JsonValue:
        """Return the project's plan: naming no files that hold secrets, which leaves lup's own, or naming its own alone."""
        if not self.declared:
            return PLAN
        named: JsonValue = [{"pattern": "config/bot.toml", "why": "the bot's token"}]
        return {
            "format": 1,
            "parts": [],
            "tools": [],
            "files": [],
            "secret_files": named,
        }

    def made(self, common: Path) -> dict[Path, bool]:
        """Make a worktree of the repository at `common`, its first commit holding `.env` and `config/.env`, then what's planted; and return each path planted, whether the room should hide it."""
        worktree = common / "tree" / "main"
        GIT.git(
            "worktree",
            "add",
            "--quiet",
            "-b",
            "main",
            str(worktree),
            COMMIT.id,
            cwd=common,
        )
        GIT.committed(worktree, {".env": "TOKEN=\n", "config/.env": "TOKEN=\n"})
        named = not self.declared
        planted: dict[Path, bool] = {}
        if self.committed:
            planted[worktree / ".env"] = False
        if self.changed:
            (worktree / "config" / ".env").write_text("TOKEN=never-committed\n")
            planted[worktree / "config" / ".env"] = named
        if self.untracked:
            (worktree / ".env.local").write_text("TOKEN=secret\n")
            planted[worktree / ".env.local"] = named
        if self.nested:
            clone = GIT.made(worktree / "tmp" / "clone")
            (clone / ".env").write_text("TOKEN=\n")
            planted[clone / ".env"] = named
        if self.large:
            with (worktree / "big.pem").open("wb") as big:
                big.truncate((1 << 20) + 1)
            planted[worktree / "big.pem"] = named
        if self.locked and os.geteuid() != 0:
            (worktree / "locked").mkdir(mode=0)
            planted[worktree / "locked"] = True
        if self.environments:
            (worktree / ".venv").mkdir()
            (worktree / "tools" / ".venv").mkdir(parents=True)
            planted[worktree / ".venv"] = True
            planted[worktree / "tools" / ".venv"] = False
        if self.own:
            (worktree / "config" / "bot.toml").write_text("token = 'secret'\n")
            planted[worktree / "config" / "bot.toml"] = self.declared
        return planted


type Kept = Literal["plain", "bare", "clone"]
"""What a directory lent to a room is: a directory of files, a bare repository
with a worktree under it, as lup's own are kept, or a clone."""


class Lent(Model):
    """A directory a project's profile lends its sessions' rooms, as a promise makes it: what it is, and whether the room may write it."""

    kept: Kept
    writable: bool

    def plan(self, path: Path) -> JsonValue:
        """Return the project's plan, lending the directory at `path` as its profile says."""
        lent: JsonValue = [{"path": str(path), "writable": self.writable}]
        return {"format": 1, "parts": [], "tools": [], "files": [], "lent": lent}

    def made(self, path: Path) -> dict[Path, bool]:
        """Make the directory at `path`: a note, a `.env.local` never committed, and, in a repository, a `.env` as committed, in its worktree; return each file made, whether the room should hide it."""
        match self.kept:
            case "plain":
                root = path
                root.mkdir()
            case "bare":
                GIT.made(path, bare=True)
                root = path / "tree" / "main"
                GIT.git("worktree", "add", "--quiet", "--orphan", str(root), cwd=path)
            case "clone":
                root = GIT.made(path)
        files: dict[Path, bool] = {}
        if self.kept != "plain":
            GIT.committed(root, {".env": "TOKEN=\n"})
            files[root / ".env"] = False
        (root / "notes.md").write_text("what was measured\n")
        (root / ".env.local").write_text("TOKEN=secret\n")
        return {**files, root / "notes.md": False, root / ".env.local": True}


class Unlendable(Model):
    """What a profile lends that no room can be lent: a path that isn't there, a file, a path neither absolute nor from the operator's home, one inside the room's own repository, one holding it, and one holding what lup mounts in the room of its own, where rooms keep their history."""

    lends: Literal["missing", "file", "relative", "inside", "holding", "kept"]


class Said(Model):
    """A path a session's start says its room hides."""

    path: Path


class Counted(Model):
    """How many things an answer's line says there are."""

    count: int


class Begun(Model):
    """A session's start as it answers, of which the promises read its agent, what its room hides, and how many it says under its line."""

    agent: Agent | None = None
    hid: Counted | None = None
    hidden: list[Said] = []


def unlocked(planted: dict[Path, bool]) -> None:
    """Let each directory planted be listed again, so the promise's directory can be removed."""
    for path in planted:
        if path.name == "locked":
            path.chmod(0o755)


def covered(command: list[str], path: Path) -> bool:
    """Say whether podman's arguments `command` cover `path` read-only by something empty of the machine's own, mounted after what holds it."""
    landing = mounted(command, path)
    return any("ro=true" in each and source_of(each) != path for each in landing)


class Named(Model):
    """What a session is called, as the operator names one."""

    name: Literal["reader", "harmon-bot", "story.teller", "writer_2"]


class Runtimed(Model):
    """A runtime a session runs on, by lup's name for it."""

    runtime: Literal["claude", "codex"]


class Conversed(Model):
    """A conversation lup didn't start, as the second lup ran one: the runtime's id for it."""

    known_as: uuid.UUID

    def id(self) -> str:
        """Return the id as Claude Code writes one."""
        return str(self.known_as)


class Called(Model):
    """A call a session's conversation is about to make, as its hook says it: to one of lup's own tools or another, by the session's own conversation or a subagent's."""

    tool: Literal["mcp__lup__note", "mcp__lup__send", "Bash", "Read", "mcp__other__lup"]
    conversation: Literal["a1b2c3", "agent-7", "x"] | None = None
    """The subagent's id, as Claude Code names one; none for the session's own."""
    given: dict[Literal["text", "to", "command", "path"], str] = {}
    """What the tool's given."""

    def payload(self) -> dict[str, JsonValue]:
        """Return what Claude Code's `PreToolUse` is given of it."""
        return {
            "tool_name": self.tool,
            "tool_input": {str(key): value for key, value in self.given.items()},
            "tool_use_id": "toolu_1",
            **({} if self.conversation is None else {"agent_id": self.conversation}),
        }


class Committer(Model):
    """Who the operator's git names as committing in a repository: each of `user.name` and `user.email`, or neither set."""

    name: Literal["Ada Lovelace", "op", "Ågot Ørn"] | None
    email: Literal["ada@example.com", "op@localhost"] | None


class Words(Model):
    """Words someone says: an agent's last words of a turn, or the operator's to an agent."""

    text: str = Field(min_length=1, max_length=200)


class Later(Model):
    """A hook a subagent's conversation runs after their end, as a later turn of theirs does, by the subagent it names as Claude Code's hooks name one."""

    hook: Literal["UserPromptSubmit", "PreToolUse", "PostToolUse", "SubagentStart"]
    agent_id: Literal["a1b2c3", "agent-7"] = "a1b2c3"
    agent_type: Literal["explore", "worker"] = "explore"

    def subagent(self) -> dict[str, JsonValue]:
        """Return what every hook of the subagent's is given of them."""
        return {"agent_id": self.agent_id, "agent_type": self.agent_type}

    def payload(self) -> dict[str, JsonValue]:
        """Return what the hook is given."""
        match self.hook:
            case "UserPromptSubmit":
                return {**self.subagent(), "prompt": "go on"}
            case "SubagentStart":
                return self.subagent()
            case "PreToolUse" | "PostToolUse":
                return {
                    **self.subagent(),
                    "tool_name": "Bash",
                    "tool_input": {"command": "ls"},
                    "tool_response": {"stdout": ""},
                    "tool_use_id": "toolu_3",
                }


class Next(Model):
    """The hook a session's own conversation runs at its next prompt or a call's end, which tells them what waits."""

    hook: Literal["UserPromptSubmit", "PostToolUse"]

    def payload(self) -> dict[str, JsonValue]:
        """Return what the hook is given."""
        if self.hook == "UserPromptSubmit":
            return {"prompt": "go on"}
        return {
            "tool_name": "Bash",
            "tool_input": {"command": "ls"},
            "tool_response": {"stdout": ""},
            "tool_use_id": "toolu_2",
        }


class Most(Model):
    """The most sessions a promise's machine runs at once."""

    most: int = Field(ge=1, le=3)


class SessionsPromises(Part):
    """What the operator, and a session's agent, can count on of the sessions lup starts and holds."""

    @lup.scenario
    async def a_session_starts_held_in_a_room_of_its_own(self, by: Testing) -> None:
        """Starting a session starts its holder, then its room: behind the walls every container stands behind, its first program the one connecting its runtime to its holder, over the socket the holder listens on in the room's own directory of sockets, mounted at `/run/lup`, then its runtime; a call from that directory is by the session's own agent, whatever it says."""
        named, runtime = by.any(Named).name, by.any(Runtimed).runtime
        inside = Inside()
        async with machined(by) as machine:
            session = await machine.begun(named, runtime)
            runs = machine.started.heard.runs
            command = machine.room(session)
            holding = next(
                index
                for index, each in enumerate(runs)
                if HOLDER in each.arguments and "start" in each.arguments
            )
            rooming = next(
                index for index, each in enumerate(runs) if each.arguments == command
            )
            assert holding < rooming
            assert all(wall in command for wall in get_args(Wall.__value__))
            assert any(each.startswith("--pids-limit=") for each in command)
            tag = next(
                index
                for index, each in enumerate(command)
                if each.startswith("localhost/lup:")
            )
            program = command[tag + 1 :]
            assert program.index("lup.machine.environment.sessions.connected") == 3
            assert program.index("-m") == 2
            separator = program.index("--")
            assert program[separator + 1] == runtime
            [sockets] = mounted(command, inside.sockets)
            assert "ro=true" not in sockets
            directory = source_of(sockets)
            [holds] = machine.holder.holds
            connecting = Path(program[separator - 1])
            assert holds.room.parent == directory
            assert connecting.parent == inside.sockets
            assert holds.room.name == connecting.name
            routed = await machine.routed(directory)
            assert isinstance(routed, Accepted), routed
            carried = Carried.model_validate_json(routed.answer())
            assert carried.call.by == Agent.of(session).model_dump(mode="json")

    @lup.scenario
    async def the_installed_lup_starts_sessions(self, by: Testing) -> None:
        """Whoever only installs lup, naming no home repository, starts sessions as the operator does: the machine's parts the installed `lup` runs, from the declaration it ships, offer the operator `lup spawn`."""
        shipped = Path(lup.machine.__file__).with_name("installed.py")
        declaration = await asyncio.to_thread(shipped.read_text)
        started = await by.started(
            lup.core.testing.Repository(declaration=declaration),
            programs={"podman": Podman(), "git": Store(), "uv": UV, "curl": Curl()},
            machine=True,
        )
        typed = await started.typed(["--help"], Operator())
        assert typed.listed is not None
        assert "spawn" in typed.listed

    @lup.scenario
    async def spawn_starts_a_session_where_its_typed(self, by: Testing) -> None:
        """`lup spawn NAME`, typed in a worktree of a project running, starts a session called so on that project: told `--prompt`'s words as its first turn where they're given, idle where they aren't."""
        named, words, prompted = by.any(Named).name, by.any(Words).text, by.any(bool)
        async with machined(by) as machine:
            where = lup.core.testing.TypedIn(
                directory=machine.common / "tree" / "dev",
                repository=REPOSITORY,
                common=machine.common,
            )
            worktree = machine.common / "tree" / named
            prompt = [f"--prompt={words}"] if prompted else []
            typed = await machine.started.typed(
                ["spawn", named, f"--worktree={worktree}", *prompt],
                Operator(),
                typed_in=where,
            )
            assert typed.status == 0, typed
            [holds] = machine.holder.holds
            assert holds.worktree == worktree
            turns = [
                each.text for each in machine.holder.orders if each.order == "turn"
            ]
            assert turns == ([words] if prompted else [])

    @lup.scenario
    async def a_session_under_a_name_taken_starts_called_a_variant_of_it(
        self, by: Testing
    ) -> None:
        """A session started under a name its project's inbox holds already, as a concern's, starts all the same, its agent called the first variant of it no party or concern holds (`name-2`): it's listed so, its agent is told so once, at the first hook of theirs telling them anything, and what's said to that name reaches them."""
        named, words = by.any(Named).name, by.any(Words).text
        async with machined(by) as machine:
            watcher = Agent.of(str(uuid.uuid4())).model_dump(mode="json")
            opened = await machine.started.serve(
                "concern",
                {"agent": watcher, "said": {"text": "watch it", "name": named}},
                Codebase(repository=REPOSITORY),
            )
            assert isinstance(opened, Accepted), opened
            started = await machine.session(named)
            assert isinstance(started, Accepted), started
            [listed] = await machine.listed()
            assert listed.name == f"{named}-2"
            first = await machine.hooked(
                listed.session, "SessionStart", {"source": "startup"}
            )
            assert f"`@{listed.name}`" in (spoken(first).told or "")
            item = await machine.told(listed.name, words)
            await machine.holder.told("turn")
            turns = [
                each.text for each in machine.holder.orders if each.order == "turn"
            ]
            assert any(f'item="{item}"' in each for each in turns)
            then = await machine.hooked(
                listed.session, "UserPromptSubmit", {"prompt": turns[-1]}
            )
            assert f"`@{listed.name}`" not in (spoken(then).told or "")

    @lup.invariant
    def only_the_operator_takes_a_conversation_over(self, step: Step) -> bool:
        """No call but the operator's starts a session going on with a conversation: an agent's spawn and a project's code start theirs afresh, so neither takes over another's conversation, the operator's own among them."""
        resumed = [
            each
            for run in step.programs
            if (each := holds(run)) is not None and each.begin.begun == "resume"
        ]
        return not resumed or isinstance(step.by(), Operator)

    @lup.scenario
    async def a_conversation_the_second_lup_ran_goes_on_where_it_ran(
        self, by: Testing
    ) -> None:
        """`lup spawn NAME --resume ID --worktree PATH` goes on with the conversation the runtime calls `ID`, from the record the project's rooms keep of it run in that worktree: its holder resumes it there, under the runtime's id as lup's, so the agent the inbox knew by it, ended as a conversion of the second lup's leaves them, is named so and holds what they held again. It's told once, beside its first start, that it goes on in this lup; its first turn is `--prompt`'s words where they're given; and it isn't taken over twice."""
        named, words, prompted = by.any(Named).name, by.any(Words).text, by.any(bool)
        known_as = by.any(Conversed).id()
        async with machined(by) as machine:
            worktree = machine.common / "tree" / named
            await asyncio.to_thread(worktree.mkdir)
            await asyncio.to_thread(machine.recorded, known_as, worktree)
            agent = Agent.of(known_as).model_dump(mode="json")
            opened = await machine.started.serve(
                "concern",
                {"agent": agent, "said": {"text": "watch the keys", "title": "keys"}},
                Codebase(repository=REPOSITORY),
            )
            assert isinstance(opened, Accepted), opened
            ended = await machine.started.serve(
                "agent_ended", {"repository": REPOSITORY, "agent": agent}, Machine()
            )
            assert isinstance(ended, Accepted), ended
            assert await machine.holding("keys") == "@no-agent"
            where = lup.core.testing.TypedIn(
                directory=machine.common / "tree" / "dev",
                repository=REPOSITORY,
                common=machine.common,
            )
            prompt = [f"--prompt={words}"] if prompted else []
            typed = await machine.started.typed(
                [
                    "spawn",
                    named,
                    f"--resume={known_as}",
                    f"--worktree={worktree}",
                    *prompt,
                ],
                Operator(),
                typed_in=where,
            )
            assert typed.status == 0, typed
            [holding] = machine.holder.holds
            assert holding.worktree == worktree
            assert holding.begin.begun == "resume"
            assert holding.begin.session == holding.begin.known_as == known_as
            assert await machine.holding("keys") == f"@{named}"
            turns = [
                each.text for each in machine.holder.orders if each.order == "turn"
            ]
            assert turns == ([words] if prompted else [])
            first = await machine.hooked(known_as, "SessionStart", {"source": "resume"})
            again = await machine.hooked(known_as, "SessionStart", {"source": "resume"})
            assert spoken(first).told is not None
            assert spoken(again).told is None
            twice = await machine.taken("again", known_as, worktree)
            assert isinstance(twice, Refused)
            assert named in twice.rejection.about
            assert len(machine.holder.holds) == 1

    @lup.scenario
    async def a_conversation_goes_on_only_from_a_record_its_rooms_keep(
        self, by: Testing
    ) -> None:
        """A conversation the project's rooms keep no record of run in the worktree named, as one run in another worktree or in no room of the project's, isn't taken over: refused before any holder or room starts, lup holding no session of it."""
        named, known_as, elsewhere = (
            by.any(Named).name,
            by.any(Conversed).id(),
            by.any(bool),
        )
        async with machined(by) as machine:
            worktree = machine.common / "tree" / named
            await asyncio.to_thread(worktree.mkdir)
            if elsewhere:
                other = machine.common / "tree" / "other"
                await asyncio.to_thread(machine.recorded, known_as, other)
            refused = await machine.taken(named, known_as, worktree)
            assert isinstance(refused, Refused)
            assert known_as in refused.rejection.about
            assert machine.holder.holds == []
            assert not [
                each for each in machine.started.ran("podman") if "--detach" in each
            ]
            assert all(each.session != known_as for each in await machine.listed())

    @lup.scenario
    async def a_conversation_the_second_lup_still_writes_isnt_taken_over(
        self, by: Testing
    ) -> None:
        """While a launch of the second lup's holds its lock on writing a conversation, taking the conversation over is refused, naming the launch, before any holder starts, since two processes writing one conversation branch its record; once the launch lets go, it goes on here."""
        named, known_as = by.any(Named).name, by.any(Conversed).id()
        launch = "6ead03247923f7fd"
        async with machined(by) as machine:
            worktree = machine.common / "tree" / named
            await asyncio.to_thread(worktree.mkdir)
            await asyncio.to_thread(machine.recorded, known_as, worktree)
            lock = await asyncio.to_thread(machine.writer, known_as, launch)
            held = await asyncio.to_thread(os.open, lock, os.O_RDWR)
            try:
                await asyncio.to_thread(fcntl.flock, held, fcntl.LOCK_EX)
                refused = await machine.taken(named, known_as, worktree)
            finally:
                await asyncio.to_thread(os.close, held)
            assert isinstance(refused, Refused)
            assert launch in refused.rejection.about
            assert machine.holder.holds == []
            taken = await machine.taken(named, known_as, worktree)
            assert isinstance(taken, Accepted), taken

    @lup.scenario
    async def a_room_holds_the_machines_own_lup_whole(self, by: Testing) -> None:
        """A session's room holds the machine's own lup whole, read-only at its own paths, for its first program, its hooks and its tool server to import: the machine's environment, and the directory `lup` is imported from where that's beside the environment, as an editable install's source tree is."""
        async with machined(by) as machine:
            session = await machine.begun(by.any(Named).name)
            command = machine.room(session)
        environment = Path(sys.prefix)
        source = Path(lup.__file__).parents[1]
        whole = [environment, *([] if source.is_relative_to(environment) else [source])]
        for directory in whole:
            [mount] = mounted(command, directory)
            assert "ro=true" in mount
            assert source_of(mount) == directory.resolve()

    @lup.scenario
    async def a_rooms_uv_places_each_projects_environment(self, by: Testing) -> None:
        """A session's room names no project's environment for every process, which would have uv sync a scratch project's lock into the worktree's: its own `uv`, on its `PATH` before the image's, places each project's environment among the session's own, in a directory the room mounts read-write apart from the repository, so an environment's files are links into uv's cache and none sits in a worktree, where the operator's own uv would run it."""
        async with machined(by) as machine:
            session = await machine.begun(by.any(Named).name)
            command = machine.room(session)
        variables = [each.removeprefix("--env=") for each in command]
        assert not any(each.startswith("UV_PROJECT_ENVIRONMENT=") for each in variables)
        [path] = [
            each.removeprefix("PATH=") for each in variables if each.startswith("PATH=")
        ]
        searched = [Path(each) for each in os.get_exec_path({"PATH": path})]
        own = next(each for each in searched if (each / "uv").is_file())
        assert any(
            "ro=true" in each and own.is_relative_to(source_of(each))
            for each in mounts(command)
            if "type=bind" in each
        )
        launched = (own / "uv").read_text().splitlines()[-1]
        exec_, python, isolated, script, environments, uv, rest = shlex.split(launched)
        assert (exec_, isolated, rest) == ("exec", "-I", "$@")
        assert Path(script).name == "environments.py"
        assert Path(uv) == Path("/usr/bin/uv")
        writable = [
            source_of(each)
            for each in mounts(command)
            if "type=bind" in each
            and "ro=true" not in each
            and Path(environments).is_relative_to(source_of(each))
        ]
        assert writable
        assert not Path(environments).is_relative_to(machine.common)
        assert Path(python).is_absolute()

    @lup.scenario
    async def a_session_is_told_each_tool_it_may_call_once(self, by: Testing) -> None:
        """Across what a session reads at its start, each tool its agent may call is named once: by a section of its project's guidance where one names it, else in the list its start adds, by its name and summary, as the machine's own tools are, which no module of the project serves; so a tool its runtime defers behind its tool search is never one it doesn't know of. A tool its agent may not call isn't named."""
        sectioned = by.any(bool)
        async with machined(by, plan=offering()) as machine:
            if sectioned:
                building = Section(
                    module="tools",
                    method="Building.told",
                    text="`build` builds the project.",
                    tools=["build"],
                )
                machine.podman.guidance = Guidance(
                    sections=[*GUIDANCE.sections, building]
                )
            session = await machine.begun(by.any(Named).name)
            offered = await machine.callable(session)
            told = await machine.guided(session)
        assert "build" in offered
        assert "audit" not in offered
        assert all(told.count(f"`{each}`") == 1 for each in offered)
        assert "`audit`" not in told

    @lup.scenario
    async def a_room_types_lup(self, by: Testing) -> None:
        """A session's room has `lup` on its `PATH`, read-only beside its own `uv`, as the operator types it: the lup of the project the working directory is in, run through the room's own `uv`, which places its environment, so a command running where it's typed (`lup check`) runs over the worktree's code; and the machine's own, isolated, where the image's uv finds no project there."""
        async with machined(by) as machine:
            session = await machine.begun(by.any(Named).name)
            command = machine.room(session)
        variables = [each.removeprefix("--env=") for each in command]
        [path] = [
            each.removeprefix("PATH=") for each in variables if each.startswith("PATH=")
        ]
        searched = [Path(each) for each in os.get_exec_path({"PATH": path})]
        own = next(each for each in searched if (each / "lup").is_file())
        assert (own / "uv").is_file()
        assert any(
            "ro=true" in each and own.is_relative_to(source_of(each))
            for each in mounts(command)
            if "type=bind" in each
        )
        lines = [shlex.split(each) for each in (own / "lup").read_text().splitlines()]
        [probe] = [each for each in lines if each and each[0] == "if"]
        assert probe[1:4] == ["/usr/bin/uv", "workspace", "dir"]
        [project, machines] = [each for each in lines if each and each[0] == "exec"]
        assert project[1:] == [str(own / "uv"), "run", "lup", "$@"]
        python, isolated, module, name, rest = machines[1:]
        assert Path(python).is_absolute()
        assert (isolated, module, rest) == ("-I", "-m", "$@")
        assert name == "lup.core.environment.command_line"

    @lup.scenario
    async def a_room_commits_as_the_operator(self, by: Testing) -> None:
        """A session's room commits as the operator: its git configuration names who their own git names in the repository, `user.name` and `user.email` each, so a commit there needs nothing set first; one their git leaves unset, the room's leaves unset too."""
        who = by.any(Committer)
        async with machined(by, real=GIT) as machine:
            config = str(machine.common / "config")
            for key, value in [("user.name", who.name), ("user.email", who.email)]:
                if value is not None:
                    GIT.git("config", "--file", config, key, value, cwd=machine.common)
            session = await machine.begun(by.any(Named).name)
            variables = [each.removeprefix("--env=") for each in machine.room(session)]
            [configuration] = [
                each.removeprefix("GIT_CONFIG_GLOBAL=")
                for each in variables
                if each.startswith("GIT_CONFIG_GLOBAL=")
            ]
            for key, value in [("user.name", who.name), ("user.email", who.email)]:
                asked = ["config", "get", "--file", configuration, key]
                if value is None:
                    unset = GIT.ran(asked, None, {}, machine.common)
                    assert unset.status == 1, unset
                else:
                    assert GIT.git(*asked, cwd=machine.common) == value

    @lup.scenario
    async def a_room_cant_swap_its_repositorys_git_directory(self, by: Testing) -> None:
        """A session's room can't rename or replace its repository's git directory, whose `config` the machine's git reads: a bare repository's is the root of the room's mount of it, and a clone's `.git` a mount of its own inside the clone's, read-write; its `config` and `hooks/` are read-only mounts after it."""
        clone = by.any(bool)
        async with machined(by, clone=clone) as machine:
            session = await machine.begun(by.any(Named).name)
            command = machine.room(session)
        destinations = [
            Path(each.removeprefix("destination="))
            for mount in mounts(command)
            for each in mount
            if each.startswith("destination=")
        ]
        [own] = mounted(command, machine.common)
        assert "ro=true" not in own
        assert source_of(own) == machine.common
        if clone:
            [tree] = mounted(command, machine.common.parent)
            assert "ro=true" not in tree
            assert destinations.index(machine.common.parent) < destinations.index(
                machine.common
            )
        for each in [machine.common / "config", machine.common / "hooks"]:
            [mount] = mounted(command, each)
            assert "ro=true" in mount
            assert destinations.index(each) > destinations.index(machine.common)

    @lup.scenario
    async def a_room_hides_what_holds_a_secret(self, by: Testing) -> None:
        """A session's room hides each file whose path its project's plan names as holding a secret, lup's own names where it names none, unless the repository's git objects hold its exact content: one never committed, or changed since, or too large to read, or in a repository nested in this one, whatever it holds. It hides each directory lup can't look in, and each worktree's own `.venv`, which the operator's uv runs. Each is covered read-only by something empty of the machine's own, and the session's start names each but the environments in its data, saying under its line only how many, which on a busy repository run to dozens; a file as committed, and anything else, stays in view."""
        planted = by.any(Planted)
        async with machined(by, real=GIT, plan=planted.plan()) as machine:
            expected = await asyncio.to_thread(planted.made, machine.common)
            try:
                started = await machine.session(by.any(Named).name)
            finally:
                await asyncio.to_thread(unlocked, expected)
            assert isinstance(started, Accepted), started
            [session] = [
                each
                for each in machine.started.ran("podman")
                if "--detach" in each and f"--name=lup-{REPOSITORY}-" in "".join(each)
            ]
        begun = Begun.model_validate_json(started.answer())
        said = [each.path for each in begun.hidden]
        assert (begun.hid.count if begun.hid is not None else 0) == len(said)
        for path, hidden in expected.items():
            assert covered(session, path) == hidden, path
            assert (path in said) == (hidden and path.name != ".venv"), path

    @lup.scenario
    async def a_room_is_lent_what_its_profile_lends(self, by: Testing) -> None:
        """A session's room is lent each directory the profile its session runs on lends, at its own path, read-only unless the profile says the room may write it, so nothing in it can be written: a directory of files, a bare repository with its worktrees, or a clone. Each file in it with a secret's name is hidden as in the room's own repository, unless its repository's git objects hold its exact content, and the session's start names it; the rest stays in view. A writable repository's git `config` and `hooks/` stay read-only, as the room's own repository's do."""
        lent = by.any(Lent)
        with tempfile.TemporaryDirectory(prefix="lup-lent-") as directory:
            path = await asyncio.to_thread(Path(directory).resolve) / "lent"
            made = await asyncio.to_thread(lent.made, path)
            async with machined(by, real=GIT, plan=lent.plan(path)) as machine:
                name = by.any(Named).name
                started = await machine.session(name)
                assert isinstance(started, Accepted), started
                command = machine.room(await machine.known(name))
        [mount] = mounted(command, path)
        assert source_of(mount) == path
        assert ("ro=true" in mount) != lent.writable
        inside = [
            each
            for each in mounts(command)
            if destination_of(each).is_relative_to(path)
        ]
        assert lent.writable or all("ro=true" in each for each in inside)
        said = [
            each.path for each in Begun.model_validate_json(started.answer()).hidden
        ]
        for each, hidden in made.items():
            assert covered(command, each) == hidden, each
            assert (each in said) == hidden, each
        if lent.writable and lent.kept != "plain":
            common = path if lent.kept == "bare" else path / ".git"
            for each in [common / "config", common / "hooks"]:
                [held] = mounted(command, each)
                assert "ro=true" in held

    @lup.scenario
    async def a_room_lent_what_it_cant_mount_is_refused(self, by: Testing) -> None:
        """A session whose profile lends what no room can be lent is refused, and its room never starts: where the lend is mistaken (a path that isn't there, a file, a path neither absolute nor from the operator's home, one inside the room's own repository or holding it), before its worktree is made, naming the lend as the profile writes it; where it would sit over or under what lup mounts in the room of its own, as the room starts."""
        unlendable = by.any(Unlendable).lends
        with tempfile.TemporaryDirectory(prefix="lup-lent-") as directory:
            scratch = await asyncio.to_thread(Path(directory).resolve)
            await asyncio.to_thread((scratch / "file").write_text, "a file\n")
            async with machined(by) as machine:
                lends = {
                    "missing": scratch / "gone",
                    "file": scratch / "file",
                    "relative": Path("notes"),
                    "inside": machine.common / "tree",
                    "holding": machine.common.parent,
                    "kept": machine.common.parent / "kept",
                }[unlendable]
                if unlendable == "kept":
                    await asyncio.to_thread(lends.mkdir, exist_ok=True)
                machine.podman.plan = Lent(kept="plain", writable=False).plan(lends)
                reopened = await machine.started.serve(
                    "opened",
                    {"repository": REPOSITORY, "common": str(machine.common)},
                    Machine(),
                )
                assert isinstance(reopened, Accepted), reopened
                name = by.any(Named).name
                started = await machine.session(name, made=True)
                runs = machine.started.ran("podman")
        rooms = [
            each
            for each in runs
            if "--detach" in each and f"--name=lup-{REPOSITORY}-" in "".join(each)
        ]
        worktrees = [
            each for each in runs if f"--name=lup-{REPOSITORY}-worktree-{name}" in each
        ]
        assert isinstance(started, Refused), started
        assert rooms == []
        if unlendable != "kept":
            assert str(lends) in started.rejection.about
            assert worktrees == []

    @lup.scenario
    async def a_project_is_planned_with_its_own_layer_alone(self, by: Testing) -> None:
        """A project is planned with the repository's own layer, where the operator keeps one, mounted read-only at its own path in the container planning it and named in what it's asked, so what it sets, a directory its sessions' profile lends among it, reaches what runs; the machine's layer, which holds what's never lent to a container, is neither mounted there nor named, whether it's there or not."""
        machine_layer, own = by.any(bool), by.any(bool)
        everyone = "lup/lup_project.local.py"
        alone = f"lup/repositories/{REPOSITORY}/lup_project.local.py"
        files = {
            **({everyone: "project = None\n"} if machine_layer else {}),
            **({alone: "project = None\n"} if own else {}),
        }
        async with machined(by, layers=files) as machine:
            [planning] = [
                each
                for each in machine.started.heard.runs
                if each.program == "podman"
                and f"--name=lup-plan-{REPOSITORY}" in each.arguments
            ]
            configuration = machine.common.parent / "configuration"
        asked = json.loads(planning.given or b"{}")
        expected = [configuration / alone] if own else []
        assert [Path(each) for each in asked["layers"]] == expected
        for each in expected:
            [layer] = mounted(planning.arguments, each)
            assert "ro=true" in layer
        assert mounted(planning.arguments, configuration / everyone) == []

    @lup.scenario
    async def a_sessions_room_reads_the_repositorys_own_layer(
        self, by: Testing
    ) -> None:
        """A session's room is lent the repository's own layer, where the operator keeps one, read-only where the room's `lup` reads it, under the room's home: the gate there keys its pass on the same layer `land` looks a pass up with on the machine, so a branch whose gate passed in its room lands. The machine's layer is lent to no room, whether it's there or not."""
        machine_layer, own = by.any(bool), by.any(bool)
        everyone = "lup/lup_project.local.py"
        alone = f"lup/repositories/{REPOSITORY}/lup_project.local.py"
        files = {
            **({everyone: "project = None\n"} if machine_layer else {}),
            **({alone: "project = None\n"} if own else {}),
        }
        async with machined(by, layers=files) as machine:
            session = await machine.begun(by.any(Named).name)
            room = machine.room(session)
            configuration = machine.common.parent / "configuration"
        [home] = [
            Path(each.removeprefix("--env=HOME="))
            for each in room
            if each.startswith("--env=HOME=")
        ]
        reads = mounted(room, home / ".config" / alone)
        assert len(reads) == (1 if own else 0)
        for each in reads:
            assert source_of(each) == configuration / alone
            assert "ro=true" in each
        assert not any(
            source_of(each) == configuration / everyone for each in mounts(room)
        )

    @lup.scenario
    async def a_subagents_call_to_lups_tools_is_stamped(self, by: Testing) -> None:
        """A call about to run, as a session's hook says it, is read with the session's runtime: a subagent's call to one of lup's own tools is answered with what it's given and lup's stamp of their conversation beside it; the session's own conversation's call, or a call to another tool, runs as it is, unstamped; a hook from the room of a session lup never started is refused."""
        called, stranger = by.any(Called), by.any(Agent)
        async with machined(by) as machine:
            session = await machine.begun(by.any(Named).name)
            answered = await machine.hooked(session, "PreToolUse", called.payload())
            updated = spoken(answered).updated
            if called.conversation is None or not called.tool.startswith("mcp__lup__"):
                assert updated is None
            else:
                assert updated is not None
                assert called.given.items() <= updated.items()
                [stamp] = [
                    value for key, value in updated.items() if key not in called.given
                ]
                assert stamp == called.conversation
            refused = await machine.started.serve(
                "hooked",
                {"hook": "PreToolUse", "payload": json.dumps(called.payload())},
                stranger,
            )
            assert isinstance(refused, Refused)

    @lup.scenario
    async def what_waits_is_told_at_the_next_hook_once(self, by: Testing) -> None:
        """What waits in the inbox for a session's own agent, mid-turn, is told them at their next prompt or a call's end, once: the hooks after tell them nothing of it."""
        named, words = by.any(Named).name, by.any(Words).text
        first, then = by.any(Next), by.any(Next)
        async with machined(by) as machine:
            session = await machine.begun(named)
            began = await machine.hooked(
                session, "UserPromptSubmit", {"prompt": "start"}
            )
            assert spoken(began).told is None
            item = await machine.told(named, words)
            telling = spoken(await machine.hooked(session, first.hook, first.payload()))
            assert telling.told is not None
            assert f'item="{item}"' in telling.told
            again = await machine.hooked(session, then.hook, then.payload())
            assert spoken(again).told is None
            assert await machine.times(named, item) == 1

    @lup.scenario
    async def a_calls_start_tells_nothing(self, by: Testing) -> None:
        """What waits for a session's own agent isn't told as a call starts, where it would reach the model only once the call returns, and a call waiting on the inbox would hold on news its own start took: it's told at the call's end."""
        named, words = by.any(Named).name, by.any(Words).text
        async with machined(by) as machine:
            session = await machine.begun(named)
            await machine.hooked(session, "UserPromptSubmit", {"prompt": "start"})
            item = await machine.told(named, words)
            starting = await machine.hooked(
                session, "PreToolUse", Called(tool="Bash").payload()
            )
            assert spoken(starting).told is None
            finished = await machine.hooked(
                session, "PostToolUse", Next(hook="PostToolUse").payload()
            )
            told = spoken(finished).told
            assert told is not None
            assert f'item="{item}"' in told

    @lup.scenario
    async def a_subagent_runs_again_at_any_hook_of_theirs(self, by: Testing) -> None:
        """A subagent whose conversation ended reads as running again at their next hook, whichever it is, since a runtime may say their conversation started only as it's made, as Codex does: what they hold is theirs again."""
        named, later = by.any(Named).name, by.any(Later)
        async with machined(by) as machine:
            session = await machine.begun(named)
            subagent: dict[str, JsonValue] = {
                "party": "agent",
                "id": f"{session}/{later.agent_id}",
                "session": session,
            }
            opened = await machine.started.serve(
                "concern",
                {
                    "agent": subagent,
                    "said": {"text": "watch the keys", "title": "keys"},
                },
                Codebase(repository=REPOSITORY),
            )
            assert isinstance(opened, Accepted), opened
            await machine.hooked(
                session,
                "SubagentStop",
                {**later.subagent(), "last_assistant_message": "done"},
            )
            assert await machine.holding("keys") == "@no-agent"
            await machine.hooked(session, later.hook, later.payload())
            assert await machine.holding("keys") != "@no-agent"

    @lup.scenario
    async def a_subagents_end_is_told_to_their_session(self, by: Testing) -> None:
        """A subagent's conversation ending, as Claude Code's `SubagentStop` says, is told to their session's own agent at their next hook, as lup's word that they ended, and isn't news to the operator."""
        named = by.any(Named).name
        subagent = Later(hook="SubagentStart").subagent()
        async with machined(by) as machine:
            session = await machine.begun(named)
            await machine.hooked(session, "UserPromptSubmit", {"prompt": "start"})
            await machine.hooked(session, "SubagentStart", subagent)
            before = await machine.inboxed()
            ended = await machine.hooked(
                session,
                "SubagentStop",
                {**subagent, "last_assistant_message": "found it"},
            )
            assert isinstance(ended, Accepted), ended
            told = spoken(
                await machine.hooked(session, "UserPromptSubmit", {"prompt": "go on"})
            ).told
            assert told is not None
            assert 'kind="inbox:agent-end"' in told
            after = await machine.inboxed()
            [words] = [each for each in after.new if each not in before.new]
            assert f"@{words}" in told

    @lup.scenario
    async def a_turns_last_words_are_kept_as_its_end(self, by: Testing) -> None:
        """A session's own conversation ending their turn, as its `Stop` hook says, has their last words kept in the inbox as their turn's end, in their buffer, new to the operator."""
        named, words = by.any(Named).name, by.any(Words).text
        async with machined(by) as machine:
            session = await machine.begun(named)
            before = await machine.inboxed()
            stopped = await machine.hooked(
                session, "Stop", {"last_assistant_message": words}
            )
            assert isinstance(stopped, Accepted), stopped
            after = await machine.inboxed()
            [new] = [each for each in after.new if each not in before.new]
            buffer = await machine.started.view(
                "inbox",
                "party",
                {"repository": REPOSITORY, "name": named},
                Operator(),
            )
            assert isinstance(buffer, Accepted), buffer
            assert isinstance(buffer.output, lup.Blocks)
            [heading] = [
                each
                for each in buffer.output.every()
                if isinstance(each, lup.Fold) and each.id == f"item-{new}"
            ]
            [text] = [
                each
                for each in buffer.output.every()
                if isinstance(each, lup.Markdown) and each.id == f"item-{new}-text"
            ]
            assert any("turn-end" in span.text for span in heading.summary)
            assert text.text == words

    @lup.scenario
    async def a_room_starts_its_projects_room_parts_as_its_session(
        self, by: Testing
    ) -> None:
        """A session's room whose project has parts run in each session's room starts them as that session's, given a directory of the session's own for what they keep and one in memory for what lasts while the room runs; a project with none starts none there."""
        roomed = by.any(bool)
        part: JsonValue = {
            "module": "papers",
            "part": "Writing",
            "holds": {"room": roomed},
            "doorways": [],
        }
        plan: JsonValue = {"format": 1, "parts": [part], "tools": [], "files": []}
        async with machined(by, plan=plan) as machine:
            session = await machine.begun(by.any(Named).name)
            command = machine.room(session)
            served = [
                json.loads(command[at + 1])
                for at, each in enumerate(command)
                if each == "--serving"
            ]
            if not roomed:
                assert not served
                return
            [start] = served
            assert start["session"] == session
            assert start["parts"] == ["papers.Writing"]
            assert start["data"] is not None
            assert start["runtime"] is not None

    @lup.scenario
    async def ending_a_session_ends_its_holder_and_room(self, by: Testing) -> None:
        """Ending a session tells its holder to end, then stops its room; a call from its room is refused from then on."""
        named = by.any(Named).name
        async with machined(by) as machine:
            session = await machine.begun(named)
            room = f"lup-{REPOSITORY}-{session}"
            [sockets] = mounted(machine.room(session), Inside().sockets)
            ended = await machine.started.run(
                "machine",
                "stop",
                {"agent": Agent.of(session).model_dump(mode="json")},
                Operator(),
            )
            assert isinstance(ended, Accepted), ended
            runs = machine.started.heard.runs
            [ending] = [
                index for index, each in enumerate(runs) if ordered(each, "end")
            ]
            stopping = [
                index
                for index, each in enumerate(runs)
                if each.program == "podman"
                and each.arguments[0] == "stop"
                and each.arguments[-1] == room
            ]
            assert stopping
            assert ending < min(stopping)
            gone = await machine.routed(source_of(sockets))
            assert isinstance(gone, Refused)

    @lup.scenario
    async def ending_says_what_it_did(self, by: Testing) -> None:
        """Ending a session running ends it; ending one stopped as it was idle ends its agent too, and answers otherwise, since nothing ran; ending one ended already is refused, naming it, until a reply starts it again, when it ends as any running."""
        named, idled = by.any(Named).name, by.any(bool)

        async with machined(by, "session_idle=timedelta(minutes=30)") as machine:
            session = await machine.begun(named)

            async def end(machine: Machined) -> Accepted | Refused:
                return await machine.started.run(
                    "machine",
                    "stop",
                    {"agent": Agent.of(session).model_dump(mode="json")},
                    Operator(),
                )

            await machine.hooked(session, "SessionStart", {"source": "startup"})
            if idled:
                await machine.podman.stopped(f"lup-{REPOSITORY}-{session}")
            first = await end(machine)
            assert isinstance(first, Accepted), first
            again = await end(machine)
            assert isinstance(again, Refused)
            assert named in again.rejection.about
            await machine.told(named, "one more thing")
            await machine.holder.told("turn")
            revived = await end(machine)
            assert isinstance(revived, Accepted), revived
            assert (type(first.output) is type(revived.output)) != idled

    @lup.scenario
    async def stopping_an_agent_ends_their_session(self, by: Testing) -> None:
        """An agent's block offers stopping their session and interrupting its turn, and `lup stop @agent` runs it, as the stop key on that block does: the session ends, and their block offers neither once they've ended."""
        named = by.any(Named).name

        async def offered(machine: Machined) -> list[str]:
            cited = await machine.started.view(
                "inbox",
                "cited",
                {"cite": f"@{named}", "repository": REPOSITORY},
                Operator(),
            )
            assert isinstance(cited, Accepted), cited
            assert isinstance(cited.output, lup.Blocks)
            return [each.verb for each in cited.output.blocks[0].offers]

        async with machined(by) as machine:
            await machine.begun(named)
            before = await offered(machine)
            assert "stop" in before
            assert "interrupt" in before
            where = TypedIn(directory=Path("/"), repository=REPOSITORY)
            stopped = await machine.started.typed(
                ["stop", f"@{named}"], Operator(), typed_in=where
            )
            assert stopped.status == 0, stopped.error
            assert stopped.call is not None
            assert stopped.call.kind == "command"
            runs = machine.started.heard.runs
            assert any(ordered(each, "end") for each in runs)
            after = await offered(machine)
            assert "stop" not in after
            assert "interrupt" not in after

    @lup.scenario
    async def past_the_most_sessions_running_a_start_is_refused(
        self, by: Testing
    ) -> None:
        """Past `Hosting.most_sessions` sessions running, a start is refused before its holder or room starts; one ended makes room for another."""
        most, ending = by.any(Most).most, by.any(bool)
        async with machined(by, f"most_sessions={most}") as machine:
            names = [f"reader-{each}" for each in range(most)]
            begun = [await machine.begun(name) for name in names]
            if ending:
                ended = await machine.started.run(
                    "machine",
                    "stop",
                    {"agent": Agent.of(begun[0]).model_dump(mode="json")},
                    Operator(),
                )
                assert isinstance(ended, Accepted), ended

            def rooms() -> int:
                return len(
                    [
                        each
                        for each in machine.started.ran("podman")
                        if "--detach" in each
                    ]
                )

            holders, started = len(machine.holder.holds), rooms()
            past = await machine.session("writer")
            assert isinstance(past, Accepted) == ending
            assert (len(machine.holder.holds) == holders) != ending
            assert (rooms() == started) != ending

    @lup.scenario
    async def an_idle_session_with_something_for_it_is_woken(self, by: Testing) -> None:
        """A session idle, its own agent told something in the inbox, is woken by the sweep: its holder told to start a turn on what waits, which is told once, never again at its hooks, the turn's own start's among them."""
        named, words, later = by.any(Named).name, by.any(Words).text, by.any(Next)
        async with machined(by) as machine:
            session = await machine.begun(named)
            item = await machine.told(named, words)
            await machine.holder.told("turn")
            after = await machine.hooked(session, later.hook, later.payload())
            assert spoken(after).told is None
            await machine.holder.looked(1)
            assert await machine.times(named, item) == 1

    @lup.scenario
    async def a_reply_starts_a_session_a_restart_stopped_again(
        self, by: Testing
    ) -> None:
        """A session whose holder is gone and room stopped, as a machine's restart leaves one, not ended, is started again by a reply to it: its holder resumes its conversation, under the runtime's id for it, and the reply is told once, as its turn, never beside the start that resumes it."""
        named, words = by.any(Named).name, by.any(Words).text
        async with machined(by) as machine:
            session = await machine.begun(named)
            await machine.hooked(session, "SessionStart", {"source": "startup"})
            machine.holder.gone = [session]
            await machine.podman.stopped(f"lup-{REPOSITORY}-{session}")
            item = await machine.told(named, words)
            resumed = await machine.holder.resumed(session)
            assert resumed.begin.known_as == session
            start = await machine.hooked(session, "SessionStart", {"source": "resume"})
            assert f'item="{item}"' not in (spoken(start).told or "")
            await machine.holder.told("turn")
            await machine.holder.looked(1)
            assert await machine.times(named, item) == 1

    @lup.scenario
    async def a_session_stopped_under_its_agent_reads_interrupted(
        self, by: Testing
    ) -> None:
        """A session whose holder goes away mid-turn, as its room stopping or the machine's restart leaves one, has its agent read interrupted rather than at work once the sweep has looked; cleared, as `lup done` on them does, they read idle, and the sweep looking again doesn't bring it back; a reply to them starts their session again, cleared or not, its conversation resumed, and they read interrupted no more."""
        named, words, clearing = by.any(Named).name, by.any(Words).text, by.any(bool)
        async with machined(by) as machine:
            session = await machine.begun(named)
            await machine.begun("other")
            await machine.hooked(session, "SessionStart", {"source": "startup"})
            turned = await machine.hooked(
                session, "UserPromptSubmit", {"prompt": "go on"}
            )
            assert isinstance(turned, Accepted), turned
            assert await machine.stands(named) == "agent-running"
            machine.holder.gone = [session]
            while await machine.stands(named) != "agent-interrupted":
                await machine.holder.looked(1)
            if clearing:
                where = TypedIn(directory=Path("/"), repository=REPOSITORY)
                cleared = await machine.started.typed(
                    ["done", f"@{named}"], Operator(), typed_in=where
                )
                assert cleared.status == 0, cleared.error
                assert await machine.stands(named) == "agent-idle"
                await machine.holder.looked(2)
                assert await machine.stands(named) == "agent-idle"
            await machine.told(named, words)
            resumed = await machine.holder.resumed(session)
            assert resumed.begin.known_as == session
            await machine.holder.told("turn")
            assert await machine.stands(named) == "agent-idle"

    @lup.scenario
    async def a_resume_refused_says_why_once(self, by: Testing) -> None:
        """A reply to a session that can't be started again, as past the most sessions running, tells the operator why once, in an item in its agent's name that waits on them, however many sweeps refuse it; once a later sweep starts it, that item waits no more."""
        named, words = by.any(Named).name, by.any(Words).text
        async with machined(by, "most_sessions=1") as machine:
            session = await machine.begun(named)
            await machine.hooked(session, "SessionStart", {"source": "startup"})
            machine.holder.gone = [session]
            await machine.podman.stopped(f"lup-{REPOSITORY}-{session}")
            other = await machine.begun("other")
            before = (await machine.inboxed()).waiting
            await machine.told(named, words)
            await machine.holder.looked(4)
            failed = [
                each for each in (await machine.inboxed()).waiting if each not in before
            ]
            assert len(failed) == 1
            assert not any(
                each.begin.session == session and each.begin.begun == "resume"
                for each in machine.holder.holds
            )
            ended = await machine.started.run(
                "machine",
                "stop",
                {"agent": Agent.of(other).model_dump(mode="json")},
                Operator(),
            )
            assert isinstance(ended, Accepted), ended
            await machine.holder.resumed(session)
            await machine.holder.told("turn")
            assert failed[0] not in (await machine.inboxed()).waiting

    @lup.scenario
    async def a_session_idle_past_its_time_is_ended(self, by: Testing) -> None:
        """A session idle past `Hosting.session_idle` is ended by the sweep: its holder told to end, then its room stopped."""
        named = by.any(Named).name
        async with machined(by, "session_idle=timedelta(0)") as machine:
            session = await machine.begun(named)
            room = f"lup-{REPOSITORY}-{session}"
            await machine.podman.stopped(room)
            runs = machine.started.heard.runs
            ending = [index for index, each in enumerate(runs) if ordered(each, "end")]
            stopping = next(
                index
                for index, each in enumerate(runs)
                if each.program == "podman"
                and each.arguments[0] == "stop"
                and each.arguments[-1] == room
            )
            assert ending
            assert min(ending) < stopping

    @lup.scenario
    async def a_look_that_fails_doesnt_end_the_sweep(self, by: Testing) -> None:
        """A look of the sweep's that fails, as one whose holder doesn't answer the turn it's told, ends nothing: the sweep looks again, so what the operator says to the session after it still wakes it."""
        named = by.any(Named).name
        first, then = by.any(Words).text, by.any(Words).text
        holder = Refusing()
        async with machined(by, holder=holder) as machine:
            await machine.begun(named)
            holder.refusing = ["turn"]
            await machine.told(named, first)
            await holder.refused_one("turn")
            await machine.told(named, then)
            await holder.told("turn")

    @lup.scenario
    async def a_turn_refused_leaves_what_waits_untold(self, by: Testing) -> None:
        """A turn waking a session that its holder doesn't answer tells its agent nothing: what waits stays untold, and the next turn that starts carries it, told once."""
        named, words = by.any(Named).name, by.any(Words).text
        holder = Refusing()
        async with machined(by, holder=holder) as machine:
            await machine.begun(named)
            holder.refusing = ["turn"]
            item = await machine.told(named, words)
            await holder.refused_one("turn")
            await holder.looked(2)
            turns = [each.text for each in holder.orders if each.order == "turn"]
            assert any(f'item="{item}"' in each for each in turns)
            assert await machine.times(named, item) == 1

    @lup.scenario
    async def a_failure_a_later_turn_gets_past_waits_no_more(self, by: Testing) -> None:
        """A turn waking a session that its holder doesn't answer tells the operator so once, in an item waiting on them; once a later turn carries what waits for the session, that item waits on them no more, settled telling nobody: nothing of it is left to wake the session's agent."""
        named, words = by.any(Named).name, by.any(Words).text
        holder = Refusing()
        async with machined(by, holder=holder) as machine:
            session = await machine.begun(named)
            before = (await machine.inboxed()).waiting
            holder.refusing = ["turn"]
            await machine.told(named, words)
            await holder.refused_one("turn")
            await holder.told("turn")
            await holder.looked(1)
            inbox = await machine.inboxed()
            assert len(inbox.settled) == 1
            assert [each for each in inbox.waiting if each not in before] == []
            assert Agent.of(session) not in await machine.untold()


def tool_spec(name: str) -> JsonValue:
    """Return what a session is told of a tool named `name`, taking nothing."""
    return {
        "name": name,
        "description": f"Do {name}.",
        "input_schema": {"type": "object", "properties": {}},
    }


def offering() -> JsonValue:
    """Return a project's plan whose one module, `tools`, serves its sessions' agents two tools, `build` and `test`, and the operator a third, `audit`."""
    ways: list[JsonValue] = [
        {"door": "tool", "name": "build", "parties": ["Agent"]},
        {"door": "tool", "name": "test", "parties": ["Agent"]},
        {"door": "tool", "name": "audit", "parties": ["Operator"]},
    ]
    return {
        "format": 1,
        "modules": [{"name": "core"}, {"name": "tools"}],
        "parts": [
            {
                "module": "tools",
                "part": "Building",
                "holds": {"room": True},
                "doorways": ways,
            }
        ],
        "tools": [tool_spec("build"), tool_spec("test"), tool_spec("audit")],
        "files": [],
        "rooms": [{"name": "dev", "side": "dev", "modules": ["core", "tools"]}],
    }


def two_sided(caches: list[JsonValue] | None = None) -> JsonValue:
    """Return a project's plan with two rooms, each holding a module whose part run in the room serves a tool: `dev` holding `tools` (`build`), `project` holding `papers` (`submit`), and the caches `caches`."""
    parts: list[JsonValue] = [
        {
            "module": module,
            "part": part,
            "holds": {"room": True},
            "doorways": [{"door": "tool", "name": tool, "parties": ["Agent"]}],
        }
        for module, part, tool in [
            ("tools", "Building", "build"),
            ("papers", "Writing", "submit"),
        ]
    ]
    return {
        "format": 1,
        "modules": [{"name": "core"}, {"name": "tools"}, {"name": "papers"}],
        "parts": parts,
        "tools": [tool_spec("build"), tool_spec("submit")],
        "files": [],
        "rooms": [
            {"name": "dev", "side": "dev", "modules": ["core", "tools"]},
            {"name": "project", "side": "project", "modules": ["core", "papers"]},
        ],
        "caches": caches or [],
    }


class Sided(Model):
    """A room of the two-sided project's, on its dev side or its project side, with what's served there and what isn't."""

    room: Literal["dev", "project"]

    def mine(self) -> str:
        """Return the tool its module serves."""
        return "build" if self.room == "dev" else "submit"

    def other(self) -> str:
        """Return the tool the other room's module serves."""
        return "submit" if self.room == "dev" else "build"

    def part(self) -> str:
        """Return the part of its module run in its sessions' rooms."""
        return "tools.Building" if self.room == "dev" else "papers.Writing"


def elan(variable: str = "ELAN_HOME") -> JsonValue:
    """Return a cache as a module declares it: a toolchain's home, told in `variable`, its programs on the `PATH`."""
    return {
        "name": "elan",
        "why": "Lean's toolchains",
        "variable": variable,
        "programs": "bin",
    }


def told(command: list[str], variable: str) -> str:
    """Return the value podman's arguments `command` give the container's `variable`, which they must give."""
    [value] = [
        each.removeprefix(f"--env={variable}=")
        for each in command
        if each.startswith(f"--env={variable}=")
    ]
    return value


class RoomedSessionsPromises(Part):
    """What a project can count on of its dev side and its project side: a session in a room gets that room's modules alone, a project-side session uses the commit the project runs, every room holds the project's caches, and a project's code and its agents start sessions in its rooms."""

    @lup.scenario
    async def a_session_gets_its_rooms_modules_alone(self, by: Testing) -> None:
        """A session started in a room keeps it, is offered the tools of that room's modules alone, is refused a tool of a module its room doesn't hold, and has the parts of its room's modules alone run in its room."""
        sided, named = by.any(Sided), by.any(Named).name
        async with machined(by, plan=two_sided()) as machine:
            session = await machine.begun(named, room=sided.room)
            [listed] = [
                each for each in await machine.listed() if each.session == session
            ]
            assert listed.room == sided.room
            offered = await machine.offered(session)
            assert sided.mine() in offered
            assert sided.other() not in offered
            assert isinstance(await machine.called(session, sided.mine()), Accepted)
            assert isinstance(await machine.called(session, sided.other()), Refused)
            command = machine.room(session)
            [start] = [
                json.loads(command[at + 1])
                for at, each in enumerate(command)
                if each == "--serving"
            ]
            assert start["parts"] == [sided.part()]

    @lup.scenario
    async def a_project_side_session_uses_the_commit_the_project_runs(
        self, by: Testing
    ) -> None:
        """A session in `dev` works on a new branch from `dev`, its room's parts run from its worktree; one on the project side works on a new branch from the commit the project runs, its room's parts run from that commit's tree, mounted read-only."""
        sided, named = by.any(Sided), by.any(Named).name
        async with machined(by, plan=two_sided()) as machine:
            started = await machine.session(named, room=sided.room, made=True)
            assert isinstance(started, Accepted), started
            [making] = [
                each
                for each in machine.started.ran("podman")
                if f"--name=lup-{REPOSITORY}-worktree-{named}" in each
            ]
            projected = sided.room == "project"
            assert making[-1] == (COMMIT.id if projected else "refs/heads/dev")
            command = machine.room(await machine.known(named))
            [start] = [
                json.loads(command[at + 1])
                for at, each in enumerate(command)
                if each == "--serving"
            ]
            assert ("--code" in command) == projected
            if projected:
                code = Path(command[command.index("--code") + 1])
                assert Path(start["root"]) == code
                [mount] = mounted(command, code)
                assert "ro=true" in mount
            else:
                assert Path(start["root"]) == machine.common / "tree" / named

    @lup.scenario
    async def a_session_starts_only_where_its_room_says(self, by: Testing) -> None:
        """A session named in a room the project doesn't declare, or on the project side and given a branch to start from, is refused, and nothing starts."""
        named = by.any(Named).name
        async with machined(by, plan=two_sided()) as machine:
            nowhere = await machine.session(named, room="nowhere", made=True)
            branched = await machine.session(
                named, room="project", made=True, start="dev"
            )
            assert isinstance(nowhere, Refused)
            assert isinstance(branched, Refused)
            assert not machine.holder.holds
            assert not await machine.listed()

    @lup.scenario
    async def every_room_holds_the_projects_caches(self, by: Testing) -> None:
        """Every session's room of a project, in any room, holds each cache its modules declare: one directory the project's rooms share, written to from every room, told in its variable, its programs first on the `PATH`; a cache named in a variable the room sets itself is refused."""
        named = by.any(Named).name
        async with machined(by, plan=two_sided([elan()])) as machine:
            commands = [
                machine.room(await machine.begun(f"{named}-{room}", room=room))
                for room in ["dev", "project"]
            ]
            homes = list(dict.fromkeys(told(each, "ELAN_HOME") for each in commands))
            [home] = [Path(each) for each in homes]
            for command in commands:
                assert any(
                    "ro=true" not in each and home.is_relative_to(source_of(each))
                    for each in mounts(command)
                    if "type=bind" in each
                )
                path = {"PATH": told(command, "PATH")}
                searched = [Path(each) for each in os.get_exec_path(path)]
                assert searched.index(home / "bin") < searched.index(Path("/usr/bin"))
            assert not home.is_relative_to(machine.common)
        async with machined(by, plan=two_sided([elan("HOME")])) as machine:
            assert isinstance(await machine.session(named), Refused)

    @lup.scenario
    async def a_projects_code_starts_a_session_in_its_project_room(
        self, by: Testing
    ) -> None:
        """A project's own code starts a session of its project, in its room `project` unless it names another, told its words as its first turn, and is given the session's agent."""
        named, words = by.any(Named).name, by.any(Words).text
        async with machined(by, plan=two_sided()) as machine:
            served = await machine.started.serve(
                "spawned",
                {"name": named, "prompt": words},
                Codebase(repository=REPOSITORY),
            )
            assert isinstance(served, Accepted), served
            [listed] = await machine.listed()
            assert listed.room == "project"
            assert Begun.model_validate_json(served.answer()).agent == Agent.of(
                listed.session
            )
            turns = [
                each.text for each in machine.holder.orders if each.order == "turn"
            ]
            assert turns == [words]

    @lup.scenario
    async def an_agent_spawns_a_session_and_is_told_its_end(self, by: Testing) -> None:
        """An agent's `spawn` starts a session in their own room unless they name another, and they're told when it ends."""
        sided = by.any(Sided)
        async with machined(by, plan=two_sided()) as machine:
            parent = await machine.begun("reader", room=sided.room)
            spawned = await machine.started.call(
                "spawn", {"name": "writer_2"}, Agent.of(parent)
            )
            assert isinstance(spawned, Accepted), spawned
            [child] = [
                each for each in await machine.listed() if each.name == "writer_2"
            ]
            assert child.room == sided.room
            before = await machine.inboxed()
            ended = await machine.started.run(
                "machine",
                "stop",
                {"agent": Agent.of(child.session).model_dump(mode="json")},
                Operator(),
            )
            assert isinstance(ended, Accepted), ended
            after = await machine.inboxed()
            assert any(
                each.party == "@reader"
                for each in after.told
                if each not in before.told
            )

    @lup.scenario
    async def the_rooms_caches_are_listed_and_emptied(self, by: Testing) -> None:
        """`lup machine caches` lists each cache a project's rooms filled, with what it holds; `lup machine empty-cache` empties one once no session of the project runs, refusing while one does, and never follows a link a room left in its place or in place of the directory holding the caches: what a link aims at is neither counted nor emptied."""
        named = by.any(Named).name

        def filled(home: Path) -> None:
            (home / "bin").mkdir(parents=True, exist_ok=True)
            (home / "bin" / "lean").write_bytes(b"lean" * 4096)

        def linked(home: Path, outside: Path) -> None:
            outside.mkdir()
            (outside / "kept").write_bytes(b"kept" * 4096)
            home.symlink_to(outside)

        def relinked(home: Path, outside: Path) -> None:
            home.unlink()
            home.parent.rmdir()
            (outside / "elan").mkdir()
            (outside / "elan" / "kept").write_bytes(b"kept" * 4096)
            home.parent.symlink_to(outside)

        async with machined(by, plan=two_sided([elan()])) as machine:
            session = await machine.begun(named)
            home = Path(told(machine.room(session), "ELAN_HOME"))
            await asyncio.to_thread(filled, home)
            assert any(
                each.name == "elan" and each.bytes >= 4 * 4096
                for each in await machine.sizes()
            )
            emptying = {"repository": REPOSITORY, "name": "elan"}
            refused = await machine.started.run(
                "machine", "empty_cache", emptying, Operator()
            )
            assert isinstance(refused, Refused)
            assert await asyncio.to_thread((home / "bin" / "lean").exists)
            stopped = await machine.started.run(
                "machine",
                "stop",
                {"agent": Agent.of(session).model_dump(mode="json")},
                Operator(),
            )
            assert isinstance(stopped, Accepted), stopped
            emptied = await machine.started.run(
                "machine", "empty_cache", emptying, Operator()
            )
            assert isinstance(emptied, Accepted), emptied
            assert not await asyncio.to_thread(home.exists)
            outside = machine.common.parent / "outside"
            await asyncio.to_thread(linked, home, outside)
            assert all(each.name != "elan" for each in await machine.sizes())
            through = await machine.started.run(
                "machine", "empty_cache", emptying, Operator()
            )
            assert isinstance(through, Refused)
            assert await asyncio.to_thread((outside / "kept").exists)
            await asyncio.to_thread(relinked, home, outside)
            assert all(each.name != "elan" for each in await machine.sizes())
            above = await machine.started.run(
                "machine", "empty_cache", emptying, Operator()
            )
            assert isinstance(above, Refused)
            assert await asyncio.to_thread((outside / "elan" / "kept").exists)

    @lup.scenario
    async def the_project_sides_door_starts_a_session_in_project(
        self, by: Testing
    ) -> None:
        """What the project's own command runs typed alone or with words, `lup machine begin`, starts a session in the room `project`, its first turn the words, called after the room and the first number no session of the project has (`project-1`, then `project-2`)."""
        words = by.any(Words).text
        async with machined(by, plan=two_sided()) as machine:
            for _ in range(2):
                begun = await machine.started.run(
                    "machine",
                    "begin",
                    {"repository": REPOSITORY, "prompt": words},
                    Operator(),
                )
                assert isinstance(begun, Accepted), begun
            listed = await machine.listed()
            assert [each.name for each in listed] == ["project-1", "project-2"]
            assert all(each.room == "project" for each in listed)
            turns = [
                each.text for each in machine.holder.orders if each.order == "turn"
            ]
            assert turns == [words, words]


PROBE = "probe"
"""The id of a request the room makes of its holder, as a runtime asking
something of lup, which answers none: the holder refuses it under that id."""


class Content(Model):
    """A user turn as Claude Code reads one, of which the promises read its words."""

    content: str = ""


class Response(Model):
    """A response as Claude Code reads one, of which the promises read the request it answers."""

    request_id: str = ""


class ClaudeLine(Model):
    """A line a holder writes on Claude Code's input, of which the promises read its type, a user turn's words, and the request a response answers."""

    type: str = ""
    message: Content | None = None
    response: Response | None = None


class Input(Model):
    """Words a Codex turn starts on, as its request carries them."""

    text: str = ""


class Params(Model):
    """What a request a holder writes to Codex carries, of which the promises read a turn's input."""

    input: list[Input] = []


class CodexLine(Model):
    """A line a holder writes on Codex's input, of which the promises read its id, its method, and a turn's input."""

    id: int | str | None = None
    method: str | None = None
    params: Params | None = None


def looped[T](story: Coroutine[None, None, T]) -> T:
    """Run `story` on an event loop of asyncio's own, in a thread of its own, and return what it gives: the harness's loop runs no I/O and starts no process (`lup/core/testing/README.md`, *Time and order*)."""
    with ThreadPoolExecutor(max_workers=1) as apart:
        return apart.submit(asyncio.run, story).result()


async def holder_ran(arguments: list[str], given: JsonValue) -> None:
    """Run the holder's command `arguments` for real, with the machine's own Python as the machine runs it, given `given` as JSON on its input, which must end well."""
    await lup.programs.awaited(
        sys.executable,
        "-I",
        "-m",
        HOLDER,
        *arguments,
        stdin=json.dumps(given),
        within=timedelta(minutes=2),
    )


async def as_claude(
    reader: asyncio.StreamReader, writer: asyncio.StreamWriter
) -> list[str]:
    """Play Claude Code on a holder's connection: make it one request, and return the words of each user turn it writes before it answers that."""
    asking: JsonValue = {"type": "control_request", "request_id": PROBE, "request": {}}
    writer.write(json.dumps(asking).encode() + b"\n")
    await writer.drain()
    turns: list[str] = []
    async for written in reader:
        line = ClaudeLine.model_validate_json(written)
        if line.type == "user" and line.message is not None:
            turns = [*turns, line.message.content]
        if line.response is not None and line.response.request_id == PROBE:
            break
    return turns


async def as_codex(
    reader: asyncio.StreamReader, writer: asyncio.StreamWriter
) -> list[str]:
    """Play Codex on a holder's connection: answer its initializing and its thread's opening, then make it one request, and return the words of each turn it starts before it answers that."""
    turns: list[str] = []
    async for written in reader:
        line = CodexLine.model_validate_json(written)
        answers: list[JsonValue] = []
        match line.method:
            case "initialize":
                answers = [{"id": line.id, "result": {}}]
            case "thread/start":
                opened: JsonValue = {"thread": {"id": "thread-1"}}
                asking: JsonValue = {
                    "id": PROBE,
                    "method": "item/tool/requestUserInput",
                }
                answers = [{"id": line.id, "result": opened}, asking]
            case "turn/start" if line.params is not None:
                turns = [*turns, "".join(part.text for part in line.params.input)]
            case None if line.id == PROBE:
                break
            case _:
                pass
        writer.write(b"".join(json.dumps(each).encode() + b"\n" for each in answers))
        await writer.drain()
    return turns


async def turned_before_connecting(runtime: str, words: str) -> list[str]:
    """Start a holder of a session on `runtime` for real, tell it to start a turn on `words` before its room connects, then connect as the room's first program does and play the runtime, and return the words of each turn it starts before it answers the runtime's first request."""
    with tempfile.TemporaryDirectory(prefix="lup-holder-") as directory:
        place = Path(directory)
        session = str(uuid.uuid4())
        room, control = place / "session.sock", place / "control.sock"
        holds: JsonValue = {
            "session": session,
            "runtime": runtime,
            "begin": {"begun": "start", "session": session},
            "worktree": str(place),
            "room": str(room),
            "control": str(control),
        }
        await holder_ran(["start", "--log", str(place / "holder.log")], holds)
        await holder_ran(["order", str(control)], {"order": "turn", "text": words})
        reader, writer = await asyncio.open_unix_connection(room)
        try:
            if runtime == "codex":
                return await as_codex(reader, writer)
            return await as_claude(reader, writer)
        finally:
            writer.close()


class HolderPromises(Part):
    """What the machine can count on of a session's holder, run for real: how it holds a runtime over the room's connection, which the stand-in the other promises run in its place can't show."""

    @lup.scenario
    async def a_turn_ordered_before_the_room_connects_reaches_it_once(
        self, by: Testing
    ) -> None:
        """A turn a holder is told to start before its room has connected, as one ordered right after a session starts, reaches its runtime once the room connects, after what opens the session, once, on either runtime."""
        runtime, words = by.any(Runtimed).runtime, "fix the tabs"
        assert looped(turned_before_connecting(runtime, words)) == [words]
