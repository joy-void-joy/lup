# lup's package

Every module lup ships, in one distribution, `lup-agents`, imported as `lup`: the core, which every project holds, and the modules a project selects beside it (`DESIGN.md`, *Modules*).

## Layout

**Every module is the directory named after it,** its `name` with each `-` a `_`: `lup/core/`, `lup/machine/`, `lup/code_rules/`. Everything that serves that module alone is in it, so a module is one directory to read, to skip, or to move:
- its library side at its top, what code calling agents imports, with its `Module` in `module.py`;
- its submodules and parts, each a directory nested in it (`lup/machine/sessions/`), each saying what it's for in its `__init__.py`'s docstring, which its page opens with (`lup docs machine.sessions`);
- its promises, in each directory's `promises.py`;
- its environment side, `environment/` (or `environment.py`), what runs its parts and its programs, which its library side never imports;
- its TypeScript, each project of it a directory of its own with its `package.json`: its page side, `page/` (the dashboard is the core's, `lup/core/page/`), and any program it builds and runs, named after what it is (`lup/code_rules/engine/`).

**What many modules import is the module's that defines it,** most of it the core's: a session's events, heard by any module (`lup.core.doors.events`), and what any module declares for its sessions' rooms (`lup.core.running`). The module whose part acts on it (holding sessions, making rooms) imports it as the others do.

**`lup/__init__.py` is the front door,** which a project's declaration and a module's code import: `import lup`, re-exporting what they use from the core, and the gate's steps and landing. It's the one file at the top beside the modules' directories.

**A module with libraries of its own** gets an extra of this distribution named after it (`lup-agents[realtime]`), so a project not selecting it never installs them; a model or a tool it needs is fetched where it first runs, never at install, as the code rules build their engine. None has one yet: every library lup's modules use is the core's.

**A project's package follows the same rule** under its own name: the module `lup new` writes, named after the project, is the package itself (`story_reader/`), the directory named after it, and the project's other modules are directories in it (`harmon/discord/`). A module that turns out to be general moves into lup as its directory, its imports renamed (`harmon.discord` to `lup.discord`).

Held by the gate: an import contract in `pyproject.toml` keeps every module's library side from any environment side, written as patterns so a module added later is held without being named, two more keep a promise to the front door, the harness (`lup.core.testing`), modules' packages and the core's submodules' (`lup/core/testing/README.md`), and a promise of the core's holds every module of lup's to the directory named after it (`lup.core.declaration.promises`, *Layout*).

lup declares itself as any project does, in `lup_declaration.py` at the repository's root, and its gate checks the promises of the modules that resolves to.

## Modules

- **The core** (`lup/core/`, `Core`), which every project holds and can't drop: the declaration and its grammar, the doors, running a project's parts, promises, programs, guidance, the shell and the dashboard's page, the command line, setting a repository up, the machine's lifecycle at the terminal, the store, the runtimes, and publishing. `lup docs core`.
- **The inbox** (`lup/inbox/`, `Inbox`, typed `lup inbox …`), a module of its own the core requires: parties, the concerns they hold, what's said between them, and where each stands, kept in the store. `README.md` there.
- **The machine** (`lup/machine/`, `Hosting`, typed `lup machine …`), a module of its own the home repository selects: the parts that run on the operator's machine, starting every container behind the same walls, carrying calls, keeping approvals and secrets, brokering credentials, holding sessions (`sessions/`) and making their rooms (`rooms/`). Its class is `Hosting` because `Machine` is the party a call the machine makes itself is by. `README.md` there, and in each part's directory.
- **The gate** (`lup/gate/`), among lup's default modules: the steps every module declares, run on a worktree's files where `lup check` is typed, and a pass recorded by the files it passed on. `lup docs gate`.
- **Landing** (`lup/landing/`), among lup's default modules, needing the gate: an agent landing their branch for the operator's review, what's on trial in what the operator's lup runs, and accepting a branch onto the integration branch. `README.md` there.
- **The review** (`lup/review/`), among lup's default modules: what agents change while they work, each call that changed their worktree recorded in their session's own room, for the operator to follow and mark. `lup docs review`.
- **Remote** (`lup/remote/`), among lup's default modules: a room's `git push` and `git fetch`, carried out with the operator's credentials within what the declaration allows, and `git-remote-lup`, the room's side of it, its environment side. `README.md` there.
- **GitHub** (`lup/github/`), among lup's default modules: the tools sessions act on GitHub through, with the operator's own login, within what the declaration allows. `lup docs github`.
- **Private** (`lup/private/`), among lup's default modules: what never leaves under the operator's name, refused at `Publishing` and failed at the gate. `lup docs private`.
- **Transcripts** (`lup/transcripts/`), among lup's default modules: every session's record on the machine read where the runtimes keep it, indexed with what the operator said through lup, and searched (`lup transcripts search`). `lup docs transcripts`.
- **The code rules** (`lup/code_rules/`), a module a project adds, not among lup's default modules: patterns rarely the right choice, read with pyright's own tree through an engine built where it first runs, told after each write in a session's room and checked by the gate's `rules` step, and the `# lup:` comments every module reads. `lup docs code-rules`.
