"""Focused parser and boundary tests for the hygiene checker."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check-hygiene.py"


def _load():
    spec = importlib.util.spec_from_file_location("check_hygiene_helpers", SCRIPT)
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HYGIENE = _load()


class HygieneHelperTests(unittest.TestCase):
    def test_frontmatter_requires_a_closing_delimiter(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            skill = Path(raw) / "SKILL.md"
            skill.write_text("---\nname: demo\ndescription: >\n  text\n", encoding="utf-8")
            for helper in (
                HYGIENE.frontmatter_keys,
                HYGIENE.body_after_frontmatter,
                HYGIENE.description_text,
            ):
                with self.subTest(helper=helper.__name__):
                    with self.assertRaisesRegex(SystemExit, "closing YAML frontmatter"):
                        helper(skill)

    def test_folded_description_accepts_strip_chomping(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            skill = Path(raw) / "SKILL.md"
            skill.write_text(
                "---\nname: demo\ndescription: >-\n  First line.\n  Second line.\n---\n# Body\n",
                encoding="utf-8",
            )
            self.assertEqual(HYGIENE.frontmatter_keys(skill), ["name", "description"])
            self.assertEqual(HYGIENE.description_text(skill), "First line.\nSecond line.")
            self.assertEqual(HYGIENE.body_after_frontmatter(skill), "# Body\n")

    def test_empty_changelog_reports_a_missing_heading(self) -> None:
        self.assertIsNone(HYGIENE.current_edition_lines(""))
        self.assertEqual(
            HYGIENE.changelog_read_findings(""),
            ["current edition heading is missing"],
        )

    def test_zip_edition_boundary_shapes(self) -> None:
        self.assertEqual(HYGIENE.zip_edition("pack-v0.5.82-free.zip"), "0.5.82-free")
        self.assertEqual(HYGIENE.zip_edition("pack-v2.zip"), "2")
        self.assertIsNone(HYGIENE.zip_edition("pack-v.zip"))
        self.assertIsNone(HYGIENE.zip_edition("pack-version.zip"))


if __name__ == "__main__":
    unittest.main()
