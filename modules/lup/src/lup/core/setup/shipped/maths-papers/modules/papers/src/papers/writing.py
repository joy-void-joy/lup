"""The run's own tools, `Writing`, a part in each session's room: compiling a paper with tectonic, and submitting a version of it to the editor's desk, both on the worktree's files as they stand.

They run in the room, where the agent's worktree and tectonic are, from the
worktree's own code; what's submitted is kept by the project's own part
(`papers.editor`), which shows it to the operator.
"""

import asyncio
from pathlib import Path

import lup
from lup import Agent, Model, Part, Program, RefusedError
from papers.editor import Editor, Uploading
from papers.lean import Leaned, leaned
from papers.paper import Paper


class At(Model):
    """A paper, by its file."""

    path: Path = Path("paper.tex")
    """Its file, from the worktree's root, as `papers/<slug>/paper.tex`."""


class Compiled(Model):
    """What compiling a paper did: whether it compiled, where its PDF is, and what tectonic said."""

    compiled: bool
    pdf: Path | None = None
    """The PDF tectonic wrote beside the paper, where it compiled."""
    said: str
    """What tectonic said, its errors and warnings among it, each with its line."""


class Submitted(Model):
    """A version submitted: how many versions its run has submitted, and its statements as the operator will read them."""

    versions: int
    statements: list[str]
    """Each statement's heading, as the dashboard heads it: `Theorem 1.1 (Rédei)`."""
    lean: Leaned | None = None
    """How each Lean declaration its statements name stood, where any does."""


class Writing(Part, calls=[Editor]):
    """A run's tools on its paper: compiling it, and submitting a version for the operator to read."""

    tectonic: Program = Program(
        name="tectonic",
        package="tectonic",
        optional=True,
        why="compiles a paper's LaTeX to a PDF, fetching only the TeX packages it uses",
        install="https://tectonic-typesetting.github.io/en-US/install.html",
    )

    @lup.tool
    async def compile(self, at: At, by: Agent) -> Compiled:
        """Compile a paper to a PDF with tectonic.

        The PDF is written beside the paper; what tectonic said holds its
        errors and warnings, each with its line.
        """
        del by
        return await self.compiled(Path.cwd() / at.path)

    @lup.tool
    async def submit(self, at: At, by: Agent) -> Submitted:
        """Submit a version of your paper for the operator.

        It must compile. Their comments on it come back to you; submit again
        once you've answered them.
        """
        del by
        path = Path.cwd() / at.path
        compiled = await self.compiled(path)
        if not compiled.compiled:
            message = (
                f"{at.path} doesn't compile, so it isn't submitted:\n{compiled.said}"
            )
            raise RefusedError(message)
        source = await asyncio.to_thread(path.read_text)
        statements = Paper.read(source).statements()
        linked = [each.lean for each in statements if each.lean is not None]
        checked = await leaned(path.parent / "Proofs.lean", linked) if linked else None
        uploaded = await Editor.upload(
            Uploading(
                path=at.path,
                source=source,
                lean=[] if checked is None else checked.linked,
            )
        )
        return Submitted(
            versions=uploaded.versions,
            statements=[each.called() for each in statements],
            lean=checked,
        )

    @lup.tool
    async def lean(self, at: At, by: Agent) -> Leaned:
        r"""Check your statements against their Lean proofs.

        Each statement naming a declaration with `\lean{…}` is checked in
        `Proofs.lean` beside the paper, against the Lean project with mathlib
        the project's runs share, fetched on the first check: proved, using
        `sorry`, or not found; with Lean's errors and warnings in the proofs.
        """
        del by
        path = Path.cwd() / at.path
        source = await asyncio.to_thread(path.read_text)
        linked = [
            each.lean
            for each in Paper.read(source).statements()
            if each.lean is not None
        ]
        return await leaned(path.parent / "Proofs.lean", linked)

    async def compiled(self, path: Path) -> Compiled:
        """Compile the paper at `path` with tectonic, its PDF written beside it."""
        if not await asyncio.to_thread(path.is_file):
            message = f"{path} is no file: a paper is `papers/<slug>/paper.tex`"
            raise RefusedError(message)
        finished = await self.tectonic.ran(
            "-X", "compile", "--outdir", str(path.parent), str(path)
        )
        said = "\n".join(
            each.decode(errors="replace").strip()
            for each in [finished.output, finished.error]
            if each.strip()
        )
        pdf = path.with_suffix(".pdf")
        if finished.status != 0:
            return Compiled(compiled=False, said=said)
        return Compiled(compiled=True, pdf=pdf, said=said)
