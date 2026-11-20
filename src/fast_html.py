"""Abstração rápida de parsing HTML com fallback transparente para BeautifulSoup."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup

try:
    from selectolax.parser import HTMLParser as _SelectolaxHTMLParser

    HAS_SELECTOLAX = True
except ImportError:
    _SelectolaxHTMLParser = None
    HAS_SELECTOLAX = False

_WHITESPACE_RE = re.compile(r"\s+")


def _collapse_ws(text: str) -> str:
    return _WHITESPACE_RE.sub(" ", text).strip()


def visible_title_and_text(html: str, *, max_chars: int = 20000) -> tuple[str, str]:
    """Extrai o título e o texto visível normalizados (sem script/style/noscript)."""
    raw = str(html or "")
    if not raw:
        return "", ""

    if HAS_SELECTOLAX and _SelectolaxHTMLParser is not None:
        tree = _SelectolaxHTMLParser(raw)
        title_node = tree.css_first("title")
        title = _collapse_ws(title_node.text(separator=" ") if title_node is not None else "")
        tree.strip_tags(["script", "style", "noscript"])
        visible = _collapse_ws(tree.text(separator=" "))
        return title, visible[:max_chars]

    soup = BeautifulSoup(raw, "html.parser")
    title = _collapse_ws(soup.title.get_text(" ", strip=True) if soup.title else "")
    for node in soup(["script", "style", "noscript"]):
        node.decompose()
    visible = _collapse_ws(" ".join(soup.stripped_strings))
    return title, visible[:max_chars]
