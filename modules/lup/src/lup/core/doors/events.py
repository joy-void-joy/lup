"""lup's events, which a method behind `@lup.on` runs at: each a class, carrying its own facts.

A class's own start and stop: `Starting`, as the class is made where it runs,
and `Stopping`, before it stops there. And a session's, which every module may
hear, carrying the agent whose conversation each is of: each runtime's hooks are
read as them in the runtime's adapter (`lup.core.runtimes`), so nothing hearing
one names a runtime. The agent is the one the session's room vouches for
(`lup.Agent.of`): an event a room sends naming another is refused. Each is
named on the wire by its `kind`, which a hook's call carries it with. Holding
sessions is the machine's (`lup.machine.sessions`).
"""

from typing import Annotated, ClassVar, Literal
lazy from pathlib import Path

from pydantic import Field, JsonValue

from lup.core.types import Model
lazy from lup.core.doors.parties import Agent


class Event(Model):
    """Something lup runs a module's methods at: each event a class of its own, which a method behind `@lup.on` takes.

    Where the event says it's `answered`, a method run at it may answer words,
    told to whoever the event is about beside it, or refuse what it's about,
    raising `RefusedError` with the words they read instead.
    """

    answered: ClassVar[bool] = False
    """Whether a method run at it may answer words, or refuse it."""
    fired: ClassVar[bool] = False
    """Whether a part's own code may tell it to its project's parts
    (`lup.heeded`): a project's own event, never one only lup tells, as a
    session's is."""


class Unheard(Model):
    """A part that should have heard an event a part fired and didn't, which refuses the event: the part, why it didn't, and whether it may in a moment."""

    part: str
    """The part, by its name in the plan, `module.Part`."""
    why: str
    """Why it didn't hear it, following its name, as whoever's refused reads
    it: `isn't running: …`."""
    detail: str = ""
    """What the operator reads beside `why`, never whoever's refused: what
    failed, in its own words."""
    again: bool = False
    """Whether it may hear it in a moment, as a part whose container is
    starting will: trying again then is worth it. Otherwise what keeps it from
    hearing is the operator's to fix."""


class Heeded(Model):
    """What the methods run at an event answered: each one's words, in order, and the refusal, where one refused; and, for an event a part fired, which parts heard it and which didn't.

    An event a part fires goes through only where every part hearing it heard
    it and none refused: one that should have and didn't refuses it too
    (`unheard`), since a check that didn't run lets nothing through.
    """

    told: list[str] = []
    refused: str | None = None
    heard: list[str] | None = None
    """Each part whose methods run at it ran, by its name, `module.Part`, in
    order: to their end, or to the one refusing it. None where what answered
    doesn't say, as code that doesn't keep who heard it: whoever carried the
    event there takes its refusal alone, rather than refusing every event it
    carries until both run code that does."""
    unheard: list[Unheard] = []
    """Each part that should have heard it and didn't, which refuses it,
    `refused` saying why."""

    @classmethod
    def missing(cls, parts: list[Unheard], *, told: bool = False) -> Heeded:
        """Return an event refused for `parts`, which should have heard it and didn't: each by its name and why, then what to do, which is to try again in a moment where each may hear it then, else that it's the operator's to fix, and that lup has told them, where it has (`told`).

        >>> Heeded.missing([Unheard(part="private.Guard", why="is starting", again=True)]).refused
        'refused, as not every part checking it heard it: `private.Guard` is starting. Try again in a moment.'
        """
        said = "; ".join(f"`{each.part}` {each.why}" for each in parts)
        then = (
            "Try again in a moment."
            if all(each.again for each in parts)
            else "That's the operator's to fix, and lup has told them."
            if told
            else "That's the operator's to fix."
        )
        refused = f"refused, as not every part checking it heard it: {said}. {then}"
        return cls(refused=refused, heard=[], unheard=parts)

    def then(self, later: Heeded) -> Heeded:
        """Return what these methods answered, then `later`'s, told after them: the words, the parts that heard it and those that didn't, in order, and the first refusal; which parts heard it isn't said where either doesn't say it."""
        return Heeded(
            told=[*self.told, *later.told],
            refused=self.refused if self.refused is not None else later.refused,
            heard=(
                None
                if self.heard is None or later.heard is None
                else [*self.heard, *later.heard]
            ),
            unheard=[*self.unheard, *later.unheard],
        )


class Starting(Event):
    """A part made where it runs, as its container starts: what it keeps running, a bot's connection say, it starts here.

    A method run at it may go on as long as the class runs: lup stops it,
    cancelling it, once every method run at `Stopping` has ended.
    """


class Stopping(Event):
    """A part about to stop where it runs, as its container stops or its code is replaced: what it started, it ends here.

    Each method run at it ends before lup cancels what the class started at
    `Starting`.
    """


type Begun = Literal["start", "resume", "fork", "clear", "compact"]
"""How a session's conversation began, as its runtime says it: started afresh,
resumed, forked from another's, cleared, or begun again on a summary of itself."""


class SessionEvent(Event):
    """Something that happened in a session: the agent whose conversation it's of, and its own facts."""

    agent: Agent


class SessionStarted(SessionEvent):
    """A session's conversation began: started, resumed, forked, cleared or compacted."""

    answered: ClassVar[bool] = True
    kind: Literal["session-started"] = "session-started"
    begun: Begun
    runtime: str
    """The runtime it runs on, by lup's name for it (`lup.core.runtimes`)."""
    known_as: str
    """The runtime's own id for the session, which its record is filed under."""
    worktree: Path
    """The worktree it runs in, as its room mounts it."""


class TurnStarted(SessionEvent):
    """A conversation's turn started on a prompt, or a prompt reached a turn under way."""

    answered: ClassVar[bool] = True
    kind: Literal["turn-started"] = "turn-started"
    prompt: str


class CallStarting(SessionEvent):
    """A tool call is about to run: a method hearing it may refuse it, raising `RefusedError` with the words the agent reads as its answer."""

    answered: ClassVar[bool] = True
    kind: Literal["call-starting"] = "call-starting"
    call: str
    """The runtime's id for the call, the same at its start and its end."""
    tool: str
    """The tool called, by the runtime's name for it."""
    given: JsonValue = None
    """What the tool was given, as the runtime sends it."""
    writes: list[Path] = []
    """The files a file tool writes, read from what it was given: none for any
    other tool, a command among them, which can write anything."""


class CallFinished(SessionEvent):
    """A tool call finished: a method hearing it may answer words, told to the agent beside the call's result."""

    answered: ClassVar[bool] = True
    kind: Literal["call-finished"] = "call-finished"
    call: str
    tool: str
    writes: list[Path] = []
    failed: bool = False
    """Whether the call failed, rather than ran: where a runtime says so."""


class TurnEnded(SessionEvent):
    """A conversation ended their turn: their last words, or the error that ended it."""

    kind: Literal["turn-ended"] = "turn-ended"
    said: str = ""
    failed: bool = False
    """Whether the turn ended on an error from the model's API, `said` its text."""


class ConversationStarted(SessionEvent):
    """A subagent's conversation started in the session."""

    kind: Literal["conversation-started"] = "conversation-started"
    called: str = ""
    """The runtime's kind for the subagent, where it says one."""


class ConversationEnded(SessionEvent):
    """A subagent's conversation ended their turn, with their last words; the session's own goes on."""

    kind: Literal["conversation-ended"] = "conversation-ended"
    said: str = ""


class SessionEnded(SessionEvent):
    """A session's runtime ended: its process gone, its room stopping."""

    kind: Literal["session-ended"] = "session-ended"


type Happened = Annotated[
    SessionStarted
    | TurnStarted
    | CallStarting
    | CallFinished
    | TurnEnded
    | ConversationStarted
    | ConversationEnded
    | SessionEnded,
    Field(discriminator="kind"),
]
"""Any of a session's events, as a hook's call carries it: the one its `kind` names."""
