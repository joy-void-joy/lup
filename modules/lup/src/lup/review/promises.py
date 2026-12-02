"""The review's promises: what the operator, and an agent reading their own writes, can count on of what's kept of each call.

They run git for real on a scratch repository (`RealGit`), raise a session's
events as its hooks would, and read what's kept through the `writes` view,
checking which calls and files its lines are of, by their ids, never the words
laid out beside them.
"""

import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import lup
from lup import (
    Agent,
    Blocks,
    CallFinished,
    Line,
    Modules,
    Operator,
    Part,
    Project,
    SessionStarted,
)
from lup.core.testing import Accepted, RealGit, Started, Testing
from lup.review import WritesOf


@contextmanager
def worktree() -> Generator[Path]:
    """Make a scratch repository in a temporary directory, its one commit holding `main.py`, and return its worktree's root."""
    with tempfile.TemporaryDirectory() as scratch:
        git = RealGit()
        root = git.made(Path(scratch) / "project")
        git.committed(root, {"main.py": "x = 0\n"})
        yield root


class Session(lup.Model):
    """A session a promise drives: its conversation, and the worktree it works in."""

    agent: Agent
    root: Path

    async def begun(self, started: Started) -> None:
        """Start the session in its worktree, as its runtime's first hook says."""
        await started.happened(
            SessionStarted(
                agent=self.agent,
                begun="start",
                runtime="claude-code",
                known_as=self.agent.session,
                worktree=self.root,
            )
        )

    async def called(
        self,
        started: Started,
        call: str,
        files: dict[str, str | None],
        *,
        by: Agent | None = None,
    ) -> None:
        """Make a call writing each of `files` by its path from the root, removing those whose text is none, as a command would, by the session's agent or by `by`."""
        for path, text in files.items():
            file = self.root / path
            if text is None:
                file.unlink()
            else:
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text)
        await started.happened(
            CallFinished(agent=by or self.agent, call=call, tool="Bash")
        )


async def written(started: Started, agent: Agent) -> dict[str, list[str]]:
    """Return each call the `writes` view lists of `agent`'s, newest first, with the files it lists under it, read by their lines' ids."""
    answered = await started.view("review", "writes", WritesOf(agent=agent), Operator())
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Blocks)
    ids = [each.id for each in answered.output.blocks if isinstance(each, Line)]
    calls = [each.removeprefix("call:") for each in ids if each.startswith("call:")]
    return {
        call: [
            each.removeprefix(f"write:{call}:")
            for each in ids
            if each.startswith(f"write:{call}:")
        ]
        for call in calls
    }


def project() -> Project:
    """Return lup's default modules, the review among them."""
    return Project(modules=Modules.default())


class ReviewPromises(Part):
    """What the operator, and an agent reading their own writes, can count on of what's kept of each call."""

    @lup.scenario
    async def each_call_changing_files_is_kept_with_the_files_it_changed(
        self, by: Testing
    ) -> None:
        """A call that adds, changes or removes files in an agent's worktree, a command's as a file tool's, is listed among their writes, newest first, with each file it changed; a call changing nothing isn't listed, and what was there before their session started isn't theirs."""
        agent = Agent.of("session")
        with worktree() as root:
            started = await by.started(project(), programs={"git": RealGit()})
            (root / "before.py").write_text("there before\n")
            session = Session(agent=agent, root=root)
            await session.begun(started)
            await session.called(started, "wrote", {"reader.py": "x = 1\n"})
            await session.called(started, "read", {})
            await session.called(
                started, "rewrote", {"main.py": None, "reader.py": "x = 2\n"}
            )
            listed = await written(started, agent)
        assert listed == {"rewrote": ["main.py", "reader.py"], "wrote": ["reader.py"]}

    @lup.scenario
    async def scratch_and_what_git_ignores_are_never_listed(self, by: Testing) -> None:
        """A file whose role is scratch, or that git ignores, is never listed among an agent's writes, and a call that changed only such files isn't listed at all."""
        agent = Agent.of("session")
        with worktree() as root:
            started = await by.started(project(), programs={"git": RealGit()})
            session = Session(agent=agent, root=root)
            await session.called(started, "ignoring", {".gitignore": "built/\n"})
            await session.begun(started)
            await session.called(
                started, "scratch", {"tmp/probe.py": "1\n", "built/out.js": "1\n"}
            )
            await session.called(
                started, "mixed", {"tmp/probe.py": "2\n", "reader.py": "x = 1\n"}
            )
            listed = await written(started, agent)
        assert listed == {"mixed": ["reader.py"]}

    @lup.scenario
    async def a_subagents_calls_are_their_parents_too(self, by: Testing) -> None:
        """A subagent's calls are listed among their own writes and among those of the session's agent who spawned them, never the other way round."""
        parent = Agent.of("session")
        helper = Agent.of(parent.session, "helper")
        with worktree() as root:
            started = await by.started(project(), programs={"git": RealGit()})
            session = Session(agent=parent, root=root)
            await session.begun(started)
            await session.called(started, "theirs", {"reader.py": "x = 1\n"})
            await session.called(started, "helped", {"helper.py": "y = 1\n"}, by=helper)
            parents = await written(started, parent)
            helpers = await written(started, helper)
        assert list(parents) == ["helped", "theirs"]
        assert list(helpers) == ["helped"]
