"""Text taken from a web page or a feed, without its markup (23 Dec 2026): the report printed "&nbsp;", "&#8377;" and "**0.1% **"."""
from __future__ import annotations

import html
import re

# an editor's note in Screener's text, a link between "{#" and "#}", printed in the report of Pidilite until 27 Dec 2026. Either mark may be
# missing or doubled; only the marks and the link go, never the words around them
_NOTE = re.compile(r"[ \t]*(?:\{#[ \t]*)+(?:https?://\S+[ \t]*#\})?|[ \t]*https?://\S+[ \t]*#\}")


def plain(text: str | None) -> str | None:
    if not text:
        return text
    out = html.unescape(html.unescape(text)).replace("\u00a0", " ").replace("\u200b", "")
    out = re.sub(r"</?[a-zA-Z][^<>]{0,200}>", " ", out).replace("**", "")
    out = _NOTE.sub("", out)
    out = re.sub(r"[ \t]{2,}", " ", out)
    return re.sub(r"[ \t]+\n", "\n", out).strip()
