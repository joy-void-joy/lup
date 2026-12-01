"""lup's code rules: patterns that are rarely the right choice, told to an agent as they write them, and `# lup:` comments, read with pyright's own tree.

A regex, a tuple as a record, `Any`, a second library for a job: each rule
catches a choice where it's written, since other code gets built on it, says
the mistake it prevents and where it steers instead, and is kept, where its
concern doesn't hold, by an `ignore` that goes to the operator (`DESIGN.md`,
*Keeping the operator in the loop*). A project adds `CodeRules`, which isn't
among lup's default modules, and drops a rule with its reason:

>>> from lup.code_rules import CodeRules, Rules
>>> rules = CodeRules(rules=Rules().drop("elif", why="our dispatch reads better as chains"))

Each rule's category (`reports.Category`) says when it's told and whether the
gate fails on it. Its decisions:
- **The rules read pyright's own typed tree,** through an engine compiled
  against pyright's source (`engine/`), so `tuple-shape` sees through an alias
  and `string-split` tells `str.split` from `shlex.split`. The package carries
  the engine's sources, never a build: it's built where it first runs, in the
  repository's git directory every worktree shares (`engine.py`).
- **One check decides whether a finding stands,** lup's, pyright's and ruff's
  alike, each kept by an `ignore` naming its rule (`checking.py`), so the gate
  runs no `ruff check` or `pyright` of its own, which would fail on what an
  `ignore` keeps.
- **Told right after a write,** in the session's own room, by an engine kept
  running for the worktree, so a check costs what pyright's re-check of the
  files written does (`telling.py`).
- **`# lup:` comments are calls,** read with Python's own tokenizer and parser
  (`reading.py`): `ignore`, `defer` and anything else a note. One written
  wrong is `Malformed`, never read as a note, so it can't sit there doing
  nothing.
"""

from lup.code_rules.directives import Defer, Directive, Ignore, Malformed, Note
from lup.code_rules.reading import (
    Deferrals,
    Reworded,
    changed_deferrals,
    deferrals_changed,
    read_directives,
    typescript_directives,
)
from lup.code_rules.reports import (
    Examples,
    FileReport,
    Finding,
    Flagged,
    Position,
    RuleInfo,
    Span,
)

# The module, imported as it's first used: its promises, which it imports as
# it's defined, import this front door, and find it whole.
lazy from lup.code_rules.module import CodeRules, Exempt, Rules, Tests

__all__ = [
    "CodeRules",
    "Defer",
    "Deferrals",
    "Directive",
    "Examples",
    "Exempt",
    "FileReport",
    "Finding",
    "Flagged",
    "Ignore",
    "Malformed",
    "Note",
    "Position",
    "Reworded",
    "RuleInfo",
    "Rules",
    "Span",
    "Tests",
    "changed_deferrals",
    "deferrals_changed",
    "read_directives",
    "typescript_directives",
]
