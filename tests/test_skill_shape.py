"""Repository skill folders follow the requested agentskills.io shape."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_checker():
    path = ROOT / "scripts" / "check-skill-shape.py"
    spec = importlib.util.spec_from_file_location("check_skill_shape", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_skill_shape"] = module
    spec.loader.exec_module(module)
    return module


CHECKER = _load_checker()


def _write_valid_skill(root: Path) -> Path:
    skill = root / "sample-skill"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        "---\n"
        "name: sample-skill\n"
        "description: >\n"
        "  Produces careful sample reports. Use this skill when a sample report is requested.\n"
        "  Do not use it for unrelated writing.\n"
        "---\n"
        "# Sample\n",
        encoding="utf-8",
    )
    triggers = [
        {"query": f"Make sample report {number}", "should_trigger": True}
        for number in range(5)
    ]
    triggers.extend(
        {"query": f"Write unrelated note {number}", "should_trigger": False}
        for number in range(3)
    )
    (skill / "evals").mkdir()
    (skill / "evals" / "triggers.json").write_text(
        json.dumps(triggers), encoding="utf-8"
    )
    (skill / "CHANGELOG.md").write_text(
        "# Changelog\n\n## Unreleased\n\n- Added shape metadata.\n",
        encoding="utf-8",
    )
    return skill


class SkillShapeTests(unittest.TestCase):
    def test_real_tree_passes(self) -> None:
        self.assertEqual(CHECKER.validate_repo(ROOT), [])
        relative = {
            path.relative_to(ROOT).as_posix() or "."
            for path in CHECKER.discover_skill_dirs(ROOT)
        }
        self.assertEqual(
            relative,
            {".", "chatgpt-skill", "claude-skill", "cursor-skill", "grok-skill"},
        )

    def test_missing_trigger_file_and_changelog_fail(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            skill = _write_valid_skill(Path(raw))
            (skill / "evals" / "triggers.json").unlink()
            (skill / "CHANGELOG.md").unlink()
            findings = CHECKER.skill_findings(skill)
        self.assertIn("missing evals/triggers.json", findings)
        self.assertIn("missing CHANGELOG.md", findings)

    def test_trigger_minimums_are_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            skill = _write_valid_skill(Path(raw))
            sparse = [
                {"query": "Only one positive", "should_trigger": True},
                {"query": "Only one negative", "should_trigger": False},
            ]
            (skill / "evals" / "triggers.json").write_text(
                json.dumps(sparse), encoding="utf-8"
            )
            findings = CHECKER.skill_findings(skill)
        self.assertTrue(any("positive triggers" in item for item in findings))
        self.assertTrue(any("negative triggers" in item for item in findings))

    def test_description_contract_and_line_cap_are_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            skill = _write_valid_skill(Path(raw))
            body = "\n".join("line" for _ in range(500))
            (skill / "SKILL.md").write_text(
                "---\nname: sample-skill\ndescription: Helps.\n---\n" + body + "\n",
                encoding="utf-8",
            )
            findings = CHECKER.skill_findings(skill)
        self.assertTrue(any("under 500" in item for item in findings))
        self.assertTrue(any("when to use" in item for item in findings))
        self.assertTrue(any("negative" in item for item in findings))


if __name__ == "__main__":
    unittest.main()
