"""`Hosting`: the module of the parts that run on the operator's machine, which the home repository's declaration selects.

The machine's parts are one for the whole machine, serving every project, so
they're the home repository's to run: lup's own, unless the operator chose
another. A project's declaration doesn't select them; the home repository's adds
this module.
"""

from datetime import timedelta
from pathlib import Path
from typing import ClassVar

from lup.core.declaration.module import Module, Side
from lup.core.doors.parts import Parts
from lup.core.shell.kinds import (
    FoldKind,
    Folds,
    Offering,
    Offerings,
    Tone,
    Tones,
    Verb,
    Verbs,
)
from lup.core.store.records import Recorded
from lup.machine.approvals import Approvals
from lup.machine.carrying import Carrying, EventUnheard
from lup.machine.containers import Containers
from lup.machine.logins import Logins
from lup.machine.projects import Projects
from lup.machine.promises import (
    AimingPromises,
    ApprovalsPromises,
    BuildingPromises,
    ClearingPromises,
    HerePromises,
    HostingPromises,
    LendingPromises,
    MachinewidePromises,
    ProjectsPromises,
    TreesPromises,
    WithoutPromises,
)
from lup.machine.reviews import ApprovalWaits, Reviews
from lup.machine.rooms.part import Rooms
from lup.machine.secrets import Secrets
from lup.machine.sessions.part import SessionFailed, Sessions
from lup.machine.sessions.promises import (
    HolderPromises,
    RoomedSessionsPromises,
    SessionsPromises,
)
from lup.machine.trees import Trees


class Hosting(Module):
    """What runs on your machine, and what you approved to run.

    Starting every container lup runs, carrying calls, keeping approvals and
    secrets, brokering credentials, and holding every session lup starts in a
    room of its own (`sessions/`, `rooms/` here). Typed `lup machine …`, its
    data kept under `machine.<Part>`, its directory `lup/machine/`: the class
    alone is named apart, since `Machine` is the party a call the machine makes
    itself is by (`lup.Machine`), which its parts' methods name.
    """

    name = "machine"
    side: ClassVar[Side] = "both"
    """The machine starts and holds every session, on either side."""
    parts: Parts = Parts.of(
        Containers,
        Secrets,
        Logins,
        Trees,
        Approvals,
        Reviews,
        Carrying,
        Projects,
        Sessions,
        Rooms,
        HostingPromises,
        TreesPromises,
        ApprovalsPromises,
        ProjectsPromises,
        LendingPromises,
        ClearingPromises,
        WithoutPromises,
        HerePromises,
        BuildingPromises,
        MachinewidePromises,
        AimingPromises,
        SessionsPromises,
        RoomedSessionsPromises,
        HolderPromises,
    )
    tones: Tones = Tones.of(
        Tone(name="up", colour="ok"),
        Tone(name="down", colour="err"),
        Tone(name="waiting", colour="warn"),
    )
    """How `status` says a container stands: running, ended or failed, or a
    part waiting on what it needs."""
    folds: Folds = Folds.of(
        FoldKind(
            name="project",
            letter="p",
            called="project",
            starts_open=True,
            colour="cyan",
        ),
        FoldKind(
            name="approval",
            letter="y",
            called="approval",
            colour="orange",
            outlined=True,
        ),
    )
    """A project `status` shows, its containers under it, or the machine's own
    parts; and a commit waiting on your approval, its review under it."""
    kinds: Recorded = Recorded.of(ApprovalWaits, SessionFailed, EventUnheard)
    """A commit waiting on your approval in its project's inbox, lup's own
    item (`Reviews.ask`); what lup couldn't do for a session, as starting
    it again for a reply, in its agent's name (`Sessions.failed`); and an
    event a project's code fired that lup refused, as a part hearing it didn't
    hear it, lup's own news (`Carrying.tell`)."""
    verbs: Verbs = Verbs.of(
        Verb(name="spawn", says="Start a session in this project."),
        Verb(name="interrupt", says="Interrupt its turn under way."),
    )
    """Its own verbs: `spawn`, which starts a session where it's typed (`lup
    spawn tab-fix --prompt "fix the tabs"`, `Sessions.spawn`), and
    `interrupt`, which an agent's block offers beside `stop`."""
    offers: Offerings = Offerings.of(
        Offering.of(Sessions.stop), Offering.of(Sessions.interrupt)
    )
    """What it offers on an agent's block, the inbox's: stopping their session,
    and interrupting its turn; `lup stop @agent`, `lup interrupt @agent`."""
    session_idle: timedelta = timedelta(hours=1)
    """How long a session may stay idle before its process and room are
    stopped: about as long as the runtime's prompt cache lasts, so starting it
    again costs little."""
    most_sessions: int = 32
    """The most sessions running at once on the machine, against a loop of
    spawns rather than as a budget."""
    most_sessions_per_repository: int = 16
    """The most sessions of one repository running at once."""
    told_beside_a_hook: int = 9_000
    """The most characters of items a hook tells an agent whole: past it, each
    is named for `inbox` to read whole. Claude Code takes 10,000 characters of
    a hook's context, and Codex writes what's past about 10,000 bytes to a
    file."""
    rooms_keep: Path | None = None
    """Where rooms keep what they share across sessions, each project's
    history and each account's logins: lup's data (`~/.local/share/lup`),
    shared with the second lup, where none is set."""
    second_lup_state: Path | None = None
    """Where the second lup keeps its state, whose locks say which of its
    sessions it still runs, so one is taken over here only once it's ended
    there (`lup.machine.sessions.second_lup`): `~/.local/state/lup` where none
    is set."""
    configuration: Path | None = None
    """The operator's configuration directory, where each repository's own
    layer is read from as its project is planned (`MachineLayout.local`):
    `$XDG_CONFIG_HOME` as the machine's environment names it, else
    `~/.config`, where none is set."""
