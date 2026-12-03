"""The notices' promises: what the operator can count on of the notices on their desktop of what comes to wait on them.

Each is checked through the harness, the machine's parts started as the
machine's own (`machine=True`), `notify-send`, `busctl` and `xdg-open` stood
in for as each promise scripts them, so the gate raises no notice and opens no
browser. An agent's acts reach the inbox as their project's code calls its
services, as their session's tools do (`lup/inbox/README.md`, *Tools and
acts*). Most read what waits every second and gather what comes for a minute,
so what a promise says in a row comes together, whenever the sweep looks: the
harness's clock moves on a sweep at most each time a timer fires early, so a
few calls in a row take well under the minute.
"""

import asyncio
import json
from typing import Literal

from pydantic import Field

import lup
import lup.inbox
from lup import Agent, Codebase, Machine, Model, MutableModel, Operator, Part
from lup.core.testing import (
    Accepted,
    Answering,
    Repository,
    Responding,
    Scripted,
    Settled,
    Started,
    Testing,
)
from lup.inbox import (
    AskSaid,
    ConcernSaid,
    Inboxed,
    Naming,
    NoteSaid,
    Posted,
    Posting,
    SendSaid,
    Spoken,
    WithdrawSaid,
)
from lup.notices import Nothing, Noticed

HERE = Codebase(repository="harness")
"""The harness's project's own code, which calls the inbox's services for its agents."""


def declared(
    sweeping: str = "timedelta(seconds=1)",
    gathering: str = "timedelta(minutes=1)",
    spacing: str = "timedelta(0)",
) -> Repository:
    """Return a repository selecting the notices beside lup's default modules, `sweeping`, `gathering` and `spacing` as a declaration writes them: what waits read every second and gathered for a minute, unless they say otherwise."""
    return Repository(
        declaration=f"""
from datetime import timedelta

from lup import Modules, Project
from lup.notices.module import Notices

project = Project(
    modules=Modules.default().add(
        Notices(sweeping={sweeping}, gathering={gathering}, spacing={spacing})
    )
)
"""
    )


class NotifySend(MutableModel, Responding, arbitrary_types_allowed=True):
    """`notify-send` as the promises stand it in: each notice it's asked to raise heard, in order, and clicked where the promise says."""

    raised: list[list[str]] = []
    """Each notice's arguments, in the order raised."""
    heard: asyncio.Event = Field(default_factory=asyncio.Event)
    """Set each time a notice is raised."""
    clicks: bool = False
    """Whether the operator clicks each notice offering a click."""

    def answered(self, arguments: list[str], given: bytes | None) -> Answering | None:
        """Hear a notice raised, and answer as `notify-send` does: printing the action clicked, where one was offered and the operator clicks."""
        del given
        self.raised = [*self.raised, arguments]
        self.heard.set()
        offered = any(each.startswith("--action=") for each in arguments)
        return Answering(output="default\n" if offered and self.clicks else "")

    async def notice(self, count: int) -> list[str]:
        """Wait until the notice numbered `count`, from 1, is raised, and return its arguments."""
        while len(self.raised) < count:
            self.heard.clear()
            await self.heard.wait()
        return self.raised[count - 1]


class Browser(MutableModel, Responding, arbitrary_types_allowed=True):
    """`xdg-open` as the promises stand it in: each address it's asked to open heard."""

    opened: list[str] = []
    heard: asyncio.Event = Field(default_factory=asyncio.Event)

    def answered(self, arguments: list[str], given: bytes | None) -> Answering | None:
        """Hear an address opened, as `xdg-open` opens it."""
        del given
        self.opened = [*self.opened, *arguments]
        self.heard.set()
        return Answering()

    async def opening(self) -> list[str]:
        """Wait until an address is opened, and return each opened."""
        while not self.opened:
            self.heard.clear()
            await self.heard.wait()
        return self.opened


def busctl(*capabilities: str) -> Scripted:
    """Return `busctl` as the promises stand it in: the notification server offering `capabilities`, as `--json=short` prints them."""
    printed = json.dumps({"type": "as", "data": [["body", *capabilities]]})
    return Scripted(answers=[Answering(when=["--user"], output=printed)])


async def noticing(
    by: Testing,
    desktop: NotifySend | None,
    declaration: Repository | None = None,
    *,
    actions: bool = False,
    browser: Browser | None = None,
) -> Started:
    """Start the notices on the machine, `notify-send` stood in for by `desktop`, or not there where it's none, the notification server offering a click where `actions` says so."""
    programs: dict[str, Scripted | Responding] = {
        "busctl": busctl(*(["actions"] if actions else [])),
        "xdg-open": browser or Browser(),
    }
    if desktop is not None:
        programs["notify-send"] = desktop
    return await by.started(declaration or declared(), machine=True, programs=programs)


async def named(started: Started, name: str) -> Agent:
    """Name an agent, as their session does, and return them."""
    agent = Agent.of(f"{name}-id")
    answered = await started.serve(
        "agent_named", Naming(repository="harness", agent=agent, name=name), Machine()
    )
    assert isinstance(answered, Accepted), answered
    return agent


async def acted(started: Started, service: str, said: Model, agent: Agent) -> None:
    """Have `agent` say `said` through the inbox's `service`, as their project's code does for their tool, which must keep it."""
    answered = await started.serve(service, Spoken(agent=agent, said=said), HERE)
    assert isinstance(answered, Accepted), answered


async def inboxed(started: Started) -> Inboxed:
    """Read the inbox as data, as its project's code does."""
    read = await started.serve("standing", lup.inbox.Nothing(), HERE)
    assert isinstance(read, Accepted), read
    assert isinstance(read.output, Inboxed)
    return read.output


async def noticed(started: Started) -> Noticed:
    """Read what the notices told the operator, as they do."""
    read = await started.call("noticed", Nothing(), Operator())
    assert isinstance(read, Accepted), read
    assert isinstance(read.output, Noticed)
    return read.output


async def told(started: Started) -> list[int]:
    """Return the number of each wait the last notice told the operator of."""
    return [each.number for each in (await noticed(started)).last]


class Waits(Model):
    """Something an agent says that waits on the operator: a question asked, a message of a tone wanting their answer, or a concern they say is done; in words that may read as an option, or as markup."""

    way: Literal["ask", "problem", "disagreement", "question", "done"]
    text: Literal["Which way?", "- or not", "--action=x", "-u critical", "a < b & c"]


ASKED = Waits(way="ask", text="Which way?")
"""A question asked."""


async def came(started: Started, agent: Agent, waits: Waits, title: str) -> int:
    """Have `agent` say `waits`, a concern of theirs titled `title` where it's one, and return the number of what came to wait on the operator."""
    before = (await inboxed(started)).waiting
    match waits.way:
        case "ask":
            await acted(started, "ask", AskSaid(question=waits.text), agent)
        case "done":
            opening = ConcernSaid(text=waits.text, title=title)
            await acted(started, "concern", opening, agent)
            [concern] = [
                each
                for each in (await inboxed(started)).concerns
                if each.title == title
            ]
            done = ConcernSaid(name=str(concern.number), done="it passes")
            await acted(started, "concern", done, agent)
        case tone:
            message = SendSaid(to="operator", tone=tone, text=waits.text)
            await acted(started, "send", message, agent)
    after = (await inboxed(started)).waiting
    [number] = [each for each in after if each not in before]
    return number


class News(Model):
    """What an agent tells the operator that doesn't wait on them: a note, a message of a note's tone, or a concern they open."""

    way: Literal["note", "message", "concern"]


class Stopping(Model):
    """How a question stops waiting: the operator answers it, or its agent withdraws it."""

    how: Literal["answered", "withdrawn"]


class Together(Model):
    """How many questions come together."""

    count: int = Field(ge=2, le=4)


class NoticesPromises(Part):
    """What the operator can count on of the notices on their desktop."""

    @lup.invariant
    def nothing_is_noticed_twice(self, settled: Settled[Noticed]) -> bool:
        """No wait is in two notices: what was noticed is never noticed again."""
        waits = [each.wait for each in settled.state.waits]
        return all(waits.count(each) == 1 for each in waits)

    @lup.invariant
    def what_a_notice_says_is_never_read_as_an_option(self, settled: Settled) -> bool:
        """What a notice says follows `--` on `notify-send`'s command line, so words an agent wrote that start as an option would are said, never read as one."""
        return all(
            "--" in each and len(each) - each.index("--") == 3
            for each in settled.ran("notify-send")
        )

    @lup.scenario
    async def what_comes_to_wait_is_noticed_once_saying_who(self, by: Testing) -> None:
        """Something an agent says that waits on the operator, a question, a message wanting their answer or a concern said done, is noticed, its notice saying who; what comes after is the next notice's alone."""
        first, then = by.any(Waits), by.any(Waits)
        desktop = NotifySend()
        started = await noticing(by, desktop)
        agent = await named(started, "tab-fix")
        number = await came(started, agent, first, "first")
        notice = await desktop.notice(1)
        assert "@tab-fix" in notice[-2]
        assert await told(started) == [number]
        later = await came(started, agent, then, "then")
        await desktop.notice(2)
        assert await told(started) == [later]
        noticed_in = {
            each.wait.number: each.notice for each in (await noticed(started)).waits
        }
        assert noticed_in == {number: 1, later: 2}

    @lup.scenario
    async def what_doesnt_wait_isnt_noticed(self, by: Testing) -> None:
        """News an agent tells the operator, a note, a message of a note's tone or a concern they open, isn't noticed: the notice that follows is of what waits alone."""
        news = by.any(News)
        desktop = NotifySend()
        started = await noticing(by, desktop)
        agent = await named(started, "tab-fix")
        match news.way:
            case "note":
                await acted(started, "note", NoteSaid(remark="I assumed so"), agent)
            case "message":
                note = SendSaid(to="operator", text="for your eyes")
                await acted(started, "send", note, agent)
            case "concern":
                opening = ConcernSaid(text="worth a look", title="a direction")
                await acted(started, "concern", opening, agent)
        number = await came(started, agent, ASKED, "asked")
        await desktop.notice(1)
        assert await told(started) == [number]

    @lup.scenario
    async def what_stops_waiting_before_its_notice_isnt_noticed(
        self, by: Testing
    ) -> None:
        """A question the operator answers, or its agent withdraws, before its notice is raised isn't noticed: the notice that follows is of what waits alone."""
        stopping = by.any(Stopping)
        desktop = NotifySend()
        started = await noticing(by, desktop)
        agent = await named(started, "tab-fix")
        first = await came(started, agent, ASKED, "first")
        match stopping.how:
            case "answered":
                answering = lup.inbox.Answering(question=first, text="this way")
                stopped = await started.run("inbox", "answer", answering, Operator())
                assert isinstance(stopped, Accepted), stopped
            case "withdrawn":
                withdrawing = WithdrawSaid(item=first, why="moot")
                await acted(started, "withdraw", withdrawing, agent)
        later = await came(started, agent, ASKED, "later")
        await desktop.notice(1)
        assert await told(started) == [later]

    @lup.scenario
    async def the_operators_own_act_isnt_noticed(self, by: Testing) -> None:
        """An item a module posts for the operator's own act, as an approval `lup` asks for at their terminal, isn't noticed; one posted otherwise is, as anything that waits."""
        theirs = by.any(bool)
        desktop = NotifySend()
        started = await noticing(by, desktop)
        posting = Posting(
            repository="harness",
            kind="reviewing:waits",
            ancestry=["inbox:item"],
            text="a change waits on your review",
            waits=True,
            their_own=theirs,
        )
        posted = await started.serve("post", posting, Machine())
        assert isinstance(posted, Accepted), posted
        assert isinstance(posted.output, Posted)
        agent = await named(started, "tab-fix")
        later = await came(started, agent, ASKED, "later")
        await desktop.notice(1)
        assert await told(started) == [
            *([] if theirs else [posted.output.number]),
            later,
        ]

    @lup.scenario
    async def what_comes_together_is_one_notice(self, by: Testing) -> None:
        """Questions that come together are one notice, telling of each, never a notice each."""
        together = by.any(Together)
        desktop = NotifySend()
        started = await noticing(by, desktop)
        agent = await named(started, "tab-fix")
        numbers = [
            await came(started, agent, ASKED, f"asked {each}")
            for each in range(together.count)
        ]
        await desktop.notice(1)
        assert sorted(await told(started)) == sorted(numbers)

    @lup.scenario
    async def a_notice_follows_the_one_before_by_its_spacing(self, by: Testing) -> None:
        """What comes to wait within `Notices.spacing` of a notice waits for the next, which tells of all of it, rather than a notice each."""
        desktop = NotifySend()
        declaration = declared(
            sweeping="timedelta(seconds=30)",
            gathering="timedelta(0)",
            spacing="timedelta(minutes=10)",
        )
        started = await noticing(by, desktop, declaration)
        agent = await named(started, "tab-fix")
        first = await came(started, agent, ASKED, "first")
        await desktop.notice(1)
        assert await told(started) == [first]
        second = await came(started, agent, ASKED, "second")
        third = await came(started, agent, ASKED, "third")
        await desktop.notice(2)
        assert await told(started) == [second, third]

    @lup.scenario
    async def a_click_opens_the_dashboard(self, by: Testing) -> None:
        """Where the desktop's notification server takes a click, a notice offers one, and clicking it opens the dashboard in the operator's browser; where it takes none, none is offered."""
        actions = by.any(bool)
        desktop = NotifySend(clicks=True)
        browser = Browser()
        started = await noticing(by, desktop, actions=actions, browser=browser)
        agent = await named(started, "tab-fix")
        await came(started, agent, ASKED, "asked")
        notice = await desktop.notice(1)
        assert any(each.startswith("--action=") for each in notice) == actions
        if actions:
            [address] = await browser.opening()
            assert address.startswith("http://127.0.0.1:")

    @lup.scenario
    async def without_notify_send_the_machine_runs_on(self, by: Testing) -> None:
        """Where `notify-send` isn't there, what waits on the operator still waits, no notice is raised, and the notices say why there are none."""
        started = await noticing(by, None)
        agent = await named(started, "tab-fix")
        number = await came(started, agent, ASKED, "asked")
        assert number in (await inboxed(started)).waiting
        assert (await noticed(started)).off
        assert started.ran("notify-send") == []
