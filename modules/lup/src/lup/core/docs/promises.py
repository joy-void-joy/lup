"""Docs' promises: what whoever reads `lup docs` can count on of a package's page.

They read pages through the view, over an example module declared here, and
over lup's own packages, and check which blocks a page holds, keyed by what
each lists, never the words lup lays them out in.
"""

import inspect
from typing import ClassVar

from pydantic import JsonValue

import lup
from lup import (
    Agent,
    Blocks,
    Done,
    Model,
    Module,
    Modules,
    Operator,
    Part,
    Parts,
    Project,
)
from lup.core.docs import Asking
from lup.core.testing import Accepted, Refused, Started, Testing


class Said(Model):
    """What's said in the channel."""

    words: str
    """The words, as they're posted."""


class Listing(Model):
    """Nothing: what listing what's been posted takes."""


class Bot(Part):
    """The bot, posting in the channel."""

    @lup.on(lup.Starting)
    async def connect(self, starting: lup.Starting) -> None:
        """Connect to the channel as the bot starts."""
        del starting

    @lup.service
    async def deliver(self, said: Said) -> None:
        """Post what's said in the channel."""
        del said

    @lup.tool
    async def say(self, said: Said, by: Agent) -> str:
        """Say something, as the bot.

        What's said is posted as it's written, under the bot's name.
        """
        del by
        return said.words

    @lup.guidance
    async def chatting(self) -> str:
        """Say where the bot posts."""
        return "## Chat\n\nThe bot posts in the channel."


class Announced(Done):
    """Something announced in the channel."""

    line: ClassVar[str] = "announced"


class Announcing(Part, project=True):
    """What the operator runs of the chat."""

    @lup.command
    async def announce(self, said: Said, by: Operator) -> Announced:
        """Announce something in the channel."""
        del said
        return Announced()

    @lup.view
    async def posts(self, listing: Listing, by: Operator) -> Blocks:
        """Show what's been posted."""
        del listing
        return Blocks.of()


class ChatPromises(Part):
    """What the chat promises."""

    @lup.scenario
    async def posts_once(self, by: Testing) -> None:
        """What's said once is posted once."""
        del by


class Chat(Module):
    """Talking in a channel, through a bot."""

    name = "chat"
    channel: str = "#general"
    """The channel it posts to."""
    parts: Parts = Parts.of(Bot, Announcing, ChatPromises)


def chatting() -> Project:
    """Return lup's default modules, with the chat beside them."""
    return Project(modules=Modules.default().add(Chat()))


async def read(started: Started, what: list[str]) -> Blocks:
    """Read `lup docs` as the operator does, asked `what`, which must answer."""
    answered = await started.view("core", "docs", Asking(what=what), Operator())
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Blocks)
    return answered.output


async def under(started: Started, package: str) -> list[Blocks]:
    """Read `package`'s page and the page of every package under it."""
    page = await read(started, [package])
    below = [
        each.id.removeprefix("package:")
        for each in page.blocks
        if each.id.startswith("package:")
    ]
    return [page, *[found for each in below for found in await under(started, each)]]


class DocsPromises(Part):
    """What whoever reads `lup docs` can count on of a package's page."""

    @lup.scenario
    async def a_page_lists_what_its_package_offers(self, by: Testing) -> None:
        """A package's page, named by the module it declares or as it's imported, says what the package is for, then lists each setting of the module and each method its parts serve behind a door."""
        started = await by.started(chatting())
        offered = [
            "setting:channel",
            "hook:connect",
            "service:deliver",
            "tool:say",
            "guidance:chatting",
            "command:announce",
            "view:posts",
            "promise:posts_once",
        ]
        for what in ["chat", "lup.core.docs", "docs"]:
            page = await read(started, [what])
            keys = [each.id for each in page.blocks]
            assert "about" in keys
            assert all(each in keys for each in offered)

    @lup.scenario
    async def one_thing_is_shown_whole(self, by: Testing) -> None:
        """One thing on a page, named after its package, is shown alone and whole: a method's whole docstring, who may call it, and each field of what it takes."""
        started = await by.started(chatting())
        reader = Operator() if by.any(bool) else by.any(Agent)
        answered = await started.view(
            "core", "docs", Asking(what=["chat", "say"]), reader
        )
        assert isinstance(answered, Accepted)
        assert isinstance(answered.output, Blocks)
        [shown] = answered.output.blocks
        assert shown.id == "tool:say"
        text = answered.output.text()
        assert all(each in text for each in ["under the bot's name", "Agent", "words"])

    @lup.scenario
    async def what_isnt_there_is_refused(self, by: Testing) -> None:
        """A word naming no package and no module, a name nothing on the page has, or more words than a package and a name, is refused rather than answered."""
        started = await by.started(chatting())
        asked: list[list[JsonValue]] = [
            ["nowhere"],
            ["chat", "nothing"],
            ["chat", "say", "again"],
        ]
        for what in asked:
            answered = await started.view("core", "docs", {"what": what}, Operator())
            assert isinstance(answered, Refused)

    @lup.scenario
    async def a_name_is_listed_on_one_page(self, by: Testing) -> None:
        """Every name lup's packages export is listed on one page alone, however many export it, so the front door re-exporting what a module defines lists none of it twice."""
        started = await by.started(Project(modules=Modules.default()))
        pages = await under(started, "lup")
        names = [
            each.id
            for page in pages
            for each in page.blocks
            if each.id.startswith("name:")
        ]
        assert names
        assert len(names) == len(dict.fromkeys(names))

    @lup.scenario
    async def a_guide_is_listed_and_shown_whole(self, by: Testing) -> None:
        """Each guide in a package's `guides/` directory is on its page, and is shown alone by its name."""
        started = await by.started(Project(modules=Modules.default()))
        page = await read(started, ["lup.core.docs"])
        guides = [each.id for each in page.blocks if each.id.startswith("guide:")]
        assert guides
        for key in guides:
            whole = await read(started, ["lup.core.docs", key.removeprefix("guide:")])
            assert [each.id for each in whole.blocks] == [key]

    @lup.scenario(every_project=True)
    async def every_package_says_what_its_for(self, by: Testing) -> None:
        """Every package a project's modules are declared in, and every package under it, has a page that reads from its code and opens with what the package says it's for: checked at every project's gate, so a package saying nothing, or a page that can't be read, fails there."""
        started = await by.started(by.project())
        packaged = [
            each.name
            for each in started.modules
            if (module := inspect.getmodule(type(each))) is not None
            and module.__package__
        ]
        for name in packaged:
            for page in await under(started, name):
                assert any(each.id == "about" for each in page.blocks)
