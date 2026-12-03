"""Transcripts: every session's record, on both runtimes, read in place, indexed, and searched with the operator's words through lup among it.

What the operator said, and what each of their words answered, is where the
reasons for the work's shape are: an agent asked where an idea came from, or
what was proposed already, searches it (`lup transcripts search`), and reads a
session (`lup transcripts show`). It reads every project's sessions on the
machine:
- **the runtimes' records, in place:** the rooms' history homes, which keep
  them for good, and the operator's own runtime directories, which a runtime
  cleans up, so those are copied as they grow and read from the copy once the
  runtime has deleted the original;
- **the second lup's copies and its ledger,** read and never written: the
  sessions from before the rooms kept theirs, and the operator's words through
  it; its items, its threads and a conversation's exchange read whole too
  (`lup transcripts ledger-item`, `ledger-thread`, `ledger-exchange`), by its
  own numbers, never this lup's inbox's (`items.py`);
- **this lup's inbox,** the operator's words through lup, each with what it's
  on.

Its decisions:
- **A record is the room's to write,** so it's read in a container, never on
  the machine itself: the index is one part for the whole machine, in a
  container of its own, lent read-only what it reads alone (`Part.borrowed`),
  and of the operator's own runtime directories only where each keeps their
  records, never their login.
- **The inbox's words are read as the index's own,** `Machinewide`, which
  reads every project's exchange with the operator, never as a project's code
  nor as the machine.
- **One index, caught up before each answer** (`index.py`), each record read
  from where its last read stopped, rather than a process watching the files:
  a record that didn't change costs a `stat`.
- **What a session is told of it** is a part of its own (`Telling`), since a
  part holding something tells nothing.

The module itself is `lup.Transcripts`; what its views take is offered here.
"""

from lup.transcripts.index import Exchanging, Listing, Searching, Showing
from lup.transcripts.items import Numbered, Threading

__all__ = ["Exchanging", "Listing", "Numbered", "Searching", "Showing", "Threading"]
