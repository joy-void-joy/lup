"""The core: what every project has, its submodules in the directories here, and `Core` in `module.py`.

Every project holds the core, and changes or replaces it as it would any
module, but can't drop it (`DESIGN.md`, *Modules*): a selection without a
module named `core`, or without the inbox it requires, fails to resolve. It's
lup itself, so its commands are typed at `lup`'s top level (`lup init`, `lup
start`, `lup docs`), and `import lup` is its front door, re-exporting what a
project and a module use (`lup/__init__.py`).

Each submodule is a directory here, its library side at its top and its
promises in its `promises.py`, and `Core` lists their parts and promises. Its
decisions:
- **One environment side for every submodule** (`environment/`), what runs a
  project's declaration and its modules, a module or package per submodule
  named after it, which nothing on a library side imports: an import contract
  holds it.
- **The bases every model starts from** are here (`types.py`, frozen unless
  it's `MutableModel`), and the root of lup's errors (`errors.py`, `LupError`),
  so every module's shapes and errors are one kind.
- **The dashboard's page** (`page/`) is TypeScript the machine builds from the
  commit it runs, so it knows no module: a module says what it shows in blocks
  (`lup docs shell`).
"""
