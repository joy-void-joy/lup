"""Where setting a repository up finds what it lays in one: the templates lup's core ships."""

from pathlib import Path

SHIPPED = Path(__file__).parent / "shipped"
"""The templates lup's core ships, each a directory laid out as the project it
makes, which a template's relative `copied` names (`lup.core.setup.templates`)."""
