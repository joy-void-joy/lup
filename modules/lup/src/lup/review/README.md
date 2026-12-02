# The review

What agents change while they work, for the operator to follow as it's written (`DESIGN.md`, *Looking in*). `Review` is a module of its own among lup's default modules (`lup.review`).

## What's recorded

**Each call, as it left the worktree.** `Recorder`, a part in each session's own room, keeps the worktree as the session first finds it, then snapshots it after every call, whichever conversation of the session made it, and keeps the call where the worktree changed: a version of the session's `Writes` in the store, saying which conversation's call it was, its tool, the branch and `HEAD`, the worktree's files as a tree, and each file it added, changed or removed, by its blobs before and after.
- **A command's writes count as a file tool's:** a snapshot is the worktree as `git add --all` would commit it, through an index of its own (`Worktree.staged`), so nothing reads what a call was given, and a script, `sed` or an install is seen like an `Edit`.
- **What was there before isn't anyone's:** the first version is the worktree as the session found it, and so is one kept as the session starts again, with what changed meanwhile under no call. A part started again mid-session takes its first snapshot the same way.
- **Scratch and what git ignores are never listed** (`lup/core/roles/README.md`): a call that changed only those isn't kept.
- **Calls running side by side** are told apart only by which finished first: one finishing while another still writes may be kept with some of the other's files.
- **The room is the wall:** the machine never reads a worktree a room writes, so whatever reads an agent's writes reads what the room's part kept, git's objects in the repository's store, each checked against its id, and lup's store.

A snapshot costs what `git add --all` with its index's stat cache does, a few milliseconds on a worktree of a few hundred files, so it runs at every call rather than guessing which calls write. Its blobs and trees are loose objects nothing names, which `git gc` prunes once they're past its expiry, two weeks by default: an uncommitted version older than that may be gone from git, its record still saying what changed.

## Views

- **`writes`**, given an agent: each of their calls that changed files, newest first, and their subagents', with each file it added, changed or removed and the file's role.

## Promises

`promises.py`, git run for real on a scratch repository, a session's events raised as its hooks would raise them, read through `writes`: each call changing files is kept with the files it changed, a call changing nothing isn't, and what was there before the session isn't theirs; scratch and what git ignores are never listed; a subagent's calls are their parent's too, never the other way round.
