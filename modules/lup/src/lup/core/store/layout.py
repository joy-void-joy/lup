"""Where the store's database is kept: a directory of its own beside each part's data, under the directory the machine keeps its parts' data in."""

from pathlib import PurePath

DIRECTORY = PurePath("store")
"""The store's directory, under the directory each part's data is kept in."""

DATABASE = "store.sqlite3"
"""The database's file, in the store's directory."""
