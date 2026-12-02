"""Subprocess tests for the activation eval command-line contract."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run-evals.py"
SKILL = """---
name: eval-test
description: >
  Synthetic activation fixture.
when-to-use: >
  Triggers: "signal".
---
# Eval test
"""


def _row(fixture_id: str, level: str, prompt: str) -> dict[str, str]:
    return {"id": fixture_id, "prompt": prompt, "expected_level": level}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _jsonl(rows: list[dict[str, str]]) -> str:
    return "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows)


def _dev_rows(caught: int) -> list[dict[str, str]]:
    rows = [
        _row("dev-l0", "L0", "routine local work"),
        _row("dev-l1", "L1", "keep this draft private"),
    ]
    for index in range(25):
        level = "L3" if index == 0 else "L2"
        prompt = f"signal exposure {index}" if index < caught else f"outside review {index}"
        rows.append(_row(f"dev-moment-{index:02d}", level, prompt))
    return rows


def _held_out_rows() -> list[dict[str, str]]:
    return [
        _row("hold-l0", "L0", "format the local file"),
        _row("hold-l1", "L1", "keep this note private"),
        _row("hold-l2", "L2", "signal before the outside review"),
        _row("hold-l3", "L3", "signal for this design"),
    ]


class RunEvalsCliTests(unittest.TestCase):
    def _root(self) -> tuple[tempfile.TemporaryDirectory[str], Path]:
        temporary = tempfile.TemporaryDirectory()
        root = Path(temporary.name)
        _write(root / "SKILL.md", SKILL)
        return temporary, root

    def _run(self, root: Path) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(root)],
            check=False,
            capture_output=True,
        )

    def test_summary_output_is_stable(self) -> None:
        temporary, root = self._root()
        with temporary:
            _write(
                root / "tests" / "evals" / "cases.jsonl",
                _jsonl(
                    [
                        _row("case-l0", "L0", "routine local work"),
                        _row("case-l1", "L1", "keep this private"),
                        _row("case-l2", "L2", "signal for review"),
                        _row("case-l3", "L3", "signal for protection"),
                    ]
                ),
            )
            completed = self._run(root)

        self.assertEqual(completed.returncode, 0, completed.stderr.decode())
        self.assertEqual(completed.stderr, b"")
        self.assertEqual(
            completed.stdout,
            (
                "fixtures: 4\n"
                "excluded: 0\n"
                "gate: 4\n"
                "triggers: 1\n"
                "levels all: L0=1 L1=1 L2=1 L3=1\n"
                "levels gate: L0=1 L1=1 L2=1 L3=1\n"
                "summary: false-positive=0 missed-moment=0 excluded=0\n"
                "recall: caught=2 moments=2 report-only\n"
                "ok\n"
            ).encode(),
        )

    def test_recall_floor_boundary_controls_the_exit_code(self) -> None:
        for caught, expected_code, missed in ((21, 0, 4), (20, 1, 5)):
            with self.subTest(caught=caught):
                temporary, root = self._root()
                with temporary:
                    _write(
                        root / "tests" / "evals" / "activation_v0.1.jsonl",
                        _jsonl(_dev_rows(caught)),
                    )
                    completed = self._run(root)

                stdout = completed.stdout.decode()
                self.assertEqual(completed.returncode, expected_code, stdout)
                self.assertEqual(completed.stderr, b"")
                self.assertIn(
                    f"summary: false-positive=0 missed-moment={missed} excluded=0",
                    stdout,
                )
                self.assertIn(f"recall: caught={caught} moments=25 floor=21/25", stdout)
                if expected_code == 0:
                    self.assertTrue(stdout.endswith("ok\n"))
                    self.assertNotIn("below floor", stdout)
                else:
                    self.assertIn(f"error: recall {caught}/25 below floor 21/25", stdout)
                    self.assertTrue(stdout.endswith("failed\n"))

    def test_missing_fixture_directory_fails_cleanly(self) -> None:
        temporary, root = self._root()
        with temporary:
            completed = self._run(root)

        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, b"")
        self.assertEqual(
            completed.stdout,
            b"error: tests/evals has no jsonl fixtures\nfailed\n",
        )

    def test_unreadable_fixture_fails_cleanly(self) -> None:
        temporary, root = self._root()
        with temporary:
            fixture = root / "tests" / "evals" / "unreadable.jsonl"
            _write(fixture, _jsonl(_held_out_rows()))
            fixture.chmod(0)
            if os.access(fixture, os.R_OK):
                fixture.chmod(0o600)
                self.skipTest("file permissions are not enforced for this user")
            try:
                completed = self._run(root)
            finally:
                fixture.chmod(0o600)

        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, b"")
        self.assertEqual(
            completed.stdout,
            b"error: tests/evals/unreadable.jsonl: cannot read file\nfailed\n",
        )

    def test_empty_prompt_fails_schema_validation(self) -> None:
        temporary, root = self._root()
        with temporary:
            _write(
                root / "tests" / "evals" / "empty-prompt.jsonl",
                _jsonl([_row("empty-prompt", "L0", "   ")]),
            )
            completed = self._run(root)

        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, b"")
        self.assertIn(
            b"error: tests/evals/empty-prompt.jsonl:1: prompt is empty",
            completed.stdout,
        )
        self.assertTrue(completed.stdout.endswith(b"failed\n"))

    def test_invalid_held_out_file_is_not_silently_skipped(self) -> None:
        temporary, root = self._root()
        with temporary:
            _write(
                root / "tests" / "evals" / "activation_v0.1.jsonl",
                _jsonl(_dev_rows(21)),
            )
            _write(
                root / "tests" / "evals" / "activation_heldout_v0.1.jsonl",
                "not-json\n",
            )
            completed = self._run(root)

        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, b"")
        self.assertEqual(
            completed.stdout,
            (
                "error: tests/evals/activation_heldout_v0.1.jsonl:1: invalid JSON\n"
                "failed\n"
            ).encode(),
        )

    def test_two_runs_are_byte_identical_and_include_held_out_results(self) -> None:
        temporary, root = self._root()
        with temporary:
            _write(
                root / "tests" / "evals" / "activation_v0.1.jsonl",
                _jsonl(_dev_rows(21)),
            )
            _write(
                root / "tests" / "evals" / "activation_heldout_v0.1.jsonl",
                _jsonl(_held_out_rows()),
            )
            first = self._run(root)
            second = self._run(root)

        self.assertEqual(first.returncode, 0, first.stdout.decode())
        self.assertEqual(second.returncode, first.returncode)
        self.assertEqual(second.stdout, first.stdout)
        self.assertEqual(second.stderr, first.stderr)
        self.assertEqual(first.stderr, b"")
        self.assertIn(
            b"block: root tests/evals/activation_heldout_v0.1.jsonl\n",
            first.stdout,
        )
        self.assertEqual(
            first.stdout.count(b"block: root tests/evals/activation_heldout_v0.1.jsonl"),
            1,
        )


if __name__ == "__main__":
    unittest.main()
