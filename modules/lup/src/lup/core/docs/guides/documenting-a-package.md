# Documenting a package

At the end, `lup docs <your package>` shows a page saying what your package is for, then everything it offers, and nothing on it can fall behind your code.

## What a page reads

A page is read from your code each time it's shown:
- **Your package's docstring,** in its `__init__.py`, the one passage written for the page. Say what the package is for, the ideas it's built on, and the decisions that hold across it, each with its reason.
- **The first line of every other docstring:** each setting of a module the package declares, each method behind a door (a tool, a command, a view, a service, a hook, a section of guidance, a promise), and each name the package exports in its `__all__`. Make each first line say what the thing is or does on its own: the rest is shown when someone asks for that one thing, `lup docs <package> <name>`.

A setting's docstring is the string written under it:

>>> from lup import Module
>>> class Chat(Module):
...     """Talking in a channel, through a bot."""
...
...     name = "chat"
...     channel: str = "#general"
...     """The channel it posts to."""
>>> Chat().channel
'#general'

## When the code changes

What a change makes different, say in the docstring of what it changes, rewriting what was there rather than adding a sentence beside it. How each case is handled belongs in the docstring of the code handling it, never on the package's docstring, so the page stays what someone needs before opening the code.

A fact about another program your code relies on, as how a runtime's hook behaves or what git reads, is a comment above the code relying on it, with the version it was seen on and when. How it was learned goes in the message of the commit bringing that code, where `git log -S` finds it.

## Guides

A guide, as this one, is for what a page can't say: a way through several modules, as setting a project up. Put it in the `guides/` directory of the package it belongs to, a Markdown file named after what it's about, opening with what its reader will have at the end, which its package's page lists it by. The gate runs its `>>>` examples as it runs a docstring's, so an example that stops working fails there.
