"""Tree-level corpus rule. New pointer files are not on the legacy list."""

from __future__ import annotations

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import claim_rules  # noqa: E402
import sentence_split  # noqa: E402
import zipscan  # noqa: E402


def _needle(prefix: str) -> str:
    return prefix + "-ip-law-" + "ground-truth"


class CorpusRuleTests(unittest.TestCase):
    def test_clean_tree_passes(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "notes.md").write_text("hello\n", encoding="utf-8")
            errors, warnings = claim_rules.scan_corpus(root, zipscan.CORPUS_RE)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_legacy_file_is_an_error(self) -> None:
        self.assertIn("SKILL.md", claim_rules.LEGACY_CORPUS_FILES)
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "SKILL.md").write_text("see " + _needle("us") + "\n", encoding="utf-8")
            errors, warnings = claim_rules.scan_corpus(root, zipscan.CORPUS_RE)
        self.assertEqual(warnings, [])
        self.assertTrue(any(error.startswith("corpus-ref in SKILL.md:1") for error in errors))

    def test_new_file_fails(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            folder = root / "references"
            folder.mkdir()
            (folder / "sme-fund-window.json").write_text(_needle("eu") + "\n", encoding="utf-8")
            errors, warnings = claim_rules.scan_corpus(root, zipscan.CORPUS_RE)
        self.assertEqual(warnings, [])
        self.assertTrue(
            any(error.startswith("corpus-ref in references/sme-fund-window.json:1") for error in errors)
        )

    def test_new_pointer_files_are_not_listed(self) -> None:
        for name in (
            "references/sme-fund-window.json",
            "references/sme-fund-pointer-and-intake.md",
            "scripts/claim_rules.py",
            "scripts/check-hygiene.py",
            ".github/workflows/sme-fund-freshness.yml",
        ):
            self.assertNotIn(name, claim_rules.LEGACY_CORPUS_FILES)
        for pack in ("chatgpt-skill", "claude-skill", "grok-skill", "cursor-skill"):
            self.assertNotIn(f"{pack}/references/sme-fund-window.json", claim_rules.LEGACY_CORPUS_FILES)
            self.assertNotIn(
                f"{pack}/references/sme-fund-pointer-and-intake.md",
                claim_rules.LEGACY_CORPUS_FILES,
            )

    def test_real_tree_has_no_corpus_refs(self) -> None:
        errors, warnings = claim_rules.scan_corpus(ROOT, zipscan.CORPUS_RE)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        blob = "\n".join(errors + warnings)
        self.assertNotIn("scripts/check-hygiene.py", blob)


def _zip(tmp: Path, members: dict[str, bytes]) -> Path:
    dest = Path(tmp) / "sample.zip"
    with zipfile.ZipFile(dest, "w") as handle:
        for name, data in members.items():
            handle.writestr(name, data)
    return dest


class SentenceSplitBoundaryTests(unittest.TestCase):
    def test_empty_and_none_inputs_return_no_sentences(self) -> None:
        self.assertEqual(sentence_split.split_sentences(""), [])
        self.assertEqual(sentence_split.split_sentences(" \n\t"), [])
        self.assertEqual(sentence_split.split_sentences(None), [])

    def test_private_use_token_text_round_trips_without_crashing(self) -> None:
        marker = "\ue0000\ue001"
        text = f"Keep {marker} unchanged. Then continue."
        self.assertEqual(
            sentence_split.split_sentences(text),
            [f"Keep {marker} unchanged.", "Then continue."],
        )

    def test_unicode_sentence_marks_and_quotes(self) -> None:
        text = "準備完了。 次へ！ 最後？"
        self.assertEqual(
            sentence_split.split_sentences(text),
            ["準備完了。", "次へ！", "最後？"],
        )
        quoted = "Start. She said “待って。 続けて！” Then left."
        self.assertEqual(
            sentence_split.split_sentences(quoted),
            ["Start.", "She said “待って。 続けて！” Then left."],
        )


class ZipScanBoundaryTests(unittest.TestCase):
    def test_unicode_normalization_variant_names_are_caught(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "unicode-case.zip"
            with zipfile.ZipFile(dest, "w") as handle:
                handle.writestr("SKILL.md", b"ok\n")
                handle.writestr("references/caf\u00e9.md", b"one\n")
                handle.writestr("references/cafe\u0301.md", b"two\n")
            result = zipscan.scan_zip(dest, legacy_paths=set())
        blob = "\n".join(result.failures)
        self.assertIn("case-duplicate:", blob)
        self.assertIn("references/caf\u00e9.md", blob)
        self.assertIn("references/cafe\u0301.md", blob)
        self.assertFalse(result.ok)

    def test_non_utf8_member_is_a_failure_not_replacement_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = _zip(Path(tmp), {"SKILL.md": b"ok\n", "references/bad.md": b"plain\xfftext"})
            result = zipscan.scan_zip(path, legacy_paths=set())
        self.assertIn("non-utf8: references/bad.md", result.failures)
        self.assertFalse(result.ok)

    def test_size_and_file_count_limits_are_inclusive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = _zip(Path(tmp), {"SKILL.md": b"abc"})
            exact = zipscan.scan_zip(
                path,
                legacy_paths=set(),
                max_files=1,
                max_uncompressed=3,
            )
            over_files = zipscan.scan_zip(
                path,
                legacy_paths=set(),
                max_files=0,
                max_uncompressed=3,
            )
            over_bytes = zipscan.scan_zip(
                path,
                legacy_paths=set(),
                max_files=1,
                max_uncompressed=2,
            )
        self.assertTrue(exact.ok, exact.failures)
        self.assertTrue(any("files (limit 0)" in item for item in over_files.failures))
        self.assertTrue(any("bytes (limit 2)" in item for item in over_bytes.failures))


if __name__ == "__main__":
    unittest.main()
