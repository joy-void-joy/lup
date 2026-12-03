# The command line

One command line for developing with lup, the one universal interface: `lup <verb> <thing>` does to a thing what its block offers under the verb, as the verb's key does on the dashboard; `lup <module> <name> …` runs any of a module's commands and views reached by no verb, by name, as whoever types it may, and the core's are typed without its name (`lup init`), since the core is lup itself; `lup tool <name> …` calls a tool. A project's own command (`harmon …`) is the same command line over the modules the project gives it. Its library side (`lup.core.command_line`) is what typing does: parsing words into a call that crosses (`lup.core.running.wire`), handing it to an answerer, and printing the reply. Answering in this process, `lup`'s own script and a project's are the environment's (`lup.core.environment.command_line`).

## Typing

`lup jot jot-down "milk" --tags=shop --loud` runs the method `jot_down` of the module `jot`: a method's `_` is a `-`, typer's way. The fields of the model it takes are its arguments and options:
- a field with no default is an argument;
- one with a default is an option, named for its alias, else its name (`--dry-run` for `dry_run`), left out where it isn't given, so the model's own default applies;
- a `bool` is a flag, a `list` is repeated (`--tags=a --tags=b`), and a field limited to some words takes one of them;
- a field a word can't say (a model, a mapping) is written as JSON;
- a field's docstring is its help, as it's its description in the model's JSON Schema (`lup.core.types`), and the method's docstring is the command's.

**What's filled from where it's typed.** A field typed `lup.Repository` names a repository: typed, it's `-r` or `--repository`; left out, it's the repository whose worktree the command line is typed in. A field typed `lup.Common` is where git keeps a repository, its common git directory: left out, the one of that same worktree. A field typed `lup.Declaration` is a repository's declaration, relative to its root: left out, the one that worktree's `pyproject.toml` names (`[tool.lup] declaration`), so `lup machine register` and `open` read `lup_declaration.py` in lup's own repository with nothing typed. Outside any worktree, either left out is refused as the words are read, saying to name it. So nobody types the repository they're standing in, and the method always gets one: the dashboard's block offering a command gives it. The mark is in the field's JSON Schema (`lup.core.command_line.filled`), so the command line reads it from the plan, as it reads every field; what it's typed in (`TypedIn`) is the `lup` script's to say, from the worktree it finds (`lup.core.environment.command_line`), and a promise's to choose (`Started.typed(…, typed_in=…)`).

**One module at the top.** A command line types one module's methods at its top level, without the module's name, and every other module's under its name: `lup`'s is the core (`lup init`, `lup note …`, `lup machine open`), a project's own command's the first module it's given. So no module is named as one of the core's tools, commands and views is typed, which `lup` would type alike: resolving a declaration refuses one, naming it and the method, and lup's program on the operator's machine refuses a plan holding one (`Plan.shadowed`). A method's name and a module's are compared as they're typed (`lup.core.running.plan.typed`).

A command takes everything as arguments: one missing is refused as the words are read and nothing runs, but where it's asked at a terminal (*Asking*), so an agent or a test typing it fails rather than hangs. Words starting with `-` that aren't options go after `--`.

**Asking.** A field a command's model marks to be asked is asked at a terminal where the words leave it out, vite-style, through `questionary` (`asking.py`): `Annotated[str, lup.Ask("What's it called?", hint="e.g. maths-papers")]` asks for words, a hint under the question; a field limited to some words is a list to pick from, each beside what it means (`choices`), or those a field of the command's module lists, each entry by its name and description (`among="templates"`), or the project's modules it may go without (`among="modules"`), filled in where the plan is made, so a layer adding one adds it to the question; a list of them, boxes to tick; a flag, yes or no; and one asked only after other fields' answers says so (`when`, a list of words for any of them). A field typed `lup.Hidden` is asked hidden, by its description, and, where standard input isn't a terminal, read from it, so a secret is never typed on a command line. Fields are asked in their model's order, the call made with the answers once all are in. Typed in full, nothing is asked; with `--json`, or where standard input or output isn't a terminal, as an agent's and a script's never is, nothing is asked either, and a field the command needs is refused at once. `@lup.command` is as it is: what's asked is said where the field is, so the dashboard can draw the same questions. A promise answers them from a script (`Started.typed(…, answers=Answers(…))`).

**Tools** are an agent's door, typed under `tool` by whoever may call them (`lup tool concern …`), never at the top level nor under their module's name.

## Verbs

What someone does to a thing is said in one vocabulary, the same on the command line and the dashboard: a verb (`lup.Verb`), a word and a key, which a module declares as it declares a fold kind, the core's being `show`, `done`, `decline`, `toggle`, `tell` and `seen` (`lup.core.shell.kinds`). A command offered under a verb (`@lup.command(verb="done", says="clear it")`) isn't typed by its name: a block offers it, given what it takes, and `lup <verb> <thing>` reaches it there.
- **A thing is cited** as `@` cites it, `@12` an item or a concern, `@dashboard-usable` an agent, `@frictions/keys` a pile, in the repository the worktree's, else the one `-r` names. The view showing what's cited (`Inboxes.cited`) answers its block, with what it offers under each verb, and the command line runs the offer under the verb typed, given what the block gives it: so one block says what `done` does to a concern and to a landing, for the dashboard's key and the command line alike. A verb the block offers nothing under is refused, saying what it offers.
- **What's said with a verb,** the words typed after the thing, goes to the field the offered command takes words in (`lup.Words`): a comment's words for `tell`, a reason for `decline`. A command taking none refuses words, and nothing runs. `tell` sends what's said as a comment on the thing, as one written on its block does, and `--lines 10-12` quotes those lines of it.
- **`show`** runs nothing: it prints the view the thing's block opens, a concern whole or a party's buffer, or the thing's own blocks, each line of a text numbered as `--lines` counts it.
- **A module offers on a party another module's block shows** what it declares in its `Offerings` (`lup.Offering`): a command of its own, under its verb, as the machine (`Hosting`) offers stopping an agent's session on the inbox's block of the agent (`lup stop @agent`). The command's model takes the party in one field typed as one (`agent: lup.Agent`), which says what it's offered on; the block showing a party of that class offers it, given the party, until the party has ended. Two modules offering one verb on one party's class are refused as the declaration resolves.
- **With nothing cited,** a verb runs the command marked as what it does alone (`@lup.command(verb="check", alone=True)`), done to where it's typed or to lup's machine: `lup check` runs the gate on the worktree, the gate declaring the verb. A project has at most one such command for each verb, and a verb with none refuses `lup <verb>` alone.

Resolving a declaration refuses a command offered under a verb no module declares, two commands a verb runs alone, and a verb, a module or `tool` typed as another of them is (`lup.core.environment.declaration.verbed`).

## What it prints

No module writes what's printed: one printer does (`printing.py`), from what a call answers.
- **A view** prints its text form (`Blocks.text`), what the operator sees said in lines.
- **A command** prints the line said of what it did: its answer is a `lup.Done`, its data and a one-line template over its fields (`lup/core/doors/README.md`), said where it's answered, a `Done` it holds said in a line under it.
- **`--json`,** on every command and view, prints the answer's data instead: a `Done`'s fields, a view's blocks.
- **A tool** prints what it answered, words as they are and a model as its JSON.
- **A refusal** prints its reason on standard error, after the command line's name.

In a terminal, each is drawn as the dashboard draws it: a span in its tone, a fold's marker in its kind's colour, how a block stands in its meaning's colour, from the looks the plan carries, in the terminal's own palette, by name, so they follow the operator's theme; a refusal in red, and what lup itself says beside an answer (the machine started, the dashboard opened) set back. Piped, as an agent's always is, it's the same text, plain: one walk of the blocks (`Blocks.runs`) makes both, so colour only adds to what an agent reads. Its exit status is 0 where it ran or showed help, 1 where the call was refused, and 2 where the words didn't parse.

Help lists each command, view and module by its summary, its docstring's first line, standing alone, 60 characters at most, which its door, or the module as it's defined, holds it to, so no line of help is cut off.

## Who calls, and what they may run

Who calls isn't the command line's to say. It hands each call to an answerer (`Answerer`), which says who the calls are by and offers the project's plan (`offered`), then sends each call and returns its reply (`answered`). The call itself carries no `by`: whoever carries it adds one. The command line offers, and `--help` lists, only what the plan's doorways let that party call: the operator's commands in their terminal, an agent's tools and the commands and views their `by` admits in their room. `lup --help` lists the core's methods the party may run and the other modules with something they may run, and `lup <module> --help` lists that module's.

Its help is typer's rich layout where it prints to a terminal, as the operator's command line does, and plain where its output is piped, as an agent's always is.

It builds its parser from the plan alone, the JSON Schema of what each method takes (`lup/core/running/README.md`, *The plan*), never from the modules' code. That lets the program on the operator's machine answer a terminal there from a plan made in a container, so a branch's code never runs on the operator's machine to say what may be typed. Only the module named is built, so help and a run cost what one module's methods do.

## Answering in this process

`InProcess` answers over the project's parts, started here at the first call (help starts nothing) and stopped once the call is answered. Each call is answered as their container answers it (`lup.core.environment.running.container.answered`), by the party whoever made the answerer names. It starts the parts that hold nothing beyond secrets, every one of which is given. A call to any other part is refused, saying which secret it needs or that it runs apart, from approved code, through lup's program on the operator's machine. A service such a part calls, made by a part started here, goes through that program where `lup` reaches it (`InProcess.beyond`, as `Here` makes it): over the socket `lup` calls it on, which says who the call is by, as a container's does, so `lup private check`, run where it's typed, asks the machine's `Withholding` as the agent or the operator typing it. Where `lup` reaches no such program, the call is refused.

`Calling` answers through that program, over the socket `LUP_CALLING` names, as a room's command line does and the operator's can: it asks the program what may be called (`Offering`), and the program answers with who the socket says the caller is and the plan of the project asked about, the machine's own parts' beside it, so nothing of the project's code runs where the command line does. Each call goes to the program, which says who it's by and carries it where it's answered (`lup/machine/README.md`, *Carrying*). Every answerer says how it stops (`stopped`): `InProcess` stops the parts it started, the others nothing.

`Here` answers through `Calling` but for a command or a view its plan marks to run where it's typed (`@lup.command(here=True)`, `@lup.view(here=True)`, `Doorway.here`), which it answers in this process over the worktree's declaration, by the party the program names, read only once such a command is typed: what the project runs is the commit the operator approved, which never sees the worktree, its uncommitted files or its environment, and a branch's own checks, its tests, run in the room it's typed in. Where that declaration can't be read, the call is refused, saying why. Typed in the operator's terminal, it runs there, as `uv run` would. Which commands run here is the approved plan's word, so a command a branch adds runs here once its commit is approved.

## `lup`

`lup` is the core's script. Where `LUP_CALLING` names the socket of lup's program on the operator's machine, it answers through it, but what runs where it's typed (`Here`); else it reads the declaration of the worktree it runs in with its layers (`RepositoryLayout.found`, `lup.core.environment.declaration.read`) and answers in this process, as the operator. `lup init` and `lup new` come first, whatever `LUP_CALLING` says: they're lup's own program acting on the operator's machine, writing their files and running their git and uv, never a project's code, so they're answered in this process over every module lup ships, reading no declaration (`lup/core/setup/README.md`). So do `lup start`, `lup stop` (with nothing cited), `lup restart` and `lup status` at the operator's own terminal, which act on the machine itself, through the loader, and can't wait on it (`lup/core/lifecycle/README.md`); in a room they go through the machine, which offers them to the operator alone. Bare `lup` starts the machine where it isn't running, then opens the dashboard.

**Saying what it's doing.** A command that takes a while says each step as it starts, after the command line's name, and the last few lines a program it runs prints scroll under it, in a terminal, closing as the next step starts (`printing.Saying`). Piped, as an agent's always is, the steps alone are written, plain: what a terminal keeps once each window closes, so a build of a thousand lines never lands in an agent's context. It's said on standard error, so standard output holds the answer alone, and with `--json` nothing is. The steps are lup's own, starting the machine (the loader), and whatever a part's method says as the call is answered (`lup.saying`), wherever it runs: the command line's call asks to be heard, and what's said crosses back before the reply, hop by hop (`lup/core/running/README.md`, *What crosses*), so `lup machine open` shows the image building as it builds, and `lup check` each step's verdict as it ends.

## A project's own command

A project names its command in its `[project.scripts]`, on its environment side, since it imports `lup.core.environment`:

```python
# harmon/environment/command_line.py
from lup.core.environment.command_line import command_line

from harmon import Harmon
from lup_discord import Discord

main = command_line("harmon", Harmon(), Discord())
```

**It's the project side's door,** as `lup` is the dev side's (`DESIGN.md`, *Two sides*): typed alone, or with words naming none of its commands and no option (`harmon`, `papers "Rédei's theorem"`, or anything after `--`), it starts a session in the project's room `project`, the words its first turn, through lup's program on the operator's machine, started first where nothing answers, as `lup machine begin` does, then opens the project's dashboard at the first layout its own modules declare (`/<repository>/<layout>`), else the core's. It does so for the project whose worktree tracks its code, and refuses where none does, as installed.

Otherwise, whoever installs the project gets a plain command: lup's default modules and those given, answered in this process by whoever runs it (`Operator`). It offers the methods of the modules it's given alone, the first's at its top level (`harmon play`) and the others' under their names (`harmon discord post`), never the core's: those are lup's development side, the operator's and agents' (`lup init`, the inbox's), and `harmon` isn't `lup`. The core still runs under it, its parts serving the others'. Each secret a part holds is read from the environment variable named after the command and the secret, in capitals, each `-` a `_` (`HARMON_TOKEN`), or a line of `.env` or `.env.local` in the current directory setting it; the environment wins over `.env.local`, which wins over `.env`. In development, where one of the modules given is code that a worktree holding a declaration tracks, the command reads that declaration with its layers instead, so its modules have the settings the dashboard shows. It goes by where the code lives, never the current directory, so an installed command run inside another project's worktree never reads that project's declaration.

## Promises

`promises.py`, through the harness, whose `Started.typed(words, by)` types on `lup` as a party does and answers what it did (`Typed`): what its help listed, the call it made, what it printed and how it ended. The call goes through the harness's doors, every invariant checked over it. A promise checks those, never the words of help or of a refusal.
