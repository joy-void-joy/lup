"""`Papers`' promises: what someone can count on of how a paper is read."""

import tempfile
from pathlib import Path
from typing import Annotated

from annotated_types import Interval

import lup
from lup import (
    Agent,
    Blocks,
    Fold,
    Model,
    Modules,
    Operator,
    Part,
    Project,
    TurnStarted,
    Viewing,
)
from lup.core.testing import Accepted, Answering, Refused, Scripted, Testing
from papers.paper import Paper
from papers.shown import shown
lazy from papers import Papers


class Before(Model):
    """What comes before a statement in its section: how many remarks."""

    remarks: Annotated[int, Interval(ge=0, le=3)]


PAPER = (
    "\\title{Paths}\n\\begin{document}\n\\section{A}\n"
    "\\begin{theorem}\\label{thm:a}Every tournament has a path.\\end{theorem}\n"
    "\\begin{proof}By induction.\\end{proof}\n\\end{document}\n"
)
"""A paper a promise submits: one theorem, and its proof."""


def compiling(status: int) -> dict[str, Scripted]:
    """Return tectonic, stood in for, ending with `status` whatever it's asked."""
    return {"tectonic": Scripted(answers=[Answering(status=status, error=b"l.3 oops")])}


def written(directory: str) -> Path:
    """Write `PAPER` as a paper under `directory`, and return its file."""
    paper = Path(directory) / "papers" / "paths" / "paper.tex"
    paper.parent.mkdir(parents=True)
    paper.write_text(PAPER)
    return paper


class PapersPromises(Part):
    """What someone can count on of how `papers` reads a paper."""

    @lup.scenario
    async def every_statement_keeps_its_proof(self, by: Testing) -> None:
        """Each statement a paper holds is read with the proof right after it, and a proof after anything else belongs to no statement."""
        proving = by.any(bool)
        latex = "\\section{A}\n\\begin{lemma}\\label{l}One.\\end{lemma}\n" + (
            "\\begin{proof}Two.\\end{proof}\n" if proving else "Words.\n"
        )
        [statement] = Paper.read(latex).statements()
        assert statement.label == "l"
        assert (statement.proof is not None) == proving

    @lup.scenario
    async def a_statement_keeps_its_place_as_the_text_around_it_changes(
        self, by: Testing
    ) -> None:
        """A labelled statement shows as a fold holding its proof, and keeps its fold's id, which a comment on it is kept by, whatever prose and statements come before it."""
        before = "\\begin{remark}First.\\end{remark}\n" * by.any(Before).remarks
        latex = (
            f"\\section{{A}}\n{before}Some words.\n"
            "\\begin{theorem}\\label{thm:main}Main.\\end{theorem}\n"
            "\\begin{proof}Because.\\end{proof}\n"
        )
        [section] = shown(Paper.read(latex), "paper")
        assert isinstance(section, Fold)
        assert isinstance(section.content, list)
        folds = [each for each in section.content if isinstance(each, Fold)]
        [main] = [each for each in folds if each.id.endswith("/thm:main")]
        assert main.id == "paper/section-1/thm:main"
        assert isinstance(main.content, list)
        assert [each.kind for each in main.content if isinstance(each, Fold)] == [
            "proof"
        ]

    @lup.scenario
    async def each_submission_is_a_version_of_its_runs_paper(self, by: Testing) -> None:
        """A paper a run's agent submits from its room, compiling, is kept as a version of its run's, a run being its session; the operator reads its last version beside the run, a comment on which reaches the run's agent."""
        session = by.any(str)
        times = by.any(Before).remarks + 1
        with tempfile.TemporaryDirectory() as made:
            paper = written(made)
            started = await by.started(
                Project(modules=Modules.default().add(Papers())),
                programs=compiling(0),
                room=session,
            )
            submitted = [
                await started.call("submit", {"path": str(paper)}, Agent.of(session))
                for _ in range(times)
            ]
        assert all(isinstance(each, Accepted) for each in submitted)
        listed = await started.view("papers", "runs", {}, Operator())
        assert isinstance(listed, Accepted)
        [run] = Blocks.model_validate(listed.output).blocks
        assert isinstance(run, Fold)
        assert run.reaches == Agent.of(session)
        assert isinstance(run.beside, Viewing)
        shown = await started.view("papers", "paper", run.beside.given, Operator())
        assert isinstance(shown, Accepted)
        blocks = Blocks.model_validate(shown.output).blocks
        assert blocks
        assert all(each.reaches == Agent.of(session) for each in blocks)

    @lup.scenario
    async def a_paper_that_doesnt_compile_isnt_submitted(self, by: Testing) -> None:
        """A paper tectonic can't compile is refused in the run's room, before anything is uploaded."""
        session = by.any(str)
        with tempfile.TemporaryDirectory() as made:
            paper = written(made)
            started = await by.started(
                Project(modules=Modules.default().add(Papers())),
                programs=compiling(1),
                room=session,
            )
            answered = await started.call(
                "submit", {"path": str(paper)}, Agent.of(session)
            )
        assert isinstance(answered, Refused)
        assert "Editor.upload" not in answered.rejection.about

    @lup.scenario
    async def a_run_is_kept_as_its_first_turn_starts(self, by: Testing) -> None:
        """A session of the project's own is kept as a run as its first turn starts, before any version, and its later turns keep no other."""
        session = by.any(str)
        turns = by.any(Before).remarks + 1
        started = await by.started(Project(modules=Modules.default().add(Papers())))
        for _ in range(turns):
            await started.happened(
                TurnStarted(agent=Agent.of(session), prompt=by.any(str))
            )
        listed = await started.view("papers", "runs", {}, Operator())
        assert isinstance(listed, Accepted)
        [run] = Blocks.model_validate(listed.output).blocks
        assert isinstance(run, Fold)
        assert run.reaches == Agent.of(session)
