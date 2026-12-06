"""The gate: what a branch passes before it lands, every module's steps run on a worktree's files.

`lup check` runs every step the worktree's declaration selects, each from the
worktree's root, every one even after one fails, so one run shows every
failure. A step is a program and its arguments, passing where it ends with
status 0. Any module declares its own as a field, and a project drops, edits or
replaces any of them as it would any selection:

>>> from lup import Module, Step, Steps
>>> class Notes(Module):
...     '''Notes that must hold together.'''
...
...     name = "notes"
...     steps: Steps = Steps.of(Step(name="notes", command=["notes", "check"]))

`Gate` is a module of its own among lup's default modules, so a room leaving the
code's checks out, a playground's, drops it. Its decisions:
- **It runs where it's typed,** in the room, on the worktree's files and in its
  environment: the project's own containers run the commit the operator
  approved, never the branch.
- **A pass is recorded by the files it passed on:** the tree git would commit
  the worktree as, every file it doesn't ignore, and the repository's own
  layer of the declaration, from outside it, which changes what runs; never
  the machine's layer, which no container is lent (`checking.keyed`). It's kept in the repository's git
  directory, which every worktree and room shares, so the same files checked
  again anywhere, or landed, run nothing; `--again` runs them anyway.
- **Only the whole tree keys a pass,** never the files a step says it reads: a
  step listing its sources can leave out one it reads, and would pass on what
  it never saw change.
- **What a step finds without failing anyone,** a flaky check or a slow one, it
  tells the gate (`tell`), which keeps it with the run, shows it where the
  branch is reviewed, and files it as a friction of whoever lands the branch.
"""

from lup.gate.findings import Finding, tell
from lup.gate.layout import GateLayout
from lup.gate.steps import Step, Steps

__all__ = ["Finding", "GateLayout", "Step", "Steps", "tell"]
