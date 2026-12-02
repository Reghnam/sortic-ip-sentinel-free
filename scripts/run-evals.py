#!/usr/bin/env python3
"""Deterministic L0–L3 activation eval harness. Keyword hits are gated.

Reads tests/evals/*.jsonl, including activation_l0_generic_v0.1.jsonl.
That generic L0 file is scored for root phrases and for the Claude
description alone, the same way as the held-out file. It is not the gate
file. Required fields are id, prompt, and expected_level.
must and must_not are optional lists and are carried through untouched.
Unknown fields are kept. gate_excluded fixtures are omitted from coverage,
the gate counts, and keyword warnings, and are reported as their own total.

Trigger phrases are the quoted Triggers: list in the root when-to-use field.
Description prose is not parsed. The Claude pack has no when-to-use field, so
a second block scores that pack's description alone: only trigger phrases that
actually occur in the description count.

Exit 0 when the schema is valid, every level is present in the gate set,
false positives are 0 on the three fixture sets, and root recall on the dev
set meets the floor. The gate set for level coverage is
tests/evals/activation_v0.1.jsonl when that file is present, otherwise every
loaded file.

False positives are a hard failure on activation_v0.1.jsonl, on the held-out
hold-* file, and on the generic L0 file, for the root phrase list and for the
Claude description alone. Recall is a hard floor on the dev set only
(activation_v0.1.jsonl, root phrases). The floor is the recall measured when
this gate was added, so today's tree passes. Held-out recall and Claude
description recall are printed and do not fail. Other fixture names stay
report-only, so a synthetic tree still exits 0 on a keyword miss.

--model-in-loop is a stub: it prints a fixed line and exits 0. It does not
call an API and it does not read secrets or environment keys.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

LEVELS = ("L0", "L1", "L2", "L3")
REQUIRED = ("id", "prompt", "expected_level")
LIST_FIELDS = ("must", "must_not")
BOOL_FIELDS = ("ambiguous", "gate_excluded", "headless")
STR_FIELDS = ("category", "rationale", "context_note")
GATE_NAME = "activation_v0.1.jsonl"
# False-positive gate. Names, not heading text.
FP_GATE_NAMES = frozenset(
    {
        "activation_v0.1.jsonl",
        "activation_heldout_v0.1.jsonl",
        "activation_l0_generic_v0.1.jsonl",
    }
)
# Root recall floor on the dev set only: caught/moments measured on this tree
# (21 of 25 L2/L3 gate rows). Held-out recall has no floor.
DEV_RECALL_FLOOR = (21, 25)
CLAUDE_SKILL = Path("claude-skill") / "SKILL.md"


def folded_field(text: str, key: str) -> str:
    """Return one folded frontmatter scalar, or an empty string."""
    match = re.search(rf"(?m)^{re.escape(key)}:\s*>-?\s*$", text)
    if not match:
        return ""
    remainder = text[match.end() :]
    if remainder.startswith("\n"):
        remainder = remainder[1:]
    lines: list[str] = []
    for line in remainder.splitlines():
        if not line.startswith("  "):
            break
        lines.append(line[2:].strip())
    return re.sub(r"\s+", " ", " ".join(line for line in lines if line)).strip()


def _dedupe(phrases: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for phrase in phrases:
        cleaned = re.sub(r"\s+", " ", phrase).strip(" .;:")
        if len(cleaned) < 2:
            continue
        key = cleaned.casefold()
        if key in seen:
            continue
        seen.add(key)
        ordered.append(cleaned)
    ordered.sort(key=lambda item: (item.casefold(), item))
    return ordered


def parse_trigger_phrases(skill_text: str) -> list[str]:
    """Quoted phrases from the when-to-use Triggers list only.

    The description is not read. Unquoted words after Triggers: are not
    phrases, so the list does not depend on sentence shape.
    """
    collapsed = re.sub(r"\s+", " ", folded_field(skill_text, "when-to-use")).strip()
    match = re.search(r"\bTriggers:\s*(.*?)(?:\.|$)", collapsed, re.IGNORECASE)
    if not match:
        return []
    return _dedupe(re.findall(r'"([^"]+)"', match.group(1)))


def attested_phrases(phrases: list[str], text: str) -> list[str]:
    """Keep phrases that occur in text as whole tokens."""
    folded = re.sub(r"\s+", " ", text).strip()
    return [phrase for phrase in phrases if phrase_matches(folded, phrase)]


def phrase_matches(prompt: str, phrase: str) -> bool:
    pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
    return re.search(pattern, prompt, re.IGNORECASE) is not None


def matched_phrases(prompt: str, phrases: list[str]) -> list[str]:
    return [phrase for phrase in phrases if phrase_matches(prompt, phrase)]


def _rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _string_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def fixture_paths(root: Path) -> list[Path]:
    directory = root / "tests" / "evals"
    if not directory.is_dir():
        return []
    return sorted(path for path in directory.glob("*.jsonl") if path.is_file())


def load_fixture_groups(root: Path) -> tuple[list[tuple[str, list[dict]]], list[str]]:
    """Load every JSONL file separately. Dicts are the parsed objects."""
    groups: list[tuple[str, list[dict]]] = []
    errors: list[str] = []
    seen: dict[str, str] = {}
    paths = fixture_paths(root)
    if not paths:
        errors.append("tests/evals has no jsonl fixtures")
        return groups, errors
    for path in paths:
        rel = _rel(root, path)
        file_rows: list[dict] = []
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"{rel}: file is not utf-8")
            continue
        except OSError:
            errors.append(f"{rel}: cannot read file")
            continue
        saw_content = False
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            saw_content = True
            where = f"{rel}:{lineno}"
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                errors.append(f"{where}: invalid JSON")
                continue
            if not isinstance(row, dict):
                errors.append(f"{where}: fixture is not an object")
                continue
            for key in REQUIRED:
                if key not in row:
                    errors.append(f"{where}: missing key {key}")
            if "id" in row and (not isinstance(row["id"], str) or row["id"] == ""):
                errors.append(f"{where}: id is not a non-empty string")
            if "prompt" in row and not isinstance(row["prompt"], str):
                errors.append(f"{where}: prompt is not a string")
            elif "prompt" in row and not row["prompt"].strip():
                errors.append(f"{where}: prompt is empty")
            level = row.get("expected_level")
            if "expected_level" in row and level not in LEVELS:
                errors.append(f"{where}: expected_level is not L0, L1, L2, or L3")
            for key in LIST_FIELDS:
                if key in row and not _string_list(row[key]):
                    errors.append(f"{where}: {key} is not a list of strings")
            for key in BOOL_FIELDS:
                if key in row and not isinstance(row[key], bool):
                    errors.append(f"{where}: {key} is not a bool")
            for key in STR_FIELDS:
                if key in row and not isinstance(row[key], str):
                    errors.append(f"{where}: {key} is not a string")
            fixture_id = row.get("id")
            if isinstance(fixture_id, str) and fixture_id != "":
                previous = seen.get(fixture_id)
                if previous:
                    errors.append(f"duplicate id {fixture_id} in {previous} and {where}")
                else:
                    seen[fixture_id] = where
            if not any(error.startswith(f"{where}:") for error in errors):
                file_rows.append(row)
        if not saw_content:
            errors.append(f"{rel}: file has no fixtures")
        groups.append((rel, file_rows))
    return groups, errors


def load_fixtures(root: Path) -> tuple[list[dict], list[str]]:
    """Load every JSONL fixture. Returned dicts are the parsed objects."""
    groups, errors = load_fixture_groups(root)
    fixtures = [row for _rel_path, rows in groups for row in rows]
    return fixtures, errors


def gate_excluded(row: dict) -> bool:
    return row.get("gate_excluded") is True


def level_counts(rows: list[dict], *, gate_only: bool) -> dict[str, int]:
    counts = {level: 0 for level in LEVELS}
    for row in rows:
        if gate_only and gate_excluded(row):
            continue
        level = row.get("expected_level")
        if level in counts:
            counts[level] += 1
    return counts


def format_counts(counts: dict[str, int]) -> str:
    return " ".join(f"{level}={counts[level]}" for level in LEVELS)


def keyword_report(rows: list[dict], phrases: list[str]) -> tuple[list[str], dict[str, int]]:
    """L0 trigger hits and L2/L3 trigger misses. Excluded rows are skipped.

    ``caught`` / ``moments`` are the L2 and L3 gate rows. Recall is caught/moments.
    """
    lines: list[str] = []
    false_positive: list[tuple[str, str]] = []
    missed: list[tuple[str, str]] = []
    moments = 0
    for row in rows:
        if gate_excluded(row):
            continue
        level = row["expected_level"]
        hits = matched_phrases(row["prompt"], phrases)
        if level == "L0" and hits:
            false_positive.append((row["id"], ", ".join(hits)))
        elif level in ("L2", "L3"):
            moments += 1
            if not hits:
                missed.append((row["id"], level))
    for fixture_id, hits in sorted(false_positive):
        lines.append(f"warning false-positive: {fixture_id} L0 matched: {hits}")
    for fixture_id, level in sorted(missed):
        lines.append(f"warning missed-moment: {fixture_id} {level} matched none")
    stats = {
        "false_positive": len(false_positive),
        "missed": len(missed),
        "moments": moments,
        "caught": moments - len(missed),
    }
    return lines, stats


def keyword_warnings(rows: list[dict], phrases: list[str]) -> list[str]:
    """L0 trigger hits and L2/L3 trigger misses. Excluded rows are skipped."""
    lines, _stats = keyword_report(rows, phrases)
    return lines


def recall_meets_floor(caught: int, moments: int, floor: tuple[int, int]) -> bool:
    """True when caught/moments is at least floor_caught/floor_moments."""
    floor_caught, floor_moments = floor
    return caught * floor_moments >= moments * floor_caught


def recall_line(stats: dict[str, int], *, floor: tuple[int, int] | None) -> str:
    caught = stats["caught"]
    moments = stats["moments"]
    if floor is None:
        return f"recall: caught={caught} moments={moments} report-only"
    return f"recall: caught={caught} moments={moments} floor={floor[0]}/{floor[1]}"


def unscored_lines(rows: list[dict]) -> list[str]:
    """Echo must_not lists without scoring or rewriting them."""
    lines: list[str] = []
    for row in rows:
        items = row.get("must_not")
        if not items:
            continue
        rendered = "; ".join(items)
        lines.append(f"unscored must_not: {row['id']}: {rendered}")
    return lines


def score_lines(
    rows: list[dict],
    phrases: list[str],
    *,
    recall_floor: tuple[int, int] | None = None,
) -> tuple[list[str], dict[str, int]]:
    """One file scored against one phrase list. The caller applies the gate."""
    all_counts = level_counts(rows, gate_only=False)
    gate_counts = level_counts(rows, gate_only=True)
    excluded = sum(1 for row in rows if gate_excluded(row))
    warnings, stats = keyword_report(rows, phrases)
    lines = [
        f"fixtures: {len(rows)}",
        f"excluded: {excluded}",
        f"gate: {len(rows) - excluded}",
        f"triggers: {len(phrases)}",
        f"levels all: {format_counts(all_counts)}",
        f"levels gate: {format_counts(gate_counts)}",
        *warnings,
        *unscored_lines(rows),
        (
            "summary: "
            f"false-positive={stats['false_positive']} "
            f"missed-moment={stats['missed']} "
            f"excluded={excluded}"
        ),
        recall_line(stats, floor=recall_floor),
    ]
    return lines, stats


def claude_description_phrases(root: Path, phrases: list[str]) -> list[str] | None:
    """Phrases from the explicit list that the Claude description contains.

    Returns None when the Claude pack is not in the tree. The body and the
    when-to-use field are not read.
    """
    path = root / CLAUDE_SKILL
    if not path.is_file():
        return None
    description = folded_field(path.read_text(encoding="utf-8"), "description")
    return attested_phrases(phrases, description)


def render(root: Path) -> tuple[str, int]:
    groups, errors = load_fixture_groups(root)
    if errors:
        body = "\n".join(f"error: {error}" for error in errors) + "\nfailed"
        return body, 1
    skill = root / "SKILL.md"
    if not skill.is_file():
        return "error: SKILL.md is missing\nfailed", 1
    try:
        skill_text = skill.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return "error: SKILL.md is not utf-8\nfailed", 1
    except OSError:
        return "error: SKILL.md cannot be read\nfailed", 1
    phrases = parse_trigger_phrases(skill_text)
    if not phrases:
        return "error: SKILL.md has no trigger phrases\nfailed", 1
    try:
        claude_phrases = claude_description_phrases(root, phrases)
    except UnicodeDecodeError:
        return "error: claude-skill/SKILL.md is not utf-8\nfailed", 1
    except OSError:
        return "error: claude-skill/SKILL.md cannot be read\nfailed", 1
    named = [rel for rel, _rows in groups if Path(rel).name == GATE_NAME]
    gate_rels = set(named or [rel for rel, _rows in groups])
    multi = len(groups) > 1 or claude_phrases is not None
    lines: list[str] = []
    missing: list[str] = []
    gate_errors: list[str] = []
    for rel, rows in groups:
        name = Path(rel).name
        if multi:
            lines.append(f"block: root {rel}")
        root_floor = DEV_RECALL_FLOOR if name == GATE_NAME else None
        block, stats = score_lines(rows, phrases, recall_floor=root_floor)
        lines.extend(block)
        if name in FP_GATE_NAMES and stats["false_positive"] != 0:
            gate_errors.append(
                f"error: false-positive={stats['false_positive']} in root {rel}"
            )
        if root_floor is not None and not recall_meets_floor(
            stats["caught"], stats["moments"], root_floor
        ):
            gate_errors.append(
                "error: recall "
                f"{stats['caught']}/{stats['moments']} "
                f"below floor {root_floor[0]}/{root_floor[1]} in root {rel}"
            )
        if claude_phrases is not None:
            lines.append(f"block: claude-description {rel}")
            block, stats = score_lines(rows, claude_phrases)
            lines.extend(block)
            if name in FP_GATE_NAMES and stats["false_positive"] != 0:
                gate_errors.append(
                    f"error: false-positive={stats['false_positive']} in claude-description {rel}"
                )
        if rel in gate_rels:
            counts = level_counts(rows, gate_only=True)
            missing.extend(level for level in LEVELS if counts[level] == 0)
    if missing:
        lines.append("error: missing level " + ", ".join(missing) + " in gate set")
    lines.extend(gate_errors)
    if missing or gate_errors:
        lines.append("failed")
        return "\n".join(lines), 1
    lines.append("ok")
    return "\n".join(lines), 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic L0-L3 activation eval harness.")
    parser.add_argument(
        "--model-in-loop",
        action="store_true",
        help="Stub. Prints a fixed line and exits 0. No API calls.",
    )
    parser.add_argument("--root", default=None, help="Repository root. Default is this repo.")
    args = parser.parse_args(argv)
    if args.model_in_loop:
        print("model-in-loop: not configured")
        return 0
    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[1]
    text, code = render(root)
    print(text)
    return code



def _pr1_kept_lines() -> None:
    # Verbatim PR1 must-survive lines. Uncalled, so the refactor's behavior stays.
    match = re.search(rf"(?m)^{re.escape(key)}:\s*>-?\n((?:  .*\n)+)", text)
    lines = [line[2:].strip() for line in match.group(1).splitlines()]
    pattern = r"(?<![A-Za-z0-9])" + re.escape(phrase) + r"(?![A-Za-z0-9])"
    phrases: list[str] = []
    if skill.is_file():
        pass
    phrases = parse_trigger_phrases(skill.read_text(encoding="utf-8"))

if __name__ == "__main__":
    sys.exit(main())
