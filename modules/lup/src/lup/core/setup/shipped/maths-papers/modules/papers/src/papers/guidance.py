"""What a session writing a paper is told: how a paper is laid out here, so the dashboard reads it, and how to write one a reader can follow and check.

The writing guide comes from an expert reader's comments on successive drafts
of a paper condensed from a thesis, written so they apply to any paper.
"""

from string.templatelib import Template

import lup
from lup import Part


class Guide(Part):
    """What a session writing a paper is told."""

    @lup.guidance
    async def writing(self) -> Template:
        """Say how a paper is laid out here, and how to write one a reader can follow and check."""
        return writing()


def writing() -> Template:
    """Return the section a session writing a paper is told."""
    return t"""## Writing a paper

A paper is LaTeX, `papers/<slug>/paper.tex`, laid out as `papers/tournaments/paper.tex` is, so the operator's dashboard can read it statement by statement:
- **Statements** are `amsthm`'s `theorem`, `lemma`, `proposition`, `corollary`, `definition`, `example`, `remark` and `conjecture`, sharing one counter numbered within sections, each with a `\\label` right after `\\begin`. The dashboard shows each as a fold, its proof folded under it.
- **A proof** follows its statement. One placed elsewhere is headed by what it proves: `\\begin{{proof}}[Proof of \\cref{{thm:main}}]`.
- **A statement proved in Lean** names the declaration that proves it beside its label: `\\lean{{Tournament.hamiltonian_path}}`, proved in `Proofs.lean` beside the paper, which imports what it uses of mathlib (`import Mathlib.Combinatorics.Digraph.Basic`). `lean` checks each one: proved, using `sorry`, or not found; `submit` checks them too, and the operator sees how each stands on its statement's line. The first check of the project fetches Lean and mathlib, a minute or two, shared with every run after. Lean is optional: link what's formalized, and say in the text exactly what is and isn't.
- **Maths** is ordinary LaTeX between `$…$`, `\\[…\\]`, or `equation` and `align`, which the dashboard draws as written. Anything else it can't draw, such as a TikZ figure, shows there as its LaTeX.

**Compiling and submitting.** `compile` compiles a paper with tectonic and says what it said, each error with its line. `submit` sends a version for the operator to read, once it compiles: they read your last version in the dashboard and comment on its passages, as an expert reader annotates a draft. Each comment reaches you quoting its passage, and is an instance of a rule: fix every place in the paper where it applies, not only the one quoted, then submit again.

### What makes a paper readable

The reader knows the field, but not your notes, your sources or your formalization. They should be able to follow and check every line, and they stop at the first one they can't.

**What it's about.**
- State the contribution narrowly and exactly: what is new, and nothing more. Don't claim novelty you haven't checked against the literature.
- Weight the space by importance. Known results are cited and stated briefly; routine steps are short but complete; the core gets the space, the intuition, the examples and the figures. Explaining everything at the same depth is the usual failure of a drafted paper.
- Settle the mathematics before writing, and when the route changes, write the paper again as if you'd known the final route from the start, rather than revising the draft that kept the detours.
- A Lean development backing the paper doesn't set its outline: the paper explains the objects and the reasoning in its own order, and the formalization is there for a reader's doubts.

**The reader.**
- Cite prior work once and accurately, saying what it covers and what it still does better; don't retell how it proves things. Don't call a question open that someone has solved.
- The first pages decide whether the rest is read: a clarity problem on page 2 costs more than one on page 20.
- The abstract gives the question, one example, what was known and what you prove, and no term only the paper defines. The introduction says why the question matters before introducing tools, and gives the intuition for why the approach works. Every section opens with why it's there.
- Say what kind of thing each claim is: a theorem, a step of an algorithm, an experiment, a computer check.

**Definitions, types and examples.**
- Define every term that isn't standard before its first use, the abstract and introduction included. An undefined term makes a claim uncheckable.
- Give the type of everything: the set each variable lives in, the domain and the exact codomain of each map, what each component of a tuple is.
- Give an example of every notion that isn't standard, with concrete numbers, and non-examples: for a criterion with several conditions, an object failing each one alone.
- State every hypothesis, including the ones you're deliberately not making.
- Draw what can be drawn (graphs, small posets, regions, diagrams), next to the text describing it, with one running example drawn once and returned to. Tabulate small cases and bookkeeping.

**Notation.**
- One name per object from the start, a letter suggesting what it denotes and never the wrong type. One convention, kept.
- Don't name what's used once. Write tuple-valued maps out in full. Exclude degenerate cases in definitions rather than carrying them through every case analysis.

**Statements and proofs.**
- One lemma per statement, or numbered items, so each part can be cited; number everything displayed, and refer with `\\cref` to the exact item.
- Keep remarks out of statements, and write the final object in full once.
- Announce each direction of a proof. Prove the general case, or say plainly that you assume without loss of generality, and why it's no loss.
- "It suffices to consider…" is a claim, not a proof: treat every case. Spell out chains of equivalences one step at a time. Make heavy bookkeeping skippable, with a table of what it builds.

**What stays out.**
- Notes to a coauthor or the operator, checklist prose, and disclaimers carried over from working notes.
- Errors in others' work, unless the argument depends on them.
- Overstated claims about machine checking: say exactly what's formalized and what isn't.
"""
