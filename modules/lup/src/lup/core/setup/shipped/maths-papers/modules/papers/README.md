# papers

`Papers`, the project's own module: agents writing maths papers, which the operator reads in the dashboard and comments on, statement by statement.

## A paper

A paper is LaTeX, `papers/<slug>/paper.tex` from the project's root, laid out as the example, `papers/tournaments/paper.tex`, is:
- **Statements** are `amsthm`'s `theorem`, `lemma`, `proposition`, `corollary`, `definition`, `example`, `remark` and `conjecture` (`papers.markdown.Kind`), sharing one counter numbered within sections, as the example's preamble declares them, each with a `\label`.
- **A proof** follows its statement, which it's read with; one placed elsewhere is its own part, headed by its optional argument (`Proof of \cref{thm:main}`).
- **`\lean{…}`** beside a statement's label names the Lean declaration proving it. The preamble defines it to print nothing.

`papers.paper` reads one (`Paper.read`) with `pylatexenc` into its title, abstract, sections, statements and proofs, numbering each as LaTeX does, so `\ref` and `\cref` say what the PDF says. `papers.markdown` writes each part's text as Markdown, as the dashboard shows it: maths as written between `$` and `$$`, which the page draws, so a comment on a passage quotes the paper's own LaTeX; emphasis, lists and references as Markdown's; and what it can't draw, as a TikZ figure, as its LaTeX in a block of code.

`pylatexenc` ships no types, so the project types the part of it `papers` uses in `typings/pylatexenc/`, where pyright looks by default.

## What a session is told

`papers.guidance`: how a paper is laid out here, and how to write one a reader can follow and check, from an expert reader's comments on successive drafts of a paper.

## Promises

`papers.promises`: a statement is read with the proof right after it, and a proof after anything else belongs to no statement.
