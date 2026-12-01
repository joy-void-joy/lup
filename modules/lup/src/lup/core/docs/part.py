"""`Reading`: the core's view of each package's page, `lup docs`, read from the project's code where it's typed."""

from pydantic import Field

import lup
from lup.core.docs.reading import Shelf
from lup.core.doors.door import RefusedError
from lup.core.doors.parties import Agent, Operator
from lup.core.doors.parts import Declared, Part, Parts
from lup.core.shell.blocks import Blocks, Markdown
from lup.core.types import Model


class Asking(Model):
    """What `lup docs` is asked: a package, then, to show one thing on its page whole, that thing's name."""

    what: list[str] = Field(min_length=1, max_length=2)
    """The package, as it's imported (`lup.core.docs`), by its last names
    (`docs`, `programs.git`) or by the module it declares (`code-rules`); then
    one thing on its page, by its name (`check`, `Step`)."""


class Reading(Part):
    """`lup docs`: each package's page, read from the project's code where it's typed."""

    declared: Declared

    @lup.view(here=True)
    async def docs(self, asking: Asking, by: Agent | Operator) -> Blocks:
        """Show a package's page, or one thing on it whole.

        A page says what the package is for, in its docstring, then what it
        offers, each by its docstring's first line: its settings, commands,
        views, tools, services, hooks, sections of guidance, the names code
        imports from it, its promises, its guides and the packages under it, so
        `lup docs lup` lists lup's own. Name one of them after the package
        (`lup docs gate check`) to show it whole: its docstring, who may call it
        and what it takes, or a guide as it's written.
        """
        shelf = Shelf.of(self.declared.modules, self.declared.held(Parts))
        package = shelf.named(asking.what[0])
        page = shelf.page(package)
        if len(asking.what) == 1:
            return page.blocks()
        name = asking.what[1]
        shown = page.shown(name)
        if not shown:
            message = (
                f"nothing on `{package.name}`'s page is named `{name}`: "
                f"`lup docs {package.name}` lists what's there"
            )
            raise RefusedError(message)
        return Blocks.of(
            *(Markdown(id=each.key(), text=each.whole()) for each in shown)
        )
