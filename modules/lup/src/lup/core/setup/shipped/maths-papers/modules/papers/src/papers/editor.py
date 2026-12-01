"""The editor's desk, `Editor`, the project's own part: keeping each version of a paper a run submits, and showing the operator the papers, each run's last version as it reads, which they comment on.

A run is a session: its agent submits from its room (`papers.writing`), and
what they submit is kept here, in lup's store, under the run, so a comment
on a paper reaches the agent whose run it is.
"""

from pathlib import Path

import lup
from lup import Agent, Blocks, Fold, Model, Part, Span, Ticking, Viewing
from papers.kinds import Of, Run, Submission
from papers.paper import Paper
from papers.shown import shown


class Uploading(Model):
    """A version of a run's paper, as its agent submits it."""

    path: Path
    """The paper's file, from the worktree's root: `papers/<slug>/paper.tex`."""
    source: str
    """Its LaTeX, whole."""


class Uploaded(Model):
    """A version kept: its run, and how many versions the run has submitted."""

    run: int
    """The run's key in the store."""
    versions: int


class Listing(Model):
    """Which papers to show: every run's."""


class RunOf(Model):
    """A run, by its key in the store."""

    run: int


class Editor(Part, project=True):
    """The editor's desk: each run's paper kept as its agent submits it, and shown as it reads."""

    @lup.service
    async def upload(self, uploading: Uploading, by: Agent) -> Uploaded:
        """Keep a version of the paper of the caller's run.

        The run is the session `by` is in, kept first where this is its first.
        """
        run = await running(by, uploading.path)
        await lup.store.kept(
            Submission(source=uploading.source, path=uploading.path.as_posix()),
            by=by,
            drawn=[Of(target=run.key)],
        )
        return Uploaded(
            run=run.key, versions=len(await lup.store.drawn_to(run.key, Of))
        )

    @lup.view
    async def papers(self, listing: Listing) -> Blocks:
        """Show each run's paper, opening on it as it reads.

        Each run's line says its paper's title, how many versions it's had and
        when the last came.
        """
        del listing
        runs = await lup.store.nodes(Run)
        return Blocks.of(*[await summary(each) for each in runs])

    @lup.view
    async def paper(self, of: RunOf) -> Blocks:
        """Show the last version of a run's paper as it reads.

        A comment on it reaches the run's agent.
        """
        run = await lup.store.found(of.run, Run)
        last = None if run is None else await latest(run)
        if run is None or last is None:
            return Blocks()
        reaching = Agent.of(run.session)
        return Blocks.of(
            *[
                each.model_copy(update={"reaches": reaching})
                for each in shown(Paper.read(last.source), f"run-{run.key}")
            ]
        )


async def running(by: Agent, path: Path) -> Run:
    """Return the run of the session `by` is in, keeping it, named after the paper's directory, where it's its first submission."""
    runs = [each for each in await lup.store.nodes(Run) if each.session == by.session]
    if runs:
        return runs[0]
    return await lup.store.kept(Run(session=by.session, slug=path.parent.name), by=by)


async def latest(run: Run) -> Submission | None:
    """Return the last version of `run`'s paper, where it has submitted one."""
    drawn = await lup.store.drawn_to(run.key, Of)
    if not drawn:
        return None
    last = drawn[-1]
    if last.source is None:
        return None
    return await lup.store.found(last.source, Submission)


async def summary(run: Run) -> Fold:
    """Return a run's line: its paper's title, its versions, and when the last came, its paper opening under it."""
    drawn = await lup.store.drawn_to(run.key, Of)
    last = await latest(run)
    title = run.slug if last is None else Paper.read(last.source).title or run.slug
    came = (
        []
        if last is None
        else [Span(text="", ticking=Ticking(since=last.at, said="  last {} ago"))]
    )
    return Fold(
        id=f"run-{run.key}",
        kind="paper",
        summary=[
            Span(text=title, tone="strong"),
            Span(text=f"  {len(drawn)} versions", tone="muted"),
            *came,
        ],
        content=Viewing.of(Editor.paper, RunOf(run=run.key)),
        reaches=Agent.of(run.session),
    )
