"""Where the inbox reads what it brings over on the operator's machine, from their home with a leading `~`, and what it keeps in its own data."""

from pathlib import Path

LEDGER = Path("~/.local/state/lup/ledger/ledger.sqlite3")
"""The second lup's ledger, its inbox's database, in its state's `ledger/`
directory beside its write-ahead log."""

LEDGER_COPY = "ledger"
"""Where the inbox's part keeps its copy of the second lup's ledger, taken
whole at each conversion and read in its place."""
