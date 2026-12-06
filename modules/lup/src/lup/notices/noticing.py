"""`Noticing`: the machine's part watching what comes to wait on the operator, in every repository the store holds, and saying it in a notice on their desktop.

Every `Notices.sweeping` it reads what waits from the inbox
(`Inboxes.awaiting`), and what came to wait since it last read, but what the
operator's own act brought, is noticed once it's waited `Notices.gathering`,
so what comes together is one notice, and `Notices.spacing` after the notice
before, so a steady stream is one notice a while, each saying all that came
since. Each wait is kept as noticed before its notice is raised, in the
part's data, and read from there as the part starts, so nothing is noticed
twice, across the machine's restarts too; a notice that fails is lost rather
than raised again, the failure said once in the machine's log until a notice
goes again. A wait that's stopped waiting is forgotten, since nothing
answered, withdrawn or cleared waits again: a concern said done again after
something new in it is another wait (`lup.inbox.Waiting.since`).
"""

import asyncio
import html
import logging

from pydantic import Field

import lup
from lup.core.doors.door import RefusedError
from lup.core.doors.events import Starting
from lup.core.doors.parties import Operator
from lup.core.doors.parts import Data, Part, State
from lup.inbox.part import Inboxes
from lup.inbox.said import Nothing as Asking
from lup.inbox.said import Waiting
from lup.notices.desktop import Clicks, Desktop
from lup.notices.said import (
    Nothing,
    Noticed,
    NoticedWait,
    Offered,
    Raised,
    Raising,
    Wait,
)
lazy from lup.notices.module import Notices

log = logging.getLogger(__name__)
"""What the notices say in the machine's log: a notice failing, once."""


class Noticing(Part, machine=True, shared=True, calls=[Inboxes, Desktop, Clicks]):
    """The machine's part watching what comes to wait on the operator, and raising one notice for what comes together."""

    module: Notices
    records: Data
    """What's been noticed, `noticed.json`, kept across the machine's restarts."""
    record: State[Noticed] = Noticed()
    """What's been noticed, as kept: what the notices' invariants read."""
    pending_since: float | None = None
    """When what's yet to be noticed was first seen, on the event loop's
    clock; none where nothing is."""
    raised_at: float | None = None
    """When the last notice was raised, on the event loop's clock; none before
    the first since the part started."""
    failing: bool = False
    """Whether the last notice failed, said in the machine's log: the next
    failure isn't said again until a notice goes."""
    begun: asyncio.Event = Field(default_factory=asyncio.Event)
    """Set once, as the part starts, it has read what was noticed before and
    asked whether the desktop's programs are there."""

    @lup.tool(reads=True)
    async def noticed(self, nothing: Nothing, by: Operator) -> Noticed:
        """Read what the desktop's notices told you.

        Each wait noticed that still waits, with the notice it was in, what
        the last notice told of, and why there are no notices, or no clicks,
        where that's so.
        """
        del nothing, by
        await self.begun.wait()
        return self.record

    @lup.on(Starting)
    async def watched(self, starting: Starting) -> None:
        """Watch what comes to wait on the operator as long as the part runs, from what was noticed before it last stopped: where `notify-send` isn't there, nothing, keeping why."""
        del starting
        try:
            kept = self.kept()
            try:
                await Desktop.notifying(Nothing())
            except RefusedError as off:
                self.record = kept.model_copy(update={"off": str(off)})
                return
            unclickable = ""
            try:
                await Clicks.clicking(Nothing())
            except RefusedError as refused:
                unclickable = str(refused)
            update = {"off": "", "unclickable": unclickable}
            self.record = kept.model_copy(update=update)
        finally:
            self.begun.set()
        async with asyncio.TaskGroup() as raising:
            while True:
                await asyncio.sleep(self.module.sweeping.total_seconds())
                await self.sweep(raising)

    async def sweep(self, raising: asyncio.TaskGroup) -> None:
        """Read what waits on the operator once: forget what's stopped waiting, and, where something new waits and it's due (`due`), keep it as noticed and raise its notice in `raising`."""
        try:
            now = await Inboxes.awaiting(Asking())
        except RefusedError:
            return
        waiting = {Wait.of(each): each for each in now.waiting if not each.their_own}
        record = self.record
        noticed = {each.wait: each for each in record.waits}
        still = [each for each in record.waits if each.wait in waiting]
        if len(still) != len(record.waits):
            self.keep(record.model_copy(update={"waits": still}))
        fresh = [each for wait, each in waiting.items() if wait not in noticed]
        if not fresh:
            self.pending_since = None
            return
        clock = asyncio.get_running_loop().time()
        if self.pending_since is None:
            self.pending_since = clock
        if clock < self.due():
            return
        number = self.record.notices + 1
        last = [Wait.of(each) for each in fresh]
        told = [NoticedWait(wait=each, notice=number) for each in last]
        self.keep(
            self.record.model_copy(
                update={"waits": [*still, *told], "notices": number, "last": last}
            )
        )
        self.pending_since = None
        self.raised_at = clock
        raising.create_task(self.notice(fresh))

    def due(self) -> float:
        """Say when what's pending is noticed, on the event loop's clock: `Notices.gathering` after it was first seen, and `Notices.spacing` after the last notice, whichever's later."""
        gathered = (self.pending_since or 0) + self.module.gathering.total_seconds()
        if self.raised_at is None:
            return gathered
        return max(gathered, self.raised_at + self.module.spacing.total_seconds())

    async def notice(self, fresh: list[Waiting]) -> None:
        """Raise one notice telling the operator of `fresh`, offering to open the dashboard where the notification server takes a click, and open it once they click; a notice failing is said once in the machine's log, until one goes."""
        try:
            offered = await Clicks.clickable(Nothing())
        except RefusedError:
            offered = Offered()
        try:
            raised = await Desktop.notified(worded(fresh, offered, self.module.listed))
        except RefusedError as refused:
            raised = Raised(failed=str(refused))
        if raised.failed:
            if not self.failing:
                log.warning("lup's desktop notice failed: %s", raised.failed)
            self.failing = True
            return
        self.failing = False
        if not raised.clicked:
            return
        try:
            await Clicks.dashboard_opened(Nothing())
        except RefusedError as unopened:
            log.warning("lup couldn't open the dashboard you clicked: %s", unopened)

    def kept(self) -> Noticed:
        """Return what was noticed, as kept: nothing where nothing was."""
        file = self.records.path / "noticed.json"
        if not file.is_file():
            return Noticed()
        return Noticed.model_validate_json(file.read_bytes())

    def keep(self, noticed: Noticed) -> None:
        """Keep `noticed` as what's been noticed, written whole beside its place and moved there, so a stop part way leaves what was kept before."""
        self.record = noticed
        file = self.records.path / "noticed.json"
        written = file.with_suffix(".writing")
        written.write_text(noticed.model_dump_json())
        written.replace(file)


def worded(fresh: list[Waiting], offered: Offered, listed: int) -> Raising:
    """Return the notice telling the operator of `fresh`: one thing, who and what in its summary, its number and first line under it; several, how many, then a line each, `listed` at most and the rest counted, all of them in the dashboard. Its body is escaped where the server reads it as markup.

    >>> from lup.inbox import Waiting
    >>> asked = Waiting(repository="harmon", number=12, since=40, by="@tab-fix", asks="question", line="Which keys?")
    >>> worded([asked], Offered(), 5)
    Raising(summary='@tab-fix in harmon asks', body='@12: Which keys?', opens=False)
    """
    match fresh:
        case [one]:
            summary = who(one)
            lines = [f"@{one.number}: {one.line}"]
        case _:
            shown = fresh[:listed]
            rest = len(fresh) - len(shown)
            summary = f"{len(fresh)} things wait on you"
            lines = [
                *(f"{who(each)}, @{each.number}: {each.line}" for each in shown),
                *([f"and {rest} more, in the dashboard"] if rest else []),
            ]
    body = "\n".join(lines)
    return Raising(
        summary=summary,
        body=html.escape(body, quote=False) if offered.markup else body,
        opens=offered.actions,
    )


def who(waiting: Waiting) -> str:
    """Say who's waiting on the operator, where, and what for, as a notice says it.

    >>> from lup.inbox import Waiting
    >>> who(Waiting(repository="lup", number=7, since=3, by="@port", asks="done", line="the gate"))
    '@port in lup says it is done'
    """
    match waiting.asks:
        case "question":
            does = "asks"
        case "problem":
            does = "has a problem"
        case "disagreement":
            does = "disagrees"
        case "block":
            does = "is blocked"
        case "done":
            does = "says it is done"
        case "posted":
            does = "waits on you"
    return f"{waiting.by} in {waiting.repository} {does}"
