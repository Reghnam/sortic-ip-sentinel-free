"""Repository-wide quality checks for activation eval fixtures."""

from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = ROOT / "tests" / "evals"
REQUIRED_KEYS = frozenset({"id", "prompt", "expected_level"})
ACCEPTED_LEVELS = frozenset({"L0", "L1", "L2", "L3"})


def _fixture_paths() -> list[Path]:
    return sorted(EVAL_DIR.glob("*.jsonl"))


def _rows(path: Path) -> list[tuple[int, dict]]:
    parsed: list[tuple[int, dict]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            raise AssertionError(f"{path.name}:{line_number}: blank line")
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise AssertionError(
                f"{path.name}:{line_number}: invalid JSON: {error.msg}"
            ) from error
        if not isinstance(row, dict):
            raise AssertionError(f"{path.name}:{line_number}: row is not an object")
        parsed.append((line_number, row))
    return parsed


def _normalized_prompt(prompt: str) -> str:
    return " ".join(prompt.split()).casefold()


class EvalFixtureQualityTests(unittest.TestCase):
    def test_every_line_has_valid_json_and_the_required_schema(self) -> None:
        paths = _fixture_paths()
        self.assertTrue(paths, "tests/evals must contain JSONL fixtures")
        for path in paths:
            rows = _rows(path)
            self.assertTrue(rows, f"{path.name} must not be empty")
            for line_number, row in rows:
                where = f"{path.name}:{line_number}"
                with self.subTest(where=where):
                    self.assertTrue(
                        REQUIRED_KEYS.issubset(row),
                        f"{where}: missing {sorted(REQUIRED_KEYS - row.keys())}",
                    )
                    self.assertIsInstance(row.get("id"), str, f"{where}: id must be a string")
                    self.assertTrue(row.get("id", "").strip(), f"{where}: id must not be empty")
                    self.assertIsInstance(
                        row.get("prompt"), str, f"{where}: prompt must be a string"
                    )
                    self.assertTrue(
                        row.get("prompt", "").strip(), f"{where}: prompt must not be empty"
                    )
                    self.assertIn(
                        row.get("expected_level"),
                        ACCEPTED_LEVELS,
                        f"{where}: unsupported expected_level",
                    )

    def test_ids_are_unique_within_and_across_fixture_files(self) -> None:
        seen: dict[str, str] = {}
        for path in _fixture_paths():
            for line_number, row in _rows(path):
                fixture_id = row["id"]
                where = f"{path.name}:{line_number}"
                self.assertNotIn(
                    fixture_id,
                    seen,
                    f"duplicate id {fixture_id!r} in {seen.get(fixture_id)} and {where}",
                )
                seen[fixture_id] = where

    def test_training_and_held_out_prompts_do_not_overlap(self) -> None:
        paths = _fixture_paths()
        training = [path for path in paths if "heldout" not in path.name]
        held_out = [path for path in paths if "heldout" in path.name]
        self.assertTrue(training, "at least one training fixture is required")
        self.assertTrue(held_out, "at least one held-out fixture is required")

        training_prompts: dict[str, str] = {}
        for path in training:
            for line_number, row in _rows(path):
                training_prompts[_normalized_prompt(row["prompt"])] = (
                    f"{path.name}:{line_number}"
                )

        for path in held_out:
            for line_number, row in _rows(path):
                prompt = _normalized_prompt(row["prompt"])
                self.assertNotIn(
                    prompt,
                    training_prompts,
                    f"duplicate prompt in {training_prompts.get(prompt)} and "
                    f"{path.name}:{line_number}",
                )


if __name__ == "__main__":
    unittest.main()
