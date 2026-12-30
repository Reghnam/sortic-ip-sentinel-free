"""Stored-date freshness. A null date fails this mode and passes the normal run."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import claim_rules  # noqa: E402

TODAY = date(2026, 10, 4)
WINDOW = ROOT / "references" / "sme-fund-window.json"
OK_LINE = (
    "hygiene check OK: 0.5.83-free; description 999 chars; "
    "body 323 lines; 26 references; 281 evals"
)


def baseline() -> dict:
    data, error = claim_rules.parse_window_text(WINDOW.read_text(encoding="utf-8"))
    if error or not isinstance(data, dict):
        raise AssertionError(error)
    return data


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "check-hygiene.py"), *args],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


class FreshnessTests(unittest.TestCase):
    def test_null_fails_freshness(self) -> None:
        data = baseline()
        data["last_verified"] = None
        problems = claim_rules.freshness_problems(data, TODAY)
        self.assertTrue(any("not set" in problem for problem in problems))

    def test_age_limits(self) -> None:
        for days, ok in ((13, True), (14, True), (15, False)):
            data = baseline()
            data["last_verified"] = (TODAY - timedelta(days=days)).isoformat()
            data["stale_after_days"] = 14
            problems = claim_rules.freshness_problems(data, TODAY)
            with self.subTest(days=days):
                if ok:
                    self.assertEqual(problems, [])
                else:
                    self.assertTrue(any("days old" in problem for problem in problems))

    def test_future_and_grace(self) -> None:
        source = (SCRIPTS / "claim_rules.py").read_text(encoding="utf-8")
        self.assertIn("timezone grace", source)
        data = baseline()
        data["last_verified"] = "2026-12-01"
        problems = claim_rules.freshness_problems(data, TODAY)
        self.assertTrue(any("future" in problem for problem in problems))
        data["last_verified"] = "2026-10-05"
        self.assertEqual(claim_rules.freshness_problems(data, TODAY), [])
        data["last_verified"] = "2026-10-06"
        self.assertTrue(claim_rules.freshness_problems(data, TODAY))

    def test_compact_date_fails_the_schema(self) -> None:
        data = baseline()
        data["last_verified"] = "20261004"
        self.assertTrue(claim_rules.validate_window(data, TODAY))
        self.assertTrue(claim_rules.freshness_problems(data, TODAY))

    def test_by_must_be_human(self) -> None:
        data = baseline()
        data["last_verified"] = "2026-10-04"
        data["last_verified_by"] = "script"
        self.assertTrue(claim_rules.freshness_problems(data, TODAY))

    def test_cli_fixture_exit_codes(self) -> None:
        outside = Path(tempfile.mkdtemp())
        path = outside / "window-fresh.json"
        fresh = baseline()
        fresh["last_verified"] = "2026-10-04"
        path.write_text(json.dumps(fresh), encoding="utf-8")
        ok = _run(["--freshness", "--window", str(path), "--today", "2026-10-04"])
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("freshness OK:", ok.stdout)
        self.assertNotIn("Traceback", ok.stdout + ok.stderr)

        stale = baseline()
        stale["last_verified"] = "2026-09-19"
        path.write_text(json.dumps(stale), encoding="utf-8")
        aged = _run(["--freshness", "--window", str(path), "--today", "2026-10-04"])
        self.assertEqual(aged.returncode, 1, aged.stdout + aged.stderr)
        self.assertIn("days old", aged.stdout)

        missing = baseline()
        missing["last_verified"] = None
        missing["last_verified_note"] = "UNVERIFIED: fixture date is null"
        path.write_text(json.dumps(missing), encoding="utf-8")
        null = _run(["--freshness", "--window", str(path), "--today", "2026-10-04"])
        self.assertEqual(null.returncode, 1)
        self.assertIn("not set", null.stdout)
        self.assertNotIn("Traceback", null.stdout + null.stderr)

        compact = baseline()
        compact["last_verified"] = "20261004"
        path.write_text(json.dumps(compact), encoding="utf-8")
        bad = _run(["--freshness", "--window", str(path), "--today", "2026-10-04"])
        self.assertEqual(bad.returncode, 1)
        self.assertNotIn("Traceback", bad.stdout + bad.stderr)

    def test_real_tree_freshness_matches_the_stored_date(self) -> None:
        self.assertEqual(baseline()["last_verified"], "2026-10-27")
        completed = _run(["--freshness", "--today", "2026-10-27"])
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("freshness OK: references/sme-fund-window.json", completed.stdout)
        self.assertIn("last_verified 2026-10-27 is 0 days old (limit 14)", completed.stdout)
        self.assertNotIn("not set:", completed.stdout)
        self.assertIn("name patterns: skipped (no external file)", completed.stdout)
        self.assertNotIn("Traceback", completed.stdout + completed.stderr)
        self.assertNotIn("hygiene check OK:", completed.stdout)

    def test_normal_run_allows_a_null_date(self) -> None:
        completed = _run([])
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        ok_lines = [line for line in completed.stdout.splitlines() if line.startswith("hygiene check OK:")]
        self.assertEqual(ok_lines, [OK_LINE])
        self.assertNotIn("not set:", completed.stdout)
        self.assertIn("name patterns: skipped (no external file)", completed.stdout)
        self.assertNotIn("WARNING claim allow-list", completed.stdout)
        self.assertNotIn("claim allow-list warnings:", completed.stdout)
        self.assertNotIn("corpus legacy warnings:", completed.stdout)
        self.assertNotIn("corpus-ref in ", completed.stdout)

    def test_cli_extra_pattern_does_not_print_the_match(self) -> None:
        token = "zzdummyfirm"
        outside = Path(tempfile.mkdtemp())
        patterns = outside / "patterns.txt"
        patterns.write_text(token + "\n", encoding="utf-8")
        window = outside / "window.json"
        data = baseline()
        data["last_verified"] = "2026-10-04"
        data["instrument_label"] = "see " + token
        window.write_text(json.dumps(data), encoding="utf-8")
        completed = _run(
            [
                "--freshness",
                "--window",
                str(window),
                "--today",
                "2026-10-04",
                "--extra-patterns",
                str(patterns),
            ]
        )
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("extra pattern #1", completed.stdout)
        self.assertNotIn(token, completed.stdout)
        self.assertNotIn(token, completed.stderr)

    def test_malformed_url_ports_are_reported_without_crashing(self) -> None:
        data = baseline()
        data["sources"] = [
            {"label": "EUIPO", "url": "https://euipo.europa.eu:not-a-port/page"},
            {"label": "national office page", "url": "https://www.upv.gov.cz/sluzby/cosme-fund"},
        ]
        errors = claim_rules.validate_window(data, TODAY)
        self.assertTrue(any("port" in error for error in errors), errors)

        data = baseline()
        data["facts_allowed"] = list(data["facts_allowed"]) + [
            "see https://euipo.europa.eu:99999/page"
        ]
        errors = claim_rules.validate_window(data, TODAY)
        self.assertTrue(any("allow-list" in error for error in errors), errors)


def _load_hygiene():
    script = SCRIPTS / "check-hygiene.py"
    spec = importlib.util.spec_from_file_location("check_hygiene_helpers", script)
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HYGIENE = _load_hygiene()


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
