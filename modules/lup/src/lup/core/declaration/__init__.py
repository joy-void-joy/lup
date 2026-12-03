"""The declaration: what a project writes to say which modules it's made of, and the grammar it's written in.

A declaration is a Python file binding `project`, a `Project`, made of lup's
default modules unless it says otherwise. A module is a `Module` subclass,
its settings and parts fields whose defaults are its own; every collection it
holds is a selection, which a project changes by naming only what it changes:

>>> from lup import Module, Modules, Named, Project
>>> class Voices(Named[str]):
...     '''The voices a story is read in.'''
>>> class Narration(Module):
...     '''Reading a story aloud.'''
...
...     name = "narration"
...     speed: float = 1.0
...     voices: Voices = Voices.of("narrator")
>>> project = Project(
...     modules=Modules.default()
...     .add(Narration(speed=1.5))
...     .edit(Narration(voices=Voices().add("villain")), why="the villain speaks")
... )
>>> Narration(voices=Voices().add("villain")).over(Narration(speed=1.5)).held(Voices)
['narrator', 'villain']

A selection starts from the value below (`Kind()`), or over: from the defaults
(`.default()`), every entry lup knows (`.all()`), some of them by name
(`.only(…)`), or a module's own (`.of(…)`). Then `.add`, `.drop` and
`.replace` change it, and `.edit` puts a layer on the module or profile of its
name. This package is what a declaration imports, re-exported by `lup`;
loading and resolving one is the environment's
(`lup.core.environment.declaration`), which nothing here imports. Its
decisions:
- **Everything a declaration writes is a layer** on what's below it: a module
  means that module below with the fields it set changed, even to their
  default, so a base is extended without being restated. So a field a base set
  can't be unset, since writing its default back sets it again: only
  `.replace` puts in a module starting from its own defaults.
- **A selection is kept as written** and resolved only when it's read, so
  `Kind.default()` takes what a later release adds to the defaults and
  `Kind.only(…)` doesn't. A module holding a plain `list` or `dict` is
  refused: a layer would replace it whole.
- **Layers apply in order, the most specific winning:** lup's default modules,
  the repository's declaration, the machine's layer, then the repository's own
  local layer beside it, which no room can write, since the operator's own
  `lup` runs it (`layout.py`). Each is optional, and one that's there and
  doesn't load fails the read rather than being left out.
- **Loading a declaration runs it,** and what it imports, so it's loaded where
  a branch's code is harmless, never by the program on the operator's machine.
  A file binding no `Project` raises `ProjectError`, never standing in the
  defaults, which would run the project as something it isn't.
- **lup never adds or drops a module behind the declaration's back:** where no
  module is the core, or a selected module requires one that isn't selected,
  resolving fails, naming it.
- **Profiles are the core's settings** (`Core.profiles`, `Core.profile`), so a
  profile is declared where any setting is, and one in the machine's layer
  applies to every repository on it.
- **A project has two sides,** the dev side working on its code and the
  project side using it, and a module says which it serves (`Module.side`).
  Every project has the rooms `dev` and `project`, each holding its side's
  modules, which reach its sessions alone: `Project.rooms` adds rooms or
  changes what one holds by name (`rooms.py`), the core in every room.
"""
