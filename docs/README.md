# lup's docs

Each describes a module as it's built: what it's for, how to use it, and the reasons that aren't obvious. What lup is meant to be is `DESIGN.md`.

`lup docs <package>` shows a package's page, read from its code: what the package says it's for, then everything it offers, each by its docstring's first line. `lup docs lup` lists lup's packages, and `lup docs docs documenting-a-package` says how a page is written.

- `field-notes.md`: what was measured or read from a runtime's source, with its version and date.

Each module's doc is in its directory:
- `modules/lup/README.md`: lup's package, every module lup ships, and where a module's files live, lup's and a project's.
- `modules/lup/src/lup/core/README.md`: the core, every project's, and its submodules.
- `modules/lup/src/lup/core/declaration/README.md`: the declaration, what a project writes to say which modules it's made of, and its grammar.
- `modules/lup/src/lup/core/doors/README.md`: the doors a module's methods are reached through, who may call them, and a module's parts, made once where they run.
- `modules/lup/src/lup/core/testing/README.md`: promises, what a module promises and how the gate checks it, and the harness a promise reaches lup through.
- `modules/lup/src/lup/core/programs/README.md`: running programs, lup's one runner of them, and why its promises start real ones.
- `modules/lup/src/lup/core/programs/git/README.md`: git's companion, where every module asks git, how git is run, and what a store a room writes is read as.
- `modules/lup/src/lup/core/running/README.md`: running a project's modules: the plan the program on the operator's machine reads, what crosses between it and a container, and the program a container runs.
- `modules/lup/src/lup/core/told/README.md`: guidance, each module's sections of what a session is told at its start, the door they're written behind, rendering them, and the room they may take.
- `modules/lup/src/lup/core/shell/README.md`: the shell, the view door, the blocks a view answers and the kinds a module declares for them.
- `modules/lup/src/lup/machine/README.md`: what runs on the operator's machine, and who may call it.
- `modules/lup/src/lup/machine/sessions/README.md`: the sessions lup starts, each held by the machine in a room of its own.
- `modules/lup/src/lup/machine/rooms/README.md`: a session's room, what it holds and what it hides.
- `modules/lup/src/lup/core/command_line/README.md`: the command line, `lup <module> <name>`, the answerer its calls go through, and a project's own command.
- `modules/lup/src/lup/core/setup/README.md`: setting a repository up for lup, `lup init` and `lup new`, and what they write.
- `modules/lup/src/lup/core/lifecycle/README.md`: lup's machine started, stopped, restarted and read: `lup start`, `lup stop`, `lup restart` and `lup status`.
- `modules/lup/src/lup/core/store/README.md`: the store, the records modules keep their state as, the database keeping them, and the door every module keeps and reads them through (`lup.store`).
- `modules/lup/src/lup/core/roles/README.md`: path roles, what each file of a worktree is by its path, which every module reading files reads the same way.
- `modules/lup/src/lup/inbox/README.md`: the inbox, parties, concerns and piles, what's said between them, and where each stands.
- `modules/lup/src/lup/transcripts/README.md`: transcripts, every session's record read where the runtimes keep it, indexed with what the operator said through lup, and searched.
- `modules/lup/src/lup/core/runtimes/README.md`: the runtimes lup holds sessions on, behind one interface, and reading each one's records of its conversations as lup's model of one.
- `modules/lup/src/lup/gate/README.md`: the gate, the steps every module declares, run on a worktree's files, and a pass recorded by the files it passed on.
- `modules/lup/src/lup/landing/README.md`: landing a branch, the operator's review, what's on trial in what their lup runs, and accepting it onto the integration branch.
- `modules/lup/src/lup/review/README.md`: the review, what agents change while they work, recorded call by call in their own rooms.
- `modules/lup/src/lup/remote/README.md`: a room's `git push` and `git fetch`, carried out with the operator's credentials within what the declaration allows, and `git-remote-lup`, the room's side.
- `modules/lup/src/lup/github/README.md`: the tools sessions act on GitHub through, with the operator's own login, within what the declaration allows.
- `modules/lup/src/lup/private/README.md`: what never leaves under the operator's name, the list the machine alone holds, refused at `Publishing` and failed at the gate.
- `modules/lup/src/lup/core/publishing/README.md`: publishing, what's about to leave under the operator's name, told to every part hearing it before it leaves, which may refuse it.
- `modules/lup/src/lup/code_rules/README.md`: the code rules, what they catch and when each is told, the engine reading pyright's own tree, and `# lup:` comments.
