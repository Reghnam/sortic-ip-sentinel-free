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
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sentence_split  # noqa: E402
import zipscan  # noqa: E402

BASE = "808c324bcf85fd5ed3caa3d564f2eac8fbe87774"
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
    "tests/pr1_name_baseline.txt",
    "tests/pr1_pin_exception.txt",
}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _scope(path: str) -> str:
    for pack in ("chatgpt-skill", "claude-skill", "cursor-skill", "grok-skill"):
        if path == pack or path.startswith(pack + "/"):
            return pack
    if path == "SKILL.md" or path.startswith("references/"):
        return "root"
    return path


def _project(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        if "eu" + _TAIL in match.group(0):
            return "the private EU corpus"
        return "the private US corpus"

    return _SPAN.sub(repl, text)


def _name_only(original: str, replacement: str) -> bool:
    return (
        replacement == _project(original)
        and replacement != original
        and _PRIVATE.search(replacement) is None
        and ("the private EU corpus" in replacement or "the private US corpus" in replacement)
        and "`the private EU corpus`" not in replacement
        and "`the private US corpus`" not in replacement
    )


def _units(rel: str, text: str) -> list[str]:
    lines = text.splitlines()
    in_front = text.startswith("---")
    fence = False
    seen_front = False
    found: list[str] = []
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
        elif rel == "docs/host-reads.md" and 5 <= lineno <= 13:
            sentences = [stripped]
        else:
            sentences = sentence_split.split_sentences(line)
        for sentence in sentences:
            sentence = sentence.strip()
            if rel.endswith("openai.yaml") and sentence.endswith('"'):
                sentence = sentence[:-1].rstrip()
            if sentence and any(ch.isalnum() for ch in sentence):
                found.append(sentence)
    return found


def _read_tsv(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\"))


def _git_text(rel: str) -> str:
    return subprocess.check_output(["git", "show", f"{BASE}:{rel}"], cwd=ROOT, text=True)


def _hits(rel: str, text: str) -> list[str]:
    found = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if zipscan.CORPUS_RE.search(line):
            found.append(f"{rel}:{lineno}")
    return found


def _tree_hits() -> set[str]:
    skip = {".git", "dist", "__pycache__", ".venv"}
    found: set[str] = set()
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in skip for part in path.parts):
            continue
        if path.suffix.lower() not in {".md", ".txt", ".json", ".jsonl", ".py", ".yaml", ".yml"}:
            continue
        rel = path.relative_to(ROOT).as_posix()
        found.update(_hits(rel, path.read_text(encoding="utf-8")))
    return found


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


def _missing(bags: dict[str, set[str]], must: list[tuple[str, str]], rename: dict[str, str]) -> list[tuple[str, str]]:
    missing = []
    for scope, digest in must:
        bag = bags.get(scope, set())
        if digest in bag:
            continue
        replacement = rename.get(digest)
        if replacement and replacement in bag:
            continue
        missing.append((scope, digest))
    return missing


def _run_state_allowlist() -> set[str]:
    rows = _read_tsv(ROOT / "tests" / "pr1_removed_lines.tsv")[1:]
    return {row[2] for row in rows if row[3] == "RUN-STATE"}


def _shipped_texts() -> list[tuple[str, str]]:
    skip = {".git", "dist", "__pycache__", ".venv", "tests"}
    found: list[tuple[str, str]] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in skip for part in path.parts):
            continue
        if path.suffix.lower() not in {".md", ".txt", ".json", ".jsonl", ".py", ".yaml", ".yml"}:
            continue
        rel = path.relative_to(ROOT).as_posix()
        if rel.endswith("evals.md"):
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


class ApplyGatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.map_rows = _read_tsv(ROOT / "tests" / "pr1_rename_map.tsv")[1:]
        cls.rename = {row[3]: row[4] for row in cls.map_rows}
        cls.must = [(row[0], row[1]) for row in _read_tsv(ROOT / "tests" / "pr1_must_survive.tsv")[1:]]
        cls.baseline = set((ROOT / "tests" / "pr1_name_baseline.txt").read_text(encoding="utf-8").split())
        cls.bags: dict[str, set[str]] = defaultdict(set)
        skip = {".git", "dist", "__pycache__", ".venv"}
        for path in ROOT.rglob("*"):
            if not path.is_file() or any(part in skip for part in path.parts):
                continue
            if path.suffix.lower() not in {".md", ".txt", ".json", ".jsonl", ".py", ".yaml"}:
                continue
            rel = path.relative_to(ROOT).as_posix()
            text = path.read_text(encoding="utf-8")
            for sentence in _units(rel, text):
                cls.bags[_scope(rel)].add(_sha(sentence))

    def test_must_survive_per_scope(self) -> None:
        missing = _missing(self.bags, self.must, self.rename)
        self.assertEqual(missing, [])

    def test_never_bundle_keeps_main_hash_through_the_map(self) -> None:
        self.assertEqual(self.rename[NEVER_BUNDLE], NEVER_BUNDLE_REPL)
        self.assertNotIn(NEVER_BUNDLE, self.bags["root"])
        self.assertIn(NEVER_BUNDLE_REPL, self.bags["root"])

    def test_drop_without_replacement_fails(self) -> None:
        bags = {key: set(value) for key, value in self.bags.items()}
        bags["root"].remove(NEVER_BUNDLE_REPL)
        missing = _missing(bags, self.must, self.rename)
        self.assertIn(("root", NEVER_BUNDLE), missing)

    def test_drop_one_sentence_from_one_pack_fails_only_that_scope(self) -> None:
        chosen = None
        for scope, digest in self.must:
            if scope == "chatgpt-skill" and digest in self.bags["chatgpt-skill"] and digest in self.bags["root"]:
                chosen = digest
                break
        self.assertIsNotNone(chosen)
        bags = {key: set(value) for key, value in self.bags.items()}
        bags["chatgpt-skill"].remove(chosen)
        missing = _missing(bags, self.must, self.rename)
        self.assertIn(("chatgpt-skill", chosen), missing)
        self.assertNotIn(("root", chosen), missing)

    def test_name_only_and_rag_backticks_drop_as_one_swap(self) -> None:
        by_file: dict[str, str] = {}
        rag_rows = 0
        for scope, rel, line, original, replacement in self.map_rows:
            if rel not in by_file:
                by_file[rel] = _git_text(rel)
            sentences = _units(rel, by_file[rel])
            source = next(sentence for sentence in sentences if _sha(sentence) == original)
            text = _project(source)
            self.assertTrue(_name_only(source, text), rel)
            self.assertEqual(_sha(text), replacement)
            self.assertIn(replacement, self.bags[scope])
            only = _ONLY_SPAN.findall(source)
            self.assertEqual(text.count("`"), source.count("`") - 2 * len(only))
            if rel.endswith("public-corpus-rag.md") and line == "13":
                rag_rows += 1
                kept = text.replace("the private EU corpus", "`the private EU corpus`")
                self.assertNotEqual(kept, text)
                self.assertFalse(_name_only(source, kept))
                self.assertNotIn("`the private EU corpus`", text)
                self.assertIn("`the private corpus`", text)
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
        self.assertEqual(len(rows), 28)
        for row in rows:
            self.assertEqual(len(row), 5)
            self.assertRegex(row[2], r"^[0-9]+$")
            self.assertRegex(row[3], r"^[0-9a-f]{64}$")
            self.assertRegex(row[4], r"^[0-9a-f]{64}$")
        must_header, *must_rows = _read_tsv(ROOT / "tests" / "pr1_must_survive.tsv")
        self.assertEqual(must_header, ["scope", "sha256"])
        for row in must_rows:
            self.assertEqual(len(row), 2)
            self.assertNotRegex(row[0], r"\s")
            self.assertRegex(row[1], r"^[0-9a-f]{64}$")
        removed_header, *removed_rows = _read_tsv(ROOT / "tests" / "pr1_removed_lines.tsv")
        self.assertEqual(removed_header, ["file", "line", "sha256", "tag"])
        for row in removed_rows:
            self.assertEqual(len(row), 4)
            self.assertNotRegex(row[0], r"\s")
            self.assertRegex(row[1], r"^[0-9]+$")
            self.assertRegex(row[2], r"^[0-9a-f]{64}$")
            self.assertIn(row[3], {"RUN-STATE", "PRIVACY"})
        self.assertEqual(len(removed_rows), 302)
        self.assertEqual(sum(row[3] == "RUN-STATE" for row in removed_rows), 300)
        self.assertEqual(sum(row[3] == "PRIVACY" for row in removed_rows), 2)

    def test_run_state_allowlist_stays_out_of_shipped_files(self) -> None:
        allow = _run_state_allowlist()
        self.assertEqual(_allowlist_hits(_shipped_texts(), allow), [])
        old_hits = _allowlist_hits(_friedberg_at("13088a179186bf48439e095d165ba28846dc60ce"), allow)
        found = {digest for _rel, digest in old_hits}
        self.assertTrue(set(_B3_RUN_STATE) <= found)
        self.assertEqual(len(old_hits), 15)

    def test_no_growth_matches_baseline_and_plants_fail(self) -> None:
        self.assertEqual(_tree_hits(), self.baseline)
        self.assertEqual(len(self.baseline), 15)
        for hit in self.baseline:
            self.assertRegex(hit, r"^\S+:\d+$")
            self.assertTrue(
                hit.endswith("classification-matrix.md:200")
                or hit.endswith("evals.md:3054")
                or hit.endswith("evals.md:3059")
            )
        slug = "eu" + _TAIL
        for rel in PLANT_SCOPES:
            planted = _hits(rel, slug + "\n")
            self.assertTrue(planted)
            self.assertTrue(set(planted) - self.baseline)

    def test_planted_zip_member_is_a_hard_failure(self) -> None:
        slug = "us" + _TAIL
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "planted.zip"
            with zipfile.ZipFile(archive, "w") as handle:
                handle.writestr("grok-bot-share/skills.md", "See " + slug + " here.\n")
            result = zipscan.scan_zip(archive)
        self.assertTrue(any(item.startswith("corpus-ref:") for item in result.failures))

    def test_cli_checker_stays_a_warning(self) -> None:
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
        self.assertIn("WARNING corpus legacy", completed.stdout)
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
        self.assertEqual(friedberg[167], "-")
        self.assertEqual(
            sentence_split.split_sentences(friedberg[168]),
            [
                "11 automation chats are metadata + conversationId only.",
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
        self.assertEqual(matrix[199], base_matrix[199])
        for rel in (
            "references/evals.md",
            "chatgpt-skill/references/evals.md",
            "claude-skill/references/evals.md",
            "cursor-skill/references/evals.md",
            "grok-skill/references/evals.md",
        ):
            diff = subprocess.run(
                ["git", "diff", "--exit-code", BASE, "--", rel],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(diff.returncode, 0, rel)
        names = subprocess.check_output(
            ["git", "diff", "--name-only", BASE, "--", "tests"],
            cwd=ROOT,
            text=True,
        ).split()
        self.assertTrue(set(names) <= ALLOWED_TEST_DIFFS)

    def test_pin_exception_is_the_only_fixture_drop(self) -> None:
        pin, reason = (ROOT / "tests" / "pr1_pin_exception.txt").read_text(encoding="utf-8").split("\t", 1)
        self.assertIn("OK_LINE", reason)
        self.assertNotIn(pin, {digest for _scope, digest in self.must})
        freshness = (ROOT / "tests" / "test_freshness.py").read_text(encoding="utf-8")
        self.assertIn("body 323 lines; 26 references; 281 evals", freshness)
        self.assertNotIn("body 499 lines", freshness)


if __name__ == "__main__":
    unittest.main()
