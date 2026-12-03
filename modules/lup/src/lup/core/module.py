"""`Core`: the module every project holds, which packages what every project has, and lists its submodules' promises."""

from pathlib import Path
from typing import ClassVar

from lup.core import roles as path_roles
from lup.core.command_line.promises import CommandLinePromises
from lup.core.declaration.module import Module, Side
from lup.core.declaration.profiles import DEFAULT, DirectoryName, Profile, Profiles
from lup.core.declaration.promises import (
    DeclarationPromises,
    ProfilesPromises,
    SidesPromises,
)
from lup.core.docs.part import Reading
from lup.core.docs.promises import DocsPromises
from lup.core.doors.parts import Parts
from lup.core.doors.promises import (
    DoorsPromises,
    EventsPromises,
    PartsPromises,
    RoomsPromises,
)
from lup.core.lifecycle.part import Lifecycle
from lup.core.lifecycle.promises import LifecyclePromises
from lup.core.programs.git.promises import GitPromises
from lup.core.programs.promises import ProgramsPromises
from lup.core.roles import PathRoles
from lup.core.roles.part import Placed
from lup.core.roles.promises import RolesPromises
from lup.core.running import secret_files
from lup.core.running.packages import Packages, standard
from lup.core.running.plan import CORE
from lup.core.running.promises import RunningPromises, WithinPromises
from lup.core.running.secret_files import SecretFiles
from lup.core.runtimes.known import known
from lup.core.runtimes.promises import RecordsPromises
from lup.core.runtimes.runtime import Runtimes
from lup.core.setup.part import Setup
from lup.core.setup.presets import DEFAULTS, LEAN, Presets
from lup.core.setup.promises import SetupPromises
from lup.core.setup.templates import EMPTY, MATHS_PAPERS, Templates
from lup.core.shell.blocks import Viewing
from lup.core.shell.kinds import (
    SHELL_FOLDS,
    SHELL_TONES,
    SHELL_VERBS,
    Folds,
    Tones,
    Verbs,
)
from lup.core.shell.layouts import LUP, Column, Layout, Layouts, Outlining, Viewed
from lup.core.shell.pages import Dashboarding, Pages
from lup.core.shell.promises import PagesPromises, ShellPromises
from lup.core.store.part import Store
from lup.core.store.promises import StorePromises
from lup.core.testing.promises import TestingPromises
from lup.core.told.bearings import Bearings
from lup.core.told.promises import GuidancePromises
from lup.inbox.module import Inbox


class Core(Module):
    """What every project has, the inbox beside it.

    What it declares, the shell's tones, fold kinds and verbs, every module's
    views and commands may name, and a layer changes as any field.
    """

    name = CORE
    side: ClassVar[Side] = "both"
    """Every session, on either side, is one of the core's."""
    parts: Parts = Parts.of(
        DeclarationPromises,
        ProfilesPromises,
        SidesPromises,
        DoorsPromises,
        PartsPromises,
        RoomsPromises,
        EventsPromises,
        RunningPromises,
        WithinPromises,
        RecordsPromises,
        TestingPromises,
        ShellPromises,
        Pages,
        PagesPromises,
        Store,
        StorePromises,
        ProgramsPromises,
        GitPromises,
        Bearings,
        GuidancePromises,
        CommandLinePromises,
        Setup,
        SetupPromises,
        Lifecycle,
        LifecyclePromises,
        Reading,
        DocsPromises,
        Placed,
        RolesPromises,
    )
    requires: ClassVar[list[type[Module]]] = [Inbox]
    tones: Tones = Tones.of(*SHELL_TONES)
    """The shell's tones: plain, muted, strong, and the operator's own words."""
    verbs: Verbs = Verbs.of(*SHELL_VERBS)
    """The shell's verbs: show, done, decline, toggle, tell and seen, which
    every module's commands may be offered under."""
    folds: Folds = Folds.of(*SHELL_FOLDS)
    """The shell's fold kinds: a party's section, a file, a body, a run of
    unchanged lines, and where a draft's parts go."""
    dashboard: Dashboarding = Dashboarding()
    """Whether the machine serves the dashboard, and on which port; read from
    the home repository's declaration with the machine's layer over it."""
    layouts: Layouts = Layouts.of(
        Layout(
            name=LUP,
            side="dev",
            columns=[
                Column(
                    characters=34,
                    panes=[Outlining(name="outline", outlines="document")],
                ),
                Column(panes=[Viewed(name="document", height=3)]),
            ],
        )
    )
    """lup's own dashboard: the document, its outline beside it, and under the
    document what modules place there (`Placing`, column 1), as landing's
    what's on trial, the document keeping three shares of its column."""
    document: Viewing | None = None
    """The view the dashboard's document is, its root: a view listing the
    parties, each a fold of the `party` kind whose content reads what's shown of
    it, of the module named; none where the home repository's declaration names
    none, and the machine's dashboard shows the inbox's parties of the home
    repository (`lup.core.environment.shell.hosted`)."""
    # lup: defer(issue=5, why="a session's room is lent what `profile` lends (`Plan.lent`), but a session's start chooses no profile or account of its own (`lup.core.declaration.profiles.chosen`), which lup's sessions bring")
    profiles: Profiles = Profiles.of(Profile(name=DEFAULT))
    """The profiles the repository's sessions may run on: lup's `default`, and
    those its layers add (`lup.core.declaration.profiles`)."""
    profile: DirectoryName = DEFAULT
    """The profile the repository's sessions run on, by its name, where a session
    is started naming none."""
    runtimes: Runtimes = Runtimes.of(*known())
    """The runtimes the repository's sessions may run on, each held by the
    machine (`lup.core.runtimes`)."""
    packages: Packages = Packages.of(*standard())
    """The standard machine every session's room holds, which a module's own
    packages add to (`lup.machine.rooms`)."""
    secret_files: SecretFiles = SecretFiles.of(*secret_files.standard())
    """The files that hold secrets by the names tools give them, which every
    session's room hides where the repository's git objects don't hold their
    content, and which a module's own add to (`lup.machine.rooms`)."""
    roles: PathRoles = PathRoles.of(*path_roles.standard())
    """What each path of a project is, by the patterns every project's paths
    start from, which a module's own roles say more than, declared after them
    (`lup.core.roles`)."""
    templates: Templates = Templates.of(EMPTY, MATHS_PAPERS)
    """The templates `lup new` and `lup init` offer, in the order offered:
    `empty`, a module of the project's own named after it, first, the one `lup
    new` starts from unless another is named (`lup.core.setup.templates`)."""
    presets: Presets = Presets.of(LEAN, DEFAULTS)
    """The sets of lup's modules `lup new` and `lup init` offer a project's
    declaration to select, in the order offered, `custom` after them:
    `default`, lup's defaults as they change, the one selected unless another
    is picked (`lup.core.setup.presets`)."""
    home: Path | None = None
    """The home repository, by its git directory (a clone's `.git`, or a bare
    repository's own), whose approved commit's machine parts run on this
    machine: lup's own, for whoever works on lup. Never a worktree, whose
    `.git` file a room writes. Set in the machine's layer; none to run the
    installed `lup`'s own parts, as whoever only builds with lup does."""
