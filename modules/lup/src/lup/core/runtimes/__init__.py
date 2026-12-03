"""The runtimes lup holds sessions on, behind one interface: nothing outside this package names a runtime.

Claude Code and Codex each fill the interface (`runtime.py`) with classes of
their own (`claude.py`, `codex.py`): what a session's room needs to run it,
its hooks read as lup's events, how a session is held over its input and
output, where its newest CLI is fetched from, and how its records of each
conversation are read. `Core` holds each as an entry of its `runtimes`, which a
project drops or replaces as it would any:

>>> from lup import Core
>>> from lup.core.runtimes.runtime import Runtimes
>>> core = Core(runtimes=Runtimes().drop("codex", why="our sessions run on Claude Code"))
>>> [runtime.name for runtime in core.over(Core()).held(Runtimes)]
['claude']

Its decisions:
- **Nothing outside this package names a runtime** (`AGENTS.md`, *lup's
  code*): each runtime's hooks are read as lup's events, and its records as
  lup's model of a conversation (`records.py`), so the dashboard's buffer and
  transcripts read every conversation in one shape, whichever runtime held it.
- **No SDK holds either runtime:** both SDKs start the CLI on a pipe, which
  another process of the operator's can reopen through `/proc` and type into,
  so lup speaks both protocols itself, reading only what it needs and leaving
  what it doesn't know (Claude Code 2.1.319, claude-agent-sdk 0.2.165 and
  Codex 0.162.0, measured 2026-11-06 to 08; the second lup's
  `docs/field-notes.md`, *A session held with no terminal*).
- **A record is read as it grows,** from where the last read stopped, never
  whole again, and only where a link planted in it reaches nothing of the
  operator's: a room writes it, so it's read in a container, and every file a
  reader opens lies inside the home it was found in (`confined`).
- **Where each stretch of a session ran, and when it was resumed,** isn't the
  record's to say: lup knows, since it starts every session.
"""

from lup.core.runtimes.claude_records import ClaudeRecords, ClaudeResuming
from lup.core.runtimes.codex_records import CodexRecords, CodexResuming
from lup.core.runtimes.records import (
    Called,
    Counted,
    Planned,
    Read,
    Record,
    Records,
    Refused,
    Returned,
    Said,
    copied,
)

__all__ = [
    "Called",
    "ClaudeRecords",
    "ClaudeResuming",
    "CodexRecords",
    "CodexResuming",
    "Counted",
    "Planned",
    "Read",
    "Record",
    "Records",
    "Refused",
    "Returned",
    "Said",
    "copied",
]
