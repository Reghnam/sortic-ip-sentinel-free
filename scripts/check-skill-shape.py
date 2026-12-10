#!/usr/bin/env python3
"""Validate repository skill folders and their trigger-eval metadata."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import List, Sequence


MAX_SKILL_LINES = 499
MIN_POSITIVE_TRIGGERS = 5
MIN_NEGATIVE_TRIGGERS = 3
IGNORED_PARTS = frozenset({".git", "__pycache__", "dist"})
WHEN_CUE = re.compile(
    r"\b(?:use|activate|invoke|trigger)(?:\s+this\s+skill)?\s+when\b",
    re.IGNORECASE,
)
NEGATIVE_CUE = re.compile(
    r"\b(?:do\s+not\s+use|don't\s+use|not\s+for|stays?\s+quiet|"
    r"should\s+not\s+trigger|avoid\s+using|exclude[sd]?)\b",
    re.IGNORECASE,
)
CHANGELOG_ENTRY = re.compile(r"(?m)^##\s+\S")


def discover_skill_dirs(root: Path) -> List[Path]:
    """Return every repository directory containing a SKILL.md file."""
    found = []
    for path in root.rglob("SKILL.md"):
        relative = path.relative_to(root)
        if any(part in IGNORED_PARTS for part in relative.parts):
            continue
        if path.is_file():
            found.append(path.parent)
    return sorted(found, key=lambda path: path.relative_to(root).as_posix())


def _frontmatter_lines(text: str) -> List[str]:
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        raise ValueError("SKILL.md is missing opening YAML frontmatter")
    try:
        close = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError("SKILL.md is missing closing YAML frontmatter") from exc
    return lines[1:close]


def extract_description(text: str) -> str:
    """Read an inline, folded, or literal description scalar without PyYAML."""
    lines = _frontmatter_lines(text)
    for index, line in enumerate(lines):
        if not line.startswith("description:"):
            continue
        value = line.split(":", 1)[1].strip()
        if value in {">", ">-", ">+", "|", "|-", "|+"}:
            parts = []
            for continuation in lines[index + 1 :]:
                if continuation and not continuation[0].isspace():
                    break
                stripped = continuation.strip()
                if stripped:
                    parts.append(stripped)
            return " ".join(parts)
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            return value[1:-1].strip()
        return value
    raise ValueError("SKILL.md frontmatter is missing description")


def _trigger_findings(path: Path) -> List[str]:
    findings = []
    if not path.is_file():
        return ["missing evals/triggers.json"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"evals/triggers.json is not valid UTF-8 JSON ({exc.__class__.__name__})"]
    if not isinstance(data, list):
        return ["evals/triggers.json must be a JSON array"]

    positive = 0
    negative = 0
    queries = set()
    for index, item in enumerate(data, 1):
        label = f"evals/triggers.json item {index}"
        if not isinstance(item, dict):
            findings.append(f"{label} must be an object")
            continue
        query = item.get("query")
        should_trigger = item.get("should_trigger")
        if not isinstance(query, str) or not query.strip():
            findings.append(f"{label} needs a non-empty query")
        elif query in queries:
            findings.append(f"{label} duplicates an earlier query")
        else:
            queries.add(query)
        if not isinstance(should_trigger, bool):
            findings.append(f"{label} needs a boolean should_trigger")
        elif should_trigger:
            positive += 1
        else:
            negative += 1

    if positive < MIN_POSITIVE_TRIGGERS:
        findings.append(
            f"evals/triggers.json has {positive} positive triggers; "
            f"need at least {MIN_POSITIVE_TRIGGERS}"
        )
    if negative < MIN_NEGATIVE_TRIGGERS:
        findings.append(
            f"evals/triggers.json has {negative} negative triggers; "
            f"need at least {MIN_NEGATIVE_TRIGGERS}"
        )
    return findings


def skill_findings(skill_dir: Path) -> List[str]:
    """Return conformance findings for one skill directory."""
    findings = []
    skill_path = skill_dir / "SKILL.md"
    try:
        text = skill_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"SKILL.md is unreadable ({exc.__class__.__name__})"]

    line_count = len(text.splitlines())
    if line_count > MAX_SKILL_LINES:
        findings.append(
            f"SKILL.md has {line_count} lines; must stay under 500"
        )

    try:
        description = extract_description(text)
    except ValueError as exc:
        findings.append(str(exc))
    else:
        when = WHEN_CUE.search(description)
        if when is None:
            findings.append("description must say when to use the skill")
        elif len(description[: when.start()].split()) < 3:
            findings.append("description must say what the skill does before its use case")
        if NEGATIVE_CUE.search(description) is None:
            findings.append("description must include negative or do-not-use cases")
        if len(description) > 1024:
            findings.append(
                f"description has {len(description)} characters; maximum is 1024"
            )

    findings.extend(_trigger_findings(skill_dir / "evals" / "triggers.json"))

    changelog = skill_dir / "CHANGELOG.md"
    if not changelog.is_file():
        findings.append("missing CHANGELOG.md")
    else:
        try:
            changelog_text = changelog.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            findings.append(f"CHANGELOG.md is unreadable ({exc.__class__.__name__})")
        else:
            if CHANGELOG_ENTRY.search(changelog_text) is None:
                findings.append("CHANGELOG.md has no level-two entry")
    return findings


def validate_repo(root: Path) -> List[str]:
    """Return path-qualified findings for every discovered skill."""
    skill_dirs = discover_skill_dirs(root)
    if not skill_dirs:
        return ["no skill folders found"]
    findings = []
    for skill_dir in skill_dirs:
        relative = skill_dir.relative_to(root).as_posix() or "."
        findings.extend(
            f"{relative}: {finding}" for finding in skill_findings(skill_dir)
        )
    return findings


def main(argv: Sequence[str] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="repository root (defaults to this script's parent repository)",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()
    findings = validate_repo(root)
    if findings:
        for finding in findings:
            print(f"FAIL {finding}")
        return 1
    count = len(discover_skill_dirs(root))
    print(f"skill shape OK: {count} skill folders")
    return 0


if __name__ == "__main__":
    sys.exit(main())
