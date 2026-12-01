"""lup's front door: what a project's declaration and a module's code import.

`import lup` gives the bases every model starts from, the root of lup's errors,
the declaration's grammar (`Module`, `Modules`, `Project`, and the selections and
layers a module's parts are written in, and the profiles a repository's sessions
run on), and the doors a module's methods are
reached through (`lup.tool`, `lup.service`, `lup.command`, `lup.on`,
`lup.promise`), with the parties a method's `by` names, the fields the command
line fills from where it's typed (`Repository`, `Common`), lup's events,
and the parts a module is made of (`Part`, listed in its `Parts`, holding its
`Secret`s, its `Data` and what lasts while it runs, its `Runtime`, what
every module declares, `Declared`, and what the operator's machine lends it,
`GitDirectory`, `SshAgent` and `GitHubLogin`); the shell's
view door (`lup.view`), the blocks a
view answers, and the kinds a module declares for them (`Tones`, `Folds`,
`Marks`, and `Verbs`, what its commands are offered under); and the records a module keeps in the store (`Node`, `Edge`, listed
in its `Recorded`); the guidance door (`lup.guidance`), a module's section of
what a session is told at its start; and the steps a module declares the gate
runs (`Step`, listed in its `Steps`), with the gate itself, `Gate`, and landing
a branch, `Landing`; and the templates `lup new` and `lup init` offer
(`Template`, listed in the core's `Templates`). The core's environment side
(`lup.environment`) isn't among it, and nothing here imports it.

Running a program is `lup.programs` (`lup.programs.run`), kept under its own
name: alone, its names would read as lup's own (`lup.run`).

`Core`, `Gate`, `Landing` and `lup.programs` are imported when first used:
each module lists its promises, which import `lup` itself.
"""

from lup.command_line.asking import Ask, Hidden
from lup.command_line.filled import Common, Declaration, Repository, Words
from lup.declaration.errors import ProjectError
from lup.declaration.grammar import Layer, Named, Selection
from lup.declaration.module import Module, Modules
from lup.declaration.profiles import (
    Chosen,
    Lend,
    Lending,
    Profile,
    Profiles,
    RuntimeDefaults,
    chosen,
)
from lup.declaration.project import Project
from lup.doors.command import command
from lup.doors.done import Done
from lup.doors.door import DoorError, RefusedError
from lup.doors.events import Event, Starting, Stopping
from lup.doors.on import on
from lup.doors.parties import Agent, Codebase, Machine, Operator, Party
from lup.doors.parts import (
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
from lup.doors.service import UncarriedError, heeded, service, within
from lup.doors.tool import tool
from lup.errors import LupError
from lup.gate.steps import Step, Steps
from lup.setup.templates import Template, Templates
from lup.shell.blocks import (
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
    Span,
    Ticking,
    Viewing,
)
from lup.shell.draft import Commented, Commenting
from lup.shell.kinds import (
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
from lup.shell.view import view
from lup.store.records import Edge, Node, Recorded
from lup.testing.promise import promise
from lup.told.door import guidance
from lup.told.guidance import GuidanceError
from lup.types import JsonObject, Model, MutableModel, Settings
lazy from lup import programs
lazy from lup.core import Core
lazy from lup.gate.module import Gate
lazy from lup.landing.module import Landing
lazy from lup.transcripts.module import Transcripts

__all__ = [
    "Agent",
    "Anchor",
    "Ask",
    "BlockError",
    "Blocks",
    "Chosen",
    "Code",
    "Codebase",
    "Commented",
    "Commenting",
    "Common",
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
    "Gate",
    "Gauge",
    "GitDirectory",
    "GitHubLogin",
    "GuidanceError",
    "Hidden",
    "JsonObject",
    "Landing",
    "Layer",
    "Lend",
    "Lending",
    "Line",
    "LupError",
    "Machine",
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
    "Part",
    "Parts",
    "Party",
    "Profile",
    "Profiles",
    "Program",
    "Project",
    "ProjectError",
    "Recorded",
    "RefusedError",
    "Repository",
    "Runtime",
    "RuntimeDefaults",
    "Secret",
    "Selection",
    "Settings",
    "Span",
    "SshAgent",
    "Starting",
    "State",
    "Step",
    "Steps",
    "Stopping",
    "Template",
    "Templates",
    "Ticking",
    "Tone",
    "Tones",
    "Transcripts",
    "UncarriedError",
    "UnrunError",
    "Verb",
    "Verbs",
    "Viewing",
    "Words",
    "chosen",
    "command",
    "guidance",
    "heeded",
    "on",
    "programs",
    "promise",
    "service",
    "tool",
    "view",
    "within",
]
