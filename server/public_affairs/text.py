"""Hilfsfunktionen für Textabgleich und Namen."""
from __future__ import annotations

import html
import re

_TAG = re.compile(r"<[^>]+>")
_TITLES = re.compile(r"\b(Dr\.|Prof\.|Dipl\.-\w+\.?|h\.\s?c\.|med\.|rer\.\s?\w+\.)\s*", re.I)


def strip_html(s: str | None) -> str:
    if not s:
        return ""
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", s))).strip()


def match_terms(text: str | None, terms: list[str]) -> list[str]:
    """Liefert alle Suchbegriffe, die (case-insensitiv, als Teilstring) im Text vorkommen."""
    if not text:
        return []
    t = text.lower()
    return [term for term in terms if term.lower() in t]


def clip(s: str | None, n: int = 400) -> str:
    s = strip_html(s)
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + " …"


def person_key(name: str) -> str:
    """Normalisiert Personennamen für den Abgleich DIP <-> abgeordnetenwatch."""
    name = re.sub(r"\(.*?\)", "", name)           # "(Bundestag 2025 - 2029)"
    name = _TITLES.sub("", name)
    name = name.split(",")[0]                      # "Dr. Armin Grau, MdB, GRÜNE"
    return re.sub(r"\s+", " ", name).strip().lower()


def iso_date(s: str | None) -> str | None:
    if not s:
        return None
    m = re.match(r"(\d{4}-\d{2}-\d{2})", str(s))
    if m:
        return m.group(1)
    m = re.match(r"(\d{2})\.(\d{2})\.(\d{4})", str(s))
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return None
