# papers

`Papers`, the project's own module: agents writing maths papers, which the operator reads in the dashboard and comments on, statement by statement.

## A paper

A paper is LaTeX, `papers/<slug>/paper.tex` from the project's root, laid out as the example, `papers/tournaments/paper.tex`, is:
- **Statements** are `amsthm`'s `theorem`, `lemma`, `proposition`, `corollary`, `definition`, `example`, `remark` and `conjecture` (`papers.markdown.Kind`), sharing one counter numbered within sections, as the example's preamble declares them, each with a `\label`.
- **A proof** follows its statement, which it's read with; one placed elsewhere is its own part, headed by its optional argument (`Proof of \cref{thm:main}`).
- **`\lean{…}`** beside a statement's label names the Lean declaration proving it, in `Proofs.lean` beside the paper. The preamble defines it to print nothing.

`papers.paper` reads one (`Paper.read`) with `pylatexenc` into its title, abstract, sections, statements and proofs, numbering each as LaTeX does, so `\ref` and `\cref` say what the PDF says. `papers.markdown` writes each part's text as Markdown, as the dashboard shows it: maths as written between `$` and `$$`, which the page draws, so a comment on a passage quotes the paper's own LaTeX; emphasis, lists and references as Markdown's; and what it can't draw, as a TikZ figure, as its LaTeX in a block of code.

`pylatexenc` ships no types, so the project types the part of it `papers` uses in `typings/pylatexenc/`, where pyright looks by default.

## Runs and the editor's desk

A run is a session writing one paper, started by typing the project's own command with what the paper is to be about (`papers "Rédei's theorem"`): a session of the project's own room, on a branch of its own from the commit the project runs, its first words the topic, which the dashboard opens beside. `Editor` hears its first turn start (`TurnStarted`) and keeps its `Run` with its session and topic, named after the paper's directory as its first version comes. Its tools are `Writing`'s, a part in each session's room, on its worktree as it stands (`papers.writing`): `compile` runs tectonic, declared as the room's program, and `submit` compiles a paper, then hands its LaTeX to the editor's desk. `Editor`, the project's own part (`papers.editor`), keeps each version in lup's store (`papers.kinds`): a `Run` for each session, named after the paper's directory, and each `Submission` drawn to its run. Its views show every run (`runs`), what's said between the operator and its agent under it (the inbox's `parties`, filtered to the run's agent), and its paper's last version as it reads beside it (`paper`), each block reaching the run's agent, so a comment on a passage goes to whoever wrote it. The project's dashboard (`Papers.layouts`) is the paper of the run the cursor is in, beside the runs; a paper's own macros (`\newcommand`, `\DeclareMathOperator`) draw its maths. Each version is told to the operator by an item of `papers`' own kind (`NewVersion`), waiting on them until they comment on it or the next version comes, which settles it, and opening on the paper as it reads.

## Lean

`papers.lean` checks a paper's statements against their Lean proofs: `Proofs.lean`, compiled against one Lean project with mathlib every run of the project shares, with `#print axioms` after it for each declaration a statement names, Lean's messages read as JSON. A declaration is proved, uses `sorry` (`sorryAx` among its axioms), or isn't one Lean knows. The project's two caches (`Papers.caches`) keep Lean's toolchains (`elan`, `ELAN_HOME`, its `bin` on the room's `PATH`) and the mathlib project (`mathlib`, `PAPERS_MATHLIB`); the first check fetches each where it isn't there, under a lock, since two runs can start at once: elan from its installer, and the project with `lake new … math`, which fetches mathlib built. Measured on 2026-12-01: a toolchain is 3.3 GB, the mathlib project 7.8 GB, fetched and checked in 79 s. `lean` is the run's tool; `submit` checks a paper's links too, and keeps how each stood with the version, which its statement's line says.

## What a session is told

`papers` serves the project side: its guidance and its room's tools reach the project's own room's sessions, the runs, never one working on its code.


`papers.guidance`: how a paper is laid out here, and how to write one a reader can follow and check, from an expert reader's comments on successive drafts of a paper.

## Promises

`papers.promises`: a statement is read with the proof right after it, and a proof after anything else belongs to no statement; a statement keeps its fold's id whatever comes before it; each paper submitted from the run's room is kept as a version of its run's, the last shown with every block reaching its agent; and a paper that doesn't compile is refused in the room before anything is uploaded.
