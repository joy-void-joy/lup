"""What the command line prints: a view's blocks and a command's line, in colour in a terminal as the dashboard draws them, plain where it's piped, and a refusal in red.

Everything printed is `Blocks`, a view's answer or what a command did
(`lup.Done.shown`), said as lines of runs (`Blocks.runs`), so the plain text an
agent reads is the text form exactly (`Blocks.text`), and colour only adds to
it. Each run is drawn in what it names: a span's tone as its module declares it
(`Looks`, which the plan carries), a fold's marker in its kind's colour, how a
block stands in its meaning's colour. Colours are the terminal's own palette, by
name, so they follow the operator's theme; rich, which typer brings, writes
them, and writes none where the output isn't a terminal.
"""

from typing import TYPE_CHECKING, TextIO

from pydantic import SkipValidation
from rich.console import Console
from rich.live import Live
from rich.style import Style
from rich.text import Text

from lup.core.doors.saying import Hears, Said
from lup.core.shell.blocks import Blocks, Run, Standing
from lup.core.shell.kinds import Colour
from lup.core.shell.looks import Looks
from lup.core.types import MutableModel

if TYPE_CHECKING:
    from lup.core.shell.kinds import Tone


def painted(colour: Colour) -> str:
    """Return the terminal's colour, by rich's name for it, that the shell's `colour` is drawn in: the palette's meaning kept, its value the terminal's.

    >>> painted("err"), painted("ok")
    ('red', 'blue')
    """
    match colour:
        case "fg":
            return "default"
        case "muted":
            return "bright_black"
        case "link":
            return "bright_blue"
        case "ok":
            return "blue"
        case "err":
            return "red"
        case "warn":
            return "yellow"
        case "info":
            return "bright_cyan"
        case "purple":
            return "magenta"
        case "cyan":
            return "cyan"
        case "orange":
            return "dark_orange"


def meant(standing: Standing) -> Colour:
    """Return the colour a block standing so is marked in, as the page's palette means it (`page/src/shell/palette.ts`, `meanings`).

    >>> meant("waiting")
    'orange'
    """
    match standing:
        case "waiting":
            return "orange"
        case "new":
            return "link"
        case "done":
            return "muted"
        case "held":
            return "warn"


class Drawing(Looks):
    """The looks a project's modules declare, read to draw each run in what it names."""

    def tone(self, name: str) -> Style:
        """Return the style a span of the tone named `name` is drawn in: its colour, weight and slant, or those of the tone it's like, as far as it's declared; plain where nothing declares it."""
        found: dict[str, Tone] = {each.kind.name: each.kind for each in self.tones}
        style = Style()
        seen: list[str] = []
        current = found.get(name)
        while current is not None and current.name not in seen:
            seen = [*seen, current.name]
            weight = Style(
                bold=current.weight == "bold" or None,
                dim=current.weight == "dim" or None,
                italic=current.slanted,
            )
            colour = (
                Style(color=painted(current.colour))
                if current.colour is not None
                else Style()
            )
            style = colour + weight + style
            current = None if current.like is None else found.get(current.like)
        return style

    def kind(self, name: str) -> Style:
        """Return the style a fold's marker of the kind named `name` is drawn in: its colour; set back where nothing declares it."""
        found: dict[str, Colour] = {
            each.kind.name: each.kind.colour for each in self.folds
        }
        return Style(color=painted(found.get(name, "muted")))

    def drawn(self, run: Run) -> Style:
        """Return the style `run` is drawn in: how its block stands, its fold's kind, or its tone; plain where it names none."""
        if run.standing is not None:
            return Style(color=painted(meant(run.standing)))
        if run.kind is not None:
            return self.kind(run.kind)
        if run.tone is not None:
            return self.tone(run.tone)
        return Style()


def draw(blocks: Blocks, looks: Looks, out: TextIO) -> None:
    """Print `blocks` to `out` as their text form, each run in what it names where `out` is a terminal; where it isn't, their text form exactly (`Blocks.text`), as an agent reads it."""
    if not out.isatty():
        text = blocks.text()
        out.write(f"{text}\n" if text else "")
        return
    drawing = Drawing.model_validate(looks.model_dump())
    console = Console(file=out, highlight=False, soft_wrap=True, emoji=False)
    for line in blocks.runs():
        text = Text()
        for run in line:
            text.append(run.text, drawing.drawn(run))
        console.print(text, markup=False)


def refuse(name: str, reason: str, out: TextIO) -> None:
    """Print why a call was refused to `out`, after the command line's name: in red where `out` is a terminal."""
    if not out.isatty():
        out.write(f"{name}: {reason}\n")
        return
    console = Console(file=out, highlight=False, soft_wrap=True, emoji=False)
    console.print(Text(f"{name}: {reason}", Style(color="red")), markup=False)


def note(name: str, said: str, out: TextIO) -> None:
    """Print what lup itself says beside an answer to `out`, after the command line's name: set back where `out` is a terminal."""
    if not out.isatty():
        out.write(f"{name}: {said}\n")
        return
    console = Console(file=out, highlight=False, soft_wrap=True, emoji=False)
    console.print(Text(f"{name}: {said}", Style(dim=True)), markup=False)


class Saying(MutableModel, Hears, arbitrary_types_allowed=True):
    """Where lup says what it's doing as it works: a step a line, set back, and under it the last few lines a program it runs printed; nowhere, where `out` is none.

    In a terminal, the step's line stays and the lines under it scroll in a
    window of `window` lines, which closes as the next step starts, so a build
    of a thousand lines shows as it goes and leaves one line behind. Piped,
    each step is written as it starts, plain, and a program's lines aren't:
    what's written is what a terminal keeps once each window closes, so an
    agent reading it reads the steps alone. The answer comes after, in full.
    It hears what a part's method says as the command line's call is answered
    (`lup.saying`), as it hears lup's own steps.
    """

    out: SkipValidation[TextIO | None] = None
    """Where it's said: standard error, so standard output holds the answer
    alone; none to say nothing."""
    name: str = "lup"
    """What each step is said after: the command line's name."""
    window: int = 5
    """How many of a program's last lines show under its step, in a terminal."""
    current: str | None = None
    """The step under way, where one is."""
    tail: list[str] = []
    """The last lines relayed under it, at most `window`."""
    live: SkipValidation[Live | None] = None
    """The window drawing them, in a terminal, while a step is under way."""

    def drawn(self) -> Text:
        """Return the step under way and the lines scrolling under it, dim."""
        indent = " " * (len(self.name) + 6)
        lines = [
            *([] if self.current is None else [f"{self.name}: {self.current}"]),
            *(f"{indent}{each}" for each in self.tail),
        ]
        return Text("\n".join(lines), Style(dim=True))

    def opened(self, step: str | None) -> None:
        """Open a window under `step`, or under no step where it's none, in the terminal `out` is."""
        self.current = step
        self.tail = []
        console = Console(file=self.out, highlight=False, soft_wrap=True, emoji=False)
        self.live = Live(self.drawn(), console=console, auto_refresh=False)
        self.live.start()

    def step(self, text: str) -> None:
        """Say a step as it starts, closing the window of the one before."""
        if self.out is None:
            return
        self.finished()
        if not self.out.isatty():
            note(self.name, text, self.out)
            return
        self.opened(text)

    def relayed(self, line: str) -> None:
        """Say a line a program printed, under the step running it: scrolled in its window in a terminal, a window opened under no step where none is; nothing when piped."""
        if self.out is None or not self.out.isatty():
            return
        if self.live is None:
            self.opened(None)
        self.tail = [*self.tail, line][-self.window :]
        if self.live is not None:
            self.live.update(self.drawn(), refresh=True)

    async def heard(self, said: Said) -> None:
        """Say what a part's method said as the call was answered: a step, or a line a program printed under it."""
        if said.relayed:
            self.relayed(said.text)
        else:
            self.step(said.text)

    def finished(self) -> None:
        """Close the window of the step under way, leaving its line alone; nothing where none is open."""
        if self.live is None:
            return
        self.tail = []
        self.live.update(self.drawn(), refresh=True)
        self.live.stop()
        self.live = None
        self.current = None
