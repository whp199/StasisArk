"""Why something went wrong, in the words of a server or a program, and without anybody else's words.

Some servers repeat the piece they stumbled over. That can be what a girl was just writing in her
diary, and this sentence is shown in the window and written in the ship's log.
"""

import re
from typing import Any

# Without a space in it, what stands between quotation marks is mostly a name: a short one stays, and so does what comes after it.
# Anything else is cut to the end of the text, because nobody knows where it ends: there can be a mark in the middle of it.
QUOTES = re.compile(r"""(?<!\w)(["'`])([^\s"'`]{1,200})\1(?!\w)|(?:(?<!\w)["'`]|[“‘„‚«「]|<(?=[\w/|!])|\{|\[\s*(?=["'{\[])).*""", re.S)


def reason(said: Any, most: int = 200) -> str:
    """One line. A short name between quotation marks stays and a long one is an ellipsis; from any other quotation, a tag or a piece of JSON on, the rest is one."""
    said = "; ".join(map(str, said)) if isinstance(said, (list, tuple)) else str(said.get("message") or "") if isinstance(said, dict) else str(said or "")
    if m := re.search(r'"message"\s*:\s*"((?:[^"\\]|\\.)+)"', said): said = said[:m.start()].split("{")[0] + m[1].replace('\\"', '"').replace("\\n", " ")
    said = re.sub(r"((?:\bat|\bfrom) pos(?:ition)? \d+|\bfailed to parse\b[^:]{0,60}):.*", r"\1", said, flags=re.I | re.S)
    return " ".join(QUOTES.sub(lambda m: m[0] if (name := m[2]) and name.isascii() and len(name) < 25 else "…", said).split())[:most].rstrip()
