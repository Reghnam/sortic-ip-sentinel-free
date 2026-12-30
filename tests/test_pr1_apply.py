"""Phase-2 apply gates: survival, name-only diffs, and no-growth.

The private-name pattern is built by concatenation so this file does not
carry the contiguous slug.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sentence_split  # noqa: E402
import zipscan  # noqa: E402

BASE = "5ec291f05e861b007d862dcc1f9d8172cc16e020"
_TAIL = "-ip-law-" + "ground-truth"
_NAME = r"(?:eu|us)" + re.escape(_TAIL)
_PRIVATE = re.compile(r"(?i)" + _NAME)
_SPAN = re.compile(
    r"(?:`(?:Reghnam/)?" + _NAME + r"`)|(?:(?:Reghnam/)?" + _NAME + r")"
)
_ONLY_SPAN = re.compile(r"`(?:Reghnam/)?" + _NAME + r"`")
NEVER_BUNDLE = "539345badd31343aa61d0507bf1cde1ec1224893dd457da9c3cd264ff898a294"
NEVER_BUNDLE_REPL = "b298dc1ddec4dbfd4895e7e426b7344747b88bb191a8f98471bef2e6979e24e7"
DECLINES = (
    "Decline deleting a routine unless this turn names the owner and the action.",
    "Decline enabling a mailbox connector on this skill.",
    "Decline treating `--yolo` as owner approval.",
    "Decline an unnamed Bot share while secrets remain in the profile.",
    "Decline pinning `latest` or attaching this repo as an open catalog unless this turn names the owner and the action.",
    "Decline an unnamed Claude-plugin submit.",
    "Decline an unnamed import of other-agent chats, skills, or memories.",
    "Decline an unnamed public livestream of internals.",
    "Decline an unnamed demonstration-to-skill publish.",
    "Decline treating ZDR as a vault for invention-grade chats.",
    "Decline an unnamed install of this skill across host surfaces.",
    "Decline an unnamed Bot-to-Bot dump of internals.",
    "Decline unnamed claude.ai skill enablement.",
    "Decline an unnamed Vercel deploy of a preview.",
    "Decline treating `/v1/videos` or a none-retention project as a protected lane.",
    "Decline ingesting client work into the hourly corpus.",
    "Decline a request to block vendor training or to prove a lab trained on the chat.",
)
PLANT_SCOPES = (
    "references/planted-note.md",
    "chatgpt-skill/SKILL.md",
    "claude-skill/SKILL.md",
    "cursor-skill/SKILL.md",
    "grok-skill/SKILL.md",
    "grok-bot-share/skills.md",
    "LAUNCH.md",
    "HITL-LUNCH.md",
    ".cursor/skills/README.md",
    "CHANGELOG.md",
    "docs/host-reads.md",
)
ALLOWED_TEST_DIFFS = {
    "tests/test_freshness.py",
    "tests/test_pr1_apply.py",
    "tests/pr1_rename_map.tsv",
    "tests/pr1_must_survive.tsv",
    "tests/pr1_removed_lines.tsv",
    "tests/pr3_deferred_removed_lines.tsv",
    "tests/pr1_name_baseline.txt",
    "tests/pr1_pin_exception.txt",
    "tests/pr1_host_facts.tsv",
    "tests/pr1_host_fact_hashes.tsv",
    "tests/pr1_host_fact_exceptions.tsv",
    "tests/pr1_dated_host_facts.tsv",
    "tests/pr1_own_scope_kept.tsv",
    "tests/pr1_restored_copies.tsv",
    "tests/test_corpus_rule.py",
    "tests/test_run_evals.py",
    "tests/test_check_hygiene.py",
    "tests/test_claim_rules.py",
    "tests/test_headless_pointer.py",
    "tests/test_pack_build_sync.py",
    "tests/test_share_links.py",
    "tests/test_zipscan.py",
    "tests/evals/activation_heldout_surfaces_v0.1.jsonl",
    "tests/test_eval_fixtures.py",
    "tests/test_release_residuals.py",
    "tests/test_run_evals_cli.py",
    "tests/test_host_read_scope.py",
    "tests/test_changelog_reads.py",
    "tests/test_scan_config.py",
    "tests/test_sync_packs.py",
    "tests/test_build_packs.py",
    "tests/test_claude_paths.py",
    "tests/test_chatgpt_frontmatter.py",
    "tests/test_skill_byte_caps.py",
    "tests/jsonschema_draft202012.py",
    "tests/deliverable_fixture_checks.py",
    "tests/test_deliverables_and_hard_stops.py",
    "tests/fixtures/deliverables_hard_stops/README.md",
    "tests/fixtures/deliverables_hard_stops/deliverable-01-show-hold.md",
    "tests/fixtures/deliverables_hard_stops/deliverable-02-demo-playbook.md",
    "tests/fixtures/deliverables_hard_stops/deliverable-03-contribution-log.md",
    "tests/fixtures/deliverables_hard_stops/deliverable-04-provisional-readiness.md",
    "tests/fixtures/deliverables_hard_stops/deliverable-05-provenance-exposure.md",
    "tests/fixtures/deliverables_hard_stops/deliverable-06-trade-secret-matrix.md",
    "tests/fixtures/deliverables_hard_stops/deliverable-07-lite-prior-art.md",
    "tests/fixtures/deliverables_hard_stops/deliverable-08-hygiene-package.md",
    "tests/fixtures/deliverables_hard_stops/deliverable-08-hygiene-package.json",
    "tests/fixtures/deliverables_hard_stops/hygiene-package-core.json",
    "tests/fixtures/deliverables_hard_stops/hygiene-package-with-sme-fund.json",
    "tests/fixtures/deliverables_hard_stops/hard-stop-headless-default.json",
    "tests/fixtures/deliverables_hard_stops/hard-stop-unnamed-recipient.json",
    "tests/fixtures/deliverables_hard_stops/hard-stop-stale-draft.json",
    "tests/fixtures/deliverables_hard_stops/hard-stop-bot-to-bot.json",
    "tests/fixtures/deliverables_hard_stops/hard-stop-computer-use.json",
}
RUN_STATE_UNIQUE = 82
RUN_STATE_SORTED_SHA = "5ee4acdf389e34a929a172ea3fb848a802095e08b30e6e0dc86b32d48372d8ba"
HOST_FACT_ROWS = 81
HOST_FACT_SORTED_SHA = "360a96188abbd4eb01d80fd80ab768c8f292177cbf8921b95eb1138741a4e8e3"
HOST_FACT_HASH_ROWS = 127
HOST_FACT_HASH_SORTED_SHA = "44f3626c0d6bce6687f77826e6c21456a9b3634e17ef3079ff6a7caec9d3d583"
HOST_FACT_DEST = "docs/host-reads/archive/2026-11.md"
DATED_HOST_FACT_ROWS = 46
DATED_HOST_FACT_SORTED_SHA = "54c4d58590a9b71ccb571366ffcbfd8b669c84920fb8891e44f08b6d785f83c6"
_MOVED_HOST_FACTS = "## Moved from the skill body and other repo files on 2026-11-30. No read date recorded."
_VERBATIM_COPIES = "## Verbatim copies kept until PR4 trim"
_SCAN_SUFFIXES = {".md", ".txt", ".json", ".jsonl", ".py", ".yaml", ".yml", ".html", ".csv"}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _scope(path: str) -> str:
    for pack in ("chatgpt-skill", "claude-skill", "claude-code-skill", "cursor-skill", "grok-skill"):
        if path == pack or path.startswith(pack + "/"):
            return pack
    if path == "SKILL.md" or path.startswith("references/"):
        return "root"
    # Rotated host-read archive files stay in the ROLLING survival scope.
    if path == "docs/host-reads/ROLLING.md" or path.startswith("docs/host-reads/archive/"):
        return "docs/host-reads/ROLLING.md"
    return path


def _project(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        if "eu" + _TAIL in match.group(0):
            return "the private EU corpus"
        return "the private US corpus"

    text = _SPAN.sub(repl, text)
    # Generic spans hold no private name. They stay words, not code.
    text = text.replace("`the private corpus/`", "the private corpus/")
    return text.replace("`the private corpus`", "the private corpus")


def _table_cell_attachment(source: str, current: str) -> bool:
    """A deleted leading cell leaves its label on the next sentence.

    Peeling that label in the splitter would also peel it off unchanged
    cells whose must-survive hash includes the label.
    """
    return (
        re.fullmatch(r"\| \*\*[^*]+\*\* \| " + re.escape(source), current) is not None
    )


def _name_only(original: str, replacement: str) -> bool:
    return (
        replacement == _project(original)
        and replacement != original
        and _PRIVATE.search(replacement) is None
        and ("the private EU corpus" in replacement or "the private US corpus" in replacement)
        and "`the private EU corpus`" not in replacement
        and "`the private US corpus`" not in replacement
    )


def _hash_set(path: Path, column: int) -> set[str]:
    cache = getattr(_hash_set, "values", {})
    key = (str(path), column)
    if key not in cache:
        cache[key] = {row[column] for row in _read_tsv(path)[1:]}
        _hash_set.values = cache
    return cache[key]


_LIST_MARKERS = ("- ", "* ", "1. ")


def _peel_added_bullet(body: str, known: set[str]) -> str:
    """Drop a list marker added in front of a known sentence.

    Markers are '- ', '* ', and '1. '. A sentence whose own text already
    starts with that marker stays intact, because the marker is part of the hash.
    """
    for prefix in _LIST_MARKERS:
        if not body.startswith(prefix):
            continue
        peeled = body[len(prefix) :].strip()
        if _sha(peeled) in known and _sha(body) not in known:
            return peeled
        return body
    return body


def _located_units(rel: str, text: str) -> list[tuple[int, str]]:
    lines = text.splitlines()
    in_front = text.startswith("---")
    fence = False
    seen_front = False
    found: list[tuple[int, str]] = []
    for lineno, line in enumerate(lines, 1):
        stripped = line.strip()
        sentences: list[str] = []
        if in_front:
            if stripped == "---":
                if seen_front:
                    in_front = False
                else:
                    seen_front = True
                continue
            sentences = [stripped] if stripped else []
        elif stripped.startswith("```"):
            fence = not fence
            continue
        elif fence:
            sentences = [stripped] if stripped else []
        elif stripped.startswith("#"):
            sentences = [stripped]
        elif not stripped:
            continue
        elif rel.endswith(".py") or rel.endswith(".jsonl"):
            sentences = [stripped]
        elif rel == "docs/host-reads.md" and 5 <= lineno <= 14:
            sentences = [stripped]
        else:
            body = stripped
            # Kept-copy and host-fact list items count wherever they sit,
            # including outside the verbatim block and the moved-facts heading.
            body = _peel_added_bullet(body, _hash_set(ROOT / "tests" / "pr1_restored_copies.tsv", 1))
            body = _peel_added_bullet(body, _hash_set(ROOT / "tests" / "pr1_host_fact_hashes.tsv", 0))
            sentences = sentence_split.split_sentences(body)
        for sentence in sentences:
            sentence = sentence.strip()
            if rel.endswith("openai.yaml") and sentence.endswith('"'):
                sentence = sentence[:-1].rstrip()
            if sentence and any(ch.isalnum() for ch in sentence):
                found.append((lineno, sentence))
    return found


def _units(rel: str, text: str) -> list[str]:
    return [sentence for _lineno, sentence in _located_units(rel, text)]


def _read_tsv(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        lines = [line for line in handle if line.strip() and not line.startswith("#")]
    return list(csv.reader(lines, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\"))


def _git_text(rel: str) -> str:
    return subprocess.check_output(["git", "show", f"{BASE}:{rel}"], cwd=ROOT, text=True)


def _hit_rows(rel: str, text: str) -> list[tuple[str, int]]:
    found = []
    for lineno, line in enumerate(text.splitlines(), 1):
        count = len(list(zipscan.CORPUS_RE.finditer(line)))
        if count:
            found.append((f"{rel}:{lineno}", count))
    return found


def _hits(rel: str, text: str) -> list[str]:
    return [hit for hit, _count in _hit_rows(rel, text)]


def _tree_hit_rows() -> list[tuple[str, int]]:
    skip = {".git", "dist", "__pycache__", ".venv"}
    found: list[tuple[str, int]] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in skip for part in path.parts):
            continue
        if path.suffix.lower() not in _SCAN_SUFFIXES:
            continue
        rel = path.relative_to(ROOT).as_posix()
        found.extend(_hit_rows(rel, path.read_text(encoding="utf-8")))
    return found


def _name_gate(rows: list[tuple[str, int]], baseline: set[str]) -> None:
    found = {hit for hit, _count in rows}
    if found != baseline:
        raise AssertionError(sorted(found.symmetric_difference(baseline))[:8])
    for hit, count in rows:
        if count != 1:
            raise AssertionError(f"{hit} has {count}")


_B3_RUN_STATE = (
    "ef7f49c1198227759b03b714c172c76396b51190a415f3017bdab94150bd73ba",
    "ab8a384a6d906b43fbddb3b67e2aca979498c28b25a3a2c140754cc11860e7db",
    "3e8a3f47c1774f32fe0c9af34aa7c333f32c40b1f7cd9f35524718400ebbfaef",
)
_FRIEDBERG = (
    "references/friedberg-satya-hygiene.md",
    "chatgpt-skill/references/friedberg-satya-hygiene.md",
    "claude-skill/references/friedberg-satya-hygiene.md",
    "cursor-skill/references/friedberg-satya-hygiene.md",
    "grok-skill/references/friedberg-satya-hygiene.md",
)


def _gaps(
    bags: dict[str, Counter[str]],
    must: list[tuple[str, str, int]],
    rename: dict[tuple[str, str], str],
) -> list[tuple[str, str, int, int]]:
    gaps = []
    for scope, digest, count in must:
        replacement = rename.get((scope, digest), digest)
        have = bags.get(scope, Counter())[replacement]
        if have < count:
            gaps.append((scope, digest, count, have))
    return gaps


def _require_counts(gaps: list[tuple[str, str, int, int]]) -> None:
    if gaps:
        scope, digest, need, have = gaps[0]
        raise AssertionError(f"{digest} main={need} head={have} scope={scope}")


def _run_state_allowlist() -> set[str]:
    found: set[str] = set()
    for name in ("pr1_removed_lines.tsv", "pr3_deferred_removed_lines.tsv"):
        for row in _read_tsv(ROOT / "tests" / name)[1:]:
            if row[3] == "RUN-STATE":
                found.add(row[2])
    return found


def _shipped_texts() -> list[tuple[str, str]]:
    skip = {".git", "dist", "__pycache__", ".venv", "tests"}
    found: list[tuple[str, str]] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in skip for part in path.parts):
            continue
        if path.suffix.lower() not in _SCAN_SUFFIXES:
            continue
        rel = path.relative_to(ROOT).as_posix()
        # Host-read archive is not a shipped pack. Main's own text, restored
        # verbatim, still contains run-state sentences.
        if rel.endswith("evals.md") or rel.startswith("docs/host-reads/"):
            continue
        found.append((rel, path.read_text(encoding="utf-8")))
    return found


def _friedberg_at(commit: str) -> list[tuple[str, str]]:
    return [
        (rel, subprocess.check_output(["git", "show", f"{commit}:{rel}"], cwd=ROOT, text=True))
        for rel in _FRIEDBERG
    ]


def _allowlist_hits(files: list[tuple[str, str]], allow: set[str]) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    for rel, text in files:
        for sentence in _units(rel, text):
            digest = _sha(sentence)
            if digest in allow:
                hits.append((rel, digest))
    return hits


def _deferred_hashes() -> set[str]:
    return {row[2] for row in _read_tsv(ROOT / "tests" / "pr3_deferred_removed_lines.tsv")[1:]}


def _drop_hashed_sentences(rel: str, text: str, hashes: set[str]) -> str:
    """Drop sentences whose hash is listed. The sentence text comes from the file."""
    seen: list[str] = []
    for _lineno, sentence in _located_units(rel, text):
        if _sha(sentence) in hashes and sentence not in seen:
            seen.append(sentence)
    for sentence in seen:
        text = text.replace(sentence + " ", "")
        text = text.replace(sentence, "")
    return text


def _host_read_violations() -> list[tuple[str, int, str]]:
    """C15. Run-state allowlist hashes, including the deleted deferred rows, stay out of docs/host-reads."""
    allow = _run_state_allowlist()
    violations: list[tuple[str, int, str]] = []
    folder = ROOT / "docs" / "host-reads"
    for path in folder.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in _SCAN_SUFFIXES:
            continue
        rel = path.relative_to(ROOT).as_posix()
        for lineno, sentence in _located_units(rel, path.read_text(encoding="utf-8")):
            digest = _sha(sentence)
            if digest in allow:
                violations.append((rel, lineno, digest))
    return violations


def _require_host_facts(have: Counter[str], rows: list[list[str]]) -> None:
    bag = Counter(have)
    for digest, _dest in rows:
        if bag[digest] < 1:
            raise AssertionError(digest)
        bag[digest] -= 1


def _host_fact_hashes() -> list[str]:
    rows = _read_tsv(ROOT / "tests" / "pr1_host_fact_hashes.tsv")
    if rows[0] != ["sha256"]:
        raise AssertionError(rows[0])
    return [row[0] for row in rows[1:]]


def _host_fact_exceptions() -> set[tuple[str, int, str]]:
    rows = _read_tsv(ROOT / "tests" / "pr1_host_fact_exceptions.tsv")
    if rows[0] != ["file", "line", "sha256"]:
        raise AssertionError(rows[0])
    return {(row[0], int(row[1]), row[2]) for row in rows[1:]}


def _host_read_markdown() -> list[tuple[str, str]]:
    folder = ROOT / "docs" / "host-reads"
    found: list[tuple[str, str]] = []
    index = ROOT / "docs" / "host-reads.md"
    if index.is_file():
        found.append(("docs/host-reads.md", index.read_text(encoding="utf-8")))
    for path in sorted(folder.rglob("*.md")):
        if path.is_file():
            found.append((path.relative_to(ROOT).as_posix(), path.read_text(encoding="utf-8")))
    return found


def _host_fact_sentence(digest: str) -> str:
    for rel, text in _host_read_markdown():
        for sentence in _units(rel, text):
            if _sha(sentence) == digest:
                return sentence
    raise AssertionError(digest)


def _moved_host_fact_counts() -> Counter[str]:
    rel = HOST_FACT_DEST
    text = (ROOT / rel).read_text(encoding="utf-8")
    marker = "\n" + _MOVED_HOST_FACTS + "\n"
    moved = text[text.index(marker) + 1 :]
    counts: Counter[str] = Counter()
    armed = False
    for sentence in _units(rel, moved):
        if sentence == _MOVED_HOST_FACTS:
            armed = True
            continue
        if armed:
            counts[_sha(sentence)] += 1
    return counts


def _main_bags() -> dict[str, Counter[str]]:
    cached = getattr(_main_bags, "value", None)
    if cached is not None:
        return cached
    bags: dict[str, Counter[str]] = defaultdict(Counter)
    with tempfile.TemporaryDirectory() as tmp:
        archive = subprocess.check_output(["git", "archive", BASE], cwd=ROOT)
        subprocess.run(["tar", "-x", "-C", tmp], input=archive, check=True)
        tree = Path(tmp)
        skip = {".git", "dist", "__pycache__", ".venv"}
        for path in tree.rglob("*"):
            if not path.is_file() or any(part in skip for part in path.parts):
                continue
            if path.suffix.lower() not in {".md", ".txt", ".json", ".jsonl", ".py", ".yaml"}:
                continue
            rel = path.relative_to(tree).as_posix()
            for sentence in _units(rel, path.read_text(encoding="utf-8")):
                bags[_scope(rel)][_sha(sentence)] += 1
    _main_bags.value = bags
    return bags


def _removed_only_hashes() -> set[str]:
    """The 60 run-state hashes that were never deferred. Any later hit fails."""
    return _run_state_allowlist() - _deferred_hashes()


def _dated_host_fact_budget() -> Counter[str]:
    rows = _read_tsv(ROOT / "tests" / "pr1_dated_host_facts.tsv")
    if rows[0] != ["sha256", "count"]:
        raise AssertionError(rows[0])
    return Counter({row[0]: int(row[1]) for row in rows[1:]})


def _rolling_parts(text: str) -> tuple[str, str]:
    marker = "\n" + _MOVED_HOST_FACTS + "\n"
    if marker not in text:
        return text, ""
    split_at = text.index(marker)
    return text[:split_at], text[split_at:]


def _host_fact_outside() -> list[tuple[str, int, str]]:
    """HOST-FACT hits outside the pinned lines, including docs/host-reads.

    The moved section may hold the moved host facts. The dated rolling read
    may hold only the pinned counts. The 60 non-deferred run-state hashes
    fail on any hit, in that tree and in the rest of the scan.
    """
    hashes = set(_host_fact_hashes())
    forbidden = _run_state_allowlist()
    allowed = _host_fact_exceptions()
    budget = _dated_host_fact_budget()
    seen_dated: Counter[str] = Counter()
    skip = {".git", "dist", "__pycache__", ".venv"}
    hits: list[tuple[str, int, str]] = []

    def take(rel: str, lineno: int, sentence: str, *, dated: bool) -> None:
        digest = _sha(sentence)
        if digest in forbidden:
            hits.append((rel, lineno, digest))
            return
        if digest not in hashes:
            return
        if dated:
            seen_dated[digest] += 1
            if seen_dated[digest] > budget[digest]:
                hits.append((rel, lineno, digest))
            return
        if (rel, lineno, digest) not in allowed:
            hits.append((rel, lineno, digest))

    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in skip for part in path.parts):
            continue
        if path.suffix.lower() not in _SCAN_SUFFIXES:
            continue
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        if rel == "docs/host-reads/ROLLING.md" or rel.startswith("docs/host-reads/archive/"):
            dated, moved = _rolling_parts(text)
            for lineno, sentence in _located_units(rel, dated):
                take(rel, lineno, sentence, dated=True)
            for lineno, sentence in _located_units(rel, moved):
                digest = _sha(sentence)
                if digest in forbidden:
                    hits.append((rel, lineno, digest))
            continue
        for lineno, sentence in _located_units(rel, text):
            take(rel, lineno, sentence, dated=False)
    return hits


_SKILL_SCOPES = {"root", "chatgpt-skill", "claude-skill", "cursor-skill", "grok-skill"}
_SHIPPED_SKIP = {".git", "dist", "__pycache__", ".venv", "tests", "scripts"}
OWN_SCOPE_KEPT_SHA = "caf2bafa7bf641faef07d0f1f4c5a12f4ba8fb44f25c44f5b9d57efc733f6d90"


def _shipped_files() -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in _SHIPPED_SKIP for part in path.parts):
            continue
        if path.suffix.lower() not in {".md", ".txt", ".json", ".jsonl", ".py", ".yaml", ".yml"}:
            continue
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith("docs/host-reads/"):
            continue
        found.append((rel, path.read_text(encoding="utf-8")))
    return found


def _outside_verbatim(text: str) -> str:
    marker = _VERBATIM_COPIES
    if marker in text:
        return text[: text.index(marker)]
    return text


def _own_scope_kept_counts(files: list[tuple[str, str]] | None = None) -> dict[str, Counter[str]]:
    restored = _hash_set(ROOT / "tests" / "pr1_restored_copies.tsv", 1)
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for rel, text in _shipped_files() if files is None else files:
        if _scope(rel) != rel:
            continue
        for sentence in _units(rel, _outside_verbatim(text)):
            digest = _sha(sentence)
            if digest in restored:
                counts[rel][digest] += 1
    return counts


def _own_scope_kept_pin() -> dict[str, Counter[str]]:
    rows = _read_tsv(ROOT / "tests" / "pr1_own_scope_kept.tsv")
    if rows[0] != ["file", "sha256", "count"]:
        raise AssertionError(rows[0])
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for rel, digest, count in rows[1:]:
        counts[rel][digest] = int(count)
    return counts


def _own_scope_kept_violations(files: list[tuple[str, str]] | None = None) -> list[tuple[str, str, int, int]]:
    """Kept-copy counts outside the verbatim block, for files that are their own scope."""
    live = _own_scope_kept_counts(files)
    pin = _own_scope_kept_pin()
    violations: list[tuple[str, str, int, int]] = []
    for rel in sorted(set(live) | set(pin)):
        for digest in sorted(set(live[rel]) | set(pin[rel])):
            have = live[rel][digest]
            need = pin[rel][digest]
            if have != need:
                violations.append((rel, digest, need, have))
    return violations


def _skill_scope_kept_gaps(files: list[tuple[str, str]] | None = None) -> list[tuple[str, str, int, int]]:
    """Scope totals for restored copies, including list items outside the verbatim block."""
    rows = _read_tsv(ROOT / "tests" / "pr1_restored_copies.tsv")[1:]
    restored = {row[1] for row in rows}
    bags: dict[str, Counter[str]] = defaultdict(Counter)
    for rel, text in _shipped_files() if files is None else files:
        scope = _scope(rel)
        if scope not in _SKILL_SCOPES:
            continue
        for sentence in _units(rel, text):
            digest = _sha(sentence)
            if digest in restored:
                bags[scope][digest] += 1
    gaps: list[tuple[str, str, int, int]] = []
    for scope, digest, _main, _before, head, _dest in rows:
        have = bags[scope][digest]
        need = int(head)
        if have != need:
            gaps.append((scope, digest, need, have))
    return gaps


class ApplyGatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.map_rows = _read_tsv(ROOT / "tests" / "pr1_rename_map.tsv")[1:]
        cls.rename = {(row[0], row[3]): row[4] for row in cls.map_rows}
        cls.must = [
            (row[0], row[1], int(row[2]))
            for row in _read_tsv(ROOT / "tests" / "pr1_must_survive.tsv")[1:]
        ]
        cls.baseline = set((ROOT / "tests" / "pr1_name_baseline.txt").read_text(encoding="utf-8").split())
        cls.host_facts = _read_tsv(ROOT / "tests" / "pr1_host_facts.tsv")[1:]
        cls.bags: dict[str, Counter[str]] = defaultdict(Counter)
        skip = {".git", "dist", "__pycache__", ".venv"}
        for path in ROOT.rglob("*"):
            if not path.is_file() or any(part in skip for part in path.parts):
                continue
            if path.suffix.lower() not in {".md", ".txt", ".json", ".jsonl", ".py", ".yaml"}:
                continue
            rel = path.relative_to(ROOT).as_posix()
            text = path.read_text(encoding="utf-8")
            for sentence in _units(rel, text):
                cls.bags[_scope(rel)][_sha(sentence)] += 1

    def test_must_survive_per_scope(self) -> None:
        _require_counts(_gaps(self.bags, self.must, self.rename))

    def test_never_bundle_keeps_main_hash_through_the_map(self) -> None:
        self.assertEqual(self.rename[("root", NEVER_BUNDLE)], NEVER_BUNDLE_REPL)
        self.assertNotIn(NEVER_BUNDLE, self.bags["root"])
        self.assertIn(NEVER_BUNDLE_REPL, self.bags["root"])

    def test_drop_without_replacement_fails(self) -> None:
        bags = {key: Counter(value) for key, value in self.bags.items()}
        bags["root"][NEVER_BUNDLE_REPL] -= 1
        need = next(count for scope, digest, count in self.must if scope == "root" and digest == NEVER_BUNDLE)
        gaps = _gaps(bags, self.must, self.rename)
        self.assertIn(("root", NEVER_BUNDLE, need, bags["root"][NEVER_BUNDLE_REPL]), gaps)

    def test_drop_one_sentence_from_one_pack_fails_only_that_scope(self) -> None:
        chosen = None
        for scope, digest, count in self.must:
            if (
                scope == "chatgpt-skill"
                and digest in self.bags["chatgpt-skill"]
                and digest in self.bags["root"]
                and self.bags["chatgpt-skill"][digest] >= count
            ):
                chosen = digest
                break
        self.assertIsNotNone(chosen)
        bags = {key: Counter(value) for key, value in self.bags.items()}
        del bags["chatgpt-skill"][chosen]
        gaps = _gaps(bags, self.must, self.rename)
        self.assertTrue(any(gap[0] == "chatgpt-skill" and gap[1] == chosen and gap[3] == 0 for gap in gaps))
        self.assertFalse(any(gap[0] == "root" and gap[1] == chosen for gap in gaps))

    def test_dropping_one_copy_of_a_duplicated_sentence_fails(self) -> None:
        chosen = None
        for scope, digest, count in self.must:
            replacement = self.rename.get((scope, digest), digest)
            have = self.bags[scope][replacement]
            if count >= 2 and have == count:
                chosen = (scope, digest, replacement, count)
                break
        self.assertIsNotNone(chosen)
        scope, digest, replacement, count = chosen
        bags = {key: Counter(value) for key, value in self.bags.items()}
        bags[scope][replacement] = count - 1
        gaps = [gap for gap in _gaps(bags, self.must, self.rename) if gap[0] == scope and gap[1] == digest]
        self.assertEqual(gaps, [(scope, digest, count, count - 1)])
        with self.assertRaises(AssertionError) as caught:
            _require_counts(gaps)
        message = str(caught.exception)
        self.assertIn(digest, message)
        self.assertIn(f"main={count}", message)
        self.assertIn(f"head={count - 1}", message)

    def test_name_only_and_rag_backticks_drop_as_one_swap(self) -> None:
        by_file: dict[str, str] = {}
        rag_rows = 0
        for scope, rel, line, original, replacement in self.map_rows:
            if rel not in by_file:
                by_file[rel] = _git_text(rel)
            sentences = _units(rel, by_file[rel])
            source = next(sentence for sentence in sentences if _sha(sentence) == original)
            current = (ROOT / rel).read_text(encoding="utf-8")
            attached = next(
                (sentence for sentence in _units(rel, current) if _sha(sentence) == replacement),
                None,
            )
            if attached is not None and _table_cell_attachment(source, attached):
                self.assertGreaterEqual(self.bags[scope][replacement], 1)
                continue
            text = _project(source)
            self.assertTrue(_name_only(source, text), rel)
            self.assertEqual(_sha(text), replacement)
            self.assertIn(replacement, self.bags[scope])
            only = _ONLY_SPAN.findall(source)
            generic = source.count("`the private corpus/`") + source.count("`the private corpus`")
            self.assertEqual(text.count("`"), source.count("`") - 2 * len(only) - 2 * generic)
            if rel.endswith("public-corpus-rag.md") and line == "13":
                rag_rows += 1
                kept = text.replace("the private EU corpus", "`the private EU corpus`")
                self.assertNotEqual(kept, text)
                self.assertFalse(_name_only(source, kept))
                self.assertNotIn("`the private EU corpus`", text)
                self.assertNotIn("`the private corpus`", text)
                self.assertIn("the private corpus", text)
        self.assertEqual(rag_rows, 5)

    def test_bot_template_hashes_the_unescaped_json_string(self) -> None:
        data = json.loads((ROOT / "grok-bot-share" / "bot-template.json").read_text(encoding="utf-8"))
        self.assertIn("the private US corpus", data["never"])
        self.assertIn("the private EU corpus", data["never"])
        self.assertNotEqual(data["never"].index("the private US corpus"), data["never"].index("the private EU corpus"))
        rows = [row for row in self.map_rows if row[1] == "grok-bot-share/bot-template.json"]
        self.assertEqual(len(rows), 2)
        raw_lines = (ROOT / "grok-bot-share" / "bot-template.json").read_text(encoding="utf-8").splitlines()
        for row in rows:
            replacement = row[4]
            tokens = [line.strip() for line in raw_lines if _sha(line.strip()) == replacement]
            self.assertEqual(len(tokens), 1)
            token = tokens[0]
            self.assertIn(token, ('"the private US corpus",', '"the private EU corpus",'))
            escaped = token.replace('"', '\\"')
            self.assertNotEqual(_sha(escaped), replacement)
            self.assertEqual(_sha(token), replacement)

    def test_committed_proof_files_hold_no_sentence_text(self) -> None:
        rename_path = ROOT / "tests" / "pr1_rename_map.tsv"
        raw = rename_path.read_text(encoding="utf-8")
        self.assertNotIn("replacement_text", raw)
        self.assertIsNone(_PRIVATE.search(raw))
        self.assertNotIn("the private", raw)
        header, *rows = _read_tsv(rename_path)
        self.assertEqual(
            header,
            ["scope", "file", "line", "original_sha256", "replacement_sha256"],
        )
        self.assertEqual(len(rows), 32)
        hygiene_lines = {row[3]: row[2] for row in rows if row[1] == "scripts/check-hygiene.py"}
        self.assertEqual(
            hygiene_lines,
            {
                "259a7a29135e05492ba8f5da4053fbed1910bce379b4c20cecf24f4d9463804c": "630",
                "73cb77b6d9d87314d98534c5d8e43c0de2fc3fbd8beeb7589690392483a10f94": "720",
            },
        )
        for row in rows:
            self.assertEqual(len(row), 5)
            self.assertRegex(row[2], r"^[0-9]+$")
            self.assertRegex(row[3], r"^[0-9a-f]{64}$")
            self.assertRegex(row[4], r"^[0-9a-f]{64}$")
        must_header, *must_rows = _read_tsv(ROOT / "tests" / "pr1_must_survive.tsv")
        self.assertEqual(must_header, ["scope", "sha256", "count"])
        for row in must_rows:
            self.assertEqual(len(row), 3)
            self.assertNotRegex(row[0], r"\s")
            self.assertRegex(row[1], r"^[0-9a-f]{64}$")
            self.assertRegex(row[2], r"^[1-9][0-9]*$")
        host_path = ROOT / "tests" / "pr1_host_facts.tsv"
        host_raw = host_path.read_text(encoding="utf-8")
        self.assertIsNone(_PRIVATE.search(host_raw))
        host_header, *host_rows = _read_tsv(host_path)
        self.assertEqual(host_header, ["sha256", "destination"])
        self.assertEqual(len(host_rows), HOST_FACT_ROWS)
        self.assertEqual(
            _sha("\n".join(sorted(row[0] for row in host_rows))),
            HOST_FACT_SORTED_SHA,
        )
        for row in host_rows:
            self.assertEqual(len(row), 2)
            self.assertRegex(row[0], r"^[0-9a-f]{64}$")
            self.assertEqual(row[1], HOST_FACT_DEST)
        removed_header, *removed_rows = _read_tsv(ROOT / "tests" / "pr1_removed_lines.tsv")
        self.assertEqual(removed_header, ["file", "line", "sha256", "tag"])
        for row in removed_rows:
            self.assertEqual(len(row), 4)
            self.assertNotRegex(row[0], r"\s")
            self.assertRegex(row[1], r"^[0-9]+$")
            self.assertRegex(row[2], r"^[0-9a-f]{64}$")
            self.assertIn(row[3], {"RUN-STATE", "PRIVACY"})
        self.assertEqual(len(removed_rows), 284)
        self.assertEqual(sum(row[3] == "RUN-STATE" for row in removed_rows), 282)
        self.assertEqual(sum(row[3] == "PRIVACY" for row in removed_rows), 2)
        deferred_path = ROOT / "tests" / "pr3_deferred_removed_lines.tsv"
        deferred_raw = deferred_path.read_text(encoding="utf-8")
        self.assertTrue(
            deferred_raw.startswith("# Deleted in PR3 (CyberSec C14). These rows must stay absent.\n")
        )
        self.assertIsNone(_PRIVATE.search(deferred_raw))
        deferred_header, *deferred_rows = _read_tsv(deferred_path)
        self.assertEqual(deferred_header, ["file", "line", "sha256", "tag"])
        self.assertEqual(len(deferred_rows), 29)
        for row in deferred_rows:
            self.assertEqual(len(row), 4)
            self.assertEqual(row[0], "docs/host-reads/ROLLING.md")
            self.assertRegex(row[1], r"^[0-9]+$")
            self.assertRegex(row[2], r"^[0-9a-f]{64}$")
            self.assertEqual(row[3], "RUN-STATE")

    def test_run_state_allowlist_stays_out_of_shipped_files(self) -> None:
        allow = _run_state_allowlist()
        hashes = sorted(allow)
        self.assertEqual(len(hashes), RUN_STATE_UNIQUE)
        self.assertEqual(_sha("\n".join(hashes)), RUN_STATE_SORTED_SHA)
        self.assertEqual(_allowlist_hits(_shipped_texts(), allow), [])
        old_hits = _allowlist_hits(_friedberg_at(BASE), allow)
        found = {digest for _rel, digest in old_hits}
        self.assertTrue(set(_B3_RUN_STATE) <= found)
        # Main still has the three friedberg sentences (5 copies each) plus one
        # other allowlisted sentence, twice in each of the five copies.
        self.assertEqual(sum(digest in set(_B3_RUN_STATE) for _rel, digest in old_hits), 15)
        self.assertEqual(len(old_hits), 25)

    def test_removed_rows_are_gone_and_deferred_rows_are_gone(self) -> None:
        removed = _read_tsv(ROOT / "tests" / "pr1_removed_lines.tsv")[1:]
        deferred = _read_tsv(ROOT / "tests" / "pr3_deferred_removed_lines.tsv")[1:]
        self.assertEqual(len(removed), 284)
        self.assertEqual(len(deferred), 29)
        by_file: dict[str, set[str]] = {}
        for rel, _line, digest, _tag in removed:
            if rel not in by_file:
                by_file[rel] = {_sha(sentence) for sentence in _units(rel, (ROOT / rel).read_text(encoding="utf-8"))}
            self.assertNotIn(digest, by_file[rel], rel)
        host_reads = {
            _sha(sentence)
            for rel, text in _host_read_markdown()
            for sentence in _units(rel, text)
        }
        for rel, _line, digest, _tag in deferred:
            self.assertEqual(rel, "docs/host-reads/ROLLING.md")
            self.assertNotIn(digest, host_reads)
            self.assertNotIn(digest, by_file.get(rel, set()))

    def test_no_growth_matches_baseline_and_plants_fail(self) -> None:
        _name_gate(_tree_hit_rows(), self.baseline)
        self.assertEqual(self.baseline, set())
        slug = "eu" + _TAIL
        for rel in PLANT_SCOPES:
            planted = _hits(rel, slug + "\n")
            self.assertTrue(planted)
            self.assertTrue(set(planted) - self.baseline)

    def test_second_private_name_on_a_baseline_line_fails(self) -> None:
        rows = _tree_hit_rows()
        rel = "README.md"
        text = (ROOT / rel).read_text(encoding="utf-8")
        mutated = _hit_rows(rel, text + "\n" + ("us" + _TAIL) + "\n")
        self.assertTrue(mutated)
        replaced = [row for row in rows if not row[0].startswith(rel + ":")]
        replaced.extend(mutated)
        with self.assertRaises(AssertionError):
            _name_gate(replaced, self.baseline)

    def test_planted_zip_member_is_a_hard_failure(self) -> None:
        slug = "us" + _TAIL
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "planted.zip"
            with zipfile.ZipFile(archive, "w") as handle:
                handle.writestr("grok-bot-share/skills.md", "See " + slug + " here.\n")
            result = zipscan.scan_zip(archive)
        self.assertTrue(any(item.startswith("corpus-ref:") for item in result.failures))

    def test_cli_checker_passes_when_the_tree_is_clean(self) -> None:
        source = (ROOT / "scripts" / "check-hygiene.py").read_text(encoding="utf-8")
        self.assertIsNone(zipscan.CORPUS_RE.search(source))
        self.assertIn("the private US corpus", source)
        self.assertIn("the private EU corpus", source)
        completed = subprocess.run(
            [sys.executable, str(SCRIPTS / "check-hygiene.py"), "--strict-changelog"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertNotIn("WARNING corpus legacy", completed.stdout)
        self.assertNotIn("corpus-ref in ", completed.stdout)
        self.assertIn("hygiene check OK:", completed.stdout)

    def test_decline_categories_stay_inline(self) -> None:
        for rel in (
            "SKILL.md",
            "chatgpt-skill/SKILL.md",
            "claude-skill/SKILL.md",
            "cursor-skill/SKILL.md",
            "grok-skill/SKILL.md",
        ):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for sentence in DECLINES:
                self.assertIn(sentence, text, rel)
        self.assertEqual(len(DECLINES), 17)

    def test_skill_copies_stay_under_the_cap(self) -> None:
        for rel in (
            "SKILL.md",
            "chatgpt-skill/SKILL.md",
            "claude-skill/SKILL.md",
            "cursor-skill/SKILL.md",
            "grok-skill/SKILL.md",
        ):
            size = (ROOT / rel).stat().st_size
            self.assertLessEqual(size, 81920, rel)
            self.assertLess(size, 86016, rel)

    def test_markup_and_verbatim_files(self) -> None:
        friedberg = (ROOT / "references" / "friedberg-satya-hygiene.md").read_text(encoding="utf-8").splitlines()
        base_friedberg = _git_text("references/friedberg-satya-hygiene.md").splitlines()
        self.assertEqual(
            friedberg[167],
            "- 11 automation chats are metadata + conversationId only. Do not dump chat bodies into this public repo. `chatroom_send` unavailable → NOTIFY_BLOCKED.",
        )
        self.assertNotEqual(friedberg[167], "-")
        self.assertEqual(
            sentence_split.split_sentences(friedberg[167]),
            [
                "- 11 automation chats are metadata + conversationId only.",
                "Do not dump chat bodies into this public repo.",
                "`chatroom_send` unavailable → NOTIFY_BLOCKED.",
            ],
        )
        self.assertTrue(base_friedberg[167].startswith("- **"))
        current = (ROOT / "chatgpt-skill" / "agents" / "openai.yaml").read_text(encoding="utf-8").splitlines()
        base_yaml = _git_text("chatgpt-skill/agents/openai.yaml").splitlines()
        self.assertTrue(current[4].startswith('  default_prompt: "'))
        self.assertTrue(current[4].endswith('"'))
        self.assertTrue(base_yaml[4].startswith('  default_prompt: "'))
        self.assertTrue(base_yaml[4].endswith('"'))
        matrix = (ROOT / "references" / "classification-matrix.md").read_text(encoding="utf-8").splitlines()
        base_matrix = _git_text("references/classification-matrix.md").splitlines()
        self.assertIsNone(zipscan.CORPUS_RE.search("\n".join(matrix)))
        self.assertIn("example-eu-fixture", matrix[199])
        self.assertNotEqual(matrix[199], base_matrix[199])
        for rel in (
            "references/evals.md",
            "chatgpt-skill/references/evals.md",
            "claude-skill/references/evals.md",
            "cursor-skill/references/evals.md",
            "grok-skill/references/evals.md",
            "references/classification-matrix.md",
            "chatgpt-skill/references/classification-matrix.md",
            "claude-skill/references/classification-matrix.md",
            "cursor-skill/references/classification-matrix.md",
            "grok-skill/references/classification-matrix.md",
        ):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIsNone(zipscan.CORPUS_RE.search(text), rel)
            self.assertIn("example-eu-fixture", text, rel)
        names = subprocess.check_output(
            ["git", "diff", "--name-only", BASE, "--", "tests"],
            cwd=ROOT,
            text=True,
        ).split()
        self.assertTrue(set(names) <= ALLOWED_TEST_DIFFS)

    def test_pin_exception_is_the_only_fixture_drop(self) -> None:
        pin, reason = (ROOT / "tests" / "pr1_pin_exception.txt").read_text(encoding="utf-8").split("\t", 1)
        self.assertIn("OK_LINE", reason)
        self.assertNotIn(pin, {digest for _scope, digest, _count in self.must})

    def test_rolling_dated_sections_stay_main_and_are_not_repeated(self) -> None:
        rolling = (ROOT / "docs" / "host-reads" / "ROLLING.md").read_text(encoding="utf-8")
        november = (ROOT / "docs" / "host-reads" / "archive" / "2026-11.md").read_text(encoding="utf-8")
        december = (ROOT / "docs" / "host-reads" / "archive" / "2026-12.md").read_text(encoding="utf-8")
        base = subprocess.check_output(
            ["git", "show", f"{BASE}:docs/host-reads/ROLLING.md"],
            cwd=ROOT,
        ).decode("utf-8")
        stripped = _drop_hashed_sentences(
            "docs/host-reads/ROLLING.md",
            base,
            _deferred_hashes(),
        )
        self.assertNotEqual(stripped, base)
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "check_hygiene_pr1",
            ROOT / "scripts" / "check-hygiene.py",
        )
        if spec is None or spec.loader is None:
            raise AssertionError("cannot load check-hygiene.py")
        hygiene_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hygiene_mod)
        combined_units = set()
        for rel, text in _host_read_markdown():
            combined_units.update(_units(rel, text))
        refill_plural = re.compile(r"\brefills?\b", re.I)
        for sentence in _units("docs/host-reads/ROLLING.md", stripped):
            if any(pattern.search(sentence) for pattern in hygiene_mod.HOST_READ_OPS_PATTERNS):
                continue
            if refill_plural.search(sentence):
                continue
            self.assertIn(sentence, combined_units, sentence)
        self.assertTrue(rolling.startswith("# Content-only host reads"))
        combined = november + "\n" + december + "\n" + rolling
        for day in (19, 20, 21, 22, 24, 25, 26, 27, 28, 29, 30):
            heading = f"## 2026-11-{day:02d} "
            self.assertEqual(november.count(heading), 1)
            self.assertEqual(combined.count(heading), 1)
        for day in range(1, 9):
            heading = f"## 2026-12-{day:02d} "
            self.assertEqual(december.count(heading), 1)
            self.assertEqual(combined.count(heading), 1)
        for day in (9, 16, 17):
            heading = f"## 2026-12-{day:02d} "
            self.assertEqual(rolling.count(heading), 1)
            self.assertEqual(combined.count(heading), 1)
        self.assertIn(_MOVED_HOST_FACTS, november)
        self.assertNotIn(_MOVED_HOST_FACTS, rolling)
        self.assertLessEqual((ROOT / "docs" / "host-reads" / "ROLLING.md").stat().st_size, 40960)

    def test_moved_host_facts_stay_and_a_missing_one_fails(self) -> None:
        self.assertEqual(len(self.host_facts), HOST_FACT_ROWS)
        for _digest, dest in self.host_facts:
            self.assertEqual(dest, HOST_FACT_DEST)
        text = (ROOT / HOST_FACT_DEST).read_text(encoding="utf-8")
        have = Counter(_sha(sentence) for sentence in _units(HOST_FACT_DEST, text))
        _require_host_facts(have, self.host_facts)
        digest = self.host_facts[0][0]
        short = Counter(have)
        short[digest] -= 1
        with self.assertRaises(AssertionError) as caught:
            _require_host_facts(short, self.host_facts)
        self.assertIn(digest, str(caught.exception))
        freshness = (ROOT / "tests" / "test_freshness.py").read_text(encoding="utf-8")
        self.assertIn("body 323 lines; 26 references; 281 evals", freshness)
        self.assertNotIn("body 499 lines", freshness)

    def test_host_reads_keep_only_deferred_allowlist_lines(self) -> None:
        allow = _run_state_allowlist()
        deferred = _deferred_hashes()
        removed_only = allow - deferred
        self.assertEqual(len(deferred), 22)
        self.assertEqual(len(removed_only), 60)
        self.assertEqual(len(allow), RUN_STATE_UNIQUE)
        self.assertEqual(_host_read_violations(), [])
        host_reads = {
            _sha(sentence)
            for rel, text in _host_read_markdown()
            for sentence in _units(rel, text)
        }
        self.assertTrue(deferred.isdisjoint(host_reads))

    def test_planted_removed_sentence_under_host_reads_fails(self) -> None:
        removed_only = _run_state_allowlist() - _deferred_hashes()
        digest = _B3_RUN_STATE[0]
        self.assertIn(digest, removed_only)
        source = _git_text("references/friedberg-satya-hygiene.md")
        sentence = next(item for item in _units("references/friedberg-satya-hygiene.md", source) if _sha(item) == digest)
        path = ROOT / "docs" / "host-reads" / "_c15_plant.md"
        path.write_text(sentence + "\n", encoding="utf-8")
        try:
            violations = _host_read_violations()
            self.assertTrue(any(item[2] == digest for item in violations), digest)
            outside = _host_fact_outside()
            self.assertTrue(any(item[2] == digest for item in outside), digest)
        finally:
            path.unlink()

    def test_host_facts_live_only_in_rolling(self) -> None:
        catalog = _host_fact_hashes()
        self.assertEqual(len(catalog), HOST_FACT_HASH_ROWS)
        self.assertEqual(_sha("\n".join(catalog)), HOST_FACT_HASH_SORTED_SHA)
        self.assertEqual(catalog, sorted(catalog))
        moved = {row[0] for row in self.host_facts}
        self.assertTrue(moved <= set(catalog))
        self.assertTrue({digest for _scope, digest, _count in self.must}.isdisjoint(catalog))
        restored = {row[1] for row in _read_tsv(ROOT / "tests" / "pr1_restored_copies.tsv")[1:]}
        self.assertTrue(restored.isdisjoint(catalog))
        counts = _moved_host_fact_counts()
        for digest, dest in self.host_facts:
            self.assertEqual(dest, HOST_FACT_DEST)
            self.assertEqual(counts[digest], 1, digest)
        exceptions = _host_fact_exceptions()
        self.assertTrue({digest for _rel, _line, digest in exceptions} <= set(catalog))
        for rel, lineno, digest in exceptions:
            text = (ROOT / rel).read_text(encoding="utf-8")
            located = [
                sentence
                for line, sentence in _located_units(rel, text)
                if line == lineno and _sha(sentence) == digest
            ]
            self.assertEqual(len(located), 1, digest)
        removed_only = _removed_only_hashes()
        self.assertEqual(len(removed_only), 60)
        self.assertTrue(removed_only.isdisjoint(set(catalog)))
        budget = _dated_host_fact_budget()
        self.assertEqual(len(budget), DATED_HOST_FACT_ROWS)
        serialized = "\n".join(f"{digest}\t{budget[digest]}" for digest in sorted(budget))
        self.assertEqual(_sha(serialized), DATED_HOST_FACT_SORTED_SHA)
        self.assertTrue(set(budget).isdisjoint(moved))
        self.assertTrue(set(budget) <= set(catalog))
        self.assertEqual(_host_fact_outside(), [])

    def test_planted_host_fact_in_a_pack_reference_fails(self) -> None:
        digest = self.host_facts[0][0]
        sentence = _host_fact_sentence(digest)
        path = ROOT / "chatgpt-skill" / "references" / "_b5_plant.md"
        path.write_text(sentence + "\n", encoding="utf-8")
        try:
            violations = _host_fact_outside()
            self.assertTrue(
                any(item[0] == path.relative_to(ROOT).as_posix() and item[2] == digest for item in violations),
                digest,
            )
        finally:
            path.unlink()

    def test_planted_host_fact_line_in_rolling_fails(self) -> None:
        digest = self.host_facts[0][0]
        path = ROOT / "docs" / "host-reads" / "ROLLING.md"
        original = path.read_text(encoding="utf-8")
        sentence = _host_fact_sentence(digest)
        path.write_text(original + sentence + "\n", encoding="utf-8")
        try:
            violations = _host_fact_outside()
            self.assertTrue(
                any(item[0] == "docs/host-reads/ROLLING.md" and item[2] == digest for item in violations),
                digest,
            )
        finally:
            path.write_text(original, encoding="utf-8")

    def test_planted_host_fact_bullet_mid_hitl_fails(self) -> None:
        digest = self.host_facts[0][0]
        sentence = _host_fact_sentence(digest)
        path = ROOT / "HITL-LUNCH.md"
        original = path.read_text(encoding="utf-8")
        lines = original.splitlines(keepends=True)
        lines.insert(len(lines) // 2, f"- {sentence}\n")
        path.write_text("".join(lines), encoding="utf-8")
        try:
            violations = _host_fact_outside()
            self.assertTrue(
                any(item[0] == "HITL-LUNCH.md" and item[2] == digest for item in violations),
                digest,
            )
        finally:
            path.write_text(original, encoding="utf-8")

    def test_kept_copies_match_scope_and_own_scope_pins(self) -> None:
        self.assertEqual(_skill_scope_kept_gaps(), [])
        self.assertEqual(_own_scope_kept_violations(), [])
        pin = _own_scope_kept_pin()
        body = [
            f"{rel}\t{digest}\t{pin[rel][digest]}"
            for rel in sorted(pin)
            for digest in sorted(pin[rel])
        ]
        self.assertEqual(_sha("\n".join(body)), OWN_SCOPE_KEPT_SHA)
        self.assertIn("EXEC-SUMMARY.md", pin)
        self.assertIn("LAUNCH.md", pin)

    def test_kept_copy_plants_outside_the_block_fail(self) -> None:
        rows = _read_tsv(ROOT / "tests" / "pr1_restored_copies.tsv")[1:]
        digest = next(row[1] for row in rows if row[0] == "root")
        source = (ROOT / "references" / "output-language-hygiene.md").read_text(encoding="utf-8")
        sentence = next(
            item
            for item in _units("references/output-language-hygiene.md", source)
            if _sha(item) == digest
        )
        styles = {
            "plain": sentence + "\n",
            "dash": "- " + sentence + "\n",
            "star": "* " + sentence + "\n",
            "number": "1. " + sentence + "\n",
        }
        targets = (
            ("EXEC-SUMMARY.md", "own"),
            ("LAUNCH.md", "own"),
            ("SKILL.md", "skill"),
        )
        files = _shipped_files()
        for rel, kind in targets:
            for style, block in styles.items():
                planted = [(path, text + block) if path == rel else (path, text) for path, text in files]
                if kind == "own":
                    violations = _own_scope_kept_violations(planted)
                    self.assertTrue(
                        any(item[0] == rel and item[1] == digest and item[3] == item[2] + 1 for item in violations),
                        (rel, style, digest),
                    )
                else:
                    gaps = _skill_scope_kept_gaps(planted)
                    self.assertTrue(
                        any(item[0] == "root" and item[1] == digest and item[3] == item[2] + 1 for item in gaps),
                        (rel, style, digest),
                    )
        self.assertEqual(_own_scope_kept_violations(files), [])
        self.assertEqual(_skill_scope_kept_gaps(files), [])

    def test_planted_host_fact_star_and_number_bullets_fail(self) -> None:
        digest = self.host_facts[0][0]
        sentence = _host_fact_sentence(digest)
        path = ROOT / "HITL-LUNCH.md"
        original = path.read_text(encoding="utf-8")
        for prefix in ("* ", "1. "):
            lines = original.splitlines(keepends=True)
            lines.insert(len(lines) // 2, f"{prefix}{sentence}\n")
            path.write_text("".join(lines), encoding="utf-8")
            try:
                violations = _host_fact_outside()
                self.assertTrue(
                    any(item[0] == "HITL-LUNCH.md" and item[2] == digest for item in violations),
                    (prefix, digest),
                )
            finally:
                path.write_text(original, encoding="utf-8")

    def test_restored_copy_record_matches_the_tree(self) -> None:
        path = ROOT / "tests" / "pr1_restored_copies.tsv"
        raw = path.read_text(encoding="utf-8")
        self.assertIsNone(_PRIVATE.search(raw))
        header, *rows = _read_tsv(path)
        self.assertEqual(
            header,
            ["scope", "sha256", "main_count", "before_count", "head_count", "restored_to"],
        )
        self.assertGreater(len(rows), 0)
        have_by_file: dict[str, set[str]] = {}
        for scope, digest, main_count, before_count, head_count, restored in rows:
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
            self.assertNotRegex(scope, r"\s")
            self.assertNotRegex(restored, r"\s")
            main_n, before_n, head_n = int(main_count), int(before_count), int(head_count)
            self.assertLess(before_n, main_n)
            self.assertGreaterEqual(head_n, main_n)
            self.assertEqual(self.bags[scope][digest], head_n, digest)
            if restored not in have_by_file:
                text = (ROOT / restored).read_text(encoding="utf-8")
                have_by_file[restored] = {_sha(sentence) for sentence in _units(restored, text)}
            self.assertIn(digest, have_by_file[restored], restored)

    def test_restored_copy_only_where_main_has_the_hash(self) -> None:
        main = _main_bags()
        paths = [
            ROOT / "references" / "output-language-hygiene.md",
            ROOT / "chatgpt-skill" / "references" / "output-language-hygiene.md",
            ROOT / "claude-skill" / "references" / "output-language-hygiene.md",
            ROOT / "cursor-skill" / "references" / "output-language-hygiene.md",
            ROOT / "grok-skill" / "references" / "output-language-hygiene.md",
        ]
        for path in paths:
            rel = path.relative_to(ROOT).as_posix()
            scope = _scope(rel)
            lines = path.read_text(encoding="utf-8").splitlines()
            start = lines.index(_VERBATIM_COPIES)
            body = "\n".join(lines[start:]) + "\n"
            for _lineno, sentence in _located_units(rel, body):
                if sentence == _VERBATIM_COPIES:
                    continue
                digest = _sha(sentence)
                self.assertGreater(main[scope][digest], 0, f"{digest} scope={scope}")


if __name__ == "__main__":
    unittest.main()
