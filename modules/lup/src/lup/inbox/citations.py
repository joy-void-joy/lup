"""What an agent's words cite, `@12`, `@12.3`, `@dashboard-usable`, `@frictions/keys`, found where Markdown reads prose, so the dashboard's `gd` follows each.

Each is read by an inline rule of markdown-it's, so none is read in code, a
span or a block, nor after a backslash; nor where its `@` follows a letter, a
digit, an `@` or a `_`, as an address's does (`name@1505.example`). A name runs
on over letters, digits and `-_./`, the punctuation it ends with left out, as a
sentence's full stop is.
"""

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline

NAMED = "-_./"
"""What a name runs on over, beside letters and digits."""


# lup: ignore("FBT001", why="markdown-it calls an inline rule with its state and whether it's silent, positionally")
def citing(state: StateInline, silent: bool) -> bool:
    """Read what's cited at the inline position `state` is at, as markdown-it's inline rules do: `@` and a number or a name, leaving a token holding what it read."""
    src, start = state.src, state.pos
    if src[start] != "@":
        return False
    before = src[start - 1] if start > 0 else ""
    if before.isalnum() or before in ["@", "_"]:
        return False
    end = start + 1
    while end < len(src) and (src[end].isalnum() or src[end] in NAMED):
        end += 1
    while end > start + 1 and src[end - 1] in NAMED:
        end -= 1
    if end == start + 1:
        return False
    if not silent:
        token = state.push("cited", "", 0)
        # lup: ignore("string-slice", why="markdown-it's inline rules read their text by position, as its own rules do: what's cited is what lies between its `@` and where its name or number ends")
        token.content = src[start:end]
    state.pos = end
    return True


def cited(text: str) -> list[str]:
    r"""Return what `text` cites where Markdown reads prose, each once, in the order they first come.

    >>> cited("see @12 and @12.3, ask @dashboard-usable.\nnot `@7`, nor \\@8, nor me@9")
    ['@12', '@12.3', '@dashboard-usable']
    """
    reader = MarkdownIt("commonmark")
    reader.inline.ruler.before("text", "cited", citing)
    found = [
        each.content
        for block in reader.parse(text)
        if block.type == "inline" and block.children is not None
        for each in block.children
        if each.type == "cited"
    ]
    return list(dict.fromkeys(found))
