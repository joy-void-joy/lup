"""lup's own declaration: the modules lup is made of, declared as any project's are, the machine's parts among them, since lup's repository is the home one, and its own guidance, about working on lup.

The gate checks the promises of every module it resolves to (`lup_declaration`
in `pyproject.toml`'s pytest settings).
"""

# lup: defer(issue=13, why="named apart from `lup_project.py`, which the second lup, judging this repository's sessions until this lup runs its own, reads as its own declaration and would refuse")

import asyncio
from pathlib import Path
from typing import ClassVar

import lup
from lup import (
    Agent,
    Gate,
    Module,
    Modules,
    Package,
    Packages,
    Part,
    Parts,
    Project,
    Side,
    Step,
    Steps,
)
from lup.code_rules import CodeRules
from lup.core.testing import Testing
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
        Package(
            name="chromium",
            why="shows the built page headless, through the page's `playwright-core`, "
            "so a session changing how it looks sees it as the operator will",
        ),
    )
    """What a room needs to run the page's step, and to see the page."""


class Briefing(Part):
    """What a session working on lup's own code is told of how lup is worked on."""

    @lup.guidance
    async def working_on_lup(self) -> str:
        """Say what lup is meant to be, how work lands here, and how lup's code, tests and docs are written."""
        return working_on_lup()


def working_on_lup() -> str:
    """Return this repository's own guidance, which `AGENTS.md` says too until the switch (#13): its text, but for the lines `AGENTS.md` says for a session the second lup starts (`InStep.adapted`)."""
    return """# Working on lup

lup is the environment sessions on Claude Code and Codex work in: the workflows, skills, defaults and patterns that make the work go well, for the agents doing it and for the operator working with them, as modules every project can use. `DESIGN.md` says what it's meant to be. Read it before anything else, and judge your piece against it rather than against a checklist: it's short, and edits to it wait for the operator, so it says what they mean lup to be.

To change what sessions are told, propose an edit to the file it belongs in, with its reason. Before adding a line, check that every session needs it, not only your task, and that lup doesn't already say it at the moment it's due: lines added mid-task for one task are what make guidance hard to read. Edits to this file and to `DESIGN.md` wait for the operator, so they see how the guidance changes.

## Where this repository stands

This is the third lup, and it starts from `DESIGN.md`. Milestone 1's tracking issue (#1) lists the pieces in order, and each piece's issue says what it is, what carries over and when it's done.

You run on this lup: its rooms, its tools and its guidance are this repository's. Where the second lup's docs speak of lup's own repository (its docs, its commands, `lup-dev`), they mean the second lup's, not this one.

**Everything written here was written by agents,** in this repository and its issues, `DESIGN.md` included: each line came from a conversation with the operator, and the operator approving an edit doesn't make it their ruling for the work in front of you. Their reasons are in their own words: the transcripts keep what they typed and what each answered, with what they said through lup (`lup transcripts search`, `show`). Where a line bears on your work's shape, read what they said about it, and where it's still a choice, ask them.

## The earlier lups

- **The second lup** (`joy-void-joy/lup-legacy-2`; where the operator relates it, a room mounts it read-only beside this one) has working code for most pieces. For a piece, read its doc there first (`docs/`, a screen or two each), then its code and its tests, which show how it behaves. Carry over what fits this repository's shape (a module in its own directory, nothing outside the contract, a page that knows no module), and rewrite what doesn't. Its files of thousands of lines are the shape to leave behind, not to copy.
- **Its docs, issues and design texts were written by sessions.** They say what was built and how it was reasoned, not what the operator decided, its roadmap and its design issues included. Where one bears on the shape of your piece, put it to the operator rather than taking it as settled.
- **Its `docs/field-notes.md`** is what was measured of each runtime and of git, with each version. Where your piece relies on a note, say its fact above the code relying on it, citing the note, as `docs/` below says.
- **The first lup** (`joy-void-joy/lup-legacy`) is evidence only: how something behaved, what a measurement found.

## Landing work

1. **One concern per branch,** from `dev`, landed with `land` by whoever wrote it, never by the session that handed them the work: what waits on the operator at landing, and each comment on it, reaches the one who wrote the code. A simple doc change skips the branch: commit it on `dev` and call `land` without one.
2. **A merge never drops code silently.** Where a conflict is resolved, keep both sides rather than lose one, and don't let a rename on one side swallow an addition on the other. Before finishing, compare the result against both parents: each function, parameter or command removed should be removed on purpose, not as a side effect of picking a side.
3. **Commit messages** are `type(scope): what changed and why`. A merge commit's message says what changed and why the code works that way, every new file and public-API change, how it was tested, and what got in the way, if anything.
4. **A release is a pull request from `dev` to `main`,** which the operator reviews and merges. Its description says what changed since the last release. Never merge into `main` or push to it yourself.

**Issues stay few and current.** Before filing, search, and add to the issue that's there rather than file one beside it. The tracking issue orders the work: filing or closing an issue it lists means editing its list. An issue is written for someone reading it outside lup, saying what and why; a session's raw detail stays in the session.

## lup's code

Beside the code rules every project gets:
- **Modules from the first commit.** Every piece is a module in its own directory, the core's included, and nothing sits outside the contract. A module whose doc no longer fits a screen or two is two modules.
- **The page knows no module.** A view a module can't say in blocks is a reason to grow the blocks, for every module, never to draw that view in the page.
- **Say it once, where it's looked up.** A message lup sends at an event (a hook's reason, a finding, a refusal) says only what its reader needs next; what they'd need again goes where it can be looked up, a command or a doc. A line repeated at every event stops being read.
- **A library side never imports an environment side,** held apart by import contracts.
- **Nothing above the runtimes' adapter names a runtime.** Codex rotted in the first lup because features were built per runtime above the adapter.

## Tests

A test is a promise, a method behind `@lup.invariant` or `@lup.scenario` (`lup docs testing`):
- **Start from the invariants:** what always holds of a module, or never happens, said over the state its part keeps (`State`) or what a call runs (`step.ran`), which every run of every promise then checks. A scenario is for what only a story shows: that something can happen at all, or where several steps end up.
- **A piece's proposal names its invariants,** so the operator reads its rules before its code.
- **It checks what someone relies on,** said in its docstring, through the module's doors, never its internal types, so a change inside the module leaves its promises alone.
- **Properties, not the whole output:** one field, membership, what holds of all, with ids read from what the promise made. A refusal's or a message's words aren't asserted: check its `about`, or the structured result behind it.
- **No real time:** the harness's clock moves only to the next timer, so wait on the event, never on a sleep.

## docs/

A package's doc is its page, `lup docs <package>`, read from its code each time: the package's `__init__.py` docstring, then everything it offers, each by its docstring's first line. A README beside the code grew a sentence with each fix and rarely lost one, so:
- **The package's docstring** says what someone needs before opening the code: what the package is for, how to use it, with an example the gate runs where one helps, and the decisions across it, each with its reason. How each case is handled goes in the docstring of the code handling it, rewritten as that code changes rather than added to.
- **A first line says the thing on its own,** since the page lists it by that line.
- **A fact about another program** the code relies on, as what a runtime's hook does or what git reads, is a comment above the code relying on it, with the version and the date it was seen on; how it was learned goes in the commit's message.
- **A guide** (Markdown in a package's `guides/`) is for a way through several modules, written for whoever uses lup, in a session spawned for it. Outside one, leave guides as they are, but for an example of one the gate fails on.
- **Future work goes in issues.** No history: what was tried, when, and who decided stays out.

A README still beside a module is being moved into its docstrings: leave it as it is, and say what your change makes different in the docstring of what it changes."""


class InStep(Part):
    """What a session on this repository can count on of its own guidance: that it's told it, and, until `AGENTS.md` goes, that the two say the same."""

    # lup: defer(issue=13, why="`AGENTS.md` is read by the second lup's sessions through `CLAUDE.md` until the switch, when it goes, and this list and the promise keeping the two in step with it")
    adapted: ClassVar[list[str]] = [
        "Sessions on two lups read this file until the switch (#13), and a session tells which it runs on by its room: one with `lup-dev` runs on the second lup, one without runs on this one. On this one, the room, the tools, the `lup` command and the guidance a session is given are this repository's own. On the second lup they're all the second lup's, and where its guidance speaks of lup's own repository (its docs, its commands, `lup-dev`), it means the second lup's, not this one.",
        "**Everything written here was written by agents,** in this repository and its issues, `DESIGN.md` included: each line came from a conversation with the operator, and the operator approving an edit doesn't make it their ruling for the work in front of you. Their reasons are in their own words: the transcripts keep what they typed and what each answered (`lup transcripts search` and `show`, `lup-dev transcripts` on the second lup), and `inbox`, given a session's `conversation` with `whole`, reads what they answered through lup. Where a line bears on your work's shape, read what they said about it, and where it's still a choice, ask them.",
    ]
    """The lines of `AGENTS.md` this repository's own section says otherwise,
    as each stands there: a session the second lup starts reads `lup-dev` and
    the second lup's rooms where one this lup starts reads its own."""

    @lup.scenario
    async def a_session_on_lups_code_is_told_how_lup_is_worked_on(
        self, by: Testing
    ) -> None:
        """A session in this repository's `dev` room is told its own guidance, after every section of lup's modules, so where the two differ, it holds."""
        started = await by.started(by.project())
        told = await started.guidance(by.any(Agent), "dev")
        assert told.sections[-1].module == WorkingOnLup.name

    @lup.scenario
    async def its_guidance_says_what_agents_md_says(self, by: Testing) -> None:
        """Until `AGENTS.md` goes, this repository's own section says what it says, line for line, but for the lines adapted for a session this lup starts, each of which `AGENTS.md` still holds: an edit to either fails the gate until the other says it too."""
        agents = await asyncio.to_thread(
            Path(__file__).with_name("AGENTS.md").read_text
        )
        started = await by.started(by.project())
        told = await started.guidance(by.any(Agent), "dev")
        [section] = [each for each in told.sections if each.module == WorkingOnLup.name]
        theirs, ours = agents.strip().splitlines(), section.text.splitlines()
        assert len(theirs) == len(ours)
        assert all(line in theirs for line in self.adapted)
        assert all(
            one == other or one in self.adapted
            for one, other in zip(theirs, ours, strict=True)
        )


class WorkingOnLup(Module):
    """How lup is worked on, told to sessions on its code.

    This repository's own guidance, about working on lup, told to every session
    working on its code, after lup's own modules' sections.
    """

    name = "working-on-lup"
    side: ClassVar[Side] = "dev"
    """What a session working on lup's code is told."""
    parts: Parts = Parts.of(Briefing, InStep)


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
    .add(Hosting(), Notices(), Page(), CodeRules(), WorkingOnLup())
)
