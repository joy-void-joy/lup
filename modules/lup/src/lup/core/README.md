# The core

The module every project holds: what every project has, packaged as submodules, which a project changes or replaces as it would any module but can't drop (`DESIGN.md`, *Modules*). It's lup itself, so its commands are typed at `lup`'s top level (`lup init`, `lup start`), and what a project and a module use of it is re-exported by lup's front door (`import lup`, `lup/__init__.py`).

## Layout

- **`Core`** (`module.py`), the module itself, listing its submodules' parts and promises. The front door imports it when it's first used, since its promises import `lup`.
- **The bases every model starts from** (`types.py`) and the root of lup's errors (`errors.py`, `LupError`).
- **One directory per submodule,** each with its own `README.md`: its library side at its top, its promises in its `promises.py`.
- **Its environment side** (`environment/`), what runs a project's declaration and its modules, one module or package per submodule, named after it: nothing on any library side imports it.
- **The dashboard's page** (`page/`), its TypeScript, built by the machine from the commit it runs (`lup.core.shell.pages`).

## Submodules

- **The declaration** (`declaration/`, `environment/declaration.py`): what a project writes to say which modules it's made of, the grammar every module's parts are written in, and loading and resolving it.
- **The doors** (`doors/`, `environment/doors.py`): what a module's methods are reached through (`@lup.tool`, `@lup.service`, `@lup.command`, `@lup.on`), the parties who may call them, lup's events (a part's start and stop, and a session's), the parts a module is made of, each made once where it runs, holding what it holds, and starting, calling and stopping them.
- **Running** (`running/`, `environment/running/`): a declaration's plan, which the program on the operator's machine reads rather than running it, what a module declares for its sessions' rooms (`Packages`, `SecretFiles`), what crosses between the machine and a container, the program a container runs, and the loader the installed `lup` runs.
- **Promises** (`testing/`, `environment/testing/`): what a module promises (`@lup.invariant` and `@lup.scenario`), the harness a promise reaches lup through, and checking them, with the pytest plugin the gate runs them through.
- **Programs** (`programs/`): running a program, lup's one runner of them, which every module's code uses: to its end, on an event loop, or beside its caller; and its companion for git (`programs/git/`), which every module asks git through, each question a method reading git's answer into a model. `README.md` in each.
- **Guidance** (`told/`, `environment/told.py`): the guidance door (`@lup.guidance`), each module's sections of what a session is told at its start, written in Python, rendering them in the declaration's order, and the room they may take under the smallest runtime's ceiling.
- **The shell** (`shell/`, `environment/shell/`): the view door (`@lup.view`), the blocks a view answers, the kinds a module declares for them, and answering a view; the dashboard that draws them, its page built in a container.
- **The command line** (`command_line/`, `environment/command_line.py`): `lup <module> <name>`, running a module's tools, commands and views by name as whoever types it may, the answerer its calls go through, and a project's own command.
- **Setting a repository up** (`setup/`, `environment/setup.py`): `lup init`, setting lup up in a repository that exists, and `lup new <name>`, making one with a module of its own, the operator's commands at `lup`'s top level, run where they're typed.
- **The lifecycle** (`lifecycle/`, `environment/lifecycle.py`): `lup start`, `lup stop`, `lup restart` and `lup status`, lup's machine started, stopped, started again and read at the operator's own terminal.
- **The store** (`store/`): the records every module keeps its state as, the kinds a module declares them in (`Recorded`), the database keeping them, and its door (`lup.store`), every module's code keeping and reading its records through the core's `Store` part, in the store's own process.
- **Path roles** (`roles/`): what each file of a worktree is by its path, production, a test, docs, data, generated, scratch, protected or the operator's, as the modules declare it (`PathRoles`), read the same way by every module reading files, and `lup role` and `lup roles`.
- **The runtimes** (`runtimes/`): Claude Code and Codex behind one interface, each one's hooks read as a session's events, and its records of its conversations read as lup's model of one, which the dashboard's buffer and transcripts read.
- **Publishing** (`publishing/`): what's about to leave under the operator's name, told to every part hearing it before it leaves (`Publishing`), which may refuse it.
