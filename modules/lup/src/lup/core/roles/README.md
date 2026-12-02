# Path roles

What each file of a worktree is, by its path: production code, a test, docs, data, generated, scratch, protected, or one of the operator's documents. Every module reading files reads it the same way (`lup.core.roles`), so the review, the code rules and whatever comes next can't disagree on what a file is.

```python
from lup import Module, PathRole, PathRoles


class Corpus(Module):
    """A story's text."""

    name = "corpus"
    roles: PathRoles = PathRoles.of(
        PathRole(pattern="corpus/**", role="data", why="the story's text")
    )
```

## How a path gets its role

- **A module declares the roles of the paths it brings,** a `PathRoles` field, as it declares its room's packages, so the module bringing a package manager says where it installs before anything does. `Core.roles` holds the roles every project's paths start from (`standard`).
- **The last pattern matching a path decides,** in the order the declaration holds the modules (`Roles.declared`): a module declared later says more than one before it, as a layer does, and the core's own run from the general to the particular. A path nothing matches is production code.
- **A file with a secret's name** (`SecretFiles`, `lup/core/running/README.md`) is protected, whatever a module's pattern says of it, so the two lists can't disagree.
- **A pattern** is a path from the worktree's root, matched whole (`PurePath.full_match`), `**` for any directories.

## What a role is for

A role says what a file is, never what a change to it asks:
- the review shows a test, data or generated file folded whole, and never shows scratch;
- the code rules' rules for tests read the files whose role is a test, promises among them (`lup/code_rules/README.md`);
- what holds a write is what the change does, read by the module that knows that kind of file: a role only says which files those are.

The core's defaults take data by its format, tables and records (`csv`, `tsv`, `jsonl`, `ndjson`, `parquet`), and leave JSON, YAML and TOML as production, since in a project they're mostly configuration read as code is. A lockfile is generated: what it changes is what its manifest's change says.

## Views

- `lup role <paths…>`: each path's role, and the pattern and reason giving it.
- `lup roles`: every pattern declared, in the order they're read, the files with a secret's name last.

Both read the declaration where they're typed, as the gate does.

## Promises

`promises.py`, through `lup role` and `lup roles`, over example modules declaring roles of their own: the last pattern decides and a path nothing matches is production; a file with a secret's name is protected; a project's own files, with lup's defaults alone, are what they are; the patterns are listed in the order read.
