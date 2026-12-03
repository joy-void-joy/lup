"""`Transcripts`: every session's record on the machine, read where the runtimes keep it, indexed with what the operator said through lup, and searched, among lup's default modules.

Its index is one part for the whole machine (`Transcribing`),
which reads before each answer what every record added since, and copies the
operator's own records so a runtime's cleanup can't lose them; what a session
is told of it is a part of its own (`Telling`), since a part holding something
tells nothing.
"""

from pathlib import Path
from typing import ClassVar, override
lazy from collections.abc import Iterator
lazy from string.templatelib import Template

import lup
from lup.core.declaration.module import Module, Side
from lup.core.doors.door import RefusedError
from lup.core.doors.events import Stopping
from lup.core.doors.parts import Data, Declared, Part, Parts
from lup.core.runtimes.records import Records, copied
from lup.core.runtimes.runtime import Runtimes
from lup.core.shell.blocks import Blocks
from lup.core.shell.kinds import Folds
from lup.inbox.part import Inboxes
from lup.inbox.said import Since
from lup.transcripts.index import (
    Exchanging,
    Home,
    Index,
    Listing,
    Searching,
    Showing,
)
from lup.transcripts.items import (
    Numbered,
    Threading,
    Whole,
    item_whole,
    thread_whole,
    threads_named,
)
from lup.transcripts.layout import ARCHIVE, HOMES, INDEX, KEPT, LEDGER, LEDGER_COPY
from lup.transcripts.ledger import Party
from lup.transcripts.promises import TranscriptsPromises
from lup.transcripts.views import (
    FOLDS,
    Opens,
    exchange_blocks,
    ledger_item_blocks,
    ledger_thread_blocks,
    listed_blocks,
    searched_blocks,
    shown_blocks,
)


class Transcribing(Part, shared=True, calls=[Inboxes]):
    """The index of every conversation on the machine, every project's, on both runtimes, with what the operator said through lup: caught up before each answer with what was added since, the first time with everything."""

    module: Transcripts
    data: Data
    """Where the index, and lup's copies of the operator's own records and of
    the second lup's ledger, are kept."""
    declared: Declared
    """The project's modules, whose runtimes say how each runtime's records are
    read and where the operator's own are."""
    index: Index | None = None
    """The index, opened the first time it's needed."""

    @classmethod
    @override
    def borrowed(cls, module: Module, declared: Declared) -> list[Path]:
        """Return the directories the index reads, lent it read-only: the rooms' homes, the second lup's copies and its ledger's directory, which holds its write-ahead log beside it, and, of the operator's own runtime directories, only where each runtime keeps their records, so never their login."""
        if not isinstance(module, Transcripts):
            return []
        own = [
            runtime.records.own / each
            for runtime in declared.held(Runtimes)
            for each in runtime.records.kept_in
            if module.own
        ]
        return [
            module.homes,
            *own,
            *([] if module.archive is None else [module.archive]),
            *([] if module.ledger is None else [module.ledger.parent]),
        ]

    def opened(self) -> Index:
        """Return the index, opening it the first time."""
        if self.index is None:
            self.index = Index.opened(self.data.path / INDEX)
        return self.index

    def homes(self) -> list[Home]:
        """Return every home the index reads: the operator's own runtime directories and lup's copy of them, the rooms' homes, and the second lup's copies."""
        homes = self.module.homes.expanduser()
        archive = self.module.archive.expanduser() if self.module.archive else None

        def each() -> Iterator[Home]:
            """Yield each runtime's homes, in the order a conversation kept in several is read from."""
            for runtime in self.declared.held(Runtimes):
                records = runtime.records
                yield from (
                    Home(
                        runtime=runtime.name, path=path, whose="rooms", records=records
                    )
                    for path in [
                        *sorted(homes.glob(f"projects/*/{runtime.name}")),
                        homes / "shared" / runtime.name,
                    ]
                    if path.is_dir()
                )
                if self.module.own:
                    yield Home(
                        runtime=runtime.name,
                        path=records.own.expanduser(),
                        whose="operator",
                        records=records,
                    )
                    yield Home(
                        runtime=runtime.name,
                        path=self.data.path / KEPT / runtime.name,
                        whose="kept",
                        records=records,
                    )
                if archive is not None:
                    yield from (
                        Home(
                            runtime=runtime.name,
                            path=path,
                            whose="archive",
                            records=records,
                        )
                        for path in archived(archive, runtime.name)
                    )

        return list(each())

    def kept(self) -> None:
        """Copy what the operator's own records added since into lup's copy of them, so a runtime's cleanup can't lose them."""
        if not self.module.own:
            return
        for runtime in self.declared.held(Runtimes):
            records: Records = runtime.records
            own = records.own.expanduser()
            if own.is_dir():
                copied(records, own, self.data.path / KEPT / runtime.name)

    async def caught_up(self) -> None:
        """Read what was added since the index was last caught up: each record's new lines, the second lup's ledger where it changed, and the inbox's new items."""
        index = self.opened()
        self.kept()
        index.caught_up(self.homes())
        if self.module.ledger is not None:
            index.ledger_caught_up(
                self.module.ledger.expanduser(), self.data.path / LEDGER_COPY
            )
        said = await Inboxes.said(Since(after=index.inbox_after()))
        index.inbox_caught_up(said)

    @lup.on(Stopping)
    async def closed(self, stopping: Stopping) -> None:
        """Close the index."""
        del stopping
        if self.index is not None:
            self.index.close()

    def opens(self) -> Opens:
        """Return the views a block opens."""
        return Opens(
            show=Transcribing.show,
            item=Transcribing.ledger_item,
            thread=Transcribing.ledger_thread,
        )

    def ledger_copy(self) -> Path:
        """Return the copy of the second lup's ledger the index read last, as catching up keeps it.

        Raise `RefusedError` where transcripts reads no ledger of the second
        lup's, or none was there to copy.
        """
        ledger = self.module.ledger
        if ledger is None:
            message = "transcripts reads no ledger of the second lup's here"
            raise RefusedError(message)
        copy = self.data.path / LEDGER_COPY / ledger.name
        if not copy.is_file():
            message = f"the second lup's ledger wasn't there to read: {ledger}"
            raise RefusedError(message)
        return copy

    def titles(self, parties: list[Party | None]) -> dict[str, str]:
        """Return the name the index knows each session of `parties` by, by the runtime's id for it."""
        sessions = [
            each.session
            for each in parties
            if each is not None and each.session is not None
        ]
        return self.opened().titles(list(dict.fromkeys(sessions)))

    @lup.view
    async def sessions(self, listing: Listing) -> Blocks:
        """List the conversations kept, the latest first.

        List the conversations kept on the machine, the latest first: each with its
        name, when it last moved, where it ran, and how often the operator spoke in it.
        """
        await self.caught_up()
        return listed_blocks(self.opened().listed(listing), self.opens())

    @lup.view
    async def show(self, showing: Showing) -> Blocks:
        """Show a conversation, or what was said around a step.

        Show a conversation: the operator's words, each after the agent's last words
        before them; or what was said around a step; or, `--whole`, every step.
        """
        await self.caught_up()
        index = self.opened()
        named = index.named_by(showing.session, showing.subagent)
        match named:
            case [conversation]:
                return shown_blocks(index.shown(conversation, showing), showing)
            case []:
                message = f"no conversation kept is `{showing.session}`"
                raise RefusedError(message)
            case _:
                listed = ", ".join(
                    f"{each.runtime} {each.session} ({each.title or 'untitled'})"
                    for each in named
                )
                message = f"`{showing.session}` names several conversations: {listed}"
                raise RefusedError(message)

    @lup.view
    async def search(self, searching: Searching) -> Blocks:
        """Find each time words were said, the latest first.

        Find each time words were said, the operator's by default, each under what it
        answered, the latest first: in every session's record and in what was said
        through lup.
        """
        await self.caught_up()
        found = self.opened().searched(searching)
        return searched_blocks(found, self.opens(), whole=searching.whole)

    @lup.view
    async def ledger_item(self, numbered: Numbered) -> Blocks:
        """Show an item of the second lup's inbox, by its number.

        Show an item of the second lup's inbox whole, by its number there, never
        this lup's inbox's: who sent it to whom and when, the thread it's in,
        where it stands, its words, and your words on it.
        """
        await self.caught_up()
        whole = item_whole(self.ledger_copy(), numbered.number)
        if whole is None:
            message = f"the second lup's ledger holds no item @{numbered.number}"
            raise RefusedError(message)
        said = self.opened().said_on([numbered.number])[numbered.number]
        return ledger_item_blocks(
            whole, said, self.titles(parties([whole])), self.opens()
        )

    @lup.view
    async def ledger_thread(self, threading: Threading) -> Blocks:
        """Show a thread of the second lup's inbox whole.

        Show a thread of the second lup's inbox whole, by its name or its number
        there: where it stands, its body, the threads under it, then its latest
        items, each whole, with your words on each.
        """
        await self.caught_up()
        copy = self.ledger_copy()
        match threads_named(copy, threading.thread):
            case [thread]:
                threaded = thread_whole(copy, thread, threading.limit)
            case []:
                message = (
                    f"the second lup's ledger holds no thread `{threading.thread}`"
                )
                raise RefusedError(message)
            case several:
                numbers = ", ".join(f"@{each.number}" for each in several)
                message = (
                    f"`{threading.thread}` names several threads, one per "
                    f"repository: {numbers}; name one by its number"
                )
                raise RefusedError(message)
        numbers = [each.item.number for each in threaded.items]
        said = self.opened().said_on(numbers)
        named = [threaded.thread.holder, *parties(threaded.items)]
        return ledger_thread_blocks(threaded, said, self.titles(named), self.opens())

    @lup.view
    async def ledger_exchange(self, exchanging: Exchanging) -> Blocks:
        """Show a conversation's exchange in the second lup's inbox.

        Show what a conversation said through the second lup's inbox, and what
        you told them there, each whole, oldest first, the latest up to
        `--limit`: by the session's name, or the start of its id, a subagent's
        with `--subagent`.
        """
        await self.caught_up()
        index = self.opened()
        named = index.ledger_sessions(exchanging.conversation, exchanging.subagent)
        match named:
            case [conversation]:
                return exchange_blocks(index.exchanged(conversation, exchanging))
            case []:
                message = (
                    "the second lup's ledger holds nothing said by or to "
                    f"`{exchanging.conversation}`"
                )
                raise RefusedError(message)
            case _:
                listed = ", ".join(
                    f"{each.runtime} {each.session}"
                    + (f" subagent {each.subagent}" if each.subagent else "")
                    + f" ({each.title or 'untitled'})"
                    for each in named
                )
                message = (
                    f"`{exchanging.conversation}` names several conversations: {listed}"
                )
                raise RefusedError(message)


def parties(wholes: list[Whole]) -> list[Party | None]:
    """Return every party the items `wholes` name: who sent each, to whom, who moved it on, and whom a review wrote to."""
    return [
        party
        for each in wholes
        for party in [
            each.item.by,
            each.item.recipient,
            each.item.reason.to,
            *(stood.by for stood in each.stood),
            *(letter.to for letter in each.item.reason.letters),
            *(remark.to for remark in each.item.reason.remarks),
            None if each.thread is None else each.thread.holder,
        ]
    ]


class Telling(Part):
    """What a session is told of past sessions: that they're searchable, and how."""

    @lup.guidance
    async def past(self) -> Template:
        """Tell a session where past sessions are, and how to find what the operator said."""
        return told()


def told() -> Template:
    """Return what a session is told of past sessions."""
    return t"""## Past sessions

Every session on this machine is kept and searchable, every project's, on both runtimes, with what the operator said through lup: their reviews, answers and comments, in the second lup's ledger and in this lup's inbox. The operator's words hold the reasons for the work's shape, so before designing something, read what they said about it, and what was already proposed:
- `lup transcripts search <words>`: each time the operator said all of them, a word matching any word it starts, each under what it answered, the latest first. `--by agent` searches agents' proposals and last words of each turn instead, `--by tools` calls and what they returned, `--by any` everything; `--under <path>`, `--since`, `--until` and `--limit` narrow it, and `--whole` shows all of what each hit answered.
- `lup transcripts show <session>`: the operator's words in one session, each after the agent's last words before them; `--at <step>` what was said around a hit, `--whole` every step.
- `lup transcripts sessions`: every session kept, the latest first.

The second lup's inbox reads whole too, its numbers its own, never this lup's inbox's: `@12404` there and here are two items.
- `lup transcripts ledger-item <number>`: one of its items, who sent it and when, the thread it's in, where it stands, and the operator's words on it.
- `lup transcripts ledger-thread <name or number>`: one of its threads, its body, the threads under it, then its latest items, each whole.
- `lup transcripts ledger-exchange <session>`: what one conversation said and was told through it, each whole, oldest first; `--subagent`, `--since`, `--until` and `--limit` narrow it.

What you read there is what was said then, not a decision for now: where the operator's view matters, ask them.
"""


def archived(archive: Path, runtime: str) -> list[Path]:
    """Return each home the second lup's copies keep of `runtime`'s records: every repository's, and every related repository's beside it, from each home it was kept from."""
    return sorted(
        path
        for pattern in [f"*/{runtime}/*", f"*/related/*/{runtime}/*"]
        for path in archive.glob(pattern)
        if path.is_dir() and path.name in ("host", "rooms", "shared")
    )


class Transcripts(Module):
    """Every session's record, searched."""

    name = "transcripts"
    side: ClassVar[Side] = "dev"
    """What the operator said about the code's shape, read before designing it."""
    homes: Path = HOMES
    """The rooms' history homes, from the operator's home with `~`."""
    own: bool = True
    """Whether the operator's own runtime directories are read, and copied so a
    runtime's cleanup can't lose them, where each runtime keeps them
    (`Records.own`)."""
    archive: Path | None = ARCHIVE
    """The copies the second lup kept of every session's record, read and never
    written; none to leave them out."""
    ledger: Path | None = LEDGER
    """The second lup's ledger, read and never written; none to leave it out."""
    folds: Folds = Folds.of(*FOLDS)
    """A search's hit, a conversation listed, and a run of calls."""
    parts: Parts = Parts.of(Transcribing, Telling, TranscriptsPromises)
