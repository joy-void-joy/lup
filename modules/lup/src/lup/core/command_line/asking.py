"""Asking at a terminal what a command's words left out, vite-style: each field marked to be asked (`Ask`, `Hidden`), in its model's order.

A model a command takes marks a field with the question it's asked by, and how:
text with a hint, one of some words each said in a line, checkboxes for a list
of them, a yes or no, or hidden as it's typed, as a secret is. The mark is in the
field's JSON Schema (`ASKED`), so the command line reads it from the plan, as it
reads every field. The words a question offers may be a module's to say
(`among`): a field of the command's module listing them, as the core's
templates are, read where the plan is made, so a layer adding one adds it to
the question. Typed in full, nothing is asked. Left out, a field is asked
where the command line is at a terminal and its answer isn't asked for as JSON;
anywhere else, where an agent or a script types it, a field the command needs
is refused at once, as every missing argument is, so nothing hangs on a
question nobody will answer.
"""

import sys
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import Field, JsonValue

from lup.core.types import Model, MutableModel

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic.fields import FieldInfo

ASKED = "x-lup-asked"
"""The key of a field's JSON Schema saying how it's asked (`Asked`)."""


class Asked(Model):
    """How a field is asked at a terminal where it's left out: its question, a hint under it, what each of the words it takes means, whether it's asked only after another field's answer, and whether what's typed is hidden."""

    question: str = ""
    """What's asked; its field's description where none is given."""
    hint: str = ""
    """What's said under the question: what a good answer looks like, an
    example."""
    choices: dict[str, str] = {}
    """What each word a field limited to some takes means, by the word, shown
    beside it in the list: those `among` names first, then these."""
    among: str = ""
    """Where the words it offers come from, beside `choices`: a field of the
    command's module listing entries that each say a `name` and a
    `description` (`"templates"`, `Core.templates`), or `modules` (`MODULES`),
    the project's modules it may go without; read where the plan is made,
    which fills `choices` with them. None where it's empty."""
    when: dict[str, JsonValue] = {}
    """The answers to other fields, by their key, after which alone it's
    asked: `{"modules": "custom"}`, or, a list, after any of them:
    `{"template": ["none", "empty"]}`."""
    hidden: bool = False
    """Whether what's typed is hidden, as a secret is."""

    def follows(self, given: dict[str, JsonValue]) -> bool:
        """Say whether it's asked after the answers `given`, by their key: each answer `when` names is the one it says, or one of those it lists.

        >>> Asked(when={"modules": "custom"}).follows({"modules": "lean"})
        False
        >>> Asked(when={"template": ["none", "empty"]}).follows({"template": "empty"})
        True
        """
        return all(
            given.get(key) in value
            if isinstance(value, list)
            else given.get(key) == value
            for key, value in self.when.items()
        )


MODULES = "modules"
"""What `Asked.among` names for the project's modules it may go without: every
one but the core and those the core requires, which no project drops; those
lup selects by default ticked at first."""


class Among(Model):
    """What a question's `among` offers, as the plan is made: each word with what it means, and, for a list, those ticked at first."""

    choices: dict[str, str]
    ticked: list[str] | None = None
    """The words ticked at first, where the field takes a list; none to tick
    those its default holds."""


# lup: ignore("N802", why="a field's marker, written as pydantic's own `Field` is, inside `Annotated`")
def Ask(
    question: str,
    *,
    hint: str = "",
    choices: dict[str, str] | None = None,
    among: str | None = None,
    when: dict[str, JsonValue] | None = None,
) -> FieldInfo:
    """Mark a field to be asked by `question` at a terminal where it's left out, as `Annotated[str, lup.Ask("What's it called?", hint="e.g. maths-papers")]`: with `hint` under it, the words a field of its module lists (`among`) and what each word means (`choices`), and only after the answers `when` gives.

    >>> Ask("What's it called?").json_schema_extra
    {'x-lup-asked': {'question': "What's it called?"}}
    """
    asked = Asked(
        question=question,
        hint=hint,
        choices=choices or {},
        among=among or "",
        when=when or {},
    )
    return Field(
        json_schema_extra={ASKED: asked.model_dump(mode="json", exclude_defaults=True)}
    )


type Hidden = Annotated[str, Field(json_schema_extra={ASKED: {"hidden": True}})]
"""Words a field takes hidden: asked at a terminal as they're typed, unseen, by
the field's description, where they're left out; read from standard input
where it isn't a terminal, as `echo "$TOKEN" | lup machine keep token` gives
them, so they're never typed on a command line, where the shell's history and
`ps` would keep them."""


def offering(schema: JsonValue, among: Callable[[str], Among]) -> JsonValue:
    """Return `schema` with each question naming where its words come from (`Asked.among`) given them, before its own, `among` saying what each name offers; and the field's default, where it says which are ticked.

    Raise what `among` raises, for a name nothing offers words by.
    """
    match schema:
        case dict():
            walked = {key: offering(value, among) for key, value in schema.items()}
            asked = walked.get(ASKED)
            if not isinstance(asked, dict):
                return walked
            marked = Asked.model_validate(asked)
            if not marked.among:
                return walked
            offered = among(marked.among)
            filled = marked.model_copy(
                update={"choices": {**offered.choices, **marked.choices}}
            )
            marks: JsonValue = filled.model_dump(mode="json", exclude_defaults=True)
            ticked: dict[str, JsonValue] = (
                {} if offered.ticked is None else {"default": list(offered.ticked)}
            )
            return {**walked, **ticked, ASKED: marks}
        case list():
            return [offering(each, among) for each in schema]
        case _:
            return schema


class Question(Model):
    """One question, as it's put: how it's answered, what's asked, the hint under it, the words it offers with what each means, and its default."""

    kind: Literal["text", "hidden", "pick", "check", "confirm"]
    """Words, words typed unseen, one word from a list, any words ticked from a
    list, or yes or no."""
    question: str
    hint: str = ""
    choices: dict[str, str] = {}
    default: JsonValue = None


class Asker(ABC):
    """What asks a question at a terminal: the operator, through `questionary`, or a promise's script."""

    @abstractmethod
    async def asked(self, question: Question) -> JsonValue:
        """Ask `question` and return its answer: words, a word, a list of words, or yes or no, as its kind says."""


class Questioning(Model, Asker):
    """The operator, asked at their terminal through `questionary`, its keys theirs: arrows and Enter to pick, Space to tick a box."""

    async def asked(self, question: Question) -> JsonValue:
        """Ask `question` as its kind says, the hint as questionary's instruction, each word beside what it means."""
        import questionary

        hint = question.hint or None
        listed = [
            questionary.Choice(
                title=f"{word}  {said}".strip(),
                value=word,
                checked=isinstance(question.default, list) and word in question.default,
            )
            for word, said in question.choices.items()
        ]
        match question.kind:
            case "text":
                default = "" if question.default is None else str(question.default)
                prompt = questionary.text(
                    question.question, instruction=hint, default=default
                )
            case "hidden":
                prompt = questionary.password(question.question, instruction=hint)
            case "pick":
                default = None if question.default is None else str(question.default)
                prompt = questionary.select(
                    question.question, choices=listed, default=default
                )
            case "check":
                prompt = questionary.checkbox(question.question, choices=listed)
            case "confirm":
                prompt = questionary.confirm(
                    question.question, default=question.default is True
                )
        return await prompt.unsafe_ask_async()


class Answers(MutableModel, Asker):
    """A script's answers, by the question asked: how a promise answers what the command line asks, and sees what it asked."""

    answers: dict[str, JsonValue] = {}
    """Each answer, by its question as asked."""
    asked_questions: list[Question] = []
    """Each question asked, in order."""

    async def asked(self, question: Question) -> JsonValue:
        """Answer `question` from the script, noting it was asked; raise `KeyError` where the script gives no answer to it."""
        self.asked_questions = [*self.asked_questions, question]
        return self.answers[question.question]


def piped() -> str | None:
    """Return the first line given on standard input where it isn't a terminal, a hidden field's words when piped; none where it is one or gives nothing."""
    if sys.stdin.isatty():
        return None
    return sys.stdin.readline().removesuffix("\n") or None
