"""`Keeper`: each session's writes, as its room's part snapshots them, kept in the store by the project's own part, for the calling agent's own session alone.

The store keeps what a project's own code says, never what a room's code says
(`lup.store`): the code in a session's room is the agent's own, which nobody
approved, so it mustn't write whatever it likes into the store. So the room's
part (`Recorder`) snapshots the worktree, which only the room sees, and hands
each version to this part, the project's own (`project=True`), run in the
project's container from the commit the operator approved, which keeps it in
the store as the project's code.

Its doors are a room's alone (`by: Agent`), and whose session a version is of
is the caller's, as lup vouches for it from the socket the call came in on,
never what the call says: a room keeps versions of its own session's writes
alone, each the worktree as the session found it or the call of one of that
session's conversations, and reads back the last one kept, never another
session's. What else a version says is the room's word, as the worktree it
snapshots is the room's: the tree it names in the repository's store, and the
files that changed since the version before.

Where it can't keep a version, or the room can't snapshot its worktree, the
operator is told, never the agent, whose failure it isn't: once for each
session while this part runs, in an item in the session's agent's name
(`WritesUnkept`), news beside their work rather than a question, since there's
nothing for the operator to answer. Where this part can't be reached at all,
nobody is told, and the room's part still says nothing to its agent.
"""

import lup
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Agent
from lup.core.doors.parts import Part
from lup.core.store import door as store
from lup.core.types import Model
from lup.inbox.part import Inboxes
from lup.inbox.said import Nothing, Posting
from lup.review import LastWrites, Snapshot, Unkept, WritesIn
from lup.review.following import theirs
from lup.review.records import Writes, WritesUnkept


class Place(Model):
    """A session's worktree, by lup's id for the session and the worktree's root: what one node of `Writes` is the versions of."""

    session: str
    worktree: str


class Keeper(Part, project=True, calls=[Inboxes]):
    """Each session's writes, as its room's part snapshots them, kept in the store as the project's code, for the calling agent's own session alone."""

    kept: dict[Place, Writes] = {}
    """The last version kept of each session's writes in each worktree, read
    from the store the first time it's asked for: no other part keeps one."""
    told: list[str] = []
    """Each session the operator was told lup couldn't keep the writes of, by
    lup's id for it, so each is told once while this part runs."""
    repository: str | None = None
    """The project's repository, as lup names it, once read
    (`named_repository`)."""

    @lup.service
    async def last_writes(self, where: WritesIn, by: Agent) -> LastWrites:
        """Return the last version kept of the calling session's writes in the worktree `where` names; none where none is."""
        place = Place(session=by.session, worktree=where.worktree)
        return LastWrites(version=await self.last(place))

    @lup.service
    async def keep_writes(self, snapshot: Snapshot, by: Agent) -> Writes:
        """Keep `snapshot` as the next version of the calling session's writes in its worktree, and return it as kept: the last version itself where the worktree's files are as that one left them.

        Raise `RefusedError` where it's said to be the call of a conversation
        of another session than the caller's, and where the store can't keep
        it, the operator told of that (`tell`).
        """
        version = Writes(
            session=by.session,
            agent=None if snapshot.agent is None else snapshot.agent.id,
            worktree=snapshot.worktree,
            branch=snapshot.branch,
            head=snapshot.head,
            tree=snapshot.tree,
            call=snapshot.call,
            tool=snapshot.tool,
            changed=snapshot.changed,
        )
        own = Agent.of(by.session)
        if snapshot.agent is not None and not (
            snapshot.agent.session == by.session and theirs(own, version)
        ):
            message = (
                f"a session's room keeps its own session's writes alone, never "
                f"those of `{snapshot.agent.id}`"
            )
            raise RefusedError(message, about=[snapshot.agent.id])
        place = Place(session=by.session, worktree=snapshot.worktree)
        try:
            last = await self.last(place)
            if last is not None and last.tree == snapshot.tree:
                return last
            kept = await store.kept(
                version.model_copy(update={"key": 0 if last is None else last.key}),
                by=snapshot.agent or by,
            )
        except RefusedError as unkept:
            await self.tell(by, str(unkept))
            raise
        self.kept = {**self.kept, place: kept}
        return kept

    @lup.service
    async def writes_unkept(self, unkept: Unkept, by: Agent) -> None:
        """Tell the operator the calling session's room couldn't snapshot what a call changed, and why: once for the session (`tell`)."""
        await self.tell(by, unkept.why)

    async def last(self, place: Place) -> Writes | None:
        """Return the last version kept of the writes `place` names: as this part kept it, else as the store holds it; none where it holds none."""
        known = self.kept.get(place)
        if known is not None:
            return known
        found = next(
            (
                each
                for each in await store.nodes(Writes)
                if each.session == place.session and each.worktree == place.worktree
            ),
            None,
        )
        if found is not None:
            self.kept = {**self.kept, place: found}
        return found

    async def tell(self, by: Agent, why: str) -> None:
        """Tell the operator lup couldn't keep what `by`'s session's calls changed, and `why`, in an item in the session's agent's name: once for the session while this part runs, a later failure of it said by the first; where the inbox can't take it, nobody is told, since nothing else could be."""
        if by.session in self.told:
            return
        text = (
            "lup couldn't keep what this session's calls changed for your review, "
            f"which misses some of it: {why}"
        )
        try:
            await Inboxes.post(
                Posting.of(
                    WritesUnkept,
                    by=Agent.of(by.session),
                    repository=await self.named_repository(),
                    text=text,
                )
            )
        except RefusedError:
            return
        self.told = [*self.told, by.session]

    async def named_repository(self) -> str:
        """Return the project's repository, as lup names it from the socket this part calls on, since nothing tells a project's code its own name: read once, the first time something's to be told, as the store stamped a version of any session's writes, else, where none was ever kept, as the project's inbox says it, which reads it whole."""
        if self.repository is None:
            stamped = next(iter(await store.nodes(Writes)), None)
            self.repository = (
                stamped.repository
                if stamped is not None
                else (await Inboxes.standing(Nothing())).repository
            )
        return self.repository
