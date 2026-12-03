# Setting a repository up

`lup init` sets lup up in a repository that exists; `lup new <name>` makes one, set up for lup, from a template. Both are the core's commands, typed at `lup`'s top level, the operator's alone, served by the core's part `Setup` (`part.py`); what they lay in a project is its template's (`templates.py`). Nothing of lup is copied into a project but its template: it depends on lup's core, and its declaration selects lup's modules and its own.

## Where they run

They're lup's own program acting on the operator's machine, writing their files and running their git and uv, never a project's code. So `lup` answers them in the process it's typed in, as the operator, over every module lup ships, before it reads any declaration or reaches lup's program on the machine (`lup.core.environment.command_line.main`), and they read nothing of a repository's declaration but whether its file is there.

Each takes everything as arguments, where it's typed unless `--directory` says otherwise, and answers what it did as a model (`SetUp`), which the command line prints as JSON: the worktree's root, the declaration written, whether the gitignore line was added, the dependency on lup's core, the project's own modules its template laid, the programs lup's other parts run that aren't there, and whether the operator's lup was told of the repository, and why not.

## `lup init`

In the worktree of a repository (`RepositoryLayout.located`, git finding its root from the directory):
1. **lup's core, as the project's dependency,** added by `uv add`, never by editing its `pyproject.toml`, locked and synced into no environment (`--no-sync`): uv would otherwise sync the one `UV_PROJECT_ENVIRONMENT` names, which, under `uv run`, is the environment `lup` runs in, not the project's, whose first `uv run` makes its own; where it has none, `uv init --bare` writes one first, holding nothing else, so nothing lands among the project's own files. It's added first, since uv may refuse it (a project on an older Python), and then nothing else is written.
2. **Its declaration,** `lup_project.py` at the root, or the file `[tool.lup]` names, binding the modules picked (*Modules*), lup's defaults unless another preset is named (`Project()`). A declaration already there is never overwritten: `init` refuses, writing nothing.

It makes no module of the project's own, unless a template is named (`--template`, `none` unless given): then it lays the template in the repository, as `new` does (*Templates*), refusing with nothing written where a file it lays is there already; `empty` names its module after the worktree's root, and a template laid as a tree brings its own declaration in place of the one `init` writes.

Until lup's releases are published (#23), the dependency is the core from GitHub at the commit of the lup running `init`: the commit an install from git records (`direct_url.json`, PEP 610), or, where the core is installed from a directory, as lup's own workspace installs it, that checkout's `HEAD`, which git gives. An install from an index records no commit, and `init` refuses.

Once the repository is set up, `lup` registers it with the operator's lup, so the dashboard lists it: it sends `hosting register` (the repository named after its main worktree, its shared git directory, its declaration) to lup's program on the machine, over the socket `LUP_CALLING` names, else the machine's own, started first where nothing answers there (`lup.core.environment.setup`). That's `lup`'s, on the environment side, not the part's: a part's code reaches no command of the machine's. Without podman no machine runs, and nothing is registered; the answer says whether it was, and why not (`registered`, `unregistered`).

## `lup new <name>`

Makes `<name>`'s directory, then:
1. a git repository there (`git init`), its own even inside another's worktree;
2. a uv workspace (`uv init --bare --no-workspace`), its root named `<name>-workspace`, holding no code of its own, the Python versions lup's core runs on, and a `.gitignore` of its environment and Python's bytecode;
3. what `init` writes, and what its template lays (`--template`, `empty` unless given), its declaration selecting the modules picked (*Modules*) and the template's;
4. the template's modules as members of the workspace (`uv add --workspace`), and the dev group checking their promises: `pytest`, and lup's core with what checking promises needs (`lup-agents[environment,dashboard]`, the harness importing the dashboard's server), so `uv run pytest` checks them from the first day.

A name is lowercase letters and digits, words joined by `-`. From `empty`, whose module takes the project's name, it's refused, with nothing written, where it would shadow: the core's, one of the core's tools, commands and views (`lup` would type the module and the command alike), a Python keyword, or a package Python finds already. A directory there already is refused too, and so is a template the core doesn't offer. A step failing after the directory is made removes it.

## Templates

A template is a project to start from (`Template`, `templates.py`), offered by its name and a line saying what it is: the question `lup new` and `lup init` ask offers the core's (`Core.templates`), in order, which a layer changes as any field. It lays in a project its files, its declaration, the lines its `.gitignore` adds to the project's, and its own modules, each a member of the project's workspace (`Laid`):
- **`empty`,** the first and the one `new` starts from, is a module of the project's own named after it, with nothing in it (`skeleton.py`): `modules/<name>/`, laid out as lup's own modules are (`modules/lup/` is the model), a `pyproject.toml` naming the distribution `<name>`, depending on lup's core; its package under `src/`, `<name>` with each `-` a `_`, its `Module` subclass at the top (`story-reader`'s is `StoryReader`), with the docstring lup shows it by; its promises in `promises.py`, one scenario; and its `README.md`. It's written after the project's name, so no tree holds it.
- **Every other** is a tree laid out as the project it makes (`copied`), copied as it is, byte for byte, but what running its code leaves there (`passed_over`, Python's bytecode): its declaration (`lup_project.py`), its modules under `modules/`, keeping their own names whatever the project's, and whatever else it holds. Those lup ships are under `shipped/` here (`layout.py`), real code in lup's repository, so lup's gate checks them as it checks the core, and a change to lup that breaks one fails there rather than at a `lup new`: `lup new` runs from the installed `lup`, which is the core's package alone, so a template it copies is in it.
- **`maths-papers`,** lup's first shipped template: agents writing maths papers in LaTeX, each a run, a session of the project's own room started by the project's command with its topic, which the operator reads in the project's dashboard statement by statement, Lean checking what links to a proof (`shipped/maths-papers/modules/papers/README.md`).

## Asked at a terminal

Typed at a terminal with words left out, each asks what's missing, vite-style (`lup/core/command_line/README.md`, *Asking*): `new` its name, its template among the core's, then its modules; `init` whether to lay a template too, `none` first, then its modules, where it writes its declaration (`none` or `empty`). The words each offers are the core's fields, read where the plan is made (`Ask(…, among=…)`), so a template or a preset a layer adds is offered too.

## Modules

What a declaration lup writes selects is picked by name (`--modules`): a preset among the core's (`Core.presets`, `presets.py`), in the order offered, which a layer changes as any field, or `custom`, picking each (`--picked`). A preset names the modules it selects beside the core and what it requires, which every project holds: `lean` none, `default` none at all, for lup's defaults as they change. `custom` offers every module lup ships but the core's own, those lup selects by default ticked; where none are picked, lup's defaults. So `lup` answers `init` and `new` over every module lup ships (`Modules.all()`).

`default` writes `Modules.default()`, which follows lup's defaults as they change; any other writes `Modules.only(…)`, each module on a line of its own, imported from where its class is defined, in the order lup lists them, so what was picked stays picked. A preset the core doesn't offer, a module lup doesn't ship, one picked without a module it requires (`landing` without `gate`) or whose parts its parts call (`github` without `remote`), and modules picked for a template laid as a tree, which brings its own declaration, are refused with nothing written.

## What they need

`Setup` declares git and uv as programs (`Program`), with what lup runs each for and how to install it, and runs them through those fields, so a promise stands each in. Both are optional, so a project's container without them still starts its other parts: where either isn't there, `Setup` isn't made, and `init` and `new` are refused before anything runs or is written, saying how to install it (`Program.checked`, before a part starts). Both also check the programs lup's other parts run, the core's and the machine's, and say which aren't there or aren't at a version they take (`missing`): podman, which runs a project's parts in containers, among them. None of those stops `init` or `new`.

## Promises

`promises.py`, through the harness, each in a temporary directory, git and uv stood in for: `init` writes a declaration that loads and resolves to lup's defaults, and adds the core pinned to a commit; never overwrites a declaration; writes nothing where uv refuses the core; says which optional programs are missing; `new` makes a project whose every Python file compiles and TOML file reads, whose declaration loads and selects its own module, a member of its workspace; a name `new` can't take, a template the core doesn't offer, and a missing git or uv, refuse with nothing run or written; `new` from a template's tree lays it as it is but Python's bytecode, its declaration selecting its modules, its `.gitignore`'s lines among the project's; `init` given a template lays it beside what's there, and refuses where a file it lays is there already, with nothing written; `init` from `empty` names its module after the worktree's root; `new` typed with its words left out asks its name, its template among the core's, a layer's among them, then its modules, the core's presets and `custom`, and with `custom`, which of lup's modules, its defaults ticked; the declaration `init` and `new` write selects the preset's modules, lup's defaults, or those picked, the core and what it requires among them; and a preset the core doesn't offer, a module lup doesn't ship, and modules picked for a template's tree are refused with nothing written.
