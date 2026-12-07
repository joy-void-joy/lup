"""`private`'s promises: what the operator can count on of what never leaves under their name.

Checked through the harness, lup's parts started in one process: `Withholding`
builds its list there, no project the machine runs among it, so the operator's
home, user name and machine name are withheld, and the values a promise's
machine layer gives. A promise about the room lup gates its own merge in starts
lup alone, as `lup` runs there, reaching nothing of the machine's, so
`Withholding` isn't there at all.
"""

import tempfile
from pathlib import Path
from typing import Literal

import lup
from lup import Agent, Codebase, Machine, Model, Operator, Part
from lup.core.testing import (
    Accepted,
    Answering,
    RealGit,
    Refused,
    Repository,
    Scripted,
    Testing,
)
from lup.gate import GateLayout

DEFAULT = """
from lup import Modules, Project

project = Project(modules=Modules.default())
"""
"""A project on lup's defaults."""

KESTREL = """
from lup import Modules, Project
from lup.private.module import Private, Values

project = Project(modules=Modules().edit(Private(values=Values().add("Kestrel Labs"))))
"""
"""The operator's machine layer, withholding a value of their own."""


class Said(Model):
    """A line a check reads: holding the operator's value or not, in prose or in a file, written as is or in code."""

    word: Literal["Kestrel Labs", "kestrel labs", "Kestrel Labsworth", "nothing"]


def checking(text: str, *, prose: bool = False) -> lup.JsonObject:
    """Return a check of `text`, one line, as `Guard` asks one."""
    return {
        "texts": [
            {
                "within": "the body",
                "lines": [{"number": 1, "text": text}],
                "prose": prose,
            }
        ]
    }


class Found(Model):
    """A place a check found something, as the caller reads it."""

    within: str
    what: str
    steer: str


class Founds(Model):
    """Every place a check found something."""

    places: list[Found]


def places(answered: Accepted) -> list[Found]:
    """Return each place a check found something."""
    return Founds.model_validate_json(answered.answer()).places


class Unchecked(Model):
    """A worktree the gate's check is asked of, by a directory in it."""

    directory: Path


class Left(Model):
    """What the gate's check answers of the merge it leaves to lup's push, as the caller reads it; none where it checked the worktree."""

    merge: str | None = None


def left(answered: Accepted) -> str | None:
    """Return the merge the gate's check left to lup's push; none where it checked."""
    return Left.model_validate_json(answered.answer()).merge


def checked_out(git: RealGit, work: Path, commit: str, *, apart: bool) -> Path:
    """Check `commit` of the repository at `work` out in a worktree of its own, detached, and return it: where the gate checks a commit out apart, as lup's merge is, where `apart`, else beside `work`."""
    place = (
        GateLayout(common=work / ".git").apart(commit)
        if apart
        else work.parent / "elsewhere"
    )
    git.git("worktree", "add", "--quiet", "--detach", str(place), commit, cwd=work)
    return place


STANDING = {
    "git": RealGit(),
    "ssh": Scripted(answers=[Answering(when=["-G"], output="hostname github.com\n")]),
}
"""git run for real and ssh stood in for, which `Withholding` runs to read a
project's remotes."""


class PrivatePromises(Part):
    """What the operator can count on of what never leaves under their name."""

    @lup.scenario
    async def a_value_withheld_is_found_by_its_kind_never_said(
        self, by: Testing
    ) -> None:
        """A value of the operator's own, given in their machine's layer, is found in a text however it's cased, never inside a longer word, and named by its kind: what's said of it never holds it."""
        word = by.any(Said).word
        started = await by.started(
            Repository(declaration=DEFAULT, machine=KESTREL), programs=STANDING
        )
        checked = await started.serve(
            "checked", checking(f"made by {word} today"), Codebase(repository="harmon")
        )
        assert isinstance(checked, Accepted), checked
        found = places(checked)
        held = word in ["Kestrel Labs", "kestrel labs"]
        assert bool(found) == held
        assert all("kestrel" not in each.model_dump_json().casefold() for each in found)

    @lup.scenario
    async def an_item_number_is_found_in_prose_never_in_code(self, by: Testing) -> None:
        """An inbox item's number is found where Markdown reads prose, a commit's message or a post's part, never in code, after a backslash, nor in a file."""
        written = by.any(Cited).written
        prose = by.any(bool)
        started = await by.started(
            lup.Project(modules=lup.Modules.default()), programs=STANDING
        )
        checked = await started.serve(
            "checked", checking(written, prose=prose), Codebase(repository="harmon")
        )
        assert isinstance(checked, Accepted), checked
        assert bool(places(checked)) == (prose and written == "see @1505")

    @lup.scenario
    async def a_post_holding_a_value_withheld_isnt_posted(self, by: Testing) -> None:
        """A post holding a value withheld is refused at `Publishing`, saying where, and nothing reaches GitHub."""
        held = by.any(bool)
        git = RealGit()
        with tempfile.TemporaryDirectory(prefix="lup-private-") as directory:
            work = git.made(Path(directory) / "work")
            git.git(
                "config", "remote.origin.url", "git@github.com:a/harmon.git", cwd=work
            )
            started = await by.started(
                Repository(declaration=DEFAULT, machine=KESTREL),
                programs={
                    "git": git,
                    "ssh": Scripted(
                        answers=[Answering(when=["-G"], output="hostname github.com\n")]
                    ),
                    "gh": Scripted(
                        answers=[
                            Answering(
                                when=["issue", "create"],
                                output="https://github.com/a/harmon/issues/1\n",
                            )
                        ]
                    ),
                },
                git=work / ".git",
            )
            filed = await started.call(
                "file_issue",
                {"title": "a bug", "body": "at Kestrel Labs" if held else "at home"},
                by.any(Agent),
            )
        assert isinstance(filed, Refused) == held
        created = [
            each for each in started.ran("gh") if "issue" in each and "create" in each
        ]
        assert bool(created) != held

    @lup.scenario
    async def lups_merge_gated_beyond_the_lists_reach_is_left_to_its_push(
        self, by: Testing
    ) -> None:
        """Where nothing reaches the machine's list, as in the room lup gates its own merge in, the gate's check passes on that merge, checked out where the gate checks a commit out apart, saying it leaves it to lup's push, even holding a value withheld; on a worktree anywhere else there, it's refused, since a check that didn't run lets nothing through."""
        apart = by.any(bool)
        git = RealGit()
        with tempfile.TemporaryDirectory(prefix="lup-private-") as directory:
            work = git.made(Path(directory) / "work")
            merge = git.committed(work, {"notes.md": "at Kestrel Labs\n"}, "notes")
            place = checked_out(git, work, merge, apart=apart)
            started = await by.started(
                Repository(declaration=DEFAULT, machine=KESTREL),
                programs={"git": git},
                alone=True,
            )
            checked = await started.run(
                "private", "check", Unchecked(directory=place), Operator()
            )
        assert isinstance(checked, Accepted) == apart
        if isinstance(checked, Accepted):
            assert left(checked) == merge

    @lup.scenario
    async def a_sessions_room_checks_a_worktree_wherever_its_checked_out(
        self, by: Testing
    ) -> None:
        """Where the machine's list is reached, as from a session's room, the gate's check reads the worktree and refuses one holding a value withheld, even checked out where the gate checks lup's merge apart."""
        held = by.any(bool)
        apart = by.any(bool)
        session = by.any(str)
        git = RealGit()
        with tempfile.TemporaryDirectory(prefix="lup-private-") as directory:
            work = git.made(Path(directory) / "work")
            commit = git.committed(
                work, {"notes.md": "at Kestrel Labs\n" if held else "at home\n"}
            )
            place = checked_out(git, work, commit, apart=apart)
            started = await by.started(
                Repository(declaration=DEFAULT, machine=KESTREL),
                programs=STANDING,
                room=session,
            )
            checked = await started.run(
                "private", "check", Unchecked(directory=place), Agent.of(session)
            )
        assert isinstance(checked, Refused) == held
        if isinstance(checked, Accepted):
            assert left(checked) is None

    @lup.scenario
    async def the_machines_push_holding_a_value_withheld_leaves_nothing(
        self, by: Testing
    ) -> None:
        """The machine's push onto the integration branch, as the operator's accept makes it, is refused where a commit it publishes holds a value withheld, and the branch stays where it was: what the gate's check leaves to lup's push is checked as it leaves."""
        held = by.any(bool)
        git = RealGit()
        with tempfile.TemporaryDirectory(prefix="lup-private-") as directory:
            forge = git.made(Path(directory) / "forge.git", bare=True)
            work = git.made(Path(directory) / "work")
            git.git("config", "remote.origin.url", str(forge), cwd=work)
            dev = git.committed(work, {"README.md": "harmon\n"}, "start")
            git.git("push", "--quiet", "origin", "dev:refs/heads/dev", cwd=work)
            commit = git.committed(
                work, {"notes.md": "at Kestrel Labs\n" if held else "at home\n"}
            )
            started = await by.started(
                Repository(declaration=DEFAULT, machine=KESTREL),
                programs=STANDING,
                git=work / ".git",
            )
            pushed = await started.serve(
                "pushed",
                {
                    "remote": "origin",
                    "updates": [{"source": commit, "destination": "refs/heads/dev"}],
                    "leases": [{"ref": "refs/heads/dev", "expected": dev}],
                },
                Machine(),
            )
            moved = git.git("rev-parse", "refs/heads/dev", cwd=forge) == commit
        assert isinstance(pushed, Accepted), pushed
        assert moved != held


class Cited(Model):
    """A line citing an inbox item's number, in prose or not."""

    written: Literal["see @1505", "see `@1505`", "see \\@1505", "mail me@1505.x"]
