"""lup's machine's lifecycle: `lup start`, `lup stop`, `lup restart` and `lup status`, the machine started, stopped, started again and read at the operator's own terminal.

    $ lup start
    lup: starting the machine at 0810411
    lup: syncing its environment
    lup's machine is up, at 0810411, in 41 s
    $ lup status
    lup's machine  running · at 0810411 · since 2026-12-01 04:44 · pid 590860
    lup-next.git runs 0810411
      lup-lup-next.git-project-3, running: what it prints is in …
    $ lup stop
    lup: stopping the machine at 0810411 (pid 590860)
    stopped lup's machine, at 0810411

`lup restart` is `lup stop`, then `lup start`. Its decisions:
- **`lup` answers them in the process they're typed in,** through the loader,
  before reading any declaration, as it answers `lup init` and `lup new`
  (`lup.core.environment.lifecycle`): they act on the machine itself, so what
  starts it can't run on it, and nothing answers through it while it's
  stopped. A call reaching `Lifecycle` anywhere else is refused, naming it.
- **They're the core's commands all the same,** declared as any command is,
  so help lists them and their answers print as every answer does.
- **They're the operator's alone:** an agent in a room is offered none of
  them.
"""

from lup.core.lifecycle.part import (
    Lifecycle,
    MachineDown,
    MachineRunning,
    MachineStarted,
    MachineStopped,
    Nothing,
)

__all__ = [
    "Lifecycle",
    "MachineDown",
    "MachineRunning",
    "MachineStarted",
    "MachineStopped",
    "Nothing",
]
