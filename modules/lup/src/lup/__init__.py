"""lup's front door: what a project's declaration and a module's code import.

`import lup` gives the bases every model starts from, the root of lup's errors,
the declaration's grammar (`Module`, `Modules`, `Project`, and the selections and
layers a module's parts are written in, the side a module serves and the rooms
holding each side's modules, `Side`, `Room`, `Rooms` and `Selected`, and the
profiles a repository's sessions run on), and the doors a module's methods are
reached through (`lup.tool`, `lup.service`, `lup.command`, `lup.on`,
`lup.invariant`, `lup.scenario`), with the parties a method's `by` names, what a method says as
it works (`lup.saying`), the fields the command line fills from where it's
typed (`Repository`, `Common`) or asks at a terminal (`Ask`, `Hidden`), lup's
events (a
part's own start and stop, and a session's: `CallFinished` and the rest),
what a module declares for its sessions' rooms (`Packages`, `Caches`,
`SecretFiles`), what each path of a project is (`PathRoles`, each a `PathRole`
naming a `Role`), and
the parts a module is made of (`Part`, listed in its `Parts`, holding its
`Secret`s, its `Data` and what lasts while it runs, its `Runtime`, what
every module declares, `Declared`, and what the operator's machine lends it,
`GitDirectory`, `SshAgent` and `GitHubLogin`); the shell's
view door (`lup.view`), the blocks a
view answers, and the kinds a module declares for them (`Tones`, `Folds`,
`Marks`, and `Verbs`, what its commands are offered under), and the layouts
of the dashboard's page it declares (`Layouts` of `Layout`s, columns of panes,
each `Viewed`, `Following` another or `Outlining` one) and the panes it places
in another module's (`Placings` of `Placing`s); and the records a module keeps in the store (`Node`, `Edge`, listed
in its `Recorded`); the guidance door (`lup.guidance`), a module's section of
what a session is told at its start; and the steps a module declares the gate
runs (`Step`, listed in its `Steps`), with the gate itself, `Gate`, landing
a branch, `Landing`, and the review of agents' writes, `Review`; and the templates `lup new` and `lup init` offer
(`Template`, listed in the core's `Templates`). The core's environment side
(`lup.core.environment`) isn't among it, and nothing here imports it.

What it gives is the core's, from its directory (`lup/core/`), and the gate's
and landing's, each from its own: every module of lup's is a directory named
after it, here (`modules/lup/README.md`, *Layout*).

Running a program is `lup.programs` (`lup.programs.run`), the core's
(`lup.core.programs`), kept under its own name: alone, its names would read as
lup's own (`lup.run`). So is keeping records in the store and reading them,
`lup.store` (`lup.store.kept`, `lup.store.nodes`), the core's
(`lup.core.store`).

`Core`, `Gate`, `Landing`, `lup.programs` and `lup.store` are imported when first used:
each module lists its promises, which import `lup` itself.
"""

from lup.core.command_line.asking import Ask, Hidden
from lup.core.command_line.filled import Common, Declaration, Repository, Words
from lup.core.declaration.errors import ProjectError
from lup.core.declaration.grammar import Layer, Named, Selection
from lup.core.declaration.module import Module, Modules, Side
from lup.core.declaration.profiles import (
    Chosen,
    Lend,
    Lending,
    Profile,
    Profiles,
    RuntimeDefaults,
    chosen,
)
from lup.core.declaration.project import Project
from lup.core.declaration.rooms import Room, Rooms, Selected
from lup.core.doors.command import command
from lup.core.doors.done import Done
from lup.core.doors.door import DoorError, RefusedError
from lup.core.doors.events import (
    CallFinished,
    CallStarting,
    ConversationEnded,
    ConversationStarted,
    Event,
    SessionEnded,
    SessionEvent,
    SessionStarted,
    Starting,
    Stopping,
    TurnEnded,
    TurnStarted,
)
from lup.core.doors.on import on
from lup.core.doors.parties import (
    Agent,
    Codebase,
    Machine,
    Machinewide,
    Operator,
    Party,
)
from lup.core.doors.parts import (
    Data,
    Declared,
    Finished,
    GitDirectory,
    GitHubLogin,
    Part,
    Parts,
    Program,
    Runtime,
    Secret,
    SshAgent,
    State,
    UnrunError,
)
from lup.core.doors.saying import saying
from lup.core.doors.service import UncarriedError, heeded, service, within
from lup.core.doors.tool import tool
from lup.core.errors import LupError
from lup.core.roles import PathRole, PathRoles, Role
from lup.core.running.caches import Cache, Caches
from lup.core.running.packages import Package, Packages
from lup.core.running.secret_files import SecretFile, SecretFiles
from lup.core.setup.templates import Template, Templates
from lup.core.shell.blocks import (
    Anchor,
    BlockError,
    Blocks,
    Code,
    Diff,
    FileBytes,
    FileText,
    Fold,
    Gauge,
    Line,
    Mark,
    Markdown,
    Offer,
    Referred,
    Span,
    Viewing,
    When,
    counted,
)
from lup.core.shell.draft import Commented, Commenting
from lup.core.shell.kinds import (
    FoldKind,
    Folds,
    MarkKind,
    Marks,
    Offering,
    Offerings,
    Tone,
    Tones,
    Verb,
    Verbs,
)
from lup.core.shell.layouts import (
    Column,
    Following,
    Layout,
    Layouts,
    Outlining,
    Placing,
    Placings,
    Viewed,
)
from lup.core.shell.view import view
from lup.core.store.records import Edge, Node, Recorded
from lup.core.testing.promise import invariant, scenario
from lup.core.told.door import guidance
from lup.core.told.guidance import GuidanceError
from lup.core.types import JsonObject, Model, MutableModel, Settings
from lup.gate.steps import Step, Steps
lazy from lup.core import programs, store
lazy from lup.core.module import Core
lazy from lup.gate.module import Gate
lazy from lup.inbox.module import Inbox
lazy from lup.landing.module import Landing
lazy from lup.review.module import Review
lazy from lup.transcripts.module import Transcripts

__all__ = [
    "Agent",
    "Anchor",
    "Ask",
    "BlockError",
    "Blocks",
    "Cache",
    "Caches",
    "CallFinished",
    "CallStarting",
    "Chosen",
    "Code",
    "Codebase",
    "Column",
    "Commented",
    "Commenting",
    "Common",
    "ConversationEnded",
    "ConversationStarted",
    "Core",
    "Data",
    "Declaration",
    "Declared",
    "Diff",
    "Done",
    "DoorError",
    "Edge",
    "Event",
    "FileBytes",
    "FileText",
    "Finished",
    "Fold",
    "FoldKind",
    "Folds",
    "Following",
    "Gate",
    "Gauge",
    "GitDirectory",
    "GitHubLogin",
    "GuidanceError",
    "Hidden",
    "Inbox",
    "JsonObject",
    "Landing",
    "Layer",
    "Layout",
    "Layouts",
    "Lend",
    "Lending",
    "Line",
    "LupError",
    "Machine",
    "Machinewide",
    "Mark",
    "MarkKind",
    "Markdown",
    "Marks",
    "Model",
    "Module",
    "Modules",
    "MutableModel",
    "Named",
    "Node",
    "Offer",
    "Offering",
    "Offerings",
    "Operator",
    "Outlining",
    "Package",
    "Packages",
    "Part",
    "Parts",
    "Party",
    "PathRole",
    "PathRoles",
    "Placing",
    "Placings",
    "Profile",
    "Profiles",
    "Program",
    "Project",
    "ProjectError",
    "Recorded",
    "Referred",
    "RefusedError",
    "Repository",
    "Review",
    "Role",
    "Room",
    "Rooms",
    "Runtime",
    "RuntimeDefaults",
    "Secret",
    "SecretFile",
    "SecretFiles",
    "Selected",
    "Selection",
    "SessionEnded",
    "SessionEvent",
    "SessionStarted",
    "Settings",
    "Side",
    "Span",
    "SshAgent",
    "Starting",
    "State",
    "Step",
    "Steps",
    "Stopping",
    "Template",
    "Templates",
    "Tone",
    "Tones",
    "Transcripts",
    "TurnEnded",
    "TurnStarted",
    "UncarriedError",
    "UnrunError",
    "Verb",
    "Verbs",
    "Viewed",
    "Viewing",
    "When",
    "Words",
    "chosen",
    "command",
    "counted",
    "guidance",
    "heeded",
    "invariant",
    "on",
    "programs",
    "saying",
    "scenario",
    "service",
    "store",
    "tool",
    "view",
    "within",
]
