# The declaration

What a project writes to say which modules it's made of, and how lup reads it. A declaration is a Python file binding `project`, a `Project`:

```python
from lup import Module, Modules, Named, Project


class Voices(Named[str]):
    """The voices a story is read in."""


class Narration(Module):
    """Reading a story aloud."""

    name = "narration"
    speed: float = 1.0
    voices: Voices = Voices.of("narrator")


project = Project(
    modules=Modules.default()
    .add(Narration(speed=1.5))
    .edit(Narration(voices=Voices().add("villain")), why="the villain speaks")
)
```

Its library side (`lup.core.declaration`, re-exported by `lup`) is what a declaration imports; loading and resolving it is the environment's (`lup.core.environment.declaration`), which nothing on the library side imports.

## A project

`Project` holds the modules a project is made of: lup's default ones, `Modules.default()`, unless it says otherwise; and its rooms, which say which of them reach which of its sessions (*Rooms*). Loading runs the file and returns its `project`; a file that binds none, binds something else or fails as it runs raises `ProjectError`, never standing in the defaults, which would run the project as something it isn't. Loading runs the file and everything it imports, so it runs where a branch's code is harmless, never in the program on the operator's machine (`DESIGN.md`, *Where code runs*).

Resolving applies every layer in order over lup's default modules, then checks that the selection holds a module named `core` (`Core`, `lup/core/module.py`, or another put in its place with `.replace`), and every module a selected one `requires`, with no cycle among them. lup never adds or drops a module behind the declaration's back. What comes out (`Resolved`) is the modules, and what they serve behind their doors (`lup/core/doors/README.md`).

## What a module is

A `Module` subclass: its `name` and the modules it `requires` as class attributes, its docstring's first paragraph as its one sentence, and its parts and settings as fields whose defaults are the module's own. Defining the class checks it, each failure naming the module and the field:
- a module with no `name` or docstring;
- a field with no default, since a module added with nothing set stands on its own defaults;
- a plain `list` or `dict`, which a layer would replace whole, so a base couldn't be extended without restating it: it takes a selection;
- a default starting from `Kind.default()`, which would start from itself.

Unknown fields are refused, so a misspelled one fails the load rather than vanishing.

A module's methods are in classes it lists in its `parts` field, each method behind one of lup's doors (`lup/core/doors/README.md`). `Module.held(Kind)` gives every entry of a kind a module holds, each of its fields of that kind resolved over the module's own default.

## The verbs on modules

Everything a declaration writes is a layer on what's below it, naming only what it changes. A module, wherever it's written, means "that module below, with these changes": the fields it set apply, even at their default value, and every other field stays as below has it. A selection starting from `Kind()` keeps below's start and adds its operations after below's; one that starts over (`.default()`, `.all()`, `.only(…)`, `.of(…)`) replaces below's whole. Any other value replaces below's.

| Verb | Means |
|---|---|
| `Modules.default()` | lup's default modules |
| `Modules.only(*modules)` | exactly these, so a module a later release adds to the default doesn't come in |
| `Modules()` | the modules below, to change |
| `.add(*modules)` | a module that isn't there, or one a layer below gives, with this as a layer on it |
| `.drop(name, why=…)` | without the module of that name |
| `.edit(module, why=…)` | the module of that name, with `module` as a layer on it; another class is refused, so a swap is said with `.replace` |
| `.replace(name, module, why=…)` | another module in its place, from its own defaults |

A name that isn't there fails, naming those that are. What a field can't do: a field a base set can't be unset, since writing the default back sets it again; only a `.replace` with a fresh module unsets it.

## One grammar for every kind

Every collection a module holds is a selection (`Selection`): where its entries start from, and the operations changing them, recorded as written and resolved only when the module's owner reads it, so `Kind.default()` takes whatever a later release adds to the default and `Kind.only(…)` doesn't.

| Start or verb | Means |
|---|---|
| `Kind()` | the value below, to change |
| `Kind.default()` | the defaults: the module's own inside a module |
| `Kind.all()` | every entry lup knows |
| `Kind.only(*names)` | these known entries, and no other |
| `Kind.of(*entries, before=…, after=…)` | these entries, with no defaults: a module's own |
| `.add(*entries, before=…, after=…)` | beside the entries there; a name from below takes the entry as `.edit` would; one this layer gave already is an error |
| `.drop(*names, why=…)` | without these; a name not there is an error |
| `.replace(name, entry, why=…)` | `entry` in place of the one named |

Entries placed `before=` or `after=` another go there, whichever module holds it; the rest keep the order of their modules. A `Layer` is a model of settings changed field by field, as a module is.

## Rooms

Every project has two sides (`DESIGN.md`, *Two sides*): the dev side, where sessions work on its code, and the project side, where it's used. A module says which it serves, a class attribute beside its `name` (`side: ClassVar[lup.Side] = "dev"`): lup's gate, landing, code rules, GitHub tools and transcripts serve the dev side; the core, the inbox, `private` and the machine both; a project's own modules its project side, unless they say otherwise, as lup's own `Page` says `dev`.

A room (`lup.core.declaration.rooms`) is a name and the modules its sessions get, chosen by name among the project's (`Selected`). Every project has `dev`, the dev side's, and `project`, the project side's, each holding the modules serving its side or both (`Selected.default()`); every other room is on the project side. `Project.rooms` declares more, or changes which modules a room holds, in the grammar of every selection:

```python
project = Project(
    modules=Modules.default().add(Papers(), Refereeing()),
    rooms=Rooms()
    .edit(Room(name="project", modules=Selected().drop("refereeing")))
    .add(Room(name="referees", modules=Selected.only("refereeing"))),
)
```

The core, and what it requires, are in every room, whatever its selection names. Resolving refuses rooms leaving out `dev` or `project`, a room naming a module the project doesn't hold, one dropping the core or the inbox, and one holding a module without one it requires. What a room's modules decide is what reaches its sessions: their guidance, their tools (a tool of another module is refused from the room), their hooks on a session's events, and the parts run in its room. What a module does for the whole project, its shared parts, services, views and commands, its packages and its caches, doesn't depend on rooms. The plan carries each room with its side and its modules (`RoomPlan`).

## Layers

A repository's declaration is read with layers over it (`lup.core.environment.declaration.read`), each a file binding `project`, a `Project` written as a layer on what's below it, in the same grammar: `Modules().edit(Core(profile="work"))` changes the core's `profile` and nothing else. In the order they apply, the last winning:
1. lup's default modules;
2. the repository's declaration, at its worktree's root: `lup_project.py`, unless `[tool.lup]`'s `declaration` in its `pyproject.toml` names another;
3. the machine's layer, `$XDG_CONFIG_HOME/lup/lup_project.local.py`, for every repository on this machine;
4. the repository's own local layer, named after its declaration, beside the machine's under the repository's name, as lup names it after its main worktree: `$XDG_CONFIG_HOME/lup/repositories/lup-next.git/lup_declaration.local.py` (`MachineLayout.local`). Every worktree shares it, and no room writes it: a room writes the whole repository, and the operator's own `lup` loads a layer as code, for `lup check` and every command it answers where it's typed. lup finds a worktree's root and its main worktree through git's companion (`lup.core.declaration.layout`: `RepositoryLayout.found`, through a part's own `git` where it's given one, which a promise stands in for).

So the most specific wins: a repository's own setting over the machine's, the machine's over what the repository commits. Each layer is optional, a repository with no declaration running on lup's defaults; one that's there and doesn't load fails the read, never left out without a word.

## Profiles and accounts

`Core` holds the profiles a repository's sessions may run on (`profiles`) and the one they run on where a session names none (`profile`), so a profile is declared where any setting is: in a repository's declaration or its own local layer for that repository, in the machine's layer for every repository on this machine.
- **A profile** (`Profile`) names the account its sessions log in with (`account`, or one per runtime in `accounts`), the directories it lends every session (`lent`), each runtime's model and effort (`defaults`), whether the operator's own runtime configuration is below its own, and where its rooms keep their history. `Profiles().edit(Profile(name="default", …))` changes one field by field, as a module's layer does.
- **An account** is a login per runtime, kept by its name, so every room on it shares one login. A name, a profile's or an account's, names a directory of its own, so one holding `/`, `..` or a leading `.` is refused as it's written.
- **`default`** is always there, account `default` and nothing lent: profiles leaving it out are refused when they're read.
- **A session's profile and account** (`chosen`): the profile it's started with, else `Core.profile`; the account it's started with, else the profile's for its runtime.
