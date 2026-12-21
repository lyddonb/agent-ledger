"""Text as a reader should see it, shared by every command that prints ledger text."""
from __future__ import annotations

import re
import unicodedata

_INVISIBLE_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co", "Cn", "Mn", "Me", "Zs", "Zl", "Zp"})
_FILLERS = frozenset("ᅟᅠㅤﾠ")


def visible(text: str) -> str:
    """Invisible and bidi-affecting characters, line breaks included, written as \\uXXXX, so one
    row can't hide text, start a new line or pass for another. A plain space stays a space."""
    return "".join(
        f"\\u{ord(ch):04x}" if ch != " " and (unicodedata.category(ch) in _INVISIBLE_CATEGORIES
                                             or ch in _FILLERS) else ch
        for ch in text)


def code_span(text: str) -> str:
    """A Markdown code span that holds `text` and nothing else. Its fence is one backtick longer
    than any run inside, and a pipe is written \\| so it can't end the table cell: a pipe after a
    backslash is escaped in a table however many backslashes come before it."""
    body = visible(text).replace("|", "\\|")
    if not body.strip():
        body = "(blank)"
    longest = max((len(run) for run in re.findall(r"`+", body)), default=0)
    fence = "`" * (longest + 1)
    pad = " " if body.startswith("`") or body.endswith("`") else ""
    return f"{fence}{pad}{body}{pad}{fence}"
