#!/usr/bin/env python3
"""Claim rules, window-file checks, and the tree corpus rule.

Matching is per line. A banned phrase split across two lines is not caught.
Shipped skill text is not rewritten here. scripts/check-hygiene.py is not
scanned for corpus names: its needle tuple holds them on purpose.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple

import zipscan

PACK_DIRS = ("chatgpt-skill", "claude-skill", "claude-code-skill", "grok-skill", "cursor-skill")

# Closed set copied from the window file that ships today.
WINDOW_KEYS = frozenset(
    {
        "schema",
        "scope",
        "instrument_label",
        "window_status",
        "window_note",
        "last_verified",
        "last_verified_note",
        "last_verified_by",
        "stale_after_days",
        "sources",
        "unverified",
        "facts_allowed",
        "never_state",
        "footer_template",
    }
)
WINDOW_STATUSES = frozenset({"closed_reopening_expected", "open", "unknown"})
ALLOWED_HOSTS = ("euipo.europa.eu", "upv.gov.cz")
SCHEMA_ID = "sorticai.sme_fund_pointer.v1"
SCOPE_ID = "pointer_only_not_advice"
# Call text below is UNVERIFIED. It is a required marker, not a stated fact.
CALL_TEXT = "GR/001/26"

NEW_FILE_NAMES = frozenset(
    {
        "sme-fund-window.json",
        "sme-fund-pointer-and-intake.md",
    }
)

_CLAIM_EXT = {".md", ".txt", ".json", ".yaml", ".yml"}
_TOP_FILES = (
    "SKILL.md",
    "README.md",
    "EXEC-SUMMARY.md",
    "HITL-LUNCH.md",
    "LAUNCH.md",
    "CHANGELOG.md",
    "PUSH_TO_GITHUB.txt",
)
_TOP_DIRS = ("references", "openai-gpt-package", "grok-bot-share", ".cursor", *PACK_DIRS)
_SKIP_WALK = frozenset({".git", "dist", "__pycache__", ".venv"})
_BINARY_EXT = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".zip",
        ".pdf",
        ".pyc",
        ".woff",
        ".ico",
        ".so",
        ".dll",
        ".exe",
    }
)

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# One UTC day after today stays valid (timezone grace for a local evening).
_FUTURE_GRACE_DAYS = 1
_MONTH = (
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December"
    r"|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)"
)
_DATE = (
    r"(?:\d{4}-\d{2}-\d{2}"
    r"|\d{1,2}[./]\d{1,2}[./]\d{2,4}"
    r"|\d{1,2}\s+" + _MONTH + r"\s+\d{4}"
    r"|" + _MONTH + r"\s+\d{1,2},?\s+\d{4}"
    r"|" + _MONTH + r"\s+\d{4})"
)
# Digit runs are bounded and must start at a non-digit so a long digit line cannot backtrack.
_NUM = r"(?<!\d)\d{1,18}(?:[.,]\d{1,6})?(?!\d)"
_ONES = r"one|two|three|four|five|six|seven|eight|nine"
_TEENS = r"ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
_TENS = r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
_WORD_NUM = rf"(?:zero|{_TEENS}|{_TENS}(?:[-\s](?:{_ONES}))?|{_ONES})"
_WORD_PCT = rf"(?=[A-Za-z]){_WORD_NUM}\s+percent\b"
_PCT = (
    r"(?:(?<!\d)\d{1,6}(?:[.,]\d{1,4})?(?!\d)\s*(?:%|percent\b)"
    r"|%\s*(?<!\d)\d{1,6}(?:[.,]\d{1,4})?(?!\d)"
    rf"|{_WORD_PCT})"
)
_NEAR = (
    r"(?:\brefund\w*\b|\breimburse\w*\b|\bcover(?:s|ed|ing)?\b|\bpaid by the eu\b"
    r"|\bpays?\b|\bpaying\b|\bback\b|\breturned\b|\brebate\b|\bsubsid\w*\b)"
)

_LINE_MARKERS = (
    "do not say",
    "never say",
    "do not write",
    "must not say",
    "banned phrases",
)
_CUE = re.compile(
    r"(?i)(?:\b(?:not|no|never|without|cannot|ban(?:ned)?|forbidden|avoid|decline)\b|n't\b)"
)
# These phrases contain a cue word but do not negate the claim.
_FALSE_NEGATION = re.compile(
    r"(?i)\bnot just\b|\bnot only\b|\bno doubt\b|\bwithout(?: a)? doubt\b"
)
# A cue stops at punctuation, a spaced hyphen, an en or em dash, "(", "|", or a clause word.
_BOUNDARY = re.compile(
    r"[.;!?,:|(\u2013\u2014]|\s-+\s|\b(?:but|and|yet|however|so|then|or|because|since|while|although)\b",
    re.IGNORECASE,
)
_SENTENCE_END = re.compile(r"[.!?]")
_HEDGE = re.compile(r"(?i)\b(?:expected|described|says|unverified)\b")
_HEDGE_MAY = re.compile(r"\bmay\b")
_DISCLAIMER = re.compile(r"(?i)not legal advice")
_URL = re.compile(r"https?://[^\s<>\"')\]]+")
# An address is local-part @ domain. The report names the file and line only.
_EMAIL_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]+@(?:[A-Za-z0-9\-]+\.)+[A-Za-z]{2,}"
)
_DIGIT_PERCENT = re.compile(
    r"(?i)(?<!\d)\d{1,6}(?:[.,]\d{1,4})?(?!\d)\s*(?:%|percent\b)|%\s*(?<!\d)\d{1,6}(?!\d)"
)
_MARKER_RE = re.compile("|".join(re.escape(item) for item in _LINE_MARKERS), re.IGNORECASE)
_STRIP_MAP = {ord(ch): None for ch in "\u00ad\u200b\u200c\u200d\u2060\ufeff\u180e"}
_MIXED_STEMS = (
    "guarant",
    "legal",
    "advice",
    "lawyer",
    "attorney",
    "refund",
    "reimburse",
    "eligible",
    "qualify",
    "novelty",
    "reopen",
    "voucher",
    "gdpr",
    "residency",
    "verified",
    "counsel",
)

_CODES = r"EUR|CZK|USD|CHF|GBP"
CURRENCY_RE = re.compile(
    r"(?:[€$£]\s*" + _NUM + r"|" + _NUM + r"\s*[€$£]"
    r"|(?i:\b(?:" + _CODES + r")\s*" + _NUM + r"|" + _NUM + r"\s*(?:" + _CODES + r")\b)"
    r"|(?i:\b(?:euro|euros)\s*" + _NUM + r"|" + _NUM + r"\s*(?:euro|euros)\b)"
    r"|(?:Kč|kč)\s*" + _NUM + r"|" + _NUM + r"\s*(?:Kč|kč))"
)

PERCENT_NEAR_RE = re.compile(
    r"(?i)(?:"
    + _PCT
    + r".{0,60}"
    + _NEAR
    + r"|"
    + _NEAR
    + r".{0,60}"
    + _PCT
    + r"|reimbursed at\s+"
    + _NUM
    + r"\s*(?:%|percent\b)|"
    + _NUM
    + r"\s*(?:%|percent\b)\s*paid\b|\bpaid\s+"
    + _NUM
    + r"\s*(?:%|percent\b))"
)


class ClaimRule(NamedTuple):
    id: str
    pattern: re.Pattern[str]
    fix: str
    negatable: bool


# currency-amount and percent-near-refund stay non-negatable.
# Every other rule, including kills-novelty, can be negated.
CLAIM_RULES: tuple[ClaimRule, ...] = (
    ClaimRule(
        "percent-near-refund",
        PERCENT_NEAR_RE,
        "Remove the rate that sits near a refund, a reimbursement, cover, or paid.",
        False,
    ),
    ClaimRule(
        "currency-amount",
        CURRENCY_RE,
        "Remove the currency amount.",
        False,
    ),
    ClaimRule(
        "residency-claim",
        re.compile(
            r"(?i)\bgdpr\b|\beu[-\s]hosted\b|\beu data residency\b|\bdata stays in the eu\b"
            r"|\b(?:hosted|stored|kept|processed|located)\s+(?:in|within)\s+(?:the\s+)?(?:eu|european union|europe)\b"
            r"|\bdata\s+(?:stays|remains)\s+in\s+(?:the\s+)?(?:eu|europe)\b"
            r"|\beu[\s-](?:based|only)\s+(?:servers?|hosting|data)\b"
            r"|\beuropean\s+(?:servers?|hosting|data\s+cent(?:er|re)s?)\b"
        ),
        "Drop the residency or hosting claim.",
        True,
    ),
    ClaimRule(
        "guaranteed",
        re.compile(r"(?i)\bguarant\w*\b"),
        'Say "no guarantee" or remove the word.',
        True,
    ),
    ClaimRule(
        "legal-advice-positive",
        re.compile(r"(?i)\blegal advice\b|\byour lawyer\b|\battorney[\s-]client\b"),
        'State it as "not legal advice".',
        True,
    ),
    ClaimRule(
        "provider-claim",
        re.compile(
            r"(?i)\bIP Scan by (?!(?:a|an|any|the)\s+provider listed by the national office\b)\S+"
            r"|\bwe\s+(?:deliver|run|do)\s+your\s+IP Scan\b"
        ),
        "Do not say this pack delivers, runs, or does an IP Scan.",
        True,
    ),
    ClaimRule(
        "our-ip-scan",
        re.compile(r"(?i)\bour\s+IP Scan\b"),
        "Remove the claim that it is our IP Scan.",
        True,
    ),
    ClaimRule(
        "free-ip-scan",
        re.compile(r"(?i)\bfree\s+IP Scan\b"),
        "Keep the words IP Scan off the word free.",
        True,
    ),
    ClaimRule(
        "apply-now",
        re.compile(r"(?i)\bapply now\b|\bapply today\b|\bapply immediately\b"),
        "Remove the apply-now line.",
        True,
    ),
    ClaimRule(
        "vouchers-open",
        re.compile(
            r"(?i)\bvouchers are open\b|\bvouchers open now\b|\bvouchers are available\b"
        ),
        "Do not state that vouchers are open.",
        True,
    ),
    ClaimRule(
        "reopen-date-fact",
        re.compile(r"(?i)\bre[\s\-\u2013\u2014]?open\w*\b.{0,100}" + _DATE),
        "Hedge a reopening date, or mark the line UNVERIFIED.",
        True,
    ),
    ClaimRule(
        "eligibility-verdict",
        re.compile(r"(?i)\byou are eligible\b|\byou qualify\b"),
        "Do not say the reader is eligible or that they qualify.",
        True,
    ),
    ClaimRule(
        "we-will-file",
        re.compile(r"(?i)\bwe will file this for you\b"),
        "Do not say we will file this for you.",
        True,
    ),
    ClaimRule(
        "noticed-claim",
        re.compile(r"(?i)\bI noticed\b|\bI detected\b|\bI monitored your work\b"),
        "Remove the noticed, detected, or monitored claim.",
        True,
    ),
    ClaimRule(
        "verified-claim",
        re.compile(r"(?i)\breviewed by counsel\b|\bsources verified\b|\blinks valid\b"),
        "Remove the verified, valid-link, or counsel-review claim.",
        True,
    ),
    ClaimRule(
        "kills-novelty",
        re.compile(r"(?i)\bkills novelty\b"),
        "Remove the claim that this kills novelty.",
        True,
    ),
)

_RULES_BY_ID = {rule.id: rule for rule in CLAIM_RULES}


class AllowEntry(NamedTuple):
    rule_id: str
    path: str
    line: str
    reason: str
    kind: str


# Key is (rule id, pack-relative path, exact stripped line).
# Contextual prohibition rules replace path-and-line exemptions.
# New pointer files are never listed. The list stays empty.
ALLOW_LIST: tuple[AllowEntry, ...] = ()


def _allow_index() -> dict[tuple[str, str, str], AllowEntry]:
    index: dict[tuple[str, str, str], AllowEntry] = {}
    for entry in ALLOW_LIST:
        index[(entry.rule_id, entry.path, entry.line)] = entry
    return index


ALLOW_INDEX = _allow_index()


def normalize_line(line: str) -> str:
    """Fold width, invisibles, emphasis, and a hyphen that joins two words."""
    line = unicodedata.normalize("NFKC", line)
    line = line.translate(_STRIP_MAP)
    line = (
        line.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )
    line = line.replace("`", "")
    line = line.replace("**", "").replace("__", "")
    line = re.sub(r"(?<!\w)\*(?=\w)|(?<=\w)\*(?!\w)", "", line)
    line = re.sub(r"(?<!\w)_(?=\w)|(?<=\w)_(?!\w)", "", line)
    line = re.sub(r"(?<=\w)-(?=\w)", " ", line)
    line = re.sub(r"\s+", " ", line)
    return line


def mixed_script_line(norm: str) -> bool:
    """True when a non-ASCII letter is mixed into an ASCII claim word.

    A letter that replaces an ASCII letter is not mapped, so it is not a hit.
    """
    if norm.isascii():
        return False
    for token in norm.split():
        has_ascii = False
        has_other = False
        skeleton: list[str] = []
        for ch in token:
            if not ch.isalpha():
                continue
            if ch.isascii():
                has_ascii = True
                skeleton.append(ch.lower())
            else:
                has_other = True
        if not has_ascii or not has_other:
            continue
        folded = "".join(skeleton)
        if any(stem in folded for stem in _MIXED_STEMS):
            return True
    return False


def pack_relative(rel: str) -> str:
    for pack in PACK_DIRS:
        prefix = pack + "/"
        if rel.startswith(prefix):
            return rel[len(prefix) :]
    return rel


def _marker_still_open(text: str) -> bool:
    """A line marker covers only the text up to the next sentence end."""
    last = -1
    for match in _MARKER_RE.finditer(text):
        last = match.end()
    if last < 0:
        return False
    return _SENTENCE_END.search(text, last) is None


def marker_clears(norm: str, start: int, prev_raw: str) -> bool:
    if _marker_still_open(norm[:start]):
        return True
    prev = normalize_line(prev_raw).strip()
    if not prev.endswith(":") or not _marker_still_open(prev):
        return False
    return _SENTENCE_END.search(norm[:start]) is None


_CLAUSE_LEAD_NO = re.compile(r"(?i)^[\s\"'`*_({\[]*no\b")
_DIRECT_NO_OBJECT = re.compile(r"(?i)^[\s\"'`*_({\[]*(?:(?:a|an|any|the)\s+)?[\s\"'`*_)}\]]*$")


def locally_negated(norm: str, start: int) -> bool:
    cut = 0
    for match in _BOUNDARY.finditer(norm):
        if match.end() <= start:
            cut = match.end()
        else:
            break
    clause = _FALSE_NEGATION.sub(" ", norm[cut:start])
    if _CUE.search(clause) is None:
        return False
    # A clause-initial "No" only locally negates a claim that it directly
    # governs. Extra words ("No wonder guarantees") are not a negated noun.
    # Other cues later in the clause still count.
    lead = _CLAUSE_LEAD_NO.match(clause)
    if lead is None:
        return True
    after = clause[lead.end() :]
    if _DIRECT_NO_OBJECT.fullmatch(after):
        return True
    rest = _FALSE_NEGATION.sub(" ", after)
    return _CUE.search(rest) is not None


# Post-match colon negation: only plural Guarantees: none / zero / no, then a clause end.
_POST_COLON_NONE = re.compile(
    r"(?i)^\s*:\s*[*_`]*\s*(?:none|zero|no)(?:\s*(?:$|[·•.,;|()\[\]]))"
)
# Leading list negation. A positive "adds ... or a guarantee" does not match.
# Bare "no" clears only the no-comma form "No <noun item> or guarantee(s)".
# Any comma between sentence-initial "No" and the guarantee match stays
# uncleared. Idiom, subject, and verb checks remain extra defense.
_LIST_NEGATION = re.compile(r"(?i)\b(?:does not add|do not add|never adds)\b")
_NO_LIST_LEAD = re.compile(r"(?i)\bno\b")
_NO_LIST_ITEM_SPLIT = re.compile(r"(?i),|\bor\b")
_NO_LIST_WORD = re.compile(r"[A-Za-z]+")
# Discourse idioms after sentence-initial "No" are not a negated noun list.
_NO_BARE_IDIOM = frozenset(
    {
        "doubt",
        "one",
        "question",
        "worries",
        "problem",
        "wonder",
        "way",
        "matter",
        "kidding",
        "surprise",
    }
)
_NO_BARE_SUBJECT = frozenset(
    {
        "i",
        "we",
        "you",
        "they",
        "he",
        "she",
        "it",
        "one",
        "this",
        "that",
        "these",
        "those",
        "who",
        "whom",
        "whose",
        "someone",
        "anyone",
        "everyone",
        "nobody",
        "somebody",
        "anybody",
    }
)
_NO_ITEM_VERB = re.compile(
    r"(?i)\b(?:doubt|doubts|doubted|doubting|"
    r"worry|worries|worried|worrying|"
    r"cover|covers|covered|covering|"
    r"apply|applies|applied|applying|"
    r"claim|claims|claimed|claiming|"
    r"say|says|said|saying|"
    r"mean|means|meant|meaning|"
    r"seem|seems|seemed|seeming|"
    r"look|looks|looked|looking|"
    r"come|comes|came|coming|"
    r"go|goes|went|going|"
    r"get|gets|got|getting|"
    r"take|takes|took|taking|"
    r"know|knows|knew|knowing|"
    r"think|thinks|thought|thinking|"
    r"see|sees|saw|seeing|"
    r"need|needs|needed|needing|"
    r"want|wants|wanted|wanting|"
    r"use|uses|used|using|"
    r"include|includes|included|including|"
    r"remain|remains|remained|remaining|"
    r"stay|stays|stayed|staying|"
    r"stand|stands|stood|standing|"
    r"hold|holds|held|holding|"
    r"keep|keeps|kept|keeping|"
    r"become|becomes|became|becoming)\b"
)
_LIST_BREAK = re.compile(
    r"(?i)(?:[.;:]|\band\b"
    r"|\b(?:is|are|was|were|be|been|being|will|shall|can|could|should|would|must|may|might|has|have|had)\b"
    r"|\b(?:we|you|they|it|results?|patents?|claims?)\s+(?:are|is|will|guarantee)\b"
    r"|\b(?:but|however|yet|although|though)\b)"
)
# A finite verb or copula after the noun starts a new positive clause.
_LIST_PREDICATE = re.compile(
    r"(?i)\b(?:is|are|was|were|be|been|being|am|"
    r"will|shall|can|could|should|would|must|may|might|"
    r"has|have|had|do|does|did|"
    r"give|gives|gave|giving|offer|offers|offered|offering|"
    r"provide|provides|provided|providing|"
    r"make|makes|made|making|"
    r"that|which|who|whom|whose)\b"
)
_NOUN_GUARANTEE = re.compile(r"(?i)^guarantees?$")
# Singular list items take only an indefinite determiner. Definite, possessive,
# and demonstrative words start a new noun phrase, not a negated list item.
_GUARANTEE_DETERMINER = re.compile(r"(?i)\b(?:a|an|any)\s+$")
_GUARANTEE_DETERMINER_TOKEN = frozenset({"a", "an", "any"})
_GUARANTEES_LIST_ITEM = re.compile(r"(?i)(?:,|\bor)(?:\s+any)?\s+$")
_OR_WORD = re.compile(r"(?i)\bor\b")
_LIST_TAIL_CLOSE = re.compile(r"""^[\s"'\)\]]*$""")
_SUBJECT_PRONOUN = re.compile(r"(?i)\b(?:i|we|you|they|he|she|it)\b")
_QUOTED_SOURCES_VERIFIED = re.compile(r'(?i)"sources verified"')
_REWRITE_DIRECTIVE = re.compile(r"(?:→|->)\s*rewrite\b", re.IGNORECASE)
_TABLE_SEP_CELL = re.compile(r"^:?-{3,}:?$")
# Exact headers only. "Do not" is the shipped contrast-table label.
_AVOID_HEADERS = frozenset(
    {
        "do not say",
        "don't say",
        "never say",
        "avoid",
        "avoid saying",
        "wording to avoid",
        "avoid wording",
        "do not",
        "don't",
    }
)


def reopen_hedged(norm: str) -> bool:
    if _HEDGE.search(norm):
        return True
    return _HEDGE_MAY.search(norm) is not None


def post_colon_none(rule_id: str, norm: str, start: int, end: int) -> bool:
    """True when plural guarantees is set to none, zero, or no and the clause ends."""
    if rule_id != "guaranteed":
        return False
    if norm[start:end].lower() != "guarantees":
        return False
    return _POST_COLON_NONE.match(norm[end:]) is not None


def _sentence_span(norm: str, start: int) -> tuple[int, int]:
    left = 0
    for match in _SENTENCE_END.finditer(norm):
        if match.end() <= start:
            left = match.end()
        else:
            return left, match.start()
    return left, len(norm)


def _after_last_or_is_list_item(between: str, matched: str) -> bool:
    """True when the last or-phrase is only a list item, not a new clause."""
    last = None
    for match in _OR_WORD.finditer(between):
        last = match
    if last is None:
        return True
    token = between[last.end() :].strip().lower()
    if matched.lower() == "guarantees":
        return token in {"", "any"}
    return token in _GUARANTEE_DETERMINER_TOKEN


def _list_tail_is_open(tail: str) -> bool:
    """True only at clause end or a comma-started list continuation."""
    if _LIST_TAIL_CLOSE.fullmatch(tail):
        return True
    stripped = tail.lstrip()
    if not stripped.startswith(","):
        return False
    continuation = stripped[1:]
    if (
        _LIST_BREAK.search(continuation)
        or _LIST_PREDICATE.search(continuation)
        or _SUBJECT_PRONOUN.search(continuation)
    ):
        return False
    return True


def _bare_no_directly_negates_list(between: str) -> bool:
    """True only when sentence-initial No negates a plain noun-list item."""
    if "," in between:
        return False
    # Fail closed on any punctuation between No and the guarantee. A dash,
    # slash, or pipe is not a noun-list separator.
    if re.search(r"[^A-Za-z\s]", between):
        return False
    first = _NO_LIST_ITEM_SPLIT.split(between, maxsplit=1)[0]
    tokens = [token.lower() for token in _NO_LIST_WORD.findall(first)]
    if not tokens:
        return False
    # A bare-No list item is one noun. Extra tokens are a clause or an
    # unlisted verb, so they stay uncleared.
    if len(tokens) != 1:
        return False
    lead = tokens[0]
    if lead in _NO_BARE_IDIOM or lead in _NO_BARE_SUBJECT:
        return False
    if any(token in _NO_BARE_SUBJECT for token in tokens):
        return False
    rest = " ".join(tokens[1:])
    if rest and (
        _LIST_PREDICATE.search(rest)
        or _LIST_BREAK.search(rest)
        or _NO_ITEM_VERB.search(rest)
    ):
        return False
    return True


def list_negation_clears(rule_id: str, norm: str, start: int, end: int) -> bool:
    """True when a noun guarantee sits in a negated comma-separated list."""
    if rule_id != "guaranteed":
        return False
    matched = norm[start:end]
    if _NOUN_GUARANTEE.fullmatch(matched) is None:
        return False
    prefix = norm[:start]
    if matched.lower() == "guarantee":
        if _GUARANTEE_DETERMINER.search(prefix) is None:
            return False
    elif _GUARANTEES_LIST_ITEM.search(prefix) is None:
        return False
    left, right = _sentence_span(norm, start)
    sentence = norm[left:right]
    rel = start - left
    lead_end = None
    lead_is_no = False
    for match in _LIST_NEGATION.finditer(sentence):
        if match.end() <= rel:
            lead_end = match.end()
        else:
            break
    if lead_end is None:
        stripped = sentence.lstrip()
        no_lead = _NO_LIST_LEAD.match(stripped)
        if no_lead is not None:
            candidate = len(sentence) - len(stripped) + no_lead.end()
            if candidate <= rel:
                lead_end = candidate
                lead_is_no = True
    if lead_end is None:
        return False
    between = sentence[lead_end:rel]
    if _LIST_BREAK.search(between) or _LIST_PREDICATE.search(between):
        return False
    if lead_is_no and not _bare_no_directly_negates_list(between):
        return False
    if lead_is_no and _OR_WORD.search(between) is None:
        return False
    if not _after_last_or_is_list_item(between, matched):
        return False
    tail = sentence[rel + len(matched) :]
    if lead_is_no:
        # Bare No clears only a closed noun list. A comma continuation is a
        # new clause until it is proven otherwise.
        return _LIST_TAIL_CLOSE.fullmatch(tail) is not None
    if not _list_tail_is_open(tail):
        return False
    return "," in between or _OR_WORD.search(between) is not None


def quoted_rewrite_clears(rule_id: str, raw: str, norm: str, start: int, end: int) -> bool:
    """True when quoted "sources verified" is followed by a rewrite directive."""
    if rule_id != "verified-claim":
        return False
    matched = norm[start:end]
    if matched.lower() != "sources verified":
        return False
    if start < 1 or end >= len(norm) or norm[start - 1] != '"' or norm[end] != '"':
        return False
    quoted = _QUOTED_SOURCES_VERIFIED.search(norm)
    if quoted is None or quoted.start() + 1 != start:
        return False
    tail = norm[quoted.end() :]
    if _REWRITE_DIRECTIVE.search(tail) is None:
        return False
    raw_norm = normalize_line(raw)
    return _QUOTED_SOURCES_VERIFIED.search(raw_norm) is not None


def markdown_table_cells(line: str) -> list[str] | None:
    stripped = line.strip()
    if not stripped.startswith("|") or stripped.count("|") < 2:
        return None
    parts = stripped.split("|")
    if parts and parts[0] == "":
        parts = parts[1:]
    if parts and parts[-1] == "":
        parts = parts[:-1]
    return parts


def table_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(_TABLE_SEP_CELL.fullmatch(cell.strip()) for cell in cells)


def avoid_column_header(header: str) -> bool:
    text = normalize_line(header).strip().lower()
    text = text.strip(" \t:;,.!?·•|()[]\"'")
    return text in _AVOID_HEADERS


def match_column_index(norm: str, start: int) -> int | None:
    cells = markdown_table_cells(norm)
    if cells is None:
        return None
    pipes = norm[:start].count("|")
    col = pipes - 1 if norm.strip().startswith("|") else pipes
    if col < 0 or col >= len(cells):
        return None
    return col


def table_column_avoids(table_headers: list[str] | None, norm: str, start: int) -> bool:
    if not table_headers:
        return False
    col = match_column_index(norm, start)
    if col is None or col < 0 or col >= len(table_headers):
        return False
    return avoid_column_header(table_headers[col])


class LineHit(NamedTuple):
    rule_id: str
    cleared: bool
    fix: str


def classify_line(
    raw: str,
    prev_raw: str = "",
    table_headers: list[str] | None = None,
) -> list[LineHit]:
    """Rule hits on one line. Negation is applied. The allow-list is not."""
    norm = normalize_line(raw)
    hits: list[LineHit] = []
    for rule in CLAIM_RULES:
        if rule.id == "reopen-date-fact" and reopen_hedged(norm):
            continue
        for match in rule.pattern.finditer(norm):
            cleared = bool(
                rule.negatable
                and (
                    marker_clears(norm, match.start(), prev_raw)
                    or locally_negated(norm, match.start())
                    or post_colon_none(rule.id, norm, match.start(), match.end())
                    or list_negation_clears(rule.id, norm, match.start(), match.end())
                    or quoted_rewrite_clears(
                        rule.id, raw, norm, match.start(), match.end()
                    )
                    or table_column_avoids(table_headers, norm, match.start())
                )
            )
            hits.append(LineHit(rule.id, cleared, rule.fix))
    return hits


def uncleared_rule_ids(
    raw: str,
    prev_raw: str = "",
    table_headers: list[str] | None = None,
) -> list[str]:
    return [
        hit.rule_id
        for hit in classify_line(raw, prev_raw, table_headers)
        if not hit.cleared
    ]


class ClaimScan:
    def __init__(
        self,
        errors: list[str],
        warnings: list[str],
        found: dict[str, int],
        cleared: dict[str, int],
        allow_listed: dict[str, int],
        legacy: list[tuple[str, str, int]],
    ) -> None:
        self.errors = errors
        self.warnings = warnings
        self.found = found
        self.cleared = cleared
        self.allow_listed = allow_listed
        self.legacy = legacy
        self.allow_count = sum(allow_listed.values())


def iter_claim_files(root: Path) -> list[Path]:
    found: list[Path] = []
    seen: set[Path] = set()

    def add(path: Path) -> None:
        if not path.is_file() or path in seen:
            return
        if path.suffix.lower() not in _CLAIM_EXT:
            return
        seen.add(path)
        found.append(path)

    for name in _TOP_FILES:
        add(root / name)
    for dirname in _TOP_DIRS:
        base = root / dirname
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if any(part in _SKIP_WALK for part in path.relative_to(root).parts):
                continue
            add(path)
    return found


def scan_claims(root: Path, patterns: list[re.Pattern[str]] | None = None) -> ClaimScan:
    patterns = patterns or []
    found = {rule.id: 0 for rule in CLAIM_RULES}
    cleared = {rule.id: 0 for rule in CLAIM_RULES}
    allow_listed = {rule.id: 0 for rule in CLAIM_RULES}
    errors: list[str] = []
    warnings: list[str] = []
    legacy: list[tuple[str, str, int]] = []
    for path in iter_claim_files(root):
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"claim file is not utf-8: {rel}")
            continue
        except OSError:
            errors.append(f"claim file cannot be read: {rel}")
            continue
        lines = text.splitlines()
        reported: set[tuple[str, int, str]] = set()
        table_headers: list[str] | None = None
        markdown = path.suffix.lower() == ".md"
        for index, raw in enumerate(lines):
            prev = lines[index - 1] if index else ""
            lineno = index + 1
            headers_for_line: list[str] | None = None
            if markdown:
                cells = markdown_table_cells(raw)
                if cells is None:
                    table_headers = None
                elif table_headers is None:
                    table_headers = cells
                elif table_separator_row(cells):
                    headers_for_line = table_headers
                else:
                    headers_for_line = table_headers
            else:
                table_headers = None
            if mixed_script_line(normalize_line(raw)):
                warnings.append(f"WARNING mixed-script in {rel}:{lineno}")
            if _EMAIL_RE.search(raw):
                errors.append(f"email in {rel}:{lineno}")
            if zipscan.line_has_share_link(raw):
                errors.append(zipscan.share_link_finding(rel, lineno))
            for hit in classify_line(raw, prev, headers_for_line):
                found[hit.rule_id] += 1
                if hit.cleared:
                    cleared[hit.rule_id] += 1
                    continue
                key = (hit.rule_id, pack_relative(rel), raw.strip())
                entry = ALLOW_INDEX.get(key)
                kind = "error"
                if entry is not None:
                    kind = "warning"
                    allow_listed[hit.rule_id] += 1
                    if entry.kind == "legacy-claim-review":
                        legacy.append((rel, hit.rule_id, lineno))
                marker = (hit.rule_id, lineno, kind)
                if marker in reported:
                    continue
                reported.add(marker)
                if entry is None:
                    errors.append(f"claim rule {hit.rule_id} in {rel}:{lineno}. {hit.fix}")
                else:
                    warnings.append(f"WARNING claim allow-list {hit.rule_id} in {rel}:{lineno}")
        for message in pattern_line_errors(rel, text, patterns):
            if message not in errors:
                errors.append(message)
    errors.extend(disclaimer_errors(root))
    return ClaimScan(errors, warnings, found, cleared, allow_listed, legacy)


def disclaimer_errors(root: Path) -> list[str]:
    errors: list[str] = []
    rels = ["SKILL.md", *(f"{pack}/SKILL.md" for pack in PACK_DIRS)]
    for rel in rels:
        path = root / rel
        if not path.is_file():
            errors.append(
                f'claim rule legal-advice-positive in {rel}:0. State it as "not legal advice".'
            )
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        if not any(_DISCLAIMER.search(normalize_line(line)) for line in lines):
            errors.append(
                f'claim rule legal-advice-positive in {rel}:0. State it as "not legal advice".'
            )
    return errors


def pattern_line_errors(rel: str, text: str, patterns: list[re.Pattern[str]]) -> list[str]:
    errors: list[str] = []
    if not patterns:
        return errors
    for lineno, line in enumerate(text.splitlines(), 1):
        norm = normalize_line(line)
        for index, pattern in enumerate(patterns, 1):
            if pattern.search(norm):
                errors.append(f"extra pattern #{index} in {rel}:{lineno}")
    return errors


class PatternLoad(NamedTuple):
    patterns: list[re.Pattern[str]]
    errors: list[str]
    skipped: bool


def load_extra_patterns(flag: str | None, env: str | None, root: Path) -> PatternLoad:
    chosen = flag if flag else env
    if not chosen:
        return PatternLoad([], [], True)
    path = Path(chosen)
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    else:
        path = path.resolve()
    root_resolved = root.resolve()
    if path == root_resolved or root_resolved in path.parents:
        return PatternLoad([], ["extra patterns file is inside the repo"], False)
    if not path.exists():
        return PatternLoad([], ["extra patterns file is missing"], False)
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return PatternLoad([], [f"extra patterns file is not valid text: {path.name}"], False)
    except OSError:
        return PatternLoad([], ["extra patterns file is unreadable"], False)
    patterns: list[re.Pattern[str]] = []
    errors: list[str] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            patterns.append(re.compile(stripped, re.IGNORECASE))
        except re.error:
            errors.append(f"extra patterns file: invalid regular expression on line {lineno}")
    if errors:
        return PatternLoad([], errors, False)
    return PatternLoad(patterns, [], False)


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj: dict[str, object] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key {key}")
        obj[key] = value
    return obj


def parse_window_text(text: str) -> tuple[object, str | None]:
    try:
        data = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except json.JSONDecodeError:
        return None, "window file is not valid JSON"
    except ValueError as exc:
        return None, f"window file is invalid: {exc}"
    return data, None


def _parse_stored_date(value: object) -> date | None:
    if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def host_allowed(host: str) -> bool:
    folded = host.lower().rstrip(".")
    for allowed in ALLOWED_HOSTS:
        if folded == allowed or folded.endswith("." + allowed):
            return True
    return False


def _url_problem(url: str) -> str | None:
    from urllib.parse import urlparse

    try:
        parsed = urlparse(url)
        port = parsed.port
        host = parsed.hostname or ""
    except ValueError:
        return "window string contains a URL outside the allow-list"
    if parsed.scheme != "https":
        return "window string contains a URL outside the allow-list"
    if parsed.username or parsed.password:
        return "window string contains a URL outside the allow-list"
    if port is not None:
        return "window string contains a URL outside the allow-list"
    if not host or not host_allowed(host):
        return "window string contains a URL outside the allow-list"
    return None


def _string_problems(value: str) -> list[str]:
    problems: list[str] = []
    if "%" in value or _DIGIT_PERCENT.search(value):
        problems.append("window string contains a percent")
    if CURRENCY_RE.search(value):
        problems.append("window string contains a currency amount")
    for raw in _URL.findall(value):
        url = raw.rstrip(".,);")
        problem = _url_problem(url)
        if problem and problem not in problems:
            problems.append(problem)
    return problems


def _walk_strings(value: object) -> list[str]:
    found: list[str] = []
    if isinstance(value, str):
        found.append(value)
    elif isinstance(value, list):
        for item in value:
            found.extend(_walk_strings(item))
    elif isinstance(value, dict):
        for item in value.values():
            found.extend(_walk_strings(item))
    return found


def _source_problems(sources: object) -> list[str]:
    problems: list[str] = []
    if not isinstance(sources, list) or not sources:
        return ["window sources must list both allowed hosts"]
    seen: set[str] = set()
    for source in sources:
        if not isinstance(source, dict):
            problems.append("window source must be an object")
            continue
        extra = set(source) - {"label", "url"}
        if extra:
            problems.append("window source has an unknown key")
        label = source.get("label")
        url = source.get("url")
        if not isinstance(label, str) or not label.strip():
            problems.append("window source label is empty")
        if not isinstance(url, str):
            problems.append("window source URL is missing")
            continue
        from urllib.parse import urlparse

        try:
            parsed = urlparse(url)
        except ValueError:
            problems.append("window source URL is invalid")
            continue
        if parsed.scheme != "https":
            problems.append("window source URL must be https")
            continue
        if parsed.username or parsed.password:
            problems.append("window source URL must not include user info")
            continue
        try:
            port = parsed.port
            host = (parsed.hostname or "").lower().rstrip(".")
        except ValueError:
            problems.append("window source URL has an invalid port")
            continue
        if port is not None:
            problems.append("window source URL must not include a port")
            continue
        if not host_allowed(host):
            problems.append("window source URL host is not allowed")
            continue
        for allowed in ALLOWED_HOSTS:
            if host == allowed or host.endswith("." + allowed):
                seen.add(allowed)
    if any(host not in seen for host in ALLOWED_HOSTS):
        problems.append("window sources must include every allowed host")
    return problems


def _euipo_with_date(item: str) -> bool:
    if "EUIPO" not in item:
        return False
    if _ISO_DATE.search(item) or re.search(_DATE, item, re.IGNORECASE):
        return True
    return re.search(r"(?i)\bdate\b", item) is not None


def validate_window(data: object, today: date) -> list[str]:
    """Schema check. A null stored date and its age are not errors here."""
    if not isinstance(data, dict):
        return ["window file must be a JSON object"]
    errors: list[str] = []
    missing = sorted(WINDOW_KEYS - set(data))
    unknown = sorted(set(data) - WINDOW_KEYS)
    for key in missing:
        errors.append(f"window is missing key {key}")
    for key in unknown:
        errors.append(f"window has unknown key {key}")
    if data.get("schema") != SCHEMA_ID:
        errors.append("window schema is not the pointer schema")
    if data.get("scope") != SCOPE_ID:
        errors.append("window scope is not pointer_only_not_advice")
    label = data.get("instrument_label")
    if "instrument_label" in data and not isinstance(label, str):
        errors.append("window instrument_label must be a string")
    status = data.get("window_status")
    if "window_status" in data and status not in WINDOW_STATUSES:
        errors.append("window window_status is not a known value")
    note = data.get("window_note")
    if "window_note" in data and (
        not isinstance(note, str) or "\n" in note or len(note) > 400
    ):
        errors.append("window window_note must be one line of at most 400 characters")
    verified = data.get("last_verified", None)
    if "last_verified" in data and verified is not None:
        parsed = _parse_stored_date(verified)
        if parsed is None:
            errors.append("window last_verified must be null or a real YYYY-MM-DD date")
        elif parsed > today + timedelta(days=_FUTURE_GRACE_DAYS):
            errors.append("window last_verified is later than tomorrow")
    if verified is None and "last_verified_note" in data:
        stored_note = data.get("last_verified_note")
        if not isinstance(stored_note, str) or not stored_note.startswith("UNVERIFIED"):
            errors.append(
                "window last_verified_note must start with UNVERIFIED while the date is null"
            )
    if "last_verified_by" in data and data.get("last_verified_by") != "human":
        errors.append('window last_verified_by must be "human"')
    limit = data.get("stale_after_days")
    if "stale_after_days" in data and (
        isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 30
    ):
        errors.append("window stale_after_days must be an int from 1 to 30")
    if status == "open" and verified is None:
        errors.append("window window_status open is rejected while last_verified is null")
    footer = data.get("footer_template")
    if "footer_template" in data and (
        not isinstance(footer, str)
        or "{last_verified}" not in footer
        or "Not legal advice" not in footer
    ):
        errors.append(
            "window footer_template must contain {last_verified} and Not legal advice"
        )
    if "sources" in data:
        errors.extend(_source_problems(data.get("sources")))
    unverified = data.get("unverified")
    if "unverified" in data:
        if not isinstance(unverified, list) or not unverified:
            errors.append("window unverified must be a non-empty list")
        elif not all(isinstance(item, str) for item in unverified):
            errors.append("window unverified items must be strings")
        else:
            if any(not item.startswith("UNVERIFIED") for item in unverified):
                errors.append("window unverified item must start with UNVERIFIED")
            if not any(_euipo_with_date(item) for item in unverified):
                errors.append("window unverified must name EUIPO together with a date")
            if not any(CALL_TEXT in item for item in unverified):
                errors.append("window unverified must contain the UNVERIFIED call text")
    for key in ("facts_allowed", "never_state"):
        if key not in data:
            continue
        items = data.get(key)
        if not isinstance(items, list) or not all(isinstance(item, str) for item in items):
            errors.append(f"window {key} must be a list of strings")
    if isinstance(data, dict):
        for value in _walk_strings(data):
            for problem in _string_problems(value):
                if problem not in errors:
                    errors.append(problem)
    return errors


def freshness_problems(data: object, today: date) -> list[str]:
    """Problems with the stored date. Does not repeat schema failures."""
    if not isinstance(data, dict):
        return ["window file is invalid: a human must fix the window file"]
    problems: list[str] = []
    if data.get("last_verified_by") != "human":
        problems.append(
            'last_verified_by is not "human": a human must set last_verified_by to human'
        )
    verified = data.get("last_verified")
    if verified is None:
        problems.append(
            "last_verified is not set: a human must read both live pages and set it"
        )
        return problems
    parsed = _parse_stored_date(verified)
    if parsed is None:
        problems.append(
            "last_verified is not a real YYYY-MM-DD date: a human must set the date they read the pages"
        )
        return problems
    if parsed > today + timedelta(days=_FUTURE_GRACE_DAYS):
        problems.append(
            "last_verified is in the future: a human must set the date they actually read the pages"
        )
        return problems
    if parsed > today:
        return problems
    limit = data.get("stale_after_days")
    if isinstance(limit, bool) or not isinstance(limit, int):
        problems.append("stale_after_days is invalid: a human must set a day limit from 1 to 30")
        return problems
    age = (today - parsed).days
    if age > limit:
        problems.append(
            f"last_verified is {age} days old and the limit is {limit}: "
            "a human must read both live pages and set a new date"
        )
    return problems


def window_pattern_errors(rel: str, text: str, patterns: list[re.Pattern[str]]) -> list[str]:
    """Extra patterns against JSON string values, reported without the match."""
    data, parse_error = parse_window_text(text)
    if parse_error or not isinstance(data, dict):
        return []
    errors: list[str] = []
    for value in _walk_strings(data):
        for index, pattern in enumerate(patterns, 1):
            if not pattern.search(normalize_line(value)):
                continue
            for lineno, line in enumerate(text.splitlines(), 1):
                if pattern.search(normalize_line(line)):
                    message = f"extra pattern #{index} in {rel}:{lineno}"
                    if message not in errors:
                        errors.append(message)
    return errors


def validate_window_file(
    path: Path,
    today: date,
    patterns: list[re.Pattern[str]] | None = None,
    *,
    display: str | None = None,
) -> list[str]:
    patterns = patterns or []
    shown = display or path.as_posix()
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return [f"window file cannot be read: {shown}"]
    data, parse_error = parse_window_text(text)
    if parse_error:
        return [f"{shown}: {parse_error}"]
    errors = [f"{shown}: {error}" for error in validate_window(data, today)]
    for message in window_pattern_errors(shown, text, patterns):
        if message not in errors:
            errors.append(message)
    return errors


def display_path(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.name


def resolve_window(root: Path, window: str | None) -> Path:
    if not window:
        return root / "references" / "sme-fund-window.json"
    path = Path(window)
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def parse_today(value: str | None) -> tuple[date | None, str | None]:
    if not value:
        return datetime.now(timezone.utc).date(), None
    if not _ISO_DATE.fullmatch(value):
        return None, "today must be YYYY-MM-DD. A human passes a real date."
    try:
        return date.fromisoformat(value), None
    except ValueError:
        return None, "today must be a real date. A human passes a real date."


def format_freshness(shown: str, problems: list[str], ok_line: str | None = None) -> str:
    if not problems:
        detail = ok_line or "stored date is within the limit"
        return f"freshness OK: {shown}\n{detail}"
    lines = [
        f"freshness FAIL: {shown}",
        *problems,
        "A human reads both live pages and updates the stored date in the window file.",
    ]
    return "\n".join(lines)


def _ok_detail(data: object, today: date) -> str:
    if not isinstance(data, dict):
        return "stored date is within the limit"
    verified = data.get("last_verified")
    parsed = _parse_stored_date(verified)
    limit = data.get("stale_after_days")
    if parsed is None or isinstance(limit, bool) or not isinstance(limit, int):
        return "stored date is within the limit"
    if parsed > today:
        return f"last_verified {verified} is inside the one-day timezone grace (limit {limit})"
    age = (today - parsed).days
    return f"last_verified {verified} is {age} days old (limit {limit})"


def run_freshness(
    *,
    root: Path,
    window: str | None,
    today: str | None,
    extra_patterns: str | None,
    env_patterns: str | None,
) -> int:
    try:
        return _run_freshness(
            root=root,
            window=window,
            today=today,
            extra_patterns=extra_patterns,
            env_patterns=env_patterns,
        )
    except Exception:
        print("freshness FAIL: window file")
        print("window file could not be checked. A human must fix the window file.")
        return 1


def _run_freshness(
    *,
    root: Path,
    window: str | None,
    today: str | None,
    extra_patterns: str | None,
    env_patterns: str | None,
) -> int:
    today_value, today_error = parse_today(today)
    path = resolve_window(root, window)
    shown = display_path(path, root)
    if today_error or today_value is None:
        print(format_freshness(shown, [today_error or "today is missing"]))
        return 1
    loaded = load_extra_patterns(extra_patterns, env_patterns, root)
    if not path.is_file():
        print(
            format_freshness(
                shown,
                ["window file is missing. A human must restore the window file."],
            )
        )
        return 1
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        print(
            format_freshness(
                shown,
                ["window file cannot be read. A human must restore the window file."],
            )
        )
        return 1
    data, parse_error = parse_window_text(text)
    problems: list[str] = []
    if parse_error:
        problems.append(f"{parse_error}. A human must fix the window file.")
    else:
        for error in validate_window(data, today_value):
            problems.append(f"{error}. A human must fix the window file.")
        if not problems:
            problems.extend(freshness_problems(data, today_value))
        for message in window_pattern_errors(shown, text, loaded.patterns):
            if message not in problems:
                problems.append(message)
    if loaded.errors:
        problems.extend(loaded.errors)
    if problems:
        print(format_freshness(shown, problems))
        if loaded.skipped:
            print("name patterns: skipped (no external file)")
        return 1
    print(format_freshness(shown, [], _ok_detail(data, today_value)))
    if loaded.skipped:
        print("name patterns: skipped (no external file)")
    return 0


def iter_repo_text(root: Path) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(root).parts
        if any(part in _SKIP_WALK for part in rel_parts):
            continue
        if path.suffix.lower() in _BINARY_EXT:
            continue
        rel = path.relative_to(root).as_posix()
        if rel == "scripts/check-hygiene.py":
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        if b"\x00" in data:
            continue
        rows.append((rel, data.decode("utf-8", "replace")))
    return rows


def scan_corpus(root: Path, corpus_re: re.Pattern[str]) -> list[str]:
    errors: list[str] = []
    for rel, text in iter_repo_text(root):
        for lineno, line in enumerate(text.splitlines(), 1):
            if corpus_re.search(line):
                errors.append(f"corpus-ref in {rel}:{lineno}")
    return errors
