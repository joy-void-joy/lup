"""The dashboard's server: the page, and one socket carrying every view it watches.

The page opens the socket and says the token it was handed in its address's
fragment, which no request carries; the server then tells it the document's root
view and the project's kinds (`Opened`), and answers each view the page watches
(`Watch`), as the operator reads it, with its blocks or why it can't (`Answered`,
`Unanswered`), and again once what it shows changes, which it finds by reading
it again (`Session.watched`). One socket for every watch, since
a browser keeps few connections to a host; a frame the server can't read is
refused alone, never closing the socket (`README.md` in `lup/core/shell/`, *The server*).

The machine serves it beside its socket, from the commit the operator approved
(`lup.core.environment.shell.hosted`), its page built there by `Pages`: until the
page is built, or where it can't be, the server says why in its place.
"""

import asyncio
import contextlib
import hmac
import html
import json
import logging
import secrets
from abc import ABC, abstractmethod
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, override
lazy import socket
lazy from collections.abc import Generator

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import Field, JsonValue, TypeAdapter, ValidationError
from pydantic.json_schema import GenerateJsonSchema

from lup.core.command_line.answering import Answerer, Offered
from lup.core.command_line.parameters import parameters
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Operator
from lup.core.environment.doors import Running
from lup.core.environment.running.container import REPLIES, answered
from lup.core.environment.shell.layout import ShellLayout
from lup.core.environment.shell.review import Going, reviewed
from lup.core.running import wire as crossing
from lup.core.running.plan import Plan
from lup.core.running.wire import Call, CommandCalled, Reply, ViewCalled, read
from lup.core.shell.blocks import Block, BlockError, Blocks, Fold, Offer, Viewing
from lup.core.shell.draft import Comment, Commenting, Draft, Marked, Outcome, Quote
from lup.core.shell.looks import Looks
from lup.core.shell.wire import (
    Answered,
    Delivered,
    Drafted,
    Elsewhere,
    Erase,
    Hello,
    Mark,
    Opened,
    Read,
    Reviewed,
    Seen,
    Send,
    Sent,
    Unanswered,
    Unwatch,
    Watch,
    Write,
)
from lup.core.types import Model, MutableModel
from lup.inbox.records import NO_AGENT
from lup.inbox.said import Pile, Reached
lazy from lup.inbox.module import Inbox
lazy from lup.inbox.part import Inboxes

if TYPE_CHECKING:
    from pydantic_core.core_schema import (
        ComputedField,
        CoreSchema,
        DataclassField,
        ModelField,
        TypedDictField,
    )

log = logging.getLogger(__name__)

CALLS = TypeAdapter[Call](Call)


class AsSent(GenerateJsonSchema):
    """JSON Schema of a model as it's sent: every field there, a default one among them, since dumping a model writes each; and no field titled, so a type generated from it is named after its model alone."""

    @override
    def field_title_should_be_set(
        self,
        schema: CoreSchema
        | ModelField
        | DataclassField
        | TypedDictField
        | ComputedField,
    ) -> bool:
        return False

    @override
    def field_is_required(
        self,
        field: ModelField | DataclassField | TypedDictField,
        total: bool,
    ) -> bool:
        return True


def described() -> str:
    """Describe what the page reads from the core, as JSON Schema of what's sent, which the page's types are generated from, so the two can't disagree."""
    schema = Read.model_json_schema(mode="serialization", schema_generator=AsSent)
    return json.dumps(schema, indent=2)


class Serving(MutableModel):
    """The page the dashboard serves: where it's built, or why there's none to serve yet."""

    page: Path | None = Field(default_factory=lambda: ShellLayout().page)
    """The built page's directory, its `index.html` and assets; none until
    it's built. Left out, the page built beside the package, as the page's
    build writes it in a worktree."""
    why: str = ""
    """Why there's no page, where there's none."""
    building: bool = False
    """Whether it's being built, so the page saying why reloads itself."""

    def unbuilt(self) -> str:
        """Return what's served in the page's place: why there's none, reloading itself while it's built."""
        reloads = '<meta http-equiv="refresh" content="5">' if self.building else ""
        return (
            '<!doctype html><meta charset="utf-8"><title>lup</title>'
            f"{reloads}<p>lup's dashboard has no page yet: {html.escape(self.why)}</p>"
        )


class Keeping(MutableModel, arbitrary_types_allowed=True):
    """The one draft, and the pages open on the dashboard, each told the draft as it changes."""

    draft: Draft = Draft()
    path: Path | None = None
    """Where the draft is kept across restarts of the server; none where it's
    kept in memory alone."""
    pages: list[Session] = []
    reviewing: asyncio.Task[None] | None = None
    """What lays the review of the draft out, what the next send would do with
    it, and tells it to every page open, until it has (`Dashboard.review`)."""
    sending: asyncio.Lock = Field(default_factory=asyncio.Lock)
    """Held while the draft is sent, so two pages sending at once send each
    part once."""
    readings: dict[str, Reading] = {}
    """Each view the pages watch, by the view and what it's given: read once
    however many watch it."""

    @classmethod
    def at(cls, path: Path) -> Keeping:
        """Return the draft kept at `path`, an empty one where none is kept there yet."""
        draft = (
            Draft.model_validate_json(path.read_text()) if path.exists() else Draft()
        )
        return cls(draft=draft, path=path)

    def keep(self, draft: Draft) -> None:
        """Keep `draft` in place of the draft, where it's kept across restarts too."""
        self.draft = draft
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(draft.model_dump_json())


class Watching(Model, arbitrary_types_allowed=True):
    """A page's watch on a view the dashboard reads: the page, and the number it watches the view under."""

    session: Session
    watch: int


class Reading(MutableModel, arbitrary_types_allowed=True):
    """A view the dashboard reads for every page watching it, once however many do: read again and again, each answer that changed told to every watch."""

    viewing: Viewing
    served: Served
    """The project whose view it is."""
    watches: list[Watching] = []
    told: Answered | Unanswered | None = None
    """What it last answered, told to a watch joining it at once; none before
    its first answer."""
    woken: asyncio.Event = Field(default_factory=asyncio.Event)
    """Set to read it again at once, rather than when its wait is up."""
    task: asyncio.Task[None] | None = None
    """What reads it, until no page watches it."""

    def tell(self, answer: Answered | Unanswered) -> None:
        """Keep `answer` as what it last answered, and tell it to every watch, each under its own number."""
        self.told = answer
        for each in self.watches:
            each.session.deliver(answer.model_copy(update={"watch": each.watch}))


def read_as(served: Served, viewing: Viewing) -> str:
    """Say a view of a project as one key: what the dashboard reads it under, once for every page watching it."""
    return json.dumps([served.repository, viewing.model_dump(mode="json")])


class Placed(Model):
    """A quoted block as its view answers it at a send, and whom a comment on it reaches, found through the folds holding it."""

    block: Block
    reaches: dict[str, JsonValue] | None = None


class Over(Model, Answerer, arbitrary_types_allowed=True):
    """Calls answered over parts started in this process, as the operator makes them: the harness's dashboard, whose parts it started itself, and a dashboard served from a worktree."""

    running: Running
    looks: Looks
    """The kinds the project declares, which its views' blocks are checked
    against as its containers check them."""
    plan: Plan

    @override
    async def offered(self) -> Offered:
        """Return that the calls are the operator's, and the project's plan."""
        return Offered(by=Operator(), plan=self.plan)

    @override
    async def answered(self, call: Call) -> Reply:
        """Answer `call` as the operator's, over the parts started here, as their container answers one."""
        made = call.model_copy(update={"by": Operator()})
        text = await answered(self.running, CALLS.dump_json(made), looks=self.looks)
        return read(text, REPLIES)

    @override
    async def stopped(self) -> None:
        """Stop nothing: whoever started the parts stops them."""


class Riding(Model):
    """A comment that goes as the words said with a mark on its block, rather than on its own: the comment, and the field of what the mark runs that takes them."""

    comment: Comment
    field: str
    """The field of the marked command's input typed `lup.Words`."""


class Taken(Model):
    """What takes a comment at a send: the command it's given to, offered as its block offers one, and whom it reaches, as the review says it."""

    offer: Offer
    to: str


class Served(Model, arbitrary_types_allowed=True):
    """A project the dashboard serves: its repository, what answers its views and runs its commands as the operator's, the kinds and layouts its modules declare, and its document."""

    repository: str | None
    """Its repository, by its name; none where the dashboard serves no
    repository's, as a promise's."""
    answerer: Answerer
    looks: Looks
    root: Viewing | None
    """Its document's root view: its `Core.document`, else the inbox's
    parties of its repository."""


class Others(ABC):
    """The projects the machine runs beside the dashboard's home repository, which the dashboard serves too, each a tab of its own."""

    @abstractmethod
    async def served(self) -> list[Served]:
        """Return each project the machine runs but the home repository, as it stands."""


class Dashboard(Model, arbitrary_types_allowed=True):
    """The dashboard of a running project, and of each other the machine runs: its page, and what its views answer the operator."""

    answerer: Answerer
    """What answers its views and runs its commands, as the operator's: in the
    machine, its socket, through which a project's own views reach its
    containers (`lup.core.environment.running.calling.Calling`); in the harness, the
    parts it started (`Over`)."""
    looks: Looks
    """The kinds its modules declare, which their views may name."""
    root: Viewing | None
    """The document's root view, as the core module names it (`Core.document`)."""
    kept: Keeping = Field(default_factory=Keeping)
    """The draft, and the pages open, which each change of it is told."""
    token: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    """What the page has to say before anything is answered: rooms reach every
    port on the operator's machine, so being on localhost keeps nothing out."""
    serving: Serving = Field(default_factory=Serving)
    """The page it serves, or why there's none yet."""
    repository: str | None = None
    """The repository the dashboard serves, whose No agent pile takes a comment
    on what reaches no party; none where nothing takes one."""
    others: Others | None = None
    """The other projects the machine runs, which it serves too, a socket each;
    none where it serves the home repository's alone."""
    again: timedelta = timedelta(seconds=2)
    """How soon a view watched is read again after what it shows changed, to
    tell the page what it shows next: each read finding it the same waits twice
    as long as the one before, up to `quiet`."""
    quiet: timedelta = timedelta(seconds=15)
    """The longest between two reads of a view watched, while what it shows
    stays the same: how late at most the page shows what an agent said."""
    refused: timedelta = timedelta(minutes=2)
    """The longest between two reads of a view that can't be answered, so one
    refused as absent costs a read every two minutes, never a stream of them."""

    def home(self) -> Served:
        """Return the home repository's project, as the dashboard serves it."""
        return Served(
            repository=self.repository,
            answerer=self.answerer,
            looks=self.looks,
            root=self.root,
        )

    async def project(self, repository: str | None) -> Served | None:
        """Return the project of `repository` the dashboard serves, the home repository's where it names none; none where it serves no such project, or can't say."""
        if repository is None or repository == self.repository:
            return self.home()
        if self.others is None:
            return None
        try:
            others = await self.others.served()
        except RefusedError as lost:
            log.warning("the projects the machine runs can't be read: %s", lost)
            return None
        return next((each for each in others if each.repository == repository), None)

    async def elsewhere(self) -> list[Elsewhere]:
        """Return every other project the dashboard serves, with the layouts its modules declare; none where they can't be read, the machine's log saying why."""
        if self.others is None:
            return []
        try:
            others = await self.others.served()
        except RefusedError as lost:
            log.warning("the projects the machine runs can't be read: %s", lost)
            return []
        return [
            Elsewhere(repository=each.repository, layouts=each.looks.layouts)
            for each in others
            if each.repository is not None and each.repository != self.repository
        ]

    async def changed(self, draft: Draft, by: Session | None = None) -> None:
        """Keep `draft` in place of the draft, tell every page open but `by`, the page that wrote the change, which holds it already, and lay the review out again for every page (`review`).

        Told its own change back, a page would lay a copy older than what's
        been typed since over a comment being written.
        """
        self.kept.keep(draft)
        for page in self.kept.pages:
            if page is not by:
                await page.tell(Drafted(draft=draft))
        self.review()

    def review(self) -> None:
        """Lay the review of the draft out anew, beside what the pages ask, and tell it to every page open once it's laid out; one still being laid out of the draft before is dropped unfinished.

        It reads the view of each part of the draft, which can take a while:
        laid out beside the pages' frames rather than before the next is read,
        it holds up no view a page watches, and no send.
        """
        kept = self.kept
        if kept.reviewing is not None:
            kept.reviewing.cancel()
        laying = self.lay_out(kept.draft)
        kept.reviewing = asyncio.get_running_loop().create_task(laying)

    async def lay_out(self, draft: Draft, pages: list[Session] | None = None) -> None:
        """Lay the review of `draft` out, and tell it to each of `pages`, every page open once it's laid out where none are given; to none where the draft changed meanwhile, since the review of the draft as it stands follows (`review`)."""
        review = reviewed(draft, await self.going(draft))
        if self.kept.draft != draft:
            return
        for page in self.kept.pages if pages is None else pages:
            page.deliver(Reviewed(review=review))

    async def replying(self, draft: Draft, comment: Comment) -> Draft:
        """Return `draft`, `comment` just written in it for the first time, with what its block offers to be marked by a reply marked (`Offer.replied`), as a reply clears the item it answers; unchanged where the block offers none, can't be read, or holds a mark already. The mark goes with the comment (`Marked.comment`)."""
        quote = comment.on

        def same(mark: Marked) -> bool:
            """Say whether `mark` is on the block `comment` is on."""
            keys = {"viewing": True, "repository": True, "block": True}
            return mark.on.model_dump_json(include=keys) == quote.model_dump_json(
                include=keys
            )

        if any(same(each) for each in draft.marks):
            return draft
        block = await self.block(quote)
        if isinstance(block, str):
            return draft
        offer = next((each for each in block.offers if each.replied), None)
        if offer is None:
            return draft
        mark = Marked(
            id=f"{comment.id}-reply", on=quote, offer=offer, comment=comment.id
        )
        return draft.marked(mark)

    async def going(self, draft: Draft) -> list[Going]:
        """Say where each comment of `draft` goes at a send, and what each mark does, or why it can't, each view read once for every part on it: those held back too, which the review lists unticked where they'd go; a comment going as a mark's words goes with the mark."""
        read: dict[str, Answered | Unanswered] = {}
        riding = await self.riding(draft)
        with_mark = {each.comment.id: mark for mark, each in riding.items()}
        marks = {each.id: each for each in draft.marks}
        goings = [
            *[
                Going(
                    part=comment.id,
                    to=f"with {marks[with_mark[comment.id]].offer.says}",
                )
                if comment.id in with_mark
                else await self.goes(comment, read)
                for comment in draft.comments
            ],
            *[await self.does(mark, read) for mark in draft.marks],
        ]
        # A part of another project than the home repository's says which, so
        # the review sets parts of each project apart.
        projects = {
            each.id: each.on.repository for each in [*draft.comments, *draft.marks]
        }
        return [
            each
            if projects.get(each.part) in [None, self.repository]
            else each.model_copy(update={"to": f"{each.to} in {projects[each.part]}"})
            for each in goings
        ]

    async def riding(self, draft: Draft) -> dict[str, Riding]:
        """Return, by each mark's id, the comment of `draft` that goes as the words said with it: the first written on the block it's on, both going at the send, the comment chosen to reach no one in particular, where what the mark runs takes words said with a verb (`lup.Words`), as a decline takes its reason.

        Where the plan can't be read, no comment goes with a mark, each going
        on its own, and the machine's log says why.
        """

        def on(quote: Quote) -> str:
            """Return the block `quote` is on, as a key: its project, its view and its id."""
            return quote.model_dump_json(
                include={"viewing": True, "repository": True, "block": True}
            )

        sayable = [
            each
            for each in draft.comments
            if not each.held and each.to is None and each.words.strip()
        ]
        # The first written on each block: later ones overwritten by it, read last.
        comments = {on(each.on): each for each in reversed(sayable)}
        marked = [
            each for each in draft.marks if not each.held and on(each.on) in comments
        ]
        if not marked:
            return {}

        async def planned(repository: str | None) -> Offered | None:
            """Return the plan of the project of `repository`; none where it can't be read, the machine's log saying why."""
            served = await self.project(repository)
            try:
                return None if served is None else await served.answerer.offered()
            except RefusedError as lost:
                log.warning(
                    "no comment goes with a mark: the plan can't be read: %s", lost
                )
                return None

        plans = {
            repository: await planned(repository)
            for repository in dict.fromkeys(each.on.repository for each in marked)
        }

        def taking(mark: Marked) -> str | None:
            """Return the field of what `mark` runs that takes words said with it; none where it takes none, or its project's plan can't be read."""
            offered = plans.get(mark.on.repository)
            if offered is None:
                return None
            module = mark.offer.module or mark.on.viewing.module or ""
            command = offered.offered(module, mark.offer.command)
            if command is None:
                return None
            fields = parameters(command.doorway.input_schema)
            return next((each.key for each in fields if each.said), None)

        fields = {each.id: taking(each) for each in marked}
        return {
            mark.id: Riding(comment=comments[on(mark.on)], field=field)
            for mark in marked
            if (field := fields[mark.id]) is not None
        }

    async def does(self, mark: Marked, read: dict[str, Answered | Unanswered]) -> Going:
        """Say what `mark` does at the next send, or why it can't: what it's on can't be read, or changed since it was marked; its view read once for every part on it (`read`)."""
        block = await self.block(mark.on, read)
        says = mark.offer.says
        if isinstance(block, str):
            return Going(part=mark.id, to=says, stays=block)
        if mark.on.version is not None and block.version != mark.on.version:
            stays = "what it's on changed since it was marked"
            return Going(part=mark.id, to=says, stays=stays)
        return Going(part=mark.id, to=says)

    async def goes(
        self, comment: Comment, read: dict[str, Answered | Unanswered]
    ) -> Going:
        """Say where `comment` goes at the next send, or why it can't, each view it's read through read once for every part on it (`read`)."""
        placed = await self.placed(comment.on, read)
        if isinstance(placed, str):
            return Going(part=comment.id, to="to what can't be read", stays=placed)
        taken = self.taking(comment, placed)
        if isinstance(taken, str):
            return Going(part=comment.id, to="to no one", stays=taken)
        return Going(part=comment.id, to=taken.to)

    def taking(self, comment: Comment, placed: Placed) -> Taken | str:
        """Return what takes `comment`, and whom it reaches: its block's own comment, unless the operator chose whom it reaches; else the inbox, telling the party chosen, the one what it's on reaches, or the No agent pile where it reaches none; why nothing does, where nothing does."""
        offers = placed.block.offers
        offer = next((each for each in offers if each.verb == "tell"), None)
        if comment.to is None and offer is not None:
            reaches = placed.reaches
            to = (
                f"on {comment.on.viewing.view}"
                if reaches is None
                else f"to {named(reaches)}"
            )
            return Taken(offer=offer, to=to)
        party = comment.to or placed.reaches
        repository = comment.on.repository or self.repository
        if party is None and repository is not None:
            party = Pile(repository=repository, path=NO_AGENT).model_dump(mode="json")
        if party is None:
            return "it reaches no party, and no pile takes what reaches none"
        said = named(party)
        try:
            reached = Reached.model_validate({"party": party})
        except ValidationError:
            return f"nothing tells {said} a comment"
        offer = Offer.of(Inboxes.comment_to, reached).model_copy(
            update={"module": Inbox.name}
        )
        return Taken(offer=offer, to=f"to {said}")

    def application(self) -> FastAPI:
        """Return the server's application: the page, its assets, and the socket."""
        application = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

        @application.get("/", response_model=None)
        async def index() -> Response:
            """Serve the page, or say why there's none yet."""
            page = self.serving.page
            if page is None or not (page / "index.html").is_file():
                return HTMLResponse(self.serving.unbuilt(), status_code=503)
            return FileResponse(page / "index.html")

        @application.get("/assets/{name:path}")
        async def asset(name: str) -> FileResponse:
            """Serve one of the page's assets, none outside its directory of them."""
            page = self.serving.page
            if page is None:
                raise HTTPException(status_code=404)
            assets = (page / "assets").resolve()
            found = (assets / name).resolve()
            if not found.is_relative_to(assets) or not found.is_file():
                raise HTTPException(status_code=404)
            return FileResponse(found)

        @application.get("/{repository}/{layout}", response_model=None)
        async def laid_out(repository: str, layout: str) -> Response:
            """Serve the page at a layout's address (`/lup-next/papers`), which the page reads to draw that layout: one of a project's it serves, else none."""
            served = await self.project(repository)
            if served is None or layout not in [
                each.kind.name for each in served.looks.layouts
            ]:
                raise HTTPException(status_code=404)
            return await index()

        @application.websocket("/api/socket")
        async def socket(websocket: WebSocket) -> None:
            """Carry every view the page watches, once it's said the token."""
            await websocket.accept()
            await Session(dashboard=self, socket=Carried(websocket=websocket)).run()

        return application

    def watch(self, session: Session, watch: int, viewing: Viewing) -> None:
        """Have `session` watch `viewing` under `watch`, of the project the page reads: read once for every page watching it, the page told what it last answered at once, and it read again at once for the page joining."""
        project = session.served or self.home()
        key = read_as(project, viewing)
        reading = self.kept.readings.get(key)
        if reading is None:
            reading = Reading(viewing=viewing, served=project)
            self.kept.readings[key] = reading
            reading.task = asyncio.get_running_loop().create_task(self.read(reading))
        if reading.told is not None:
            session.deliver(reading.told.model_copy(update={"watch": watch}))
            reading.woken.set()
        reading.watches = [*reading.watches, Watching(session=session, watch=watch)]

    def unwatch(self, session: Session, watch: int) -> None:
        """Stop `session` watching what it watches under `watch`, where it does: a view no page watches is read no more."""
        for key, reading in list(self.kept.readings.items()):
            reading.watches = [
                each
                for each in reading.watches
                if each.session is not session or each.watch != watch
            ]
            if not reading.watches:
                if reading.task is not None:
                    reading.task.cancel()
                del self.kept.readings[key]

    def woken(
        self, viewing: Viewing | None = None, served: Served | None = None
    ) -> None:
        """Read again at once `viewing`, of the project `served` or the home repository's, where some page watches it; or every view watched where none is given: something the operator did may have changed it."""
        for key, reading in self.kept.readings.items():
            if viewing is None or key == read_as(served or self.home(), viewing):
                reading.woken.set()

    async def read(self, reading: Reading) -> None:
        """Read `reading`'s view, and again and again, telling every watch what it shows each time it changed.

        No module says when its view changes, so the view is read again:
        `again` after it changed, each read finding it the same waiting twice
        as long, up to `quiet`, or `refused` where it can't be answered; and at
        once where it's woken, as after the operator's send.
        """
        told: str | None = None
        wait = self.again
        while True:
            reading.woken.clear()
            answer = await self.answer(0, reading.viewing, reading.served)
            said = answer.model_dump_json()
            if said != told:
                reading.tell(answer)
                told = said
                wait = self.again
            else:
                longest = self.quiet if isinstance(answer, Answered) else self.refused
                wait = min(wait * 2, longest)
            woken = asyncio.ensure_future(reading.woken.wait())
            await asyncio.wait([woken], timeout=wait.total_seconds())
            woken.cancel()

    async def answer(
        self, watch: int, viewing: Viewing, served: Served | None = None
    ) -> Answered | Unanswered:
        """Answer `viewing`, watched under `watch`, as the operator reads it, of the project `served`, the home repository's where none is given: given that project's repository in each field it leaves to be filled where it's shown (`Viewing.filled`), as a pane's view a module declares for every project."""
        project = served or self.home()
        if viewing.module is None:
            return Unanswered(watch=watch, reason=f"`{viewing.view}` names no module")
        given = viewing.where(project.repository).given
        call = ViewCalled(module=viewing.module, view=viewing.view, given=given)
        try:
            reply = await project.answerer.answered(call)
        except RefusedError as lost:
            return Unanswered(watch=watch, reason=str(lost))
        match reply:
            case crossing.Answered(output=output):
                try:
                    blocks = Blocks.model_validate(output)
                    project.looks.checked(blocks, viewing.module)
                except (ValidationError, BlockError) as wrong:
                    return Unanswered(
                        watch=watch,
                        reason=f"`{viewing.view}` answered no blocks: {wrong}",
                    )
                return Answered(watch=watch, blocks=blocks.versioned())
            case crossing.Declined(rejection=rejection):
                return Unanswered(watch=watch, reason=rejection.reason)

    async def sent(self) -> Delivered:
        """Send the draft, one send at a time whichever pages ask: each comment and mark on its own and all at once, a comment that says nothing dropped rather than sent.

        Each part, as it's done, leaves the draft where it went and stays in it
        with why where it can't, every page told the draft then and every view
        they watch read again, so a slow part (a landing's yes, which restarts
        what runs) holds up no other; what's written or erased while it runs
        is kept as it is. A comment on what changed since it was written stays
        the first time, saying so, and goes the next. A part the operator holds
        back isn't sent, and stays as it is.
        """
        async with self.kept.sending:
            draft = self.kept.draft
            riding = await self.riding(draft)
            ridden = [each.comment.id for each in riding.values()]
            outcomes: dict[str, Outcome] = {}

            async def settled(parts: list[str], outcome: Outcome) -> None:
                """Keep `outcome` as what came of each of `parts`, and tell every page the draft it leaves."""
                done = dict.fromkeys(parts, outcome)
                outcomes.update(done)
                await self.changed(self.kept.draft.settled(draft, done))
                self.woken()

            async def commenting(
                comment: Comment, placed: Placed | str | None = None
            ) -> None:
                said = comment.words.strip()
                await settled(
                    [comment.id],
                    await self.commented(comment, placed) if said else Outcome(),
                )

            async def marking(mark: Marked) -> None:
                ridden_by = riding.get(mark.id)
                reason = await self.acted(mark, ridden_by)
                # A comment that went as a mark's words went, or stayed, with it.
                with_it = [] if ridden_by is None else [ridden_by.comment.id]
                await settled([mark.id, *with_it], Outcome(reason=reason))

            # A reply's mark runs before its reply, in one task, the reply's block
            # found first: each may take what it's on out of the view it was read
            # in, as answering or clearing a question does from what waits, which
            # the other then couldn't find.
            going = [
                each
                for each in draft.comments
                if not each.held and each.id not in ridden
            ]
            marked = [each for each in draft.marks if not each.held]
            replies = [each.id for each in going]
            before = {each.comment: each for each in marked if each.comment in replies}

            async def replying(comment: Comment) -> None:
                mark = before.get(comment.id)
                if mark is None:
                    await commenting(comment)
                    return
                placed = await self.placed(comment.on)
                await marking(mark)
                await commenting(comment, placed)

            async with asyncio.TaskGroup() as sending:
                for comment in going:
                    sending.create_task(replying(comment))
                for mark in marked:
                    if mark.comment not in replies:
                        sending.create_task(marking(mark))
            said = [
                *(
                    each.id
                    for each in draft.comments
                    if each.words.strip() and not each.held
                ),
                *(each.id for each in draft.marks if not each.held),
            ]
            return Delivered(
                went=[part for part in said if outcomes[part].reason is None],
                stayed=[part for part in said if outcomes[part].reason is not None],
                held=[each.id for each in [*draft.comments, *draft.marks] if each.held],
            )

    async def once(
        self,
        viewing: Viewing,
        served: Served | None,
        read: dict[str, Answered | Unanswered],
    ) -> Answered | Unanswered:
        """Answer `viewing` of the project `served`, the home repository's where none is given, as `answer` does, once however many parts are on it: what it answered kept in `read`, by the view and its project (`read_as`)."""
        key = read_as(served or self.home(), viewing)
        if key not in read:
            read[key] = await self.answer(0, viewing, served)
        return read[key]

    async def around(
        self,
        viewing: Viewing,
        block: str,
        served: Served | None = None,
        read: dict[str, Answered | Unanswered] | None = None,
    ) -> list[Block] | str:
        """Return the block of id `block` as `viewing`, of the project `served` or the home repository's, answers it, then each fold holding it in that answer, innermost first; why not, where it can't be read. The view is read anew, but where `read` keeps what it answered already (`once`)."""

        def path(blocks: list[Block]) -> list[Block] | None:
            """Return the block of id `block` among `blocks`, then each fold holding it there; none where they hold none."""
            for each in blocks:
                if each.id == block:
                    return [each]
                if isinstance(each, Fold) and isinstance(each.content, list):
                    found = path(each.content)
                    if found is not None:
                        return [*found, each]
            return None

        answered = await self.once(viewing, served, {} if read is None else read)
        if isinstance(answered, Unanswered):
            return f"its view can't be read: {answered.reason}"
        found = path(answered.blocks.blocks)
        return "what it's on is gone from its view" if found is None else found

    async def quoted(
        self, quote: Quote, read: dict[str, Answered | Unanswered] | None = None
    ) -> list[Block] | str:
        """Return the block `quote` is on as its view answers at the send, of its project, then each fold holding it there; why not, where it can't be read or its project isn't served. Its view is read anew, but where `read` keeps what it answered already."""
        served = await self.project(quote.repository)
        if served is None:
            return f"its project, {quote.repository}, isn't one the dashboard serves"
        return await self.around(quote.viewing, quote.block, served, read)

    async def block(
        self, quote: Quote, read: dict[str, Answered | Unanswered] | None = None
    ) -> Block | str:
        """Return the block `quote` is on, as its view answers at the send; why not, where it can't be read. Its view is read anew, but where `read` keeps what it answered already."""
        around = await self.quoted(quote, read)
        return around if isinstance(around, str) else around[0]

    async def placed(
        self, quote: Quote, read: dict[str, Answered | Unanswered] | None = None
    ) -> Placed | str:
        """Return the block `quote` is on as its view answers at the send, and whom a comment on it reaches; why not, where it can't be read. Each view it's read through is read anew, but where `read` keeps what it answered already."""
        around = await self.quoted(quote, read)
        if isinstance(around, str):
            return around
        reaches = await self.reached(quote, around, read)
        return Placed(block=around[0], reaches=reaches)

    async def reached(
        self,
        quote: Quote,
        around: list[Block],
        read: dict[str, Answered | Unanswered] | None = None,
    ) -> dict[str, JsonValue] | None:
        """Return whom a comment on the first of `around`, the block `quote` is on and the folds holding it in its view, reaches: the first of them naming a party, else the first fold the view was read under (`Quote.within`) that does, or a block holding it; none where none does. Each view it was read under is read anew, but where `read` keeps what it answered already."""
        for each in around:
            if each.reaches is not None:
                return each.reaches.model_dump(mode="json")
        served = await self.project(quote.repository)
        for under in quote.within:
            outer = (
                "its project isn't served"
                if served is None
                else await self.around(under.viewing, under.block, served, read)
            )
            found = (
                None
                if isinstance(outer, str)
                else next((each.reaches for each in outer if each.reaches), None)
            )
            if found is not None:
                return found.model_dump(mode="json")
        return None

    async def commented(
        self, comment: Comment, placed: Placed | str | None = None
    ) -> Outcome:
        """Send `comment` to what its block offers for comments, and say what came of it: why it stays, where it can't go, or was written on what changed since and hasn't been sent anyway once already; its block as `placed` found it, where it was found before a mark replying with it ran, else found as it is sent."""
        if placed is None:
            placed = await self.placed(comment.on)
        if isinstance(placed, str):
            return Outcome(reason=placed)
        quote = comment.on
        if (
            quote.version is not None
            and placed.block.version != quote.version
            and not comment.warned
        ):
            return Outcome(
                reason="what it's on changed since you wrote it: send again to send it anyway",
                outdated=True,
            )
        taken = self.taking(comment, placed)
        if isinstance(taken, str):
            return Outcome(reason=taken)
        offer = taken.offer
        commenting = Commenting(
            words=comment.words.strip(),
            lines=quote.lines,
            line=quote.line,
            start=quote.start,
            end=quote.end,
            version=quote.version,
        )
        given: dict[str, JsonValue] = {
            **commenting.model_dump(mode="json"),
            "on": offer.given,
        }
        module = offer.module or quote.viewing.module or ""
        return Outcome(
            reason=await self.ran(module, offer.command, given, quote.repository)
        )

    async def acted(self, mark: Marked, riding: Riding | None = None) -> str | None:
        """Run the command `mark` marks, with the words of the comment `riding` with it where one does; why not, where it can't run, as on a block that changed since it was marked."""
        block = await self.block(mark.on)
        if isinstance(block, str):
            return block
        if mark.on.version is not None and block.version != mark.on.version:
            return "what it's on changed since it was marked"
        offer = mark.offer
        module = offer.module or mark.on.viewing.module or ""
        given: dict[str, JsonValue] = (
            offer.given
            if riding is None
            else {**offer.given, riding.field: riding.comment.words.strip()}
        )
        return await self.ran(module, offer.command, given, mark.on.repository)

    async def ran(
        self,
        module: str,
        command: str,
        given: JsonValue,
        repository: str | None = None,
    ) -> str | None:
        """Run the command `command` of the module named `module` on `given`, as the operator, in the project of `repository`, the home repository's where it names none; why not, where it's refused, can't be reached or isn't served."""
        served = await self.project(repository)
        if served is None:
            return f"its project, {repository}, isn't one the dashboard serves"
        call = CommandCalled(module=module, command=command, given=given)
        try:
            reply = await served.answerer.answered(call)
        except RefusedError as lost:
            return str(lost)
        match reply:
            case crossing.Answered():
                return None
            case crossing.Declined(rejection=rejection):
                return rejection.reason


class Socket(ABC):
    """A page's socket, as the server reads and writes it: over the network, or in memory for the harness."""

    @abstractmethod
    async def received(self) -> str | None:
        """Return the page's next frame, as it sent it; none once it's gone."""

    @abstractmethod
    async def send(self, text: str) -> None:
        """Send the page a frame."""

    @abstractmethod
    async def close(self, code: int, reason: str) -> None:
        """Close the socket, saying why."""


class Carried(Socket, Model, arbitrary_types_allowed=True):
    """A page's socket over the network: a WebSocket of the server's."""

    websocket: WebSocket

    @override
    async def received(self) -> str | None:
        try:
            return await self.websocket.receive_text()
        except WebSocketDisconnect:
            return None

    @override
    async def send(self, text: str) -> None:
        await self.websocket.send_text(text)

    @override
    async def close(self, code: int, reason: str) -> None:
        await self.websocket.close(code=code, reason=reason)


class Session(MutableModel, arbitrary_types_allowed=True):
    """One page's socket: what it watches, answered, and again as it changes; mutable, as the page watches and stops watching views."""

    dashboard: Dashboard
    socket: Socket
    sending: asyncio.Lock = Field(default_factory=asyncio.Lock)
    watching: list[int] = []
    """The number of each view the page watches, under which it's told it."""
    answers: asyncio.Queue[Answered | Unanswered | Reviewed] = Field(
        default_factory=asyncio.Queue[Answered | Unanswered | Reviewed]
    )
    """What the views it watches answered, and each review of the draft laid
    out, to tell the page in the order they came, so an older answer never
    lands over a newer one."""
    telling: asyncio.Task[None] | None = None
    """What tells the page each of `answers`, while it's open: a send that
    fails ends the page."""
    reviewing: asyncio.Task[None] | None = None
    """What lays the review of the draft out for the page as it opens, until
    it's told it."""
    served: Served | None = None
    """The project the page reads through this socket, as its first frame
    names it; none until it has."""

    async def run(self) -> None:
        """Read the page's frames until it goes, each answered or refused alone, every view it watches read by the dashboard for every page watching it; once it's gone, stop watching them."""
        kept = self.dashboard.kept
        try:
            async with asyncio.TaskGroup() as answering:
                self.telling = answering.create_task(self.relayed())
                try:
                    await self.read(answering)
                finally:
                    for watch in self.watching:
                        self.dashboard.unwatch(self, watch)
                    self.watching = []
                    self.telling.cancel()
                    self.telling = None
                    if self.reviewing is not None:
                        self.reviewing.cancel()
        finally:
            kept.pages = [page for page in kept.pages if page is not self]

    def deliver(self, told: Answered | Unanswered | Reviewed) -> None:
        """Tell the page what a view it watches answered, or the review of the draft, after what it was told before; nothing once it's gone."""
        if self.telling is not None:
            self.answers.put_nowait(told)

    async def relayed(self) -> None:
        """Tell the page each answer of a view it watches, and each review of the draft, in the order they came, until it's gone."""
        while True:
            await self.tell(await self.answers.get())

    async def read(self, answering: asyncio.TaskGroup) -> None:
        """Read the page's frames until it goes, each watched view answered as a task of `answering`, and the draft's review, once the page opens, laid out as one: no view waits on it."""
        reading = TypeAdapter[Sent](Sent)
        opened = False
        while (text := await self.socket.received()) is not None:
            try:
                frame = reading.validate_json(text)
            except ValidationError as wrong:
                await self.tell(
                    Unanswered(
                        watch=None, reason=f"a frame the server can't read: {wrong}"
                    )
                )
                continue
            if not opened and not isinstance(frame, Hello):
                await self.tell(Unanswered(watch=None, reason="say the token first"))
                continue
            match frame:
                case Hello(token=token, repository=repository):
                    if not hmac.compare_digest(token, self.dashboard.token):
                        await self.socket.close(4401, "not the dashboard's token")
                        return
                    dashboard = self.dashboard
                    served = await dashboard.project(repository)
                    if served is None:
                        await self.socket.close(
                            4404, f"the dashboard serves no project {repository}"
                        )
                        return
                    self.served = served
                    opened = True
                    await self.tell(
                        Opened(
                            root=served.root,
                            looks=served.looks,
                            repository=served.repository,
                            elsewhere=[]
                            if repository is not None
                            else await dashboard.elsewhere(),
                        )
                    )
                    dashboard.kept.pages = [*dashboard.kept.pages, self]
                    draft = dashboard.kept.draft
                    await self.tell(Drafted(draft=draft))
                    self.reviewing = answering.create_task(
                        dashboard.lay_out(draft, [self])
                    )
                case Watch(watch=watch, viewing=viewing):
                    self.unwatched(watch)
                    self.watching = [*self.watching, watch]
                    self.dashboard.watch(self, watch, viewing)
                case Unwatch(watch=watch):
                    self.unwatched(watch)
                case Write(comment=comment):
                    kept = self.dashboard.kept
                    first = all(each.id != comment.id for each in kept.draft.comments)
                    draft = kept.draft.written(comment)
                    marked = (
                        await self.dashboard.replying(draft, comment)
                        if first
                        else draft
                    )
                    # A mark the reply made is told to the page writing it too.
                    by = self if marked is draft else None
                    await self.dashboard.changed(marked, by=by)
                case Mark(marked=marked):
                    kept = self.dashboard.kept
                    await self.dashboard.changed(kept.draft.marked(marked), by=self)
                case Erase(id=part):
                    kept = self.dashboard.kept
                    await self.dashboard.changed(kept.draft.erased(part), by=self)
                case Seen(viewing=viewing, block=block):
                    answering.create_task(self.sighted(viewing, block))
                case Send():
                    await self.tell(await self.dashboard.sent())

    async def sighted(self, viewing: Viewing, block: str) -> None:
        """Run what being seen does for the block of id `block`, as `viewing` answers it at the time, where it says anything; then read `viewing` again, what it changed shown at once. A block gone, or saying nothing, runs nothing.

        Only the view showing the block is read again at once: a page shows
        many blocks for the first time together, and every view read again for
        each was the server's work many times over. The others show what being
        seen changed in them when next read.
        """
        dashboard = self.dashboard
        around = await dashboard.around(viewing, block, self.served)
        if isinstance(around, str):
            return
        sighted = around[0].sighted
        if sighted is None:
            return
        module = sighted.module or viewing.module or ""
        repository = None if self.served is None else self.served.repository
        refused = await dashboard.ran(
            module, sighted.command, sighted.given, repository
        )
        if refused is not None:
            log.warning("what being seen does for %s refused: %s", block, refused)
            return
        dashboard.woken(viewing, self.served)

    def unwatched(self, watch: int) -> None:
        """Stop watching the view watched under `watch`, where one is."""
        if watch in self.watching:
            self.watching = [each for each in self.watching if each != watch]
            self.dashboard.unwatch(self, watch)

    async def tell(
        self, told: Opened | Answered | Unanswered | Drafted | Delivered | Reviewed
    ) -> None:
        """Send the page one frame, one at a time whichever task sends it."""
        async with self.sending:
            await self.socket.send(told.model_dump_json())


def named(party: JsonValue) -> str:
    """Say a party as the review and a comment's line say whom it reaches: what identifies it, as its fields give it, but which of the core's parties it is.

    >>> named({"party": "pile", "repository": "lup", "path": "no-agent"})
    'lup no-agent'
    """
    if not isinstance(party, dict):
        return str(party)
    return " ".join(str(value) for key, value in party.items() if key != "party")


class Quiet(uvicorn.Server):
    """uvicorn's server leaving signals to whoever serves it, as the machine stops it with the rest of its parts."""

    @override
    @contextlib.contextmanager
    def capture_signals(self) -> Generator[None]:
        yield


async def serve(
    dashboard: Dashboard, listening: socket.socket, stopping: asyncio.Event
) -> None:
    """Serve `dashboard` on `listening`, a socket bound already, until `stopping` is set."""
    server = Quiet(uvicorn.Config(dashboard.application(), log_level="warning"))
    serving = asyncio.ensure_future(server.serve([listening]))
    waiting = asyncio.ensure_future(stopping.wait())
    await asyncio.wait([serving, waiting], return_when=asyncio.FIRST_COMPLETED)
    server.should_exit = True
    waiting.cancel()
    await serving
