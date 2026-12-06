# Sessions

Every session is started and held by lup itself (`DESIGN.md`, *Sessions*), each in a room of its own (`lup/machine/rooms/README.md`), on Claude Code or Codex behind one interface (`lup/core/runtimes/`). You talk with a session in its buffer in the dashboard. A terminal takes it over and gives it back. Two of the machine's own parts (`Hosting`, `lup/machine/README.md`) hold them: `Sessions` (`part.py`), which holds every session, and `Rooms` (`lup/machine/rooms/`), which makes their rooms. So wherever the machine runs, from the home repository or from the installed `lup` (`lup/machine/installed.py`), it starts sessions. Its library side is the session's events (`events.py`) and what crosses between the machine, a session's holder and its room (`held.py`, `said.py`).

## Starting, and what's kept

`lup spawn tab-fix --prompt "fix the tabs"`, typed in a worktree of a project that's running (`lup machine open`), starts a session called `tab-fix` on that project, its first turn those words; without `--prompt` it starts idle, and `lup tell @tab-fix …` says the first thing as any later one. `--runtime`, `--worktree` and `--start` say on which runtime it runs and where it works, a new worktree on a branch of its name by default. `spawn` is a verb the machine declares, run with nothing cited (`lup/core/command_line/README.md`, *Verbs*). `--room project` starts it on the project's project side instead of in `dev` (`lup.core.declaration.rooms`): a room the project doesn't declare is refused. A session in `dev` works on a new branch from `--start`, `dev` by default; one on the project side on a new branch from the commit the project runs, and is refused a `--start`. `lup machine begin` starts one in `project`, its first turn `--prompt`, called after the room and a number unless it's named (`project-1`), as the project's own command does typed alone (`lup/core/command_line/README.md`, *A project's own command*). The project's own code starts one through the service `Sessions.spawned`, by `Codebase`, in its room `project` unless it names another, and is given the session's agent. An agent starts one with the `spawn` tool, in their own room unless they name another: they're its spawner, under whom the inbox keeps it, and they're told when it ends. A session is kept for good once started: its project, its room, its runtime, lup's id for it (a UUID, its own agent's, `lup.Agent.of`) and the runtime's own, its worktree and its name. A session that's ended is still kept, and a reply starts it again with its whole conversation. `lup interrupt @agent` ends the turn under way. `lup stop @agent` lets the turn finish, then ends its runtime and its room, and what its agent held reads as in `No agent`. It says which it did: ended a session running, or, for one stopped as it was idle, ended its agent alone; it refuses one ended already, until a reply starts it again. Both are verbs on the agent, which the inbox's block of them offers, as the machine declares (`Hosting.offers`), so their keys on that block do the same; `interrupt` is a verb the machine declares itself.

At most 32 sessions run at once, 16 of one repository (`Hosting.most_sessions`, `most_sessions_per_repository`). That's against a loop of spawns, not a budget.

## Holding

Something has to keep a runtime's process alive, write the operator's words into it as turns, and read what it says. Whatever does can speak to the agent as the operator, and the machine is replaced whenever the operator approves a new commit of lup. So each session has a holder: a process of its own on the operator's machine, started by the machine (`python -m lup.machine.environment.sessions.holder start`, with the machine's own Python, so a holder is always the code of the machine that starts it), that outlives the machine. It's the machine's own code, from the commit the operator approved.

A holder listens on two sockets:
- **One in the room's own directory** (`/run/lup/session.sock` in the room). The room's first program connects to it and runs the runtime on that one connection (`lup.machine.environment.sessions.connected`). The holder then closes the socket. Another process of the operator's can reopen a pipe through `/proc/<pid>/fd/0` and write a turn, but not a socket. Since the room's first program connects before anything else in the room runs, nothing in the room can type a turn as the operator (`docs/field-notes.md`, *A session held with no terminal*).
- **One only the machine reaches,** in its own directory in memory. There the machine tells the holder to start a turn, interrupt, end, or say where its session stands (`Order`, `Standing`).

The holder speaks the runtime's own protocol (`Holding`): Claude Code's stream-json, or Codex's `app-server`. It ends once its runtime closes the connection.

## Hooks and tools

A session's runtime runs lup's hook command at each of its hooks (`lup.machine.environment.sessions.hook`), and lup's tool server over MCP (`lup.machine.environment.sessions.tools`). Both run in the room from the machine's own lup, mounted read-only, and both call out through the room's socket, which vouches for the session's agent (`lup/machine/README.md`, *Carrying*). So they behave the same whether lup holds the session or a terminal does.

The hook command reads nothing of its payload. The machine reads it with the session's runtime as one of lup's events (`hooked`) and answers what the runtime prints. A subagent's call to lup's own tools is stamped at its start with their conversation, which the tool server takes out and sends as the call's `conversation`. Every tool also has its command line, `lup <module> <tool>`, through the same socket.

## Events

A session's runtime's hooks are lup's events, the core's (`lup/core/doors/events.py`), since every module may hear them: a session started, resumed, forked, cleared or compacted (`SessionStarted`); a turn started; a call about to run (`CallStarting`), which lists the files a file tool writes; a call finished; a turn ended; a subagent started or ended; the session ended. Each carries the agent whose conversation it's of. A module's methods hear them through `@lup.on`, each imported from lup's front door (`from lup import CallFinished`), which a promise may import.

Each reaches every part of the project whose methods run at it (`@lup.on`), wherever it runs: in the project's containers, and, for a part run in each session's room (one holding nothing, `lup/core/doors/README.md`), in the session's own room, whose first program starts them from the worktree's own code beside the runtime (`Carrying.heard`). At a session's start, a turn's start, a call's start and a call's end, what they answer is told the agent beside the hook; at a call's start, a refusal refuses the call. What waits for the agent in the inbox is told at each of them but a call's start: told there, it would reach the model only once the call returns, and a call waiting on the inbox (`wait_inbox`) would hold on news its own start took. A subagent's conversation ending is said to the inbox (`agent_ended`), with whether their runtime tells the session of it itself (`Runtime.tells_subagent_ends`), and the inbox tells their session's own conversation of the end. Any later event of theirs says they're running again (`agent_started`), since a runtime may say their conversation started only as it's made: Codex fires `SubagentStart` once per subagent and `SubagentStop` at each of their turns (`docs/field-notes.md`, *A Codex subagent's turns*).

## Idle, and starting again

A sweep looks at each session running every two seconds (`swept`):
- one whose holder is gone is taken for stopped, its room stopped;
- one idle past `Hosting.session_idle` (an hour, about as long as the runtime's prompt cache) is ended.

## Promises

`promises.py`, through the harness, the holder and podman stood in for as each promise scripts them.
