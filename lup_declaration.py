"""lup's own declaration: the modules lup is made of, declared as any project's are, the machine's parts among them, since lup's repository is the home one.

The gate checks the promises of every module it resolves to (`lup_declaration`
in `pyproject.toml`'s pytest settings).
"""

# lup: defer(issue=13, why="named apart from `lup_project.py`, which the second lup, judging this repository's sessions until this lup runs its own, reads as its own declaration and would refuse")

from typing import ClassVar

from lup import Gate, Module, Modules, Package, Packages, Project, Side, Step, Steps
from lup.code_rules import CodeRules
from lup.machine.module import Hosting
from lup.notices.module import Notices


class Page(Module):
    """The dashboard's page, built from its sources.

    The dashboard's page, built from its sources here alone: a project installs it
    built.

    Its gate step installs the page's packages from its lockfile, generates its
    types from what it reads of the core, type-checks it, checks its promises
    and builds it (`modules/lup/src/lup/core/page/package.json`, `gate`).
    """

    name = "page"
    side: ClassVar[Side] = "dev"
    """Building the dashboard's page is work on lup's code."""
    steps: Steps = Steps.of(
        Step(
            name="page",
            command=[
                "pnpm",
                "--dir",
                "modules/lup/src/lup/core/page",
                "run",
                "--silent",
                "gate",
            ],
            together=True,
        )
    )
    packages: Packages = Packages.of(
        Package(
            name="nodejs", why="runs the page's type check, its promises and its build"
        ),
        Package(
            name="pnpm",
            why="installs the page's packages from its lockfile, and runs its gate",
        ),
    )
    """What a room needs to run the page's step."""


project = Project(
    modules=Modules.default()
    .edit(
        Gate(
            steps=Steps().replace(
                "promises",
                Step(
                    name="promises",
                    command=["pytest", "-n", "12", "--dist", "worksteal"],
                    together=True,
                ),
                why=(
                    "on twelve workers, stealing work so one slow file doesn't "
                    "hold the run: fewer than every core leaves room for other "
                    "sessions' gates"
                ),
            )
        ),
        why="lup's promises are many, and run on several workers",
    )
    .add(Hosting(), Notices(), Page(), CodeRules())
)
