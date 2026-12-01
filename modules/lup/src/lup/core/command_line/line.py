"""The command line: words typed parsed into a call through a door, handed to an answerer, and its reply printed.

`<name> <module> <method> …` runs a module's tool, command or view by its
method's name, typer's way (`-` for `_`), the fields of the model it takes its
arguments and options (`lup.core.command_line.parameters`); the methods of the one
module a command line puts at its top level are typed without its name, as
`lup`'s core's are (`lup init`). What it offers, and parses words for, is what
the answerer's plan lets the party it names call; `--help` lists that alone,
and a module only where it has some. A command takes everything as arguments:
one missing is asked at a terminal where its field says how
(`lup.core.command_line.asking`), and refused as the words are parsed anywhere
else, nothing run. Only the module named is built, and the top level's where no
other module is named, so help and a run cost what one module's methods do.
What's said as its call is answered (`lup.saying`) is said on standard error
as it comes, before the answer (`Saying`); nothing is, with `--json`.

A view's run prints its text (`Blocks.text`), and a command's the line said of
what it did (`lup.Done.shown`), each in colour in a terminal
(`lup.core.command_line.printing`); with `--json`, either prints the answer's data
instead. A tool's prints what it answered, words as they are and a model as
JSON. A refusal prints why, on standard error, in red in a terminal. The exit
status says which: 0 where it ran or showed help, 1 where the call was refused,
2 where the words didn't parse.
"""

import inspect
import io
from contextlib import redirect_stderr, redirect_stdout
from itertools import takewhile
from typing import TYPE_CHECKING, Annotated, TextIO

import typer
from pydantic_core import to_json
from typer.main import get_command

from lup.core.command_line.answering import TOOLS, Answerer, Offered, Runnable, Typed
from lup.core.command_line.asking import Asker, piped
from lup.core.command_line.filled import TypedIn
from lup.core.command_line.parameters import Parameter, Parsed, parameters, sent
from lup.core.command_line.printing import Saying, draw, refuse
from lup.core.command_line.verbs import Acted, Verbing, acted, verb_command
from lup.core.doors.saying import heard_by
from lup.core.running.wire import (
    Answered,
    Call,
    CommandCalled,
    Declined,
    ServiceCalled,
    ToolCalled,
    ViewCalled,
)
from lup.core.shell.blocks import Blocks
from lup.core.types import JsonObject, Model, MutableModel

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue
    from typer.core import MarkupMode


TOOLED = "Tools, an agent's door, typed by whoever may call them."
"""What help says of the group of tools."""


class Parsing(MutableModel):
    """What parsing the words came to: the call they make, once a method's command takes them, or the verb typed, and whether its answer is printed as its data."""

    call: Call | None = None
    verbing: Verbing | None = None
    """The verb typed, `lup done @12`, which reads what's cited before it
    calls anything."""
    data: bool = False
    """Whether `--json` asked for the answer's data, as JSON, rather than
    its lines."""
    unasked: Unasked | None = None
    """What's still to be asked before the call's made, where words left
    fields out that are asked here."""


class Unasked(Model):
    """A call waiting on what's asked: its method, what the words gave, and each field left out to ask, in order."""

    runnable: Runnable
    given: JsonObject
    parameters: list[Parameter]

    async def answered(self, asker: Asker) -> JsonObject:
        """Ask each field left out, in order, but one asked only after answers other fields didn't give (`Asked.when`), and return what's given with each answer."""
        given = dict(self.given)
        for each in self.parameters:
            when = {} if each.asked is None else each.asked.when
            if any(given.get(key) != value for key, value in when.items()):
                continue
            given[each.key] = await asker.asked(each.question())
        return given


def called(runnable: Runnable, given: JsonValue) -> Call:
    """Return the call `runnable` is made by, given `given`: saying nobody makes it, which only whoever carries it says."""
    way = runnable.doorway
    match way.door:
        case "tool":
            return ToolCalled(tool=way.name, given=given)
        case "service":
            return ServiceCalled(service=way.name, given=given)
        case "command":
            return CommandCalled(module=runnable.module, command=way.name, given=given)
        case "view":
            return ViewCalled(module=runnable.module, view=way.name, given=given)


def command(
    runnable: Runnable, parsing: Parsing, typed_in: TypedIn
) -> Callable[..., None]:
    """Return the function typer builds `runnable`'s command from: its signature the fields of what it takes, and its body keeping the call they make in `parsing`, made once parsing is done, each field marked so filled from where it's typed (`typed_in`)."""
    taken: list[Parameter] = parameters(runnable.doorway.input_schema)

    def parsed(*, lup_json: bool = False, **values: Parsed) -> None:
        parsing.data = lup_json
        given = sent(taken, values, typed_in)
        left = [
            each for each in taken if each.asked is not None and each.key not in given
        ]
        if left and typed_in.asking and not lup_json:
            parsing.unasked = Unasked(runnable=runnable, given=given, parameters=left)
            return
        for each in left:
            hidden = each.asked is not None and each.asked.hidden
            words = piped() if typed_in.piped and hidden else None
            if words is None and each.required:
                message = "is missing: type it, or answer it at a terminal"
                raise typer.BadParameter(message, param_hint=f"'{each.key.upper()}'")
            if words is not None:
                given = {**given, each.key: words}
        parsing.call = called(runnable, given)

    data = inspect.Parameter(
        "lup_json",
        inspect.Parameter.KEYWORD_ONLY,
        annotation=Annotated[
            bool,
            typer.Option(
                "--json", help="Print the answer's data as JSON, rather than its lines."
            ),
        ],
        default=False,
    )
    vars(parsed)["__signature__"] = inspect.Signature(
        [*(each.parameter(typed_in) for each in taken), data]
    )
    return parsed


def modules() -> None:
    """Run a module's tool, command or view by its name, the fields of what it takes its arguments and options."""


def grouped(offered: Offered, top: str | None) -> list[str]:
    """List the groups typed by their name: each module with something the party may call by its name, but the one at the top level, named `top`; then `tool`, where they may call a tool."""
    return [
        *(each for each in offered.modules() if each != top),
        *([TOOLS] if offered.tools() else []),
    ]


def under(offered: Offered, group: str) -> list[Runnable]:
    """List what's typed under the group named `group`: every tool the party may call, under `tool`; else the module's methods they may call by name."""
    if group == TOOLS:
        return offered.tools()
    return [each for each in offered.named() if each.module == group]


def built(
    name: str,
    offered: Offered,
    module: str | None,
    parsing: Parsing,
    typed_in: TypedIn,
    markup: MarkupMode = None,
    *,
    top: str | None = None,
) -> typer.Typer:
    """Return the command line `offered` makes, called `name`: each method of the module named `top` its party may call, at the top level, and each other module with something they may call, by its name, with each method they may call of the one named `module`, each command keeping the call it parses in `parsing`, its fields marked so filled from where it's typed (`typed_in`).

    The top level's methods are built only where `module` names no other
    module. Its help is plain, or, with `markup`, typer's rich layout,
    docstrings read as that markup.
    """
    line = typer.Typer(
        name=name,
        add_completion=False,
        pretty_exceptions_enable=False,
        rich_markup_mode=markup,
    )
    line.callback()(modules)
    groups = grouped(offered, top)
    if module not in groups:
        for verb in offered.verbs():
            alone = offered.alone(verb.name)
            line.command(
                verb.name,
                help=verb.says if alone is None else alone.doorway.description,
                short_help=verb.says,
            )(verb_command(verb, offered, parsing, typed_in))
        for one in offered.named():
            if one.module == top:
                line.command(
                    one.doorway.typed(),
                    help=one.doorway.description,
                    short_help=one.doorway.summary(),
                )(command(one, parsing, typed_in))
    for each in groups:
        methods = typer.Typer(
            help=TOOLED if each == TOOLS else offered.described(each) or None,
            short_help=TOOLED if each == TOOLS else offered.summarized(each) or None,
            add_completion=False,
            rich_markup_mode=markup,
        )
        if each == module:
            for one in under(offered, each):
                methods.command(
                    one.doorway.typed(),
                    help=one.doorway.description,
                    short_help=one.doorway.summary(),
                )(command(one, parsing, typed_in))
        line.add_typer(methods, name=each)
    return line


def reached(words: list[str]) -> list[str]:
    """Return the words `words` start with before an option: the module they name, then the method, then its arguments.

    >>> reached(["notes", "clear", "3"]), reached(["notes", "--help"]), reached(["--help"])
    (['notes', 'clear', '3'], ['notes'], [])
    """
    return list(takewhile(lambda word: not word.startswith("-"), words))


def listed(offered: Offered, named: list[str], top: str | None) -> list[str] | None:
    """Return what the help shown where `named` reaches lists, as each is typed: at the top, the verbs, the methods of the module named `top` typed by name, then the other groups; under a group, what's typed under it; none for a method's own."""
    groups = grouped(offered, top)
    match named:
        case []:
            return [
                *(each.name for each in offered.verbs()),
                *(
                    each.doorway.typed()
                    for each in offered.named()
                    if each.module == top
                ),
                *groups,
            ]
        case [group] if group in groups:
            return [each.doorway.typed() for each in under(offered, group)]
        case _:
            return None


def said(output: JsonValue) -> str:
    """Return what a tool or a command answered as it's printed: words as they are, nothing as nothing, and anything else as JSON."""
    match output:
        case str():
            return output
        case None:
            return ""
        case _:
            return to_json(output).decode()


def shown(call: Call, reply: Answered) -> Blocks | None:
    """Return the blocks printed of what `call` answered: a view's answer, or the line said of what a command did; none for a tool's answer, printed as it is (`said`)."""
    if isinstance(call, ViewCalled):
        return Blocks.model_validate(reply.output)
    return reply.shown


async def typed(
    words: list[str],
    answerer: Answerer,
    name: str,
    out: TextIO | None = None,
    error: TextIO | None = None,
    *,
    typed_in: TypedIn,
    top: str | None = None,
    asker: Asker | None = None,
    saying: Saying | None = None,
) -> Typed:
    """Run the command line called `name` on `words`, its calls handed to `answerer`, and say what it did.

    The methods of the module named `top` are typed at its top level, without
    its name, as `lup`'s core's are; every other module's under its name.
    A field marked to be filled from where it's typed (`lup.core.command_line.filled`)
    and left out is filled from `typed_in`. What it prints goes to `out` and
    `error`, or, where they're left out, is
    kept in what it answers. Typer's own help and messages are written to
    them as it parses: in typer's rich layout where `out` is a terminal, as
    the operator's is, and plain where it's piped, as an agent's always is.
    Given no words, it shows the help: `lup` alone on the operator's machine
    opens the dashboard before this is reached (`lup.core.environment.command_line`).
    What's said as its call is answered goes to `saying`, or, left out, is
    said on `error`; with `--json`, nowhere.
    """
    offered = await answerer.offered()
    asked = words or ["--help"]
    named = reached(asked)
    if len(asked) == 1 and named in [[each] for each in grouped(offered, top)]:
        asked = [*asked, "--help"]
    kept_out, kept_error = io.StringIO(), io.StringIO()
    printed = out or kept_out
    erring = error or kept_error
    parsing = Parsing()
    typed_in = typed_in.model_copy(update={"asking": asker is not None})
    markup: MarkupMode = "markdown" if printed.isatty() else None
    module = named[0] if named else None
    line = get_command(built(name, offered, module, parsing, typed_in, markup, top=top))
    with redirect_stdout(printed), redirect_stderr(erring):
        try:
            line.main(args=asked, prog_name=name, standalone_mode=True)
            status = 0
        except SystemExit as ended:
            status = ended.code if isinstance(ended.code, int) else 1
    if parsing.unasked is not None and asker is not None:
        parsing.call = called(
            parsing.unasked.runnable, await parsing.unasked.answered(asker)
        )
    hears = None if parsing.data else saying or Saying(out=erring, name=name)
    with heard_by(hears):
        try:
            match parsing.verbing, parsing.call:
                case Verbing() as verbing, _:
                    done = await acted(verbing, offered, answerer, typed_in)
                case None, None:
                    return Typed(
                        status=status,
                        output=kept_out.getvalue(),
                        error=kept_error.getvalue(),
                        listed=listed(offered, named, top) if status == 0 else None,
                    )
                case None, parsed:
                    done = Acted(call=parsed, reply=await answerer.answered(parsed))
        finally:
            if hears is not None:
                hears.finished()
    call, reply = done.call, done.reply
    match reply:
        case Answered(output=output):
            blocks = shown(call, reply)
            if parsing.data or blocks is None:
                text = said(output)
                printed.write(text if not text or text.endswith("\n") else f"{text}\n")
            else:
                draw(blocks, offered.plan.looks, printed)
            status = 0
        case Declined(rejection=rejection):
            refuse(name, rejection.reason, erring)
            status = 1
    return Typed(
        status=status,
        output=kept_out.getvalue(),
        error=kept_error.getvalue(),
        call=call,
        reply=reply,
    )
