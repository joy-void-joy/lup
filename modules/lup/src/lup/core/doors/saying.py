"""What a part's method says as it works, heard by whoever made the call it answers: a step a line, and under it the lines a program it runs prints.

`await lup.saying("building papers' image")` says a step; a program run with
`relayed=True` (`Program.ran`) says each line it prints under the step, as it
prints it, and what it printed is still kept whole in how it ended. Who hears
is whoever made the call being answered, where they listen (`HEARD`): the
command line, which says each on its standard error (`Saying`). Nobody hears
where the caller doesn't listen, as an agent's tool call doesn't, so a tool
says nothing to them, and outside any call nothing is said.

Where the call crossed a socket, each `Said` crosses back on its connection
before the reply, and a call the method makes in turn asks to be heard where
its own caller listens, so a service's steps show under the command typed
(`lup/core/running/README.md`, *What crosses*).
"""

from abc import ABC, abstractmethod
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Literal

from lup.core.types import Model

if TYPE_CHECKING:
    from collections.abc import Generator


class Said(Model):
    """One thing said as a call is answered: a step, or a line a program printed under it, as it crosses before the call's reply."""

    format: int = 1
    kind: Literal["said"] = "said"
    text: str
    """The step, in a line, or the line the program printed."""
    relayed: bool = False
    """Whether it's a line a program printed, said under the step running it,
    rather than a step."""


class Hears(ABC):
    """Whoever hears what's said as a call is answered: the command line, or the connection the call came in on, which carries it to them."""

    @abstractmethod
    async def heard(self, said: Said) -> None:
        """Hear `said`, as it's said."""


HEARD = ContextVar[Hears | None]("heard", default=None)
"""Who hears what's said here: set where a call that asks to be heard is
answered, and where the command line makes its call; none elsewhere."""


async def saying(text: str, *, relayed: bool = False) -> None:
    """Say `text` to whoever hears the call being answered: a step, or, `relayed`, a line a program printed under it; nothing where nobody hears.

    A program a part runs is relayed by running it with `relayed=True`
    (`Program.ran`), which says each line it prints so; a part relays lines it
    reads elsewhere, a log it follows, with `relayed` itself.
    """
    hears = HEARD.get()
    if hears is not None:
        await hears.heard(Said(text=text, relayed=relayed))


def hearing() -> bool:
    """Say whether what's said here is heard: a call made from here asks to be heard where it is, so what it says reaches the same ears."""
    return HEARD.get() is not None


@contextmanager
def heard_by(hears: Hears | None) -> Generator[None]:
    """Have `hears` hear what's said inside, nobody where it's none, whoever heard before."""
    token = HEARD.set(hears)
    try:
        yield
    finally:
        HEARD.reset(token)
