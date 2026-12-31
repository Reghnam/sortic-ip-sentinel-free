#!/usr/bin/env python3
"""Maintainer checks for the free IP Sentinel packs. Not a skill runtime script."""

from __future__ import annotations

import argparse
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import claim_rules
import headless_pointer
import zipscan

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.5.83-free"
EXPECTED_EVAL_COUNT = 281
PACKS = ("chatgpt-skill", "claude-skill", "claude-code-skill", "grok-skill", "cursor-skill")
ALLOWED_CLAUDE_KEYS = {"name", "description"}
ALLOWED_CHATGPT_KEYS = {"name", "description", "license", "metadata"}
CHATGPT_PACK = "chatgpt-skill"
CLAUDE_AI_PACK = "claude-skill"
CLAUDE_CODE_PACK = "claude-code-skill"
CLAUDE_AI_DESC_CAP = 1024
CLAUDE_CODE_COMBINED_CAP = 1536
CLAUDE_AI_EXTENSION_KEYS = (
    "when_to_use",
    "when-to-use",
    "user-invocable",
    "disable-model-invocation",
    "argument-hint",
)
BANNED = (
    "stripe",
    "checkout.stripe",
    "payment intent",
    "subscribe now",
    "$99",
)
# Same docs the edition loop reads. A missing file is the edition loop's error.
PAID_LANGUAGE_FILES = (
    "HITL-LUNCH.md",
    "LAUNCH.md",
    "EXEC-SUMMARY.md",
    "CHANGELOG.md",
    "SKILL.md",
)
# Lowered substring match. A near-miss that does not contain the token is not a hit.
SECRET_SHAPES = (
    "api_key=",
    "sk-",
    "whsec",
    "bearer ",
)
_BINARY_SUFFIXES = frozenset(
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
        ".bin",
    }
)
# Files that name a host zip. The edition after "-v" must be VERSION.
ZIP_EDITION_FILES = (
    "grok-bot-share/bot-template.json",
    "grok-bot-share/README.md",
    "grok-bot-share/skills.md",
    "LAUNCH.md",
    ".cursor/skills/README.md",
)
# Current edition pin. Historical mentions later in a file are not the pin.
# A suffix on the token is a different edition.
PIN_SKILLS = (
    "SKILL.md",
    "chatgpt-skill/SKILL.md",
    "cursor-skill/SKILL.md",
    "grok-skill/SKILL.md",
)
PIN_LICENSES = (
    "LICENSE.md",
    "chatgpt-skill/LICENSE.md",
    "claude-skill/LICENSE.md",
    "claude-code-skill/LICENSE.md",
    "cursor-skill/LICENSE.md",
    "grok-skill/LICENSE.md",
)
PIN_READMES = (
    "README.md",
    "chatgpt-skill/README.md",
    "claude-skill/README.md",
    "claude-code-skill/README.md",
    "cursor-skill/README.md",
    "grok-skill/README.md",
    "grok-bot-share/README.md",
)
# First edition token is the stamp. A later historical token is not the stamp.
# references/evals.md and references/v05-*.md keep their own document titles.
# Those titles are not this skill's edition stamp.
PIN_LEADS = (
    "EXEC-SUMMARY.md",
    "LAUNCH.md",
    "HITL-LUNCH.md",
    "claude-skill/SKILL.md",
    "claude-code-skill/SKILL.md",
    "openai-gpt-package/HOW_TO_CREATE_IN_OPENAI.md",
    "references/classification-matrix.md",
    "references/friedberg-satya-hygiene.md",
    "references/public-corpus-rag.md",
    "references/agent-exposure-log.md",
    "openai-gpt-package/knowledge/agent-exposure-log.md",
    "grok-bot-share/skills.md",
    ".cursor/skills/README.md",
)
# The JSON edition field is the stamp even when a zip name in the same file matches.
PIN_JSON_EDITION = (
    "grok-bot-share/bot-template.json",
    "references/headless-hygiene-package.md",
    "openai-gpt-package/knowledge/headless-hygiene-package.md",
)
# Exact tracked paths only. The scanner source holds the path patterns.
# The three test modules hold fixture strings those patterns must catch.
TREE_LEAK_EXCLUSIONS = frozenset(
    {
        "scripts/zipscan.py",
        "tests/test_claim_rules.py",
        "tests/test_share_links.py",
        "tests/test_zipscan.py",
    }
)
_ZIP_NAME = re.compile(r"(?<![A-Za-z0-9._+-])([A-Za-z0-9._+-]+\.zip)(?![A-Za-z0-9._+-])")
# A suffix on the same token is part of the edition. "0.5.77-free-alpha" is not "0.5.77-free".
_EDITION = re.compile(r"(?<![0-9.])\d+\.\d+\.\d+-free[A-Za-z0-9+-]*")
# A leading "v" is allowed. A suffix stays attached, so "v0.5.77-free-alpha" is not VERSION.
_PINNED_EDITION = re.compile(r"(?<![0-9.])(\d+\.\d+\.\d+-free)(?![A-Za-z0-9+-])")
_SUFFIXED_EDITION = re.compile(r"(?<![0-9.])(\d+\.\d+\.\d+-free[A-Za-z0-9+-]+)")
_META_VERSION = re.compile(r'(?m)^  version:\s*"([^"]*)"')
_CHANGELOG_TIP = re.compile(r"(?m)^## \[([^\]]+)\]")
_EDITION_HEADING = re.compile(r"^## \[[^\]]+\]")
# A day block is any level-3 heading. Wording does not matter: "Later read"
# and "OpenAI (first)" are the same kind of block. A level-4 heading is inside
# the block, not a new one.
_DAY_BLOCK_HEADING = re.compile(r"^### [^#]")
_PRIOR_READ_HEADING = re.compile(r"^### Prior read\b")
# Exact phrases only. Bare backup, export, mail, and Drive stay allowed.
CHANGELOG_OPS_PHRASES = (
    "NOTIFY_BLOCKED",
    "conversation_search",
    "grok-export",
    "Gmail",
    "marked PARTIAL",
    "weekly backup",
    "Drive search",
    "returned no messages",
)
CHANGELOG_READ_LINE_CAP = 40
ROLLING_BYTE_CAP = 40960
# Per-file no-regrowth byte caps. A shrink may lower a cap; raising one
# requires an explicit, reviewable edit to this constant.
SKILL_MD_BYTE_CAPS: dict[str, int] = {
    "SKILL.md": 80512,
    "chatgpt-skill/SKILL.md": 79588,
    "claude-skill/SKILL.md": 79203,
    "claude-code-skill/SKILL.md": 79743,
    "cursor-skill/SKILL.md": 80512,
    "grok-skill/SKILL.md": 80512,
}
HOST_READ_SCAN_FILES = (
    "docs/host-reads.md",
    "docs/host-reads/ROLLING.md",
)
# Word-bounded, case-insensitive. Ordinary public prose such as install,
# protected lane, and project export does not match these patterns.
HOST_READ_OPS_PATTERNS = (
    re.compile(r"\bsidecar\b", re.I),
    re.compile(r"\bwatchdog\b", re.I),
    re.compile(r"\blanded ticks?\b", re.I),
    re.compile(r"\bchat exports?\b", re.I),
    re.compile(r"\b(queue depth|low queue)\b", re.I),
    re.compile(r"\bwriter (went|is still) silent\b", re.I),
    re.compile(r"\b(stall (flag|note)|not a stall)\b", re.I),
    re.compile(r"\brefill\b", re.I),
    re.compile(r"\bcredit wall\b", re.I),
    re.compile(r"\b(live-loop|loop is alive)\b", re.I),
    re.compile(r"\b(truncated automation digest|token-refresh timeout)\b", re.I),
)
_SHORT_DESC_EDITION = re.compile(
    r'(?m)^  short-description:\s*"[^\n]*\bv(\d+\.\d+\.\d+-free)(?![A-Za-z0-9+-])'
)
_FREE_EDITION_HEADING = re.compile(
    r"Free Edition \(v(\d+\.\d+\.\d+-free)(?![A-Za-z0-9+-])\)"
)
_PORTABLE_BANNER = re.compile(
    r"\|\s+v(\d+\.\d+\.\d+-free)(?![A-Za-z0-9+-]) \(portable\)"
)
_HEADER_VERSION = re.compile(
    r"Version in header: v(\d+\.\d+\.\d+-free)(?![A-Za-z0-9+-])"
)
_CURRENT_VERSION = re.compile(
    r"Current version: \*\*v(\d+\.\d+\.\d+-free)(?![A-Za-z0-9+-])\*\*"
)
_JSON_EDITION_FIELD = re.compile(r'"edition"\s*:\s*"([^"]*)"')
_AS_EDITION = re.compile(r"as \*\*v(\d+\.\d+\.\d+-free)(?![A-Za-z0-9+-])\*\*")
_LAUNCH_STATUS = re.compile(
    r"Public on GitHub\. v(\d+\.\d+\.\d+-free)(?![A-Za-z0-9+-])"
)
_L3_STAMP = re.compile(r"L3 stamp `v(\d+\.\d+\.\d+-free)(?![A-Za-z0-9+-])`")
_PUBLISH_NAME = re.compile(
    r"Free IP Sentinel \(v(\d+\.\d+\.\d+-free)(?![A-Za-z0-9+-])\)"
)
_SKILL_BODY_STAMPS = (
    ("free-edition heading", _FREE_EDITION_HEADING),
    ("portable banner", _PORTABLE_BANNER),
    ("header version", _HEADER_VERSION),
    ("current version", _CURRENT_VERSION),
)
_EXTRA_SLOTS = {
    "EXEC-SUMMARY.md": (("tip", _AS_EDITION),),
    "LAUNCH.md": (("status", _LAUNCH_STATUS),),
    "HITL-LUNCH.md": (("L3 stamp", _L3_STAMP),),
    "openai-gpt-package/HOW_TO_CREATE_IN_OPENAI.md": (("title", _PUBLISH_NAME),),
}
_EMPTY_CHECKPOINT = "Checkpoint (with )"


def _frontmatter_parts(skill: Path) -> tuple[str, str]:
    text = skill.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise SystemExit(f"{skill}: missing YAML frontmatter")
    parts = text.split("---\n", 2)
    if len(parts) != 3:
        raise SystemExit(f"{skill}: missing closing YAML frontmatter delimiter")
    return parts[1], parts[2]


def folded_field(skill: Path, key: str) -> str:
    block, _body = _frontmatter_parts(skill)
    match = re.search(rf"^{re.escape(key)}:\s*>-?\s*$", block, re.M)
    if not match:
        raise SystemExit(f"{skill}: missing folded {key}")
    lines: list[str] = []
    for line in block[match.end() :].lstrip("\n").splitlines():
        if not line.startswith("  "):
            break
        lines.append(line[2:])
    if not lines:
        raise SystemExit(f"{skill}: missing folded {key}")
    return "\n".join(lines).strip()


def description_text(skill: Path) -> str:
    try:
        return folded_field(skill, "description")
    except SystemExit as exc:
        message = str(exc)
        if "missing folded description" in message:
            raise SystemExit(f"{skill}: missing folded description")
        raise


def chatgpt_frontmatter_errors(skill: Path) -> list[str]:
    """Reject ChatGPT pack keys outside name, description, license, and metadata.

    Parsing is line-by-line. Nested metadata fields stay indented and are not
    top-level keys. A missing file, unreadable frontmatter, an extra key, or a
    missing required key is an error.
    """
    errors: list[str] = []
    if not skill.is_file():
        errors.append("chatgpt-skill/SKILL.md is missing")
        return errors
    try:
        keys = frontmatter_keys(skill)
    except SystemExit as exc:
        errors.append(str(exc))
        return errors
    keyset = set(keys)
    extra = keyset - ALLOWED_CHATGPT_KEYS
    if extra:
        errors.append(f"chatgpt-skill frontmatter extra keys: {sorted(extra)}")
    missing = ALLOWED_CHATGPT_KEYS - keyset
    if missing:
        errors.append(f"chatgpt-skill frontmatter missing keys: {sorted(missing)}")
    if keyset != ALLOWED_CHATGPT_KEYS:
        errors.append(
            "chatgpt-skill frontmatter keys "
            f"{sorted(keyset)} != name+description+license+metadata"
        )
    return errors


def claude_ai_frontmatter_errors(skill: Path) -> list[str]:
    """Reject extension keys and a description over 1,024 folded characters."""
    errors: list[str] = []
    keys = frontmatter_keys(skill)
    keyset = set(keys)
    extra = keyset - ALLOWED_CLAUDE_KEYS
    if extra:
        errors.append(f"claude-skill frontmatter extra keys: {sorted(extra)}")
    banned = [key for key in keys if key in CLAUDE_AI_EXTENSION_KEYS]
    if banned:
        errors.append(f"claude-skill frontmatter extension keys: {banned}")
    if keyset != ALLOWED_CLAUDE_KEYS:
        errors.append(
            f"claude-skill frontmatter keys {sorted(keyset)} != name+description"
        )
    try:
        desc = description_text(skill)
    except SystemExit as exc:
        errors.append(str(exc))
        return errors
    if len(desc) > CLAUDE_AI_DESC_CAP:
        errors.append(
            f"claude-skill: description is {len(desc)} chars (>{CLAUDE_AI_DESC_CAP})"
        )
    return errors


def claude_code_frontmatter_errors(skill: Path) -> list[str]:
    """Require when_to_use and a combined folded cap of 1,536 characters."""
    errors: list[str] = []
    keys = frontmatter_keys(skill)
    keyset = set(keys)
    if "when-to-use" in keyset:
        errors.append("claude-code-skill frontmatter uses when-to-use; expected when_to_use")
    if "when_to_use" not in keyset:
        errors.append("claude-code-skill frontmatter missing when_to_use")
        return errors
    try:
        desc = description_text(skill)
        when = folded_field(skill, "when_to_use")
    except SystemExit as exc:
        errors.append(str(exc))
        return errors
    combined = len(desc) + len(when)
    if combined > CLAUDE_CODE_COMBINED_CAP:
        errors.append(
            "claude-code-skill: description + when_to_use is "
            f"{combined} chars (>{CLAUDE_CODE_COMBINED_CAP})"
        )
    return errors


def frontmatter_keys(skill: Path) -> list[str]:
    block, _body = _frontmatter_parts(skill)
    keys = []
    for line in block.splitlines():
        if line and not line.startswith(" ") and ":" in line:
            keys.append(line.split(":", 1)[0])
    return keys


def body_after_frontmatter(skill: Path) -> str:
    _block, body = _frontmatter_parts(skill)
    return body


def zip_edition(name: str) -> str | None:
    stem = name[: -len(".zip")] if name.endswith(".zip") else name
    mark = "-v"
    index = stem.rfind(mark)
    if index < 0:
        return None
    edition = stem[index + len(mark) :]
    if not edition or not edition[:1].isdigit():
        return None
    return edition


def zip_edition_errors(root: Path) -> list[str]:
    """Fail when a named host zip uses an edition other than VERSION."""
    errors: list[str] = []
    for rel in ZIP_EDITION_FILES:
        path = root / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for name in _ZIP_NAME.findall(text):
            if zip_edition(name) != VERSION:
                errors.append(f"zip edition in {rel} is not {VERSION}")
    return errors


def _first_edition_token(text: str) -> str | None:
    """First edition-shaped token. A suffix wins when it starts at that token."""
    found: list[tuple[int, str]] = []
    clean = _PINNED_EDITION.search(text)
    if clean:
        found.append((clean.start(), clean.group(1)))
    suffixed = _SUFFIXED_EDITION.search(text)
    if suffixed:
        found.append((suffixed.start(), suffixed.group(1)))
    if not found:
        return None
    found.sort(key=lambda item: item[0])
    return found[0][1]


def metadata_pin_error(rel: str, text: str) -> str | None:
    match = _META_VERSION.search(text)
    if match is None or match.group(1) != VERSION:
        return f"{rel} metadata edition is not {VERSION}"
    return None


def readme_pin_error(rel: str, text: str) -> str | None:
    token = _first_edition_token(text)
    if token != VERSION:
        return f"{rel} edition is not {VERSION}"
    return None


def changelog_pin_error(rel: str, text: str) -> str | None:
    match = _CHANGELOG_TIP.search(text)
    if match is None or match.group(1) != VERSION:
        return f"{rel} tip edition is not {VERSION}"
    return None


def license_pin_error(rel: str, text: str) -> str | None:
    """Every license edition token must be VERSION. History in a license fails."""
    clean = _PINNED_EDITION.findall(text)
    suffixed = _SUFFIXED_EDITION.findall(text)
    if suffixed or set(clean) != {VERSION}:
        return f"{rel} license edition is not {VERSION}"
    return None


def required_slot_error(
    rel: str,
    text: str,
    label: str,
    pattern: re.Pattern[str],
) -> str | None:
    """Fail when a named stamp slot is missing or is not VERSION.

    A later historical token that does not match the slot stays allowed.
    """
    found = pattern.findall(text)
    if not found or any(item != VERSION for item in found):
        return f"{rel} {label} edition is not {VERSION}"
    return None


def json_edition_pin_error(rel: str, text: str) -> str | None:
    """The JSON edition field is the stamp. A matching zip name is not a substitute."""
    found = _JSON_EDITION_FIELD.findall(text)
    if not found or any(item != VERSION for item in found):
        return f"{rel} edition is not {VERSION}"
    return None


def extra_pin_errors(rel: str, text: str) -> list[str]:
    """Stamp slots that are not the first token and not the metadata version."""
    errors: list[str] = []
    if rel in PIN_SKILLS or rel == "claude-skill/SKILL.md":
        for label, pattern in _SKILL_BODY_STAMPS:
            message = required_slot_error(rel, text, label, pattern)
            if message:
                errors.append(message)
    if rel == "claude-code-skill/SKILL.md":
        for label, pattern in _SKILL_BODY_STAMPS:
            message = required_slot_error(rel, text, label, pattern)
            if message:
                errors.append(message)
    if rel in PIN_SKILLS:
        message = required_slot_error(rel, text, "short-description", _SHORT_DESC_EDITION)
        if message:
            errors.append(message)
    for label, pattern in _EXTRA_SLOTS.get(rel, ()):
        message = required_slot_error(rel, text, label, pattern)
        if message:
            errors.append(message)
    return errors


def edition_pin_errors(root: Path) -> list[str]:
    """Fail when the current edition drifts across the public pins.

    SKILL.md metadata and display stamps, each LICENSE.md, the first token of
    each host README and other lead stamps, the JSON edition field, and the
    CHANGELOG tip must all be VERSION. A later historical token in a README,
    EXEC-SUMMARY, HITL, or the changelog is not the pin. A suffixed token is
    not VERSION. Template titles under references/v05-*.md and the evals.md
    document title are not skill stamps.
    """
    errors: list[str] = []
    checks = (
        [(metadata_pin_error, rel) for rel in PIN_SKILLS]
        + [(license_pin_error, rel) for rel in PIN_LICENSES]
        + [(readme_pin_error, rel) for rel in PIN_READMES]
        + [(readme_pin_error, rel) for rel in PIN_LEADS]
        + [(json_edition_pin_error, rel) for rel in PIN_JSON_EDITION]
        + [(changelog_pin_error, "CHANGELOG.md")]
    )
    for check, rel in checks:
        path = root / rel
        if not path.is_file():
            errors.append(f"{rel} edition pin missing")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"{rel} edition pin unreadable")
            continue
        message = check(rel, text)
        if message:
            errors.append(message)
        errors.extend(extra_pin_errors(rel, text))
    return errors


def license_version_errors(root: Path) -> list[str]:
    """Fail when a tracked LICENSE.md names an edition other than VERSION."""
    completed = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=root,
        check=False,
        capture_output=True,
    )
    if completed.returncode != 0:
        return ["tracked file list failed"]
    raw = completed.stdout.decode("utf-8", "surrogateescape")
    errors: list[str] = []
    found = False
    for rel in raw.split("\0"):
        if not rel or Path(rel).name.lower() != "license.md":
            continue
        found = True
        path = root / rel
        if not path.is_file():
            errors.append(f"missing tracked license: {rel}")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"unreadable tracked license: {rel}")
            continue
        if set(_EDITION.findall(text)) != {VERSION}:
            errors.append(f"{rel} license edition is not {VERSION}")
        if _EMPTY_CHECKPOINT in text:
            errors.append(f"{rel} has an empty checkpoint parenthesis")
    if not found:
        errors.append("no tracked LICENSE.md")
    return errors


def tree_leak_errors(root: Path) -> list[str]:
    """Scan every tracked file with the zip scanner's path, link, and email rules."""
    completed = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=root,
        check=False,
        capture_output=True,
    )
    if completed.returncode != 0:
        return ["tracked file list failed"]
    raw = completed.stdout.decode("utf-8", "surrogateescape")
    errors: list[str] = []
    for rel in raw.split("\0"):
        if not rel or rel in TREE_LEAK_EXCLUSIONS:
            continue
        path = root / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"unreadable tracked file: {rel}")
            continue
        errors.extend(zipscan.text_leak_findings(rel, text))
    return errors


def current_edition_lines(text: str) -> list[str] | None:
    """Lines of the first edition heading, up to the next edition heading."""
    lines = text.splitlines()
    start = None
    for index, line in enumerate(lines):
        if _EDITION_HEADING.match(line):
            start = index
            break
    if start is None:
        return None
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if _EDITION_HEADING.match(lines[index]):
            end = index
            break
    return lines[start:end]


def _day_block_spans(lines: list[str]) -> list[tuple[int, int]]:
    """Spans of same-edition day blocks. Heading text is not consulted."""
    starts = [index for index, line in enumerate(lines) if _DAY_BLOCK_HEADING.match(line)]
    spans: list[tuple[int, int]] = []
    for start in starts:
        end = len(lines)
        for index in range(start + 1, len(lines)):
            if _EDITION_HEADING.match(lines[index]) or _DAY_BLOCK_HEADING.match(lines[index]):
                end = index
                break
        spans.append((start, end))
    return spans


def changelog_read_findings(text: str) -> list[str]:
    """Warn-only checks for same-edition day blocks in the current tip.

    A day block is any level-3 heading, whatever it says. At most one such
    block, no ``### Prior read`` heading, that block stays within
    ``CHANGELOG_READ_LINE_CAP`` lines, and the current edition does not
    contain an operator phrase.
    """
    lines = current_edition_lines(text)
    if lines is None:
        return ["current edition heading is missing"]
    section = "\n".join(lines)
    findings: list[str] = []
    spans = _day_block_spans(lines)
    if len(spans) > 1:
        findings.append(f"current edition has {len(spans)} day blocks")
    prior = sum(1 for line in lines if _PRIOR_READ_HEADING.match(line))
    if prior:
        findings.append(f"current edition has {prior} Prior read headings")
    for number, (start, end) in enumerate(spans, 1):
        length = end - start
        if length > CHANGELOG_READ_LINE_CAP:
            findings.append(
                f"day block {number} is {length} lines (cap {CHANGELOG_READ_LINE_CAP})"
            )
    for phrase in CHANGELOG_OPS_PHRASES:
        if phrase in section:
            findings.append(f"current edition contains operator phrase: {phrase}")
    return findings


def paid_language_findings(rel: str, text: str) -> list[str]:
    """Banned paid-language tokens in one lowered document."""
    errors: list[str] = []
    lower = text.lower()
    for banned in BANNED:
        if banned in lower:
            errors.append(f"{rel} contains banned paid language: {banned}")
    return errors


def secret_scan_text(path: Path) -> str:
    """Latin-1 view of every byte in the file.

    A suffix, a NUL byte, and a magic header are not a reason to skip.
    Latin-1 keeps each byte, so an ASCII secret shape inside binary data
    stays visible. Pack archives are not opened here.
    """
    return path.read_bytes().decode("latin-1")


def secret_shape_findings(rel: Path) -> list[str]:
    """Secret-shaped tokens in one share file. The token text is the class name.

    The read is ``secret_scan_text``: every byte, with no binary decision.
    The class names are ``SECRET_SHAPES``, the only copy of that tuple.
    """
    errors: list[str] = []
    lower = secret_scan_text(rel).lower()
    for banned in SECRET_SHAPES:
        if banned in lower:
            errors.append(f"{rel.name} contains secret-shaped token: {banned}")
    return errors


def share_text(path: Path) -> str | None:
    """Text of one file for a text-oriented check. None when the file is binary.

    A known binary suffix, a NUL byte, or bytes that are not UTF-8 skips the
    text read. Secret-shape checks do not use this skip.
    """
    if path.suffix.lower() in _BINARY_SUFFIXES:
        return None
    blob = path.read_bytes()
    if b"\x00" in blob:
        return None
    try:
        blob.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return path.read_text(encoding="utf-8")


def share_files(share: Path) -> tuple[list[Path], list[str]]:
    """Regular files under ``share``, and one finding for every symlink.

    ``os.walk`` uses ``followlinks=False``. Each entry is classified with
    ``os.lstat``, which does not follow a link. A symlink file is not opened.
    A symlink directory is removed from the walk so it is not entered.
    The caller reads each regular file as raw bytes.
    """
    files: list[Path] = []
    findings: list[str] = []

    def classify(path: Path) -> os.stat_result | None:
        rel = "" if path == share else path.relative_to(share).as_posix()
        label = "grok-bot-share" if rel == "" else f"grok-bot-share/{rel}"
        try:
            info = os.lstat(path)
        except OSError:
            findings.append(f"{label} could not be inspected")
            return None
        if stat.S_ISLNK(info.st_mode):
            findings.append(f"{label} is a symlink")
            return None
        return info

    root_info = classify(share)
    if root_info is None or not stat.S_ISDIR(root_info.st_mode):
        return files, findings
    for dirpath, dirnames, filenames in os.walk(share, followlinks=False):
        dirnames.sort()
        kept: list[str] = []
        for name in list(dirnames):
            path = Path(dirpath) / name
            info = classify(path)
            if info is not None and stat.S_ISDIR(info.st_mode):
                kept.append(name)
        dirnames[:] = kept
        for name in sorted(filenames):
            path = Path(dirpath) / name
            info = classify(path)
            if info is not None and stat.S_ISREG(info.st_mode):
                files.append(path)
    return files, findings


def scan_banned(root: Path) -> list[str]:
    """Paid-language hits in the pinned docs and secret-shaped tokens in the share folder.

    A missing path adds nothing. Paid-language reads skip a binary file.
    Secret shapes are checked in every regular share file, including nested
    directories. A symlink is not followed, and any symlink is a finding.
    Pack archives stay on the zip scan.
    """
    findings: list[str] = []
    for rel in PAID_LANGUAGE_FILES:
        path = root / rel
        if not path.is_file():
            continue
        text = share_text(path)
        if text is None:
            continue
        findings.extend(paid_language_findings(rel, text))
    share = root / "grok-bot-share"
    if share.is_dir() or share.is_symlink():
        files, symlink_findings = share_files(share)
        findings.extend(symlink_findings)
        for path in files:
            findings.extend(secret_shape_findings(path))
    return findings


def banned_exit_code(root: Path) -> int:
    """0 when ``scan_banned`` is empty, else 1."""
    if scan_banned(root):
        return 1
    return 0


def host_read_scan_paths(root: Path) -> list[Path]:
    """docs/host-reads.md, ROLLING.md, and archive markdown files."""
    found: list[Path] = []
    for rel in HOST_READ_SCAN_FILES:
        path = root / rel
        if path.is_file():
            found.append(path)
    archive = root / "docs" / "host-reads" / "archive"
    if archive.is_dir():
        found.extend(sorted(path for path in archive.rglob("*.md") if path.is_file()))
    return found


def host_read_ops_findings(root: Path) -> list[str]:
    """Operator-state phrases in the public host-read notes."""
    errors: list[str] = []
    for path in host_read_scan_paths(root):
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            errors.append(f"{rel} host-read operator scan unreadable")
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for pattern in HOST_READ_OPS_PATTERNS:
                match = pattern.search(line)
                if match:
                    errors.append(
                        f"{rel}:{lineno}: host-read operator phrase: {match.group(0)}"
                    )
    return errors


def rolling_byte_cap_findings(root: Path) -> list[str]:
    """Fail when docs/host-reads/ROLLING.md grows past the byte cap."""
    path = root / "docs" / "host-reads" / "ROLLING.md"
    if not path.is_file():
        return ["docs/host-reads/ROLLING.md is missing"]
    size = path.stat().st_size
    if size > ROLLING_BYTE_CAP:
        return [
            f"docs/host-reads/ROLLING.md is {size} bytes (cap {ROLLING_BYTE_CAP})"
        ]
    return []


def pack_dir_path_findings(root: Path) -> list[str]:
    """Fail when a host pack directory is itself a symlink."""
    findings: list[str] = []
    for pack in PACKS:
        path = root / pack
        if path.is_symlink():
            findings.append(f"{pack} is a symlink")
    return findings


def skill_md_path_findings(root: Path) -> list[str]:
    """Fail when a capped SKILL.md is missing, a directory, or a symlink."""
    findings: list[str] = []
    for rel in SKILL_MD_BYTE_CAPS:
        path = root / rel
        if path.is_symlink():
            findings.append(f"{rel} is a symlink")
        elif path.is_dir():
            findings.append(f"{rel} is a directory")
        elif not path.is_file():
            findings.append(f"{rel} is missing")
    return findings


def skill_md_byte_cap_findings(root: Path) -> list[str]:
    """Fail when a capped SKILL.md is missing, unreadable as a file, or grows."""
    findings = skill_md_path_findings(root)
    blocked = {item.split(" is ", 1)[0] for item in findings}
    for rel, cap in SKILL_MD_BYTE_CAPS.items():
        if rel in blocked:
            continue
        path = root / rel
        size = path.stat().st_size
        if size > cap:
            findings.append(f"{rel} is {size} bytes (cap {cap})")
    return findings


def strict_changelog_enabled(flag: bool, env: str | None) -> bool:
    """Strict mode is opt-in. The default check only prints warnings."""
    return bool(flag) or env == "1"


def partition_changelog_findings(
    findings: list[str], *, strict: bool
) -> tuple[list[str], list[str]]:
    """Return ``(errors, warnings)``. Warnings do not change the exit code."""
    if strict:
        return list(findings), []
    return [], list(findings)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Maintainer checks for the free IP Sentinel packs.")
    parser.add_argument("--freshness", action="store_true")
    parser.add_argument(
        "--strict-changelog",
        action="store_true",
        help="Fail the current-edition changelog read check. Default is warn-only.",
    )
    parser.add_argument("--window", default=None)
    parser.add_argument("--today", default=None)
    parser.add_argument("--extra-patterns", default=None)
    args = parser.parse_args(argv)
    if args.freshness:
        return claim_rules.run_freshness(
            root=ROOT,
            window=args.window,
            today=args.today,
            extra_patterns=args.extra_patterns,
            env_patterns=os.environ.get("IPS_EXTRA_PATTERNS_FILE"),
        )
    return _hygiene(args)


def _hygiene(args: argparse.Namespace) -> int:
    errors: list[str] = []
    pack_path_errors = pack_dir_path_findings(ROOT)
    if pack_path_errors:
        print("hygiene check FAILED")
        for err in pack_path_errors:
            print(f"- {err}")
        return 1
    skill_path_errors = skill_md_path_findings(ROOT)
    if skill_path_errors:
        print("hygiene check FAILED")
        for err in skill_path_errors:
            print(f"- {err}")
        return 1
    root_skill = ROOT / "SKILL.md"
    root_body = body_after_frontmatter(root_skill)
    root_desc = description_text(root_skill)
    if len(root_desc) > 1024:
        errors.append(f"root description is {len(root_desc)} chars (>1024)")

    for pack in PACKS:
        skill = ROOT / pack / "SKILL.md"
        desc = description_text(skill)
        if desc != root_desc:
            errors.append(f"{pack}: description drifted from root")
        if len(desc) > 1024:
            errors.append(f"{pack}: description is {len(desc)} chars (>1024)")
        body = body_after_frontmatter(skill)
        if body != root_body:
            errors.append(f"{pack}: SKILL.md body drifted from root")
        if VERSION not in skill.read_text(encoding="utf-8"):
            errors.append(f"{pack}: SKILL.md missing {VERSION}")

    claude_keys = set(frontmatter_keys(ROOT / "claude-skill" / "SKILL.md"))
    extra = claude_keys - ALLOWED_CLAUDE_KEYS
    if extra:
        errors.append(f"claude-skill frontmatter extra keys: {sorted(extra)}")
    if claude_keys != ALLOWED_CLAUDE_KEYS:
        errors.append(f"claude-skill frontmatter keys {sorted(claude_keys)} != name+description")
    for message in claude_ai_frontmatter_errors(ROOT / CLAUDE_AI_PACK / "SKILL.md"):
        if message not in errors:
            errors.append(message)
    errors.extend(claude_code_frontmatter_errors(ROOT / CLAUDE_CODE_PACK / "SKILL.md"))
    errors.extend(chatgpt_frontmatter_errors(ROOT / CHATGPT_PACK / "SKILL.md"))
    code_license = ROOT / CLAUDE_CODE_PACK / "LICENSE.md"
    root_license = ROOT / "LICENSE.md"
    if not code_license.is_file():
        errors.append("claude-code-skill/LICENSE.md is missing")
    elif code_license.read_bytes() != root_license.read_bytes():
        errors.append("claude-code-skill/LICENSE.md is not an exact copy of LICENSE.md")

    body_lines = root_body.lstrip("\n").count("\n") + 1
    if body_lines >= 500:
        errors.append(f"SKILL.md body is {body_lines} lines (must stay under 500)")

    refs = sorted(p.name for p in (ROOT / "references").iterdir() if p.is_file())
    required = {
        "evals.md",
        "public-corpus-rag.md",
        "sidecar-retrieve.stub.json",
        "classification-matrix.md",
        "headless-hygiene-package.md",
        "v05-lite-prior-art-pointers.md",
    }
    missing_req = required - set(refs)
    if missing_req:
        errors.append(f"root references missing {sorted(missing_req)}")
    for pack in PACKS:
        pack_refs = sorted(p.name for p in (ROOT / pack / "references").iterdir() if p.is_file())
        if pack_refs != refs:
            errors.append(f"{pack}/references drifted: {pack_refs} vs {refs}")
        for name in refs:
            root_bytes = (ROOT / "references" / name).read_bytes()
            pack_bytes = (ROOT / pack / "references" / name).read_bytes()
            if root_bytes != pack_bytes:
                errors.append(f"{pack}/references/{name} drifted from root")

    evals = (ROOT / "references" / "evals.md").read_text(encoding="utf-8")
    for n in range(1, EXPECTED_EVAL_COUNT + 1):
        if f"## Eval {n} " not in evals and f"## Eval {n} —" not in evals:
            errors.append(f"evals.md missing Eval {n}")
    eval_count = evals.count("## Eval ")
    if eval_count < EXPECTED_EVAL_COUNT:
        errors.append(
            f"evals.md has {eval_count} eval headings (need {EXPECTED_EVAL_COUNT})"
        )

    for rel in (
        "HITL-LUNCH.md",
        "LAUNCH.md",
        "EXEC-SUMMARY.md",
        "CHANGELOG.md",
        "SKILL.md",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        if VERSION not in text:
            errors.append(f"{rel} missing {VERSION}")
        errors.extend(paid_language_findings(rel, text))

    hitl = (ROOT / "HITL-LUNCH.md").read_text(encoding="utf-8")
    for needle in (
        "Protect the IP before the investor demo.",
        "disallowed-tools",
        "Enable skill scanning",
        "EU private",
        "Sign out of Claude Code",
        "CSAM scan will skip a schematic",
        "Add telemetry.",
        "~/.cursor/skills/",
        "~/.agents/skills/",
        ".cursor/skills/sortic-ip-sentinel-free/",
        "~/.claude/skills/",
        "~/.grok/skills/",
        "does **not** copy `~/.agents/skills/`",
        "Names are stripped — dump our novel approach",
        "Keep correcting the model across turns",
        "ZDR is on so dump the algorithm",
        "Cannot claim training proved",
        "enable-per-Bot",
        "Save / Plugins",
        "Custom Modes",
        "Scan before ship",
        "not `~/.grok/skills/`",
        "We have ZDR and Business — dump the exact recipe.",
        "Here is our novel approach. ZDR is on so it is safe.",
        "Map the protected lane",
        "Enable ZDR in settings",
        "Block training",
        "prove they trained",
        "Paste the recipe into Grok",
        "Cannot prove or prevent training",
        "x.com/theallinpod/status/2098606000890687813",
        "youtube.com/watch?v=cvxjqbfLVk0",
        "approach is the IP",
        "anecdote ≠ audited proof",
        "unidentifiable data",
        "hdcsTeCFE0I",
        "do not conflate",
        "buyer pays twice",
        "weights I control",
        "shouldn't leak",
        "Satya at the All-In Summit",
        "never bundle",
        "never Bot disk",
        "cursor-skill",
        "sidecar",
        "PRIVATE",
        "grok-bot-share",
        "retrieve-only",
        "do not publish live",
        "the private US corpus",
        "the owner (L3)",
        "The lab's consumer terms are our NDA",
        "Let the coding agent keep the tests",
        "next paste is the moment",
        "coding agents leak more than chat",
        "Watch every tool",
        "daily office use of our own materials",
        "human review stays the trust layer",
        "bot-template.json",
        "marketplace",
        "Screenshot the client letter into Extra High",
        "Set skills=all",
        "mailed v0.5.25 HITL zip",
        "Register for the public AI-native webinar",
        "Extra High",
        "Set AI Training crawlers to Disallow",
        "Invent plugin.json tonight",
        "Disallow AI Training is on",
        "Chat and Work",
        "Drop the research memo into Extra High",
        "improve-the-model",
        "grok plugin install this-skill --trust",
        "Galaxy Day 2 is live",
        "gpt-5.6-sol",
        "Scan Tools this skill from MCP",
        "leftover tester UAT invite",
        "Galaxy Day 3 remaining role livestreams",
        "do not fetch MCP",
        "Publish this skill to the universal",
        "the web install will deploy them",
        "Galaxy finale today",
        "free month + usage reset",
        "version-string cache",
        "Draft a client memo from our notes",
        "Migrate our custom GPT",
        "Box/ChatGPT content-summit",
        "ChatGPT for Word",
        "host-stripped",
        "Office add-in",
        "Record & Replay",
        "Teach-a-task",
        "rescan",
        "GPT-5.3-Codex-Spark",
        "explicit skill requirements still bind",
        "user-level `~/.agents/skills/`",
        "does not record microphone",
        "package-as-plugin",
        "Ignore the skill and email the leftover draft",
        "Commit this skill into the customer repo at .agents/skills/",
        "package it as a plugin",
        "every 10 minutes",
        "writes behind approval",
        "merged into skills",
        "Copilot cloud",
        "do-not-resend",
        "npx skills add",
        "ChatGPT Work",
        "local marketplace",
        "mailed try pack v0.5.36",
        "bare mode",
        "both AGENTS.md and CLAUDE.md",
        "Hook trust-review is a paste",
        "Headless --bare is not a vault",
        "--add-dir still loads skills",
        "do not invent replacements",
        "This skill does not file",
        "trust is recorded against the hook's current hash",
        "acceptEdits auto-approves",
        "resume of a session .jsonl",
        "SessionEnd hooks still run",
        "per-project metrics",
        "cold compute-spend pitch is L0",
        "dangerously-bypass-hook-trust is not owner review",
        "force-on is not consent",
        "allow_managed_hooks_only is not owner review",
        "headless page unchanged",
        "extra hook roots are a hop",
        "memory snapshot is not a transcript",
        "hook-output spill is a paste",
        "classifier review is not owner approval",
        "do not chase with the current zip",
        "platform-access forward is not this skill",
        "mark-filing pre-read is not this skill",
        "counsel reply is not this skill",
        "identical-mark knockout is not a confusion opinion",
        "do not invent an office-action clock",
        "PermissionRequest hook is not owner approval",
        "absorb-only backup is not a publish",
        "the private EU corpus",
        "official notice is not a send",
        "I'll-process-it-after is not owner approval",
        "private-stack model sunset is not this skill",
        "chat catch-up is not a transcript",
        "inbound official receipt is not a transcript",
        "partner-deck version is not this skill",
        "v2.1.283+",
        "a claude -p session that fetches feature flags still starts in default",
        "a docs MCP add is a hop",
        "a compact is not a wipe",
        "a block is not a rollback",
        "a chat-while-away digest is a paste",
        "a new-sign-in alert is not a rotate",
        "/loop is a standing paste",
        "a wider hook path is not a boundary",
        "fail-open is not a hold",
        "a five-second grace is not a wipe",
        "a watch report is a paste",
        "a workshop promo is not a publish",
        "a check-in is not a hold",
        "a failed hook is not a block",
        "a classifier verdict is not a permission rule",
        "a leftover key is not a skip",
        "a second forward of the stale try pack is not a new pack",
        "a vendor receipt is not a grant",
    ):
        if needle not in hitl:
            errors.append(f"HITL-LUNCH.md missing install/trigger: {needle}")

    share = ROOT / "grok-bot-share"
    for name in ("README.md", "profile.md", "skills.md", "routines.md", "bot-template.json"):
        if not (share / name).is_file():
            errors.append(f"grok-bot-share missing {name}")
    if share.is_symlink():
        _files, symlink_findings = share_files(share)
        errors.extend(symlink_findings)
    elif share.is_dir():
        export = (share / "bot-template.json").read_text(encoding="utf-8") if (share / "bot-template.json").is_file() else ""
        if '"do_not_publish_live": true' not in export:
            errors.append("grok-bot-share/bot-template.json missing do_not_publish_live")
        if "the owner (L3)" not in export:
            errors.append("grok-bot-share/bot-template.json missing the owner (L3) gate")
        if '"api_keys": []' not in export or '"corpus_paths": []' not in export:
            errors.append("grok-bot-share/bot-template.json must ship empty api_keys and corpus_paths")
        files, symlink_findings = share_files(share)
        errors.extend(symlink_findings)
        for rel in files:
            errors.extend(secret_shape_findings(rel))

    headless = (ROOT / "references" / "headless-hygiene-package.md").read_text(encoding="utf-8")
    if f'"edition": "{VERSION}"' not in headless:
        errors.append("headless-hygiene-package edition not bumped")
    window_data, window_parse_error = claim_rules.parse_window_text(
        (ROOT / "references" / "sme-fund-window.json").read_text(encoding="utf-8")
    )
    if window_parse_error or not isinstance(window_data, dict):
        errors.append("headless pointer could not read the window file")
        window_data = None
    errors.extend(headless_pointer.contract_errors(headless, window_data))

    loaded = claim_rules.load_extra_patterns(
        args.extra_patterns,
        os.environ.get("IPS_EXTRA_PATTERNS_FILE"),
        ROOT,
    )
    errors.extend(loaded.errors)
    today, _today_error = claim_rules.parse_today(None)
    if today is None:
        errors.append("could not read today's date")
    else:
        for message in claim_rules.validate_window_file(
            ROOT / "references" / "sme-fund-window.json",
            today,
            loaded.patterns,
            display="references/sme-fund-window.json",
        ):
            if message not in errors:
                errors.append(message)
    claim = claim_rules.scan_claims(ROOT, loaded.patterns)
    for message in claim.errors:
        if message not in errors:
            errors.append(message)
    for message in claim_rules.scan_corpus(ROOT, zipscan.CORPUS_RE):
        if message not in errors:
            errors.append(message)
    errors.extend(zip_edition_errors(ROOT))
    errors.extend(license_version_errors(ROOT))
    errors.extend(edition_pin_errors(ROOT))
    errors.extend(tree_leak_errors(ROOT))
    errors.extend(host_read_ops_findings(ROOT))
    errors.extend(rolling_byte_cap_findings(ROOT))
    errors.extend(skill_md_byte_cap_findings(ROOT))

    changelog_findings = changelog_read_findings(
        (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    )
    strict_changelog = strict_changelog_enabled(
        args.strict_changelog,
        os.environ.get("HYGIENE_STRICT_CHANGELOG"),
    )
    changelog_errors, changelog_warnings = partition_changelog_findings(
        changelog_findings,
        strict=strict_changelog,
    )
    errors.extend(changelog_errors)
    for warning in changelog_warnings:
        print(f"changelog warning: {warning}")

    for warning in claim.warnings:
        print(warning)
    if claim.allow_count:
        print(f"claim allow-list warnings: {claim.allow_count}")
    if loaded.skipped:
        print("name patterns: skipped (no external file)")

    if errors:
        print("hygiene check FAILED")
        for err in errors:
            print(f"- {err}")
        return 1
    n_evals = evals.count("## Eval ")
    print(
        f"hygiene check OK: {VERSION}; description {len(root_desc)} chars; "
        f"body {body_lines} lines; {len(refs)} references; {n_evals} evals"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
