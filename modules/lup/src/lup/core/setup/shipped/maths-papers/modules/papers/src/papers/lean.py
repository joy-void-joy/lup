r"""Checking a paper's statements against their Lean proofs: each statement naming one with `\lean{…}` is proved there, uses `sorry`, or names a declaration Lean doesn't know.

A paper's proofs are `papers/<slug>/Proofs.lean`, beside it, compiled against
one Lean project with mathlib every run of the project shares, in the
project's `mathlib` cache, with Lean's toolchains in its `elan` cache: each is
fetched on the first check that needs it, under a lock, since two runs can
start at once, and kept for the next run. A check is Lean compiling the
proofs with `#print axioms` after them for each declaration a statement
names, its messages read as JSON (`lean --json`): an error at a declaration's
line says Lean doesn't know it, and `sorryAx` among its axioms says it isn't
proved.
"""

import asyncio
import fcntl
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Literal

from lup import Model, Settings, programs

type Standing = Literal["proved", "sorry", "missing"]
"""How a declaration a statement names stands in Lean: proved, proved with
`sorry` somewhere beneath it, or not a declaration Lean knows."""


class Placed(Settings):
    """Where the project's Lean caches are, as a room's environment says: Lean's toolchains, and the Lean project with mathlib every run compiles against."""

    elan_home: Path | None = None
    """`ELAN_HOME`: where elan keeps Lean's toolchains, its programs under `bin`."""
    papers_mathlib: Path | None = None
    """`PAPERS_MATHLIB`: where the Lean project with mathlib is kept."""


class Linked(Model):
    """A Lean declaration a statement names, and how it stands."""

    declaration: str
    standing: Standing


class Position(Model):
    """Where a message of Lean's is, its line counted from 1."""

    line: int


class Said(Model):
    """A message of Lean's, as it writes one in JSON: how severe, where, and what it says."""

    severity: Literal["information", "warning", "error"]
    pos: Position
    data: str


class Leaned(Model):
    """What checking a paper's proofs found: how each declaration its statements name stands, and what Lean said of the proofs themselves, each with its line."""

    linked: list[Linked] = []
    said: list[str] = []
    """Lean's errors and warnings in the proofs, each `line N: …`."""


def checking(proofs: str, declarations: list[str]) -> str:
    r"""Return `proofs` with `#print axioms` after them for each declaration in `declarations`, each on a line of its own, the first right after the proofs' last line.

    >>> print(checking("theorem t : True := trivial", ["t"]))
    theorem t : True := trivial
    #print axioms t
    """
    asked = [f"#print axioms {each}" for each in declarations]
    return "\n".join([*proofs.splitlines(), *asked])


def read(output: str, proofs: str, declarations: list[str]) -> Leaned:
    r"""Read Lean's JSON messages on `checking(proofs, declarations)` as how each declaration stands, and what it said of the proofs.

    >>> said = [
    ...     '{"severity": "information", "pos": {"line": 2, "column": 0}, "data": "\'a\' depends on axioms: [propext]"}',
    ...     '{"severity": "information", "pos": {"line": 3, "column": 0}, "data": "\'b\' depends on axioms: [sorryAx]"}',
    ...     '{"severity": "error", "pos": {"line": 4, "column": 14}, "data": "Unknown constant `c`"}',
    ... ]
    >>> [each.standing for each in read("\n".join(said), "x", ["a", "b", "c"]).linked]
    ['proved', 'sorry', 'missing']
    """
    messages = [
        Said.model_validate_json(each) for each in output.splitlines() if each.strip()
    ]
    last = len(proofs.splitlines())

    def standing(line: int) -> Standing:
        """Say how the declaration asked of at `line` stands."""
        at = [each for each in messages if each.pos.line == line]
        if not at or any(each.severity == "error" for each in at):
            return "missing"
        if any("sorryAx" in each.data for each in at):
            return "sorry"
        return "proved"

    return Leaned(
        linked=[
            Linked(declaration=each, standing=standing(last + place))
            for place, each in enumerate(declarations, start=1)
        ],
        said=[
            f"line {each.pos.line}: {each.data}"
            for each in messages
            if each.pos.line <= last and each.severity != "information"
        ],
    )


async def leaned(
    proofs: Path,
    declarations: list[str],
    *,
    within: timedelta = timedelta(minutes=30),
) -> Leaned:
    """Check the proofs at `proofs` against the Lean project the project's runs share, fetched first where it isn't there yet, and say how each of `declarations` stands."""
    caches = Placed()
    if caches.elan_home is None or caches.papers_mathlib is None:
        return Leaned(
            said=["no Lean caches here: `ELAN_HOME` and `PAPERS_MATHLIB` aren't set"]
        )
    if not await asyncio.to_thread(proofs.is_file):
        return Leaned(
            linked=[
                Linked(declaration=each, standing="missing") for each in declarations
            ],
            said=[f"no proofs at {proofs}"],
        )
    lake = await fetched(caches.elan_home, caches.papers_mathlib, within=within)
    written = await asyncio.to_thread(proofs.read_text)
    with tempfile.TemporaryDirectory() as scratch:
        checked = Path(scratch) / "Check.lean"
        await asyncio.to_thread(checked.write_text, checking(written, declarations))
        ran = await programs.awaited(
            lake,
            "env",
            "lean",
            "--json",
            str(checked),
            cwd=caches.papers_mathlib / "project",
            checked=False,
            within=within,
        )
    return read(ran.output.decode(errors="replace"), written, declarations)


async def fetched(elan: Path, mathlib: Path, *, within: timedelta) -> Path:
    """Return `lake`, fetching elan into `elan` and a Lean project with mathlib into `mathlib` first where either isn't there, one run at a time.

    elan reads where it keeps toolchains from `ELAN_HOME`, which the room sets
    to `elan`, and which each program run here inherits.
    """
    lake = elan / "bin" / "lake"
    project = mathlib / "project"
    await asyncio.to_thread(mathlib.mkdir, parents=True, exist_ok=True)
    lock = await asyncio.to_thread((mathlib / ".lock").open, "w")
    try:
        await asyncio.to_thread(fcntl.flock, lock, fcntl.LOCK_EX)
        if not await asyncio.to_thread(lake.is_file):
            installer = mathlib / "elan-init.sh"
            await programs.awaited(
                "curl",
                "-sSfL",
                "https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh",
                "-o",
                str(installer),
                within=within,
            )
            await programs.awaited(
                "sh",
                str(installer),
                "-y",
                "--default-toolchain",
                "none",
                "--no-modify-path",
                within=within,
            )
        if not await asyncio.to_thread((project / "lean-toolchain").is_file):
            await programs.awaited(
                lake,
                "+leanprover-community/mathlib4:lean-toolchain",
                "new",
                "project",
                "math",
                cwd=mathlib,
                within=within,
            )
    finally:
        await asyncio.to_thread(lock.close)
    return lake
