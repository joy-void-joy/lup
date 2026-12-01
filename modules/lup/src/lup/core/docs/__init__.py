"""Docs: each package's page, read from its code, and the guides written for people.

`lup docs inbox` shows the page of the package the `inbox` module comes from.
The page opens with what the package says it's for, in its own docstring, then
lists everything it offers, each by its docstring's first line: the settings
of a module it declares, its commands, views, tools, services, hooks and
sections of guidance, the names code imports from it, its promises, its guides
and the packages under it. `lup docs inbox concern` shows one of them whole.

Nothing on a page is written for it but the package's docstring, so a page
can't fall behind the code: what a change makes different, it says in the
docstring of what it changes. A package's docstring says what the package is
for, the ideas it's built on, and the decisions that hold across it, each with
its reason. A fact about another program the code relies on, a runtime's or
git's, is a comment above the code relying on it, with the version it was seen
on, and how it was learned goes in the commit's message.

A guide is for what a page can't say: a way through several modules, as
setting a project up. It's a Markdown file in the `guides/` directory of the
package it belongs to, opening with what you'll have at the end; the gate runs
its `>>>` examples as it runs a docstring's.
"""

from lup.core.docs.part import Asking, Reading

__all__ = ["Asking", "Reading"]
