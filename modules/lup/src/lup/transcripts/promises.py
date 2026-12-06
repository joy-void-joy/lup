"""Transcripts' promises: what an agent, or the operator, can count on of searching past sessions.

Each is checked through the harness, lup started on its default modules with
transcripts reading a rooms' home made for the promise, written as Claude Code
writes its records (`lup-legacy-2`'s `docs/field-notes.md`, *A session's
record*, Claude Code 2.1.302), and none of
the machine's own.
"""

import json
import sqlite3
import tempfile
from pathlib import Path
from typing import Literal

lazy from pydantic import JsonValue

import lup
from lup import Blocks, Modules, Operator, Part, Project
from lup.core.testing import Accepted, Refused, Started, Testing
from lup.transcripts import Exchanging, Numbered, Searching, Showing, Threading

SESSION = "5f0b9a1e-3c2d-4e8f-9a7b-1c2d3e4f5a6b"
"""A session's id, as Claude Code names one."""

OWN = [Path("~/.claude"), Path("~/.codex")]
"""The operator's own directories for Claude Code and Codex, which hold their
logins beside their records (`.credentials.json`, `auth.json`)."""


def line(**fields: JsonValue) -> bytes:
    """Return a line of a Claude Code session's record, its session and directory said."""
    return json.dumps({"sessionId": SESSION, "cwd": "/work", **fields}).encode() + b"\n"


def typed(text: str, uuid: str, at: str) -> bytes:
    """Return the line holding words the operator typed."""
    return line(
        type="user",
        uuid=uuid,
        timestamp=at,
        origin={"kind": "human"},
        message={"role": "user", "content": text},
    )


def answered(text: str, uuid: str, at: str) -> bytes:
    """Return the line holding the agent's words."""
    return line(
        type="assistant",
        uuid=uuid,
        timestamp=at,
        message={"role": "assistant", "content": [{"type": "text", "text": text}]},
    )


def ended(uuid: str, at: str) -> bytes:
    """Return the line ending the agent's turn."""
    return line(type="system", subtype="turn_duration", uuid=uuid, timestamp=at)


def recorded(homes: Path, *lines: bytes) -> Path:
    """Write a session's record holding `lines` in a project's rooms' home under `homes`, adding to it where it's there; return it."""
    folder = homes / "projects" / "digest" / "claude" / "projects" / "-work"
    folder.mkdir(parents=True, exist_ok=True)
    record = folder / f"{SESSION}.jsonl"
    with record.open("ab") as written:
        written.write(b"".join(lines))
    return record


def project(homes: Path, ledger: Path | None = None) -> Project:
    """Return lup's default modules, transcripts reading the rooms' homes under `homes`, and `ledger` where given, and nothing of the machine's own."""
    return Project(
        modules=Modules.default().edit(
            lup.Transcripts(homes=homes, own=False, archive=None, ledger=ledger)
        )
    )


async def searched(started: Started, searching: Searching) -> str:
    """Search as the operator does, and return what the command prints."""
    found = await started.view("transcripts", "search", searching, Operator())
    assert isinstance(found, Accepted), found
    assert isinstance(found.output, Blocks)
    return found.output.text()


class TranscriptsPromises(Part):
    """What searching past sessions can count on."""

    @lup.scenario
    async def the_operators_words_are_found_under_what_they_answered(
        self, by: Testing
    ) -> None:
        """Each time the operator typed words is found by a search for them, under the agent's last words before them, and the agent's words mid-turn aren't found unless asked for."""
        with tempfile.TemporaryDirectory() as made:
            homes = Path(made)
            recorded(
                homes,
                typed("start the port", "u1", "2026-11-19T10:00:00Z"),
                answered("thinking aloud mid-turn", "a1", "2026-11-19T10:00:05Z"),
                answered("I propose readers per runtime", "a2", "2026-11-19T10:00:10Z"),
                ended("e1", "2026-11-19T10:00:11Z"),
                typed("yes, readers per runtime", "u2", "2026-11-19T10:01:00Z"),
            )
            started = await by.started(machine=True, declared=project(homes))
            found = await searched(started, Searching(words=["readers"]))
            assert "yes, readers per runtime" in found
            assert "I propose readers per runtime" in found
            mid = await searched(started, Searching(words=["thinking"], by="agent"))
            assert "thinking aloud" not in mid
            proposed = await searched(started, Searching(words=["propose"], by="agent"))
            assert "I propose readers per runtime" in proposed

    @lup.scenario
    async def a_record_that_grows_is_found_again(self, by: Testing) -> None:
        """A record that grew since a search is read again for what it added, so the next search finds it."""
        with tempfile.TemporaryDirectory() as made:
            homes = Path(made)
            recorded(homes, typed("first words", "u1", "2026-11-19T10:00:00Z"))
            started = await by.started(machine=True, declared=project(homes))
            assert "first words" in await searched(started, Searching(words=["first"]))
            assert "second words" not in await searched(
                started, Searching(words=["second"])
            )
            recorded(homes, typed("second words", "u2", "2026-11-19T10:05:00Z"))
            assert "second words" in await searched(
                started, Searching(words=["second"])
            )

    @lup.scenario
    async def a_hit_opens_the_conversation_around_it(self, by: Testing) -> None:
        """A hit names the step it's at, and showing the conversation there gives what was said around it."""
        with tempfile.TemporaryDirectory() as made:
            homes = Path(made)
            recorded(
                homes,
                typed("before it", "u1", "2026-11-19T10:00:00Z"),
                answered("the proposal", "a1", "2026-11-19T10:00:10Z"),
                ended("e1", "2026-11-19T10:00:11Z"),
                typed("the hit itself", "u2", "2026-11-19T10:01:00Z"),
            )
            started = await by.started(machine=True, declared=project(homes))
            found = await started.view(
                "transcripts", "search", Searching(words=["hit"]), Operator()
            )
            assert isinstance(found, Accepted)
            assert isinstance(found.output, Blocks)
            steps = [
                span.refers.given
                for block in found.output.blocks
                for span in spans(block)
                if span.refers is not None and span.refers.view == "show"
            ]
            [given] = steps
            showing = Showing.model_validate(given)
            shown = await started.view("transcripts", "show", showing, Operator())
            assert isinstance(shown, Accepted)
            assert isinstance(shown.output, Blocks)
            text = shown.output.text()
            assert "before it" in text
            assert "the hit itself" in text

    @lup.scenario
    async def the_operators_words_through_lup_are_found(self, by: Testing) -> None:
        """What the operator said through lup's inbox is found by a search for it, with the moment it was said."""
        with tempfile.TemporaryDirectory() as made:
            started = await by.started(machine=True, declared=project(Path(made)))
            piled = await started.run(
                "inbox", "pile", {"repository": "harness", "path": "ideas"}, Operator()
            )
            assert isinstance(piled, Accepted), piled
            told = await started.run(
                "inbox",
                "address",
                {
                    "repository": "harness",
                    "to": "ideas",
                    "text": "readers per runtime, said through the inbox",
                },
                Operator(),
            )
            assert isinstance(told, Accepted), told
            found = await searched(started, Searching(words=["readers", "inbox"]))
            assert "readers per runtime, said through the inbox" in found

    @lup.scenario
    async def an_item_of_the_second_lups_reads_whole_by_its_number(
        self, by: Testing
    ) -> None:
        """An item of the second lup's reads whole by its number there, for the operator and for an agent alike, typed `lup transcripts ledger-item <number>`: its words with each decision's lean, the thread it's in, which opens that thread, the item that answered it, and the operator's words on it once though their review reached several conversations; a number the ledger holds no item of is refused."""
        reader = by.any(lup.Agent) if by.any(bool) else Operator()
        with tempfile.TemporaryDirectory() as made:
            ledger = ledgered(Path(made) / "ledger.sqlite3", copies=1 + by.any(bool))
            started = await by.started(
                machine=True, declared=project(Path(made) / "homes", ledger=ledger)
            )
            read = await started.view(
                "transcripts", "ledger_item", Numbered(number=1), reader
            )
            missing = await started.view(
                "transcripts", "ledger_item", Numbered(number=999), reader
            )
            typed = await started.typed(["transcripts", "ledger-item", "1"], reader)
        assert isinstance(read, Accepted), read
        assert isinstance(read.output, Blocks)
        assert isinstance(missing, Refused)
        text = read.output.text()
        assert typed.status == 0, typed.error
        assert "the passage quoted, and more" in typed.output
        assert "the passage quoted, and more" in text
        assert "one per runtime" in text
        assert text.count("from the ledger, my answer") == 1
        referred = [
            span.refers
            for block in read.output.blocks
            for span in spans(block)
            if span.refers is not None
        ]
        assert any(
            each.view == "ledger_thread"
            and Threading.model_validate(each.given).thread == "the-readers"
            for each in referred
        )
        assert any(
            each.view == "ledger_item"
            and Numbered.model_validate(each.given).number == 2
            for each in referred
        )

    @lup.scenario
    async def a_thread_of_the_second_lups_reads_whole(self, by: Testing) -> None:
        """A thread of the second lup's reads the same by its name, `@` before it or not, and by its number: its body, the threads under it, each opening, and its items whole; a name no thread has is refused."""
        named = by.any(Naming).thread
        with tempfile.TemporaryDirectory() as made:
            ledger = ledgered(Path(made) / "ledger.sqlite3", copies=1)
            started = await by.started(
                machine=True, declared=project(Path(made) / "homes", ledger=ledger)
            )
            read = await started.view(
                "transcripts", "ledger_thread", Threading(thread=named), Operator()
            )
            byname = await started.view(
                "transcripts",
                "ledger_thread",
                Threading(thread="the-readers"),
                Operator(),
            )
            missing = await started.view(
                "transcripts",
                "ledger_thread",
                Threading(thread="nothing-here"),
                Operator(),
            )
        assert isinstance(read, Accepted), read
        assert isinstance(byname, Accepted)
        assert isinstance(missing, Refused)
        assert read.output == byname.output
        assert isinstance(read.output, Blocks)
        text = read.output.text()
        assert "what the thread is for" in text
        assert "the passage quoted, and more" in text
        assert any(
            span.refers is not None
            and span.refers.view == "ledger_thread"
            and Threading.model_validate(span.refers.given).thread == "the-codex-reader"
            for block in read.output.blocks
            for span in spans(block)
        )

    @lup.scenario
    async def a_conversations_exchange_through_the_second_lup_reads_oldest_first(
        self, by: Testing
    ) -> None:
        """A conversation's exchange through the second lup reads by the start of its session's id (`SESSION`'s): what they said and the operator's words to them, each whole, oldest first, the latest up to its limit, and how many earlier ones there are; a conversation the ledger holds nothing of is refused."""
        limit = by.any(Limiting).limit
        with tempfile.TemporaryDirectory() as made:
            ledger = ledgered(Path(made) / "ledger.sqlite3", copies=1)
            started = await by.started(
                machine=True, declared=project(Path(made) / "homes", ledger=ledger)
            )
            read = await started.view(
                "transcripts",
                "ledger_exchange",
                Exchanging(conversation="5f0b9a1e", limit=limit),
                by.any(lup.Agent),
            )
            missing = await started.view(
                "transcripts",
                "ledger_exchange",
                Exchanging(conversation="nobody-said-anything"),
                Operator(),
            )
        assert isinstance(read, Accepted), read
        assert isinstance(missing, Refused)
        assert isinstance(read.output, Blocks)
        text = read.output.text()
        answer = text.find("from the ledger, my answer")
        assert answer >= 0
        question = text.find("the passage quoted, and more")
        assert (question >= 0) == (limit == 2)
        assert question < answer
        ids = [block.id for block in read.output.blocks]
        assert ("earlier" in ids) == (limit == 1)

    @lup.scenario
    async def the_index_is_lent_what_it_reads_and_never_a_login(
        self, by: Testing
    ) -> None:
        """The index's container is lent, read-only, the rooms' homes, the second lup's copies and its ledger's directory where it reads them, and, where it reads the operator's own records, only where each runtime keeps them, never the runtime's directory whole, which holds their login."""
        reading = by.any(Reading)
        homes = Path("~/homes")
        archive = Path("~/archive")
        ledger = Path("~/state/ledger/ledger.sqlite3")
        started = await by.started(
            machine=True,
            declared=Project(
                modules=Modules.default().edit(
                    lup.Transcripts(
                        homes=homes,
                        own=reading.own,
                        archive=archive if reading.archive else None,
                        ledger=ledger if reading.ledger else None,
                    )
                )
            ),
        )
        [index] = [
            each
            for each in started.plan.parts
            if each.module == "transcripts" and each.holds.shared
        ]
        assert homes in index.lent
        assert (archive in index.lent) == reading.archive
        assert (ledger.parent in index.lent) == reading.ledger
        assert not [each for each in index.lent if each in OWN]
        within = [
            each for each in index.lent for own in OWN if each.is_relative_to(own)
        ]
        assert bool(within) == reading.own

    @lup.scenario
    async def the_second_lups_ledger_is_searched(self, by: Testing) -> None:
        """A comment of the operator's in the second lup's ledger is found by a search, under the passage it quoted, once though its review reached several conversations."""
        with tempfile.TemporaryDirectory() as made:
            ledger = ledgered(Path(made) / "ledger.sqlite3", copies=1 + by.any(bool))
            started = await by.started(
                machine=True, declared=project(Path(made) / "homes", ledger=ledger)
            )
            found = await searched(started, Searching(words=["ledger"], whole=True))
            assert found.count("from the ledger, my answer") == 1
            assert "the passage quoted" in found


class Naming(lup.Model):
    """How a promise names the fixture ledger's thread: by its name, cited or not, or its number."""

    thread: Literal["the-readers", "@the-readers", "100"]


class Limiting(lup.Model):
    """How many of a conversation's items a promise reads at most."""

    limit: Literal[1, 2]


class Reading(lup.Model):
    """What a promise sets transcripts to read: the operator's own records or not, and the second lup's copies and ledger or not."""

    own: bool
    archive: bool
    ledger: bool


def spans(block: lup.Model) -> list[lup.Span]:
    """Return every span a block holds, its fold's summary and what's under it among them."""
    match block:
        case lup.Line(spans=held):
            return held
        case lup.Fold(summary=summary, content=list() as content):
            return [*summary, *(each for inner in content for each in spans(inner))]
        case lup.Fold(summary=summary):
            return summary
        case _:
            return []


class Kept(lup.Model):
    """A node of a ledger a promise writes: its number, kind and name, and its record as JSON."""

    number: int
    kind: str
    name: str | None = None
    record: str


class Linked(lup.Model):
    """An edge of a ledger a promise writes: its kind, the nodes it's drawn from and to, and its record as JSON."""

    kind: str
    source: int | None = None
    target: int
    record: str


def ledgered(path: Path, copies: int) -> Path:
    """Write a ledger of the second lup's at `path`, as version 2 of its tables keeps it: an agent's question, in thread @100 with @101 under it, and the operator's review commenting on it, which answers it, kept once for each of `copies` conversations it reached."""
    agent: JsonValue = {
        "party": "conversation",
        "repository": "/work",
        "runtime": "claude",
        "session": SESSION,
        "agent": None,
    }
    question: JsonValue = {
        "kind": "inbox:item",
        "number": 1,
        "repository": "/work",
        "by": agent,
        "recipient": {"party": "operator"},
        "made": "2026-10-20T10:00:00Z",
        "reason": {
            "reason": "question",
            "text": "the passage quoted, and more",
            "decisions": [{"text": "which reader", "lean": "one per runtime"}],
        },
    }
    reviews = [
        Kept(
            number=2 + each,
            kind="inbox:item",
            record=json.dumps(
                {
                    "kind": "inbox:item",
                    "number": 2 + each,
                    "repository": "/work",
                    "by": {"party": "operator"},
                    "recipient": agent,
                    "made": "2026-10-20T11:00:00Z",
                    "reason": {
                        "reason": "review",
                        "comments": [
                            {
                                "item": 1,
                                "text": "from the ledger, my answer",
                                "quote": {"text": "the passage quoted"},
                            }
                        ],
                        "letters": [],
                        "remarks": [],
                    },
                }
            ),
        )
        for each in range(copies)
    ]
    threads = [
        Kept(
            number=number,
            kind="ledger:thread",
            name=name,
            record=json.dumps(
                {
                    "kind": "ledger:thread",
                    "number": number,
                    "name": name,
                    "title": title,
                    "parent": parent,
                    "holder": agent,
                }
            ),
        )
        for number, name, title, parent in [
            (100, "the-readers", "The readers, one per runtime", None),
            (101, "the-codex-reader", "The Codex reader", 100),
        ]
    ]
    edges = [
        Linked(
            kind="ledger:in",
            source=1,
            target=100,
            record=json.dumps(
                {"at": "2026-10-20T10:00:00Z", "source": 1, "target": 100}
            ),
        ),
        Linked(
            kind="ledger:body",
            target=100,
            record=json.dumps(
                {
                    "at": "2026-10-20T09:00:00Z",
                    "by": agent,
                    "target": 100,
                    "text": "what the thread is for",
                }
            ),
        ),
        Linked(
            kind="inbox:answered",
            source=2,
            target=1,
            record=json.dumps(
                {
                    "at": "2026-10-20T11:00:00Z",
                    "source": 2,
                    "target": 1,
                    "state": {"answer": 2},
                }
            ),
        ),
    ]
    nodes = [
        Kept(number=1, kind="inbox:item", record=json.dumps(question)),
        *reviews,
        *threads,
    ]
    with sqlite3.connect(path) as database:
        database.execute(
            "CREATE TABLE nodes (number INTEGER PRIMARY KEY, version INTEGER, "
            "kind TEXT, repository TEXT, name TEXT)"
        )
        database.execute(
            "CREATE TABLE versions (version INTEGER PRIMARY KEY, number INTEGER, "
            "kind TEXT, record TEXT)"
        )
        database.execute(
            "CREATE TABLE edges (drawn INTEGER PRIMARY KEY, kind TEXT, "
            "source INTEGER, target INTEGER, record TEXT)"
        )
        for version, each in enumerate(nodes, start=1):
            database.execute(
                "INSERT INTO versions VALUES (?, ?, ?, ?)",
                (version, each.number, each.kind, each.record),
            )
            database.execute(
                "INSERT INTO nodes VALUES (?, ?, ?, ?, ?)",
                (each.number, version, each.kind, "/work", each.name),
            )
        for each in edges:
            database.execute(
                "INSERT INTO edges (kind, source, target, record) VALUES (?, ?, ?, ?)",
                (each.kind, each.source, each.target, each.record),
            )
    return path
