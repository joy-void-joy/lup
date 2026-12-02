# lup's machine's lifecycle

`lup start`, `lup stop`, `lup restart` and `lup status`: the machine started, stopped, started again and read, at the operator's own terminal.

```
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
```

They act on the machine itself: what starts it can't run on it, and nothing answers through it while it's stopped. So they're the core's (`Lifecycle`), declared as any command is, listed by help and printed as every answer is, and `lup` answers them in the process they're typed in, through the loader, before reading any declaration, as it answers `lup init` and `lup new` (`lup.core.environment.lifecycle`). A call reaching the core's part anywhere else is refused, naming it. They're the operator's alone: an agent in a room is offered none of them.

- **`lup start`** starts the machine at the commit the operator approved, saying each step and relaying its log as it comes up (`lup/core/command_line/README.md`, *Saying what it's doing*), and answers once it does; where it's running already, it says so and starts nothing.
- **`lup stop`**, the `stop` verb with nothing cited (`@lup.command(verb="stop", alone=True)`), asks the machine to end and waits until it has, its parts stopping each project's containers; where it isn't running, it says so. It refuses where the machine answers but no process of it is recorded, rather than guess which to stop.
- **`lup restart`** is `lup stop`, then `lup start`.
- **`lup status`** is a view: one line for the machine, running or not, the commit it runs, since when and its process, then what the machine's own `status` view says of each project and container, where it's running.

## Promises

`promises.py`: the operator's help lists them and an agent's doesn't, and the core's part refuses each. What starting and stopping do is the loader's, which no promise reaches; it was run by hand.
