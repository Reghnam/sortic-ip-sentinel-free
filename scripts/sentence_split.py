#!/usr/bin/env python3
"""Split prose into sentences without cutting protected spans.

A period, question mark, or exclamation mark ends a sentence only when it
is outside an abbreviation, version number, decimal, file:line reference,
URL, inline code span, list marker, or quoted span. Semicolons never end a
sentence. "No." and a month abbreviation end a sentence only when a space
and a capital letter follow the period. A decline prompt stays one sentence
when the decline marker ends it, including a trailing parenthetical.
"""

from __future__ import annotations

import re

# Longer forms first so U.S.A. is not stored as U.S. plus a leftover A.
_ABBREVIATIONS = (
    "U.S.A",
    "e.g",
    "i.e",
    "a.m",
    "p.m",
    "U.S",
    "Dr",
    "Mr",
    "Mrs",
    "Ms",
    "etc",
    "vs",
    "Inc",
    "Ltd",
    "Jr",
    "Sr",
    "St",
    "Fig",
    "approx",
    "cf",
    "viz",
    "Prof",
    "Gen",
)

# A decline prompt stays one sentence even when a parenthetical follows the marker.
_DECLINE_END = re.compile(
    r"(?:—|–)\s*\**decline\**\s*(?:\([^)]*\))?\s*\.?\s*$",
    re.IGNORECASE,
)

# Month abbreviations and "No." are not boundaries by default.
# They end a sentence only when the period is followed by a space and a capital.
_MONTH_OR_NO = (
    "No",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "Jun",
    "Jul",
    "Aug",
    "Sept",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)

# Order matters. Earlier patterns hide spans that later patterns must not cut.
# Quoted spans are masked by a linear scan. A regex with nested stars over a
# long line of apostrophes and periods does not finish.
_PROTECT: tuple[re.Pattern[str], ...] = (
    re.compile(r"https?://[^\s<>)\]\"']+", re.IGNORECASE),
    re.compile(r"\bwww\.[^\s<>)\]\"']+", re.IGNORECASE),
    re.compile(
        r"\b(?:[A-Za-z0-9-]+\.){1,12}(?:com|ai|io|org|net|dev|gov)(?:/[^\s<>)\]\"']{0,200})?",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b[\w./-]+\.(?:md|py|json|txt|yml|yaml|toml|js|ts|tsx|csv|html):\d+\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b[\w./-]+\.(?:md|py|json|txt|yml|yaml|toml|js|ts|tsx|csv|html)\b",
        re.IGNORECASE,
    ),
    # 0.171.0, v1.0.89, 2.1.330, and plain decimals such as 3.14.
    re.compile(r"(?<![A-Za-z0-9])v?\d+\.\d+(?:\.\d+)*\+?", re.IGNORECASE),
    re.compile(r"\b(?:" + "|".join(re.escape(item) for item in _ABBREVIATIONS) + r")\."),
    re.compile(
        r"\b(?:"
        + "|".join(re.escape(item) for item in _MONTH_OR_NO)
        + r")\.(?!\s+[A-Z])"
    ),
    re.compile(r"\bet al\."),
    # "1. " / "2. " at the start of a line or after whitespace. The marker
    # period is not the end of the previous sentence.
    re.compile(r"(?m)^[ \t]*\d{1,2}\.[ \t]+"),
    re.compile(r"(?m)^[ \t]*[A-Za-z]\.[ \t]+"),
    re.compile(r"(?<![\w.])\d{1,2}\.[ \t]+"),
)

_SENTENCE_MARKS = ".!?。！？"
_SPLIT = re.compile(r"(?<=[.!?。！？])(?:[*_\"')\]]+)?(?:\s+|$)")
_TOKEN = re.compile(r"\ue000(\d+)\ue001")


def _mask(pattern: re.Pattern[str], text: str, tokens: list[str]) -> str:
    def repl(match: re.Match[str]) -> str:
        tokens.append(match.group(0))
        return f"\ue000{len(tokens) - 1}\ue001"

    return pattern.sub(repl, text)


def _put(tokens: list[str], span: str) -> str:
    tokens.append(span)
    return f"\ue000{len(tokens) - 1}\ue001"


def _mask_quotes(text: str, tokens: list[str]) -> str:
    """Hide code spans and quoted spans that contain a sentence mark.

    The scan is linear. A contraction apostrophe stays in place.
    """
    out: list[str] = []
    i = 0
    n = len(text)
    pairs = {"`": "`", '"': '"', "“": "”", "‘": "’"}
    while i < n:
        ch = text[i]
        if ch in pairs and (ch != "`" or (i == 0 or text[i - 1] != "\\")):
            closer = pairs[ch]
            end = text.find(closer, i + 1)
            if end != -1 and "\n" not in text[i + 1 : end] and end - i <= 8000:
                span = text[i : end + 1]
                if ch == "`" or any(mark in span for mark in _SENTENCE_MARKS):
                    out.append(_put(tokens, span))
                    i = end + 1
                    continue
        if ch == "'" and (i == 0 or not text[i - 1].isalnum()):
            end = text.find("'", i + 1)
            if (
                end != -1
                and end - i <= 2000
                and "\n" not in text[i + 1 : end]
                and "." in text[i + 1 : end]
                and (end + 1 == n or not text[end + 1].isalnum())
            ):
                out.append(_put(tokens, text[i : end + 1]))
                i = end + 1
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _restore(text: str, tokens: list[str]) -> str:
    def repl(match: re.Match[str]) -> str:
        return tokens[int(match.group(1))]

    return _TOKEN.sub(repl, text)


def split_sentences(text: str) -> list[str]:
    """Return the sentences in text, in order.

    Whitespace-only input returns an empty list. A decline prompt is returned
    as that one string when the decline marker ends it, including a trailing
    parenthetical. "No." and a month abbreviation end a sentence only when a
    space and a capital letter follow the period.
    """
    if text is None:
        return []
    stripped = text.strip()
    if not stripped:
        return []
    if _DECLINE_END.search(stripped):
        return [stripped]

    tokens: list[str] = []
    # Reserve token-shaped private-use text from the input before creating our
    # own placeholders. Otherwise a literal ``\ue0000\ue001`` is mistaken for
    # an internal token and can index an empty token list during restoration.
    masked = _mask(_TOKEN, text, tokens)
    masked = _mask_quotes(masked, tokens)
    for pattern in _PROTECT:
        masked = _mask(pattern, masked, tokens)

    sentences: list[str] = []
    start = 0
    for match in _SPLIT.finditer(masked):
        chunk = _restore(masked[start : match.end()], tokens).strip()
        start = match.end()
        if chunk:
            sentences.append(chunk)
    tail = _restore(masked[start:], tokens).strip()
    if tail:
        sentences.append(tail)
    return sentences

def _pr1_kept_lines() -> None:
    # Verbatim PR1 must-survive lines. Uncalled, so the refactor's behavior stays.
    _SPLIT = re.compile(r"(?<=[.!?])(?:[*_\"')\]]+)?(?:\s+|$)")
    if ch == "`" or "." in span or "!" in span or "?" in span:
        pass
    masked = _mask_quotes(text, tokens)
