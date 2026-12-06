"""The review's promises: what the operator, and an agent reading their own writes, can count on of what's kept of each call, and of a branch's review.

They run git for real on a scratch repository (`RealGit`), raise a session's
events as its hooks would, and read what's kept through the `writes` and
`changes` views, checking which calls and files their blocks are of, by their
ids, and what a file's change is read from and to, never the words laid out
beside them.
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
    Diff,
    FileBytes,
    FileText,
    Line,
    Machine,
    Modules,
    Operator,
    Part,
    Project,
    SessionStarted,
)
from lup.core.testing import Accepted, Heeded, RealGit, Refused, Started, Testing
from lup.inbox import Ending, Everywhere, Nothing, Told
from lup.review import LandingFiles, LastWrites, Marking, Snapshot, WritesIn, WritesOf

GIT = RealGit()


@contextmanager
def worktree() -> Generator[Path]:
    """Make a scratch repository in a temporary directory, its one commit on `dev` holding `main.py`, and return its worktree's root."""
    with tempfile.TemporaryDirectory() as scratch:
        root = GIT.made(Path(scratch) / "project")
        GIT.committed(root, {"main.py": "x = 0\n"})
        yield root


class Session(lup.Model):
    """A session a promise drives: its conversation, and the worktree it works in."""

    agent: Agent
    root: Path

    async def begun(self, started: Started) -> Heeded:
        """Start the session in its worktree, as its runtime's first hook says, and return what the hook said to its agent."""
        return await started.happened(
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
    ) -> Heeded:
        """Make a call writing each of `files` by its path from the root, removing those whose text is none, as a command would, by the session's agent or by `by`, and return what its end's hook said to them."""
        for path, text in files.items():
            file = self.root / path
            if text is None:
                file.unlink()
            else:
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text)
        return await started.happened(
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


class Changes(lup.Model):
    """A branch's review, as the `changes` view shows it: each file to review, and each settled."""

    files: list[Diff]
    """Each file to review."""
    settled: list[str]
    """Each file standing as the operator marked it, by its path."""

    def paths(self) -> list[str]:
        """Return the path of each file to review, in order."""
        return [each.path for each in self.files]

    def of(self, path: str) -> Diff:
        """Return the file to review at `path`, which the review must show."""
        [found] = [each for each in self.files if each.path == path]
        return found


async def changes(started: Started, agent: Agent) -> Changes:
    """Return the review of `agent`'s branch, read through the `changes` view as the operator reads it."""
    answered = await started.view(
        "review", "changes", WritesOf(agent=agent), Operator()
    )
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Blocks)
    blocks = answered.output.blocks
    folded = [
        line
        for each in blocks
        if isinstance(each, lup.Fold) and isinstance(each.content, list)
        for line in each.content
        if isinstance(line, Line)
    ]
    return Changes(
        files=[each for each in blocks if isinstance(each, Diff)],
        settled=[each.spans[0].text for each in folded],
    )


def unreadable(root: Path) -> None:
    """Break the index of the scratch repository at `root`, so git can't say what its worktree holds."""
    (root / ".git" / "index").write_bytes(b"not an index")


def text(side: FileText | FileBytes | None) -> str | None:
    """Return a side of a change's text; none where the file isn't there on it."""
    return side.text if isinstance(side, FileText) else None


async def reviewing(by: Testing, root: Path, agent: Agent) -> Started:
    """Start lup on the scratch repository at `root` as `agent`'s session's room, git run for real, the review reading its git directory: the room's part snapshots each call as the agent's own code, and the project's own parts keep and read what it hands them, as they do in their containers."""
    return await by.started(
        project(),
        programs={"git": RealGit()},
        room=agent.session,
        git=root / ".git",
    )


class ReviewPromises(Part):
    """What the operator, and an agent reading their own writes, can count on of what's kept of each call."""

    @lup.scenario
    async def each_call_changing_files_is_kept_with_the_files_it_changed(
        self, by: Testing
    ) -> None:
        """A call that adds, changes or removes files in an agent's worktree, a command's as a file tool's, snapshotted in their session's room, is listed among their writes, newest first, with each file it changed, and nothing about it is said to them; a call changing nothing isn't listed, and what was there before their session started isn't theirs."""
        agent = Agent.of("session")
        with worktree() as root:
            started = await reviewing(by, root, agent)
            (root / "before.py").write_text("there before\n")
            session = Session(agent=agent, root=root)
            heard = [
                await session.begun(started),
                await session.called(started, "wrote", {"reader.py": "x = 1\n"}),
                await session.called(started, "read", {}),
                await session.called(
                    started, "rewrote", {"main.py": None, "reader.py": "x = 2\n"}
                ),
            ]
            listed = await written(started, agent)
        assert listed == {"rewrote": ["main.py", "reader.py"], "wrote": ["reader.py"]}
        assert [each.told for each in heard] == [[], [], [], []]

    @lup.scenario
    async def scratch_and_what_git_ignores_are_never_listed(self, by: Testing) -> None:
        """A file whose role is scratch, or that git ignores, is never listed among an agent's writes, and a call that changed only such files isn't listed at all."""
        agent = Agent.of("session")
        with worktree() as root:
            started = await reviewing(by, root, agent)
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
            started = await reviewing(by, root, parent)
            session = Session(agent=parent, root=root)
            await session.begun(started)
            await session.called(started, "theirs", {"reader.py": "x = 1\n"})
            await session.called(started, "helped", {"helper.py": "y = 1\n"}, by=helper)
            parents = await written(started, parent)
            helpers = await written(started, helper)
        assert list(parents) == ["helped", "theirs"]
        assert list(helpers) == ["helped"]

    @lup.scenario
    async def a_room_keeps_its_own_sessions_writes_alone(self, by: Testing) -> None:
        """What a session's room hands over is kept as a version of that session's writes, the session being the caller's as lup vouches for it: one said to be the call of another session's conversation is refused, and another session neither reads back nor lists what the room kept."""
        ours, theirs = Agent.of("ours"), Agent.of("theirs")
        started = await by.started(project(), programs={"git": RealGit()})
        found = Snapshot(worktree="/work", tree="found")
        mine = Snapshot(
            worktree="/work", tree="mine", agent=ours, call="mine", tool="Bash"
        )
        posed = Snapshot(
            worktree="/work",
            tree="posed",
            agent=Agent.of(theirs.session, "helper"),
            call="posed",
            tool="Bash",
        )
        kept = [
            await started.serve("keep_writes", each, ours) for each in [found, mine]
        ]
        posing = await started.serve("keep_writes", posed, ours)
        read = await started.serve("last_writes", WritesIn(worktree="/work"), theirs)
        assert all(isinstance(each, Accepted) for each in kept)
        assert isinstance(posing, Refused)
        assert isinstance(read, Accepted)
        assert read.output == LastWrites()
        assert await written(started, ours) == {"mine": []}
        assert await written(started, theirs) == {}

    @lup.scenario
    async def what_lup_cant_keep_is_told_to_the_operator_never_the_agent(
        self, by: Testing
    ) -> None:
        """Where lup can't keep what an agent's calls change, from their session's start or later, nothing of it is said to the agent, at a call's end or at their next call, and the operator is told once, however many calls it couldn't keep."""
        agent = Agent.of("session")
        from_the_start = by.any(bool)
        with worktree() as root:
            started = await reviewing(by, root, agent)
            session = Session(agent=agent, root=root)
            if from_the_start:
                unreadable(root)
            heard = [await session.begun(started)]
            unreadable(root)
            heard = [
                *heard,
                await session.called(started, "wrote", {"reader.py": "x = 1\n"}),
                await session.called(started, "rewrote", {"reader.py": "x = 2\n"}),
            ]
            ending = Ending(repository=started.repository, agent=agent)
            told = await started.serve("told", ending, Machine())
            seen = await started.call("everywhere", Nothing(), Operator())
        assert [each.told for each in heard] == [[], [], []]
        assert isinstance(told, Accepted)
        assert isinstance(told.output, Told)
        assert told.output.items == []
        assert isinstance(seen, Accepted)
        assert isinstance(seen.output, Everywhere)
        [inbox] = [
            each
            for each in seen.output.inboxes
            if each.repository == started.repository
        ]
        assert len(inbox.new) == 1

    @lup.scenario
    async def a_branch_is_reviewed_from_where_it_left_the_integration_branch(
        self, by: Testing
    ) -> None:
        """A branch's review shows each file it changed, committed or not, from where it left the integration branch, so what the integration branch took in since never shows as the branch undoing it."""
        agent = Agent.of("session")
        with worktree() as root:
            GIT.git("checkout", "--quiet", "-b", "work", cwd=root)
            GIT.committed(root, {"main.py": "x = 1\n"})
            GIT.git("checkout", "--quiet", "dev", cwd=root)
            GIT.committed(root, {"elsewhere.py": "y = 0\n"})
            GIT.git("checkout", "--quiet", "work", cwd=root)
            started = await reviewing(by, root, agent)
            session = Session(agent=agent, root=root)
            await session.begun(started)
            await session.called(started, "wrote", {"reader.py": "z = 1\n"})
            review = await changes(started, agent)
        assert sorted(review.paths()) == ["main.py", "reader.py"]
        main = review.of("main.py")
        assert (text(main.before), text(main.after)) == ("x = 0\n", "x = 1\n")
        assert review.of("reader.py").before is None

    @lup.scenario
    async def a_file_marked_reviewed_shows_again_only_with_what_changed_since(
        self, by: Testing
    ) -> None:
        """A file marked reviewed at the version shown is settled while it stands there, and once it's written again, its change is read from the version marked."""
        agent = Agent.of("session")
        with worktree() as root:
            GIT.git("checkout", "--quiet", "-b", "work", cwd=root)
            started = await reviewing(by, root, agent)
            session = Session(agent=agent, root=root)
            await session.begun(started)
            await session.called(started, "wrote", {"reader.py": "z = 1\n"})
            shown = (await changes(started, agent)).of("reader.py")
            marked = await started.run(
                "review",
                "reviewed",
                [Marking(branch="work", path="reader.py", blob=shown.version)],
                Operator(),
            )
            assert isinstance(marked, Accepted)
            settled = await changes(started, agent)
            await session.called(started, "rewrote", {"reader.py": "z = 2\n"})
            again = (await changes(started, agent)).of("reader.py")
        assert "reader.py" not in settled.paths()
        assert settled.settled == ["reader.py"]
        assert (text(again.before), text(again.after)) == ("z = 1\n", "z = 2\n")

    @lup.scenario
    async def tests_data_and_generated_files_fold_whole_and_scratch_never_shows(
        self, by: Testing
    ) -> None:
        """A test, a data file and a generated one are shown folded whole under their header, the rest open, and scratch never shows."""
        agent = Agent.of("session")
        with worktree() as root:
            GIT.git("checkout", "--quiet", "-b", "work", cwd=root)
            started = await reviewing(by, root, agent)
            session = Session(agent=agent, root=root)
            await session.begun(started)
            await session.called(
                started,
                "wrote",
                {
                    "reader.py": "z = 1\n",
                    "tests/test_reader.py": "assert True\n",
                    "corpus.csv": "a,b\n",
                    "uv.lock": "version = 1\n",
                    "tmp/probe.py": "1\n",
                },
            )
            review = await changes(started, agent)
        opened = {each.path: each.open for each in review.files}
        assert opened == {
            "corpus.csv": False,
            "reader.py": True,
            "tests/test_reader.py": False,
            "uv.lock": False,
        }

    @lup.scenario
    async def a_new_file_is_said_new_until_it_is_marked_reviewed(
        self, by: Testing
    ) -> None:
        """A file the branch adds is said new in its header, and once the operator marked it reviewed, never again, whatever's written to it after."""
        agent = Agent.of("session")
        with worktree() as root:
            GIT.git("checkout", "--quiet", "-b", "work", cwd=root)
            started = await reviewing(by, root, agent)
            session = Session(agent=agent, root=root)
            await session.begun(started)
            await session.called(started, "wrote", {"reader.py": "z = 1\n"})
            first = (await changes(started, agent)).of("reader.py")
            await started.run(
                "review",
                "reviewed",
                [Marking(branch="work", path="reader.py", blob=first.version)],
                Operator(),
            )
            await session.called(started, "rewrote", {"reader.py": "z = 2\n"})
            again = (await changes(started, agent)).of("reader.py")
        assert "new file" in first.says
        assert "new file" not in again.says

    @lup.scenario
    async def a_public_name_added_or_removed_is_flagged_on_its_line(
        self, by: Testing
    ) -> None:
        """A public name a change adds is flagged on its line, and one it removes on the line it had; a private one, or a function nested in another, isn't."""
        agent = Agent.of("session")
        with worktree() as root:
            GIT.committed(root, {"tool.py": "def run(): ...\ndef old(): ...\n"})
            GIT.git("checkout", "--quiet", "-b", "work", cwd=root)
            started = await reviewing(by, root, agent)
            session = Session(agent=agent, root=root)
            await session.begun(started)
            await session.called(
                started,
                "wrote",
                {
                    "tool.py": (
                        "def run():\n"
                        "    def inner(): ...\n"
                        "def fresh(): ...\n"
                        "def _hidden(): ...\n"
                    )
                },
            )
            file = (await changes(started, agent)).of("tool.py")
        flags = sorted(
            (each.side, each.first) for each in file.marks if each.kind == "flagged"
        )
        assert flags == [("after", 3), ("before", 2)]

    @lup.scenario
    async def an_ignore_added_is_flagged_and_one_moved_is_not(
        self, by: Testing
    ) -> None:
        """An `ignore` a change adds is flagged on its line; one only moved to another line, keeping the same code for the same reason, isn't."""
        agent = Agent.of("session")
        kept = 'x = 1  # lup: ignore("regex", why="a")\n'
        with worktree() as root:
            GIT.committed(root, {"tool.py": kept})
            GIT.git("checkout", "--quiet", "-b", "work", cwd=root)
            started = await reviewing(by, root, agent)
            session = Session(agent=agent, root=root)
            await session.begun(started)
            added = 'z = 2  # lup: ignore("shape", why="b")\n'
            await session.called(started, "wrote", {"tool.py": f"y = 0\n{kept}{added}"})
            file = (await changes(started, agent)).of("tool.py")
        flags = [
            (each.side, each.first) for each in file.marks if each.kind == "flagged"
        ]
        assert flags == [("after", 3)]

    @lup.scenario
    async def a_file_says_what_its_package_and_itself_are_for(
        self, by: Testing
    ) -> None:
        """A file's header ends on what it's for: the summary of the docstring of the package holding it, then its own."""
        agent = Agent.of("session")
        with worktree() as root:
            GIT.git("checkout", "--quiet", "-b", "work", cwd=root)
            started = await reviewing(by, root, agent)
            session = Session(agent=agent, root=root)
            await session.begun(started)
            await session.called(
                started,
                "wrote",
                {
                    "story/__init__.py": '"""Reading a story aloud."""\n',
                    "story/voices.py": '"""The voices it is read in.\n\nMore."""\n',
                },
            )
            file = (await changes(started, agent)).of("story/voices.py")
        package = file.says.index("Reading a story aloud.")
        assert file.says.index("The voices it is read in.") == package + 1

    @lup.scenario
    async def a_landing_shows_only_what_isnt_marked_at_the_version_it_lands(
        self, by: Testing
    ) -> None:
        """A landing's files are shown as the review shows them: one marked at the version it lands is settled, one written since its mark is read from the version marked, and one never marked from what the landing is read against."""
        agent = Agent.of("session")
        with worktree() as root:
            onto = GIT.git("rev-parse", "HEAD^{tree}", cwd=root)
            GIT.git("checkout", "--quiet", "-b", "work", cwd=root)
            started = await reviewing(by, root, agent)
            session = Session(agent=agent, root=root)
            await session.begun(started)
            await session.called(
                started, "wrote", {"settled.py": "a = 1\n", "moved.py": "b = 1\n"}
            )
            review = await changes(started, agent)
            await started.run(
                "review",
                "reviewed",
                [
                    Marking(branch="work", path=path, blob=review.of(path).version)
                    for path in ["settled.py", "moved.py"]
                ],
                Operator(),
            )
            await session.called(
                started, "rewrote", {"moved.py": "b = 2\n", "main.py": "x = 1\n"}
            )
            tip = GIT.committed(root, {})
            landing = LandingFiles(
                repository="harness",
                branch="work",
                before=onto,
                after=GIT.git("rev-parse", f"{tip}^{{tree}}", cwd=root),
            )
            answered = await started.serve("landing_files", landing, Machine())
        assert isinstance(answered, Accepted), answered
        shown = Changes(
            files=[
                each
                for each in Blocks.model_validate_json(answered.answer()).blocks
                if isinstance(each, Diff)
            ],
            settled=[],
        )
        assert sorted(shown.paths()) == ["main.py", "moved.py"]
        assert text(shown.of("moved.py").before) == "b = 1\n"
        assert text(shown.of("main.py").before) == "x = 0\n"
