"""Tree-level corpus rule. New pointer files are not on the legacy list."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import claim_rules  # noqa: E402
import zipscan  # noqa: E402


def _needle(prefix: str) -> str:
    return prefix + "-ip-law-" + "ground-truth"


class CorpusRuleTests(unittest.TestCase):
    def test_clean_tree_passes(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "notes.md").write_text("hello\n", encoding="utf-8")
            errors = claim_rules.scan_corpus(root, zipscan.CORPUS_RE)
        self.assertEqual(errors, [])

    def test_legacy_file_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "SKILL.md").write_text("see " + _needle("us") + "\n", encoding="utf-8")
            errors = claim_rules.scan_corpus(root, zipscan.CORPUS_RE)
        self.assertTrue(any(error.startswith("corpus-ref in SKILL.md:1") for error in errors))

    def test_new_file_fails(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            folder = root / "references"
            folder.mkdir()
            (folder / "sme-fund-window.json").write_text(_needle("eu") + "\n", encoding="utf-8")
            errors = claim_rules.scan_corpus(root, zipscan.CORPUS_RE)
        self.assertTrue(
            any(error.startswith("corpus-ref in references/sme-fund-window.json:1") for error in errors)
        )

    def test_new_pointer_files_are_not_listed(self) -> None:
        self.assertFalse(hasattr(claim_rules, "LEGACY_CORPUS_FILES"))
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            for name in (
                "references/sme-fund-window.json",
                "references/sme-fund-pointer-and-intake.md",
            ):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(_needle("eu") + "\n", encoding="utf-8")
            errors = claim_rules.scan_corpus(root, zipscan.CORPUS_RE)
        self.assertEqual(len(errors), 2)
        self.assertTrue(all(error.startswith("corpus-ref in ") for error in errors))

    def test_real_tree_has_no_corpus_refs(self) -> None:
        errors = claim_rules.scan_corpus(ROOT, zipscan.CORPUS_RE)
        self.assertEqual(errors, [])
        blob = "\n".join(errors)
        self.assertNotIn("scripts/check-hygiene.py", blob)


if __name__ == "__main__":
    unittest.main()
