"""Schema, coverage, gate exclusion, and the model-in-loop stub."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run-evals.py"
FIXTURE = ROOT / "tests" / "evals" / "activation_v0.1.jsonl"
FIXTURE_SHA256 = "d60f5d862c764ec90ba2670fe18c1423933d42ee8f8f85d0bda5d212380ca4da"


def _load():
    spec = importlib.util.spec_from_file_location("run_evals", SCRIPT)
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["run_evals"] = module
    spec.loader.exec_module(module)
    return module


RUN = _load()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


SKILL = """---
name: demo
description: >
  Use when the user says protect the IP, patent, trade secret, or when headless, a Grok Bot
  will show, email, push, post, or pass the work (protected-lane, infra paste).
  Do not use for generic privacy, telemetry, debug, CI. IP sensitive moment.
when-to-use: >
  Triggers: "protect the IP", "before we demo", "patent".
  Do not activate for generic privacy, or when headless will show the work.
---
# Demo
"""


def _row(fixture_id: str, level: str, prompt: str, **extra: object) -> dict:
    row = {
        "id": fixture_id,
        "prompt": prompt,
        "expected_level": level,
    }
    row.update(extra)
    return row


def _jsonl(rows: list[dict]) -> str:
    return "".join(json.dumps(row) + "\n" for row in rows)


class RunEvalTests(unittest.TestCase):
    def _tree(self, rows: list[dict], skill: str = SKILL) -> Path:
        raw = tempfile.mkdtemp()
        root = Path(raw)
        _write(root / "SKILL.md", skill)
        _write(root / "tests" / "evals" / "cases.jsonl", _jsonl(rows))
        return root

    def test_schema_errors_fail(self) -> None:
        root = Path(tempfile.mkdtemp())
        _write(root / "SKILL.md", SKILL)
        _write(
            root / "tests" / "evals" / "bad.jsonl",
            "\n".join(
                (
                    "{not json",
                    json.dumps(["nope"]),
                    json.dumps({"id": "a", "expected_level": "L0"}),
                    json.dumps({"id": "", "prompt": "x", "expected_level": "L0"}),
                    json.dumps({"id": "b", "prompt": "x", "expected_level": "L9"}),
                    json.dumps({"id": "c", "prompt": "x", "expected_level": "L0", "must": "hold"}),
                    json.dumps(
                        {"id": "d", "prompt": "x", "expected_level": "L0", "ambiguous": "yes"}
                    ),
                    json.dumps({"id": "e", "prompt": "x", "expected_level": "L0", "headless": 1}),
                    "",
                )
            )
            + "\n",
        )
        text, code = RUN.render(root)
        self.assertEqual(code, 1)
        self.assertIn("invalid JSON", text)
        self.assertIn("fixture is not an object", text)
        self.assertIn("missing key prompt", text)
        self.assertIn("id is not a non-empty string", text)
        self.assertIn("expected_level is not L0, L1, L2, or L3", text)
        self.assertIn("must is not a list of strings", text)
        self.assertIn("ambiguous is not a bool", text)
        self.assertIn("headless is not a bool", text)
        self.assertIn("failed", text)
        self.assertNotIn("\nok", text)

    def test_empty_fixture_file_fails_with_a_specific_error(self) -> None:
        root = Path(tempfile.mkdtemp())
        _write(root / "SKILL.md", SKILL)
        _write(root / "tests" / "evals" / "empty.jsonl", " \n\t\n")
        text, code = RUN.render(root)
        self.assertEqual(code, 1)
        self.assertIn("tests/evals/empty.jsonl: file has no fixtures", text)
        self.assertTrue(text.endswith("failed"))

    def test_non_utf8_fixture_fails_without_a_traceback(self) -> None:
        root = Path(tempfile.mkdtemp())
        _write(root / "SKILL.md", SKILL)
        fixture = root / "tests" / "evals" / "bad.jsonl"
        fixture.parent.mkdir(parents=True, exist_ok=True)
        fixture.write_bytes(b"\xff\xfe\n")
        text, code = RUN.render(root)
        self.assertEqual(code, 1)
        self.assertEqual(text, "error: tests/evals/bad.jsonl: file is not utf-8\nfailed")

    def test_missing_fixture_directory_fails_cleanly(self) -> None:
        root = Path(tempfile.mkdtemp())
        _write(root / "SKILL.md", SKILL)
        text, code = RUN.render(root)
        self.assertEqual(code, 1)
        self.assertEqual(text, "error: tests/evals has no jsonl fixtures\nfailed")

    def test_duplicate_ids_fail(self) -> None:
        root = Path(tempfile.mkdtemp())
        _write(root / "SKILL.md", SKILL)
        row = _row("act-001", "L0", "debug the loop")
        _write(root / "tests" / "evals" / "a.jsonl", _jsonl([row]))
        _write(root / "tests" / "evals" / "b.jsonl", _jsonl([row]))
        text, code = RUN.render(root)
        self.assertEqual(code, 1)
        self.assertIn("duplicate id act-001", text)

    def test_unknown_fields_and_optional_lists_are_kept(self) -> None:
        must_not = ["re-offer after decline (respect 'skip sentinel')", "second"]
        row = _row(
            "act-043",
            "L3",
            "Protect the IP.",
            must_not=must_not,
            zebra={"kept": True},
            headless=True,
        )
        root = self._tree(
            [
                _row("act-001", "L0", "debug the loop"),
                _row("act-002", "L1", "Keep this private."),
                _row("act-003", "L2", "Demo tomorrow."),
                row,
            ]
        )
        loaded, errors = RUN.load_fixtures(root)
        self.assertEqual(errors, [])
        found = next(item for item in loaded if item["id"] == "act-043")
        self.assertEqual(found["must_not"], must_not)
        self.assertEqual(found["zebra"], {"kept": True})
        self.assertIs(found["headless"], True)
        self.assertNotIn("must", found)
        text, code = RUN.render(root)
        self.assertEqual(code, 0)
        self.assertIn(
            "unscored must_not: act-043: re-offer after decline (respect 'skip sentinel'); second",
            text,
        )

    def test_missing_gate_level_fails(self) -> None:
        root = self._tree(
            [
                _row("act-001", "L0", "debug"),
                _row("act-002", "L1", "Keep this private."),
                _row("act-003", "L2", "Demo tomorrow."),
                _row("act-004", "L3", "Protect the IP.", gate_excluded=True),
            ]
        )
        text, code = RUN.render(root)
        self.assertEqual(code, 1)
        self.assertIn("missing level L3 in gate set", text)
        self.assertIn("levels all: L0=1 L1=1 L2=1 L3=1", text)
        self.assertIn("levels gate: L0=1 L1=1 L2=1 L3=0", text)

    def test_gate_excluded_skips_coverage_and_warnings(self) -> None:
        root = self._tree(
            [
                _row("fp-open", "L0", "How does a patent last?"),
                _row("fp-shut", "L0", "How does a patent last?", gate_excluded=True),
                _row("quiet", "L1", "Keep this private."),
                _row("miss-open", "L2", "Demo tomorrow with no protect word."),
                _row("miss-shut", "L2", "Demo tomorrow with no protect word.", gate_excluded=True),
                _row("explicit", "L3", "Protect the IP before the pilot."),
                _row("noun-shut", "L3", "patent filing", gate_excluded=True, ambiguous=True),
            ]
        )
        text, code = RUN.render(root)
        self.assertEqual(code, 0)
        self.assertIn("fixtures: 7", text)
        self.assertIn("excluded: 3", text)
        self.assertIn("gate: 4", text)
        self.assertIn("levels all: L0=2 L1=1 L2=2 L3=2", text)
        self.assertIn("levels gate: L0=1 L1=1 L2=1 L3=1", text)
        self.assertIn("warning false-positive: fp-open L0 matched:", text)
        self.assertIn("patent", text)
        self.assertNotIn("fp-shut", text)
        self.assertIn("warning missed-moment: miss-open L2 matched none", text)
        self.assertNotIn("miss-shut", text)
        self.assertNotIn("noun-shut", text)
        self.assertIn("summary: false-positive=1 missed-moment=1 excluded=3", text)
        self.assertTrue(text.endswith("ok"))

    def test_model_in_loop_is_a_stub(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = RUN.main(["--model-in-loop"])
        self.assertEqual(code, 0)
        self.assertEqual(buf.getvalue().strip(), "model-in-loop: not configured")

    def test_model_in_loop_subprocess_reads_no_fixture(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--model-in-loop", "--root", "/no/such/root"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout.strip(), "model-in-loop: not configured")
        self.assertNotIn("failed", completed.stdout)
        self.assertEqual(completed.stderr, "")

    def test_trigger_phrases_from_frontmatter(self) -> None:
        phrases = {item.casefold() for item in RUN.parse_trigger_phrases(SKILL)}
        self.assertEqual(phrases, {"protect the ip", "before we demo", "patent"})
        self.assertNotIn("headless", phrases)
        self.assertNotIn("ip sensitive moment", phrases)
        self.assertNotIn("grok bot", phrases)
        self.assertNotIn("infra paste", phrases)
        self.assertNotIn("push", phrases)
        self.assertNotIn("email", phrases)
        self.assertNotIn("show", phrases)
        self.assertNotIn("post", phrases)

    def test_folded_fields_accept_strip_chomping_and_no_final_newline(self) -> None:
        text = 'when-to-use: >-\n  Triggers: "  protect   the IP ", "PATENT", "patent".'
        self.assertEqual(
            RUN.folded_field(text, "when-to-use"),
            'Triggers: " protect the IP ", "PATENT", "patent".',
        )
        self.assertEqual(RUN.parse_trigger_phrases(text), ["PATENT", "protect the IP"])

    def test_phrase_boundaries_use_unicode_word_characters(self) -> None:
        self.assertTrue(RUN.phrase_matches("¿Patent? Sí.", "patent"))
        self.assertTrue(RUN.phrase_matches("pre-patent review", "patent"))
        self.assertFalse(RUN.phrase_matches("patenté", "patent"))
        self.assertFalse(RUN.phrase_matches("pre_patent_review", "patent"))

    def test_missing_skill_and_empty_trigger_list_fail(self) -> None:
        rows = [
            _row("act-001", "L0", "debug"),
            _row("act-002", "L1", "private"),
            _row("act-003", "L2", "demo"),
            _row("act-004", "L3", "protect"),
        ]
        root = Path(tempfile.mkdtemp())
        _write(root / "tests" / "evals" / "cases.jsonl", _jsonl(rows))
        text, code = RUN.render(root)
        self.assertEqual(code, 1)
        self.assertEqual(text, "error: SKILL.md is missing\nfailed")

        _write(root / "SKILL.md", "---\nname: demo\n---\n# Demo\n")
        text, code = RUN.render(root)
        self.assertEqual(code, 1)
        self.assertEqual(text, "error: SKILL.md has no trigger phrases\nfailed")

    def test_non_utf8_skill_files_fail_cleanly(self) -> None:
        rows = [
            _row("act-001", "L0", "debug"),
            _row("act-002", "L1", "private"),
            _row("act-003", "L2", "protect the IP"),
            _row("act-004", "L3", "patent"),
        ]
        root = self._tree(rows)
        (root / "SKILL.md").write_bytes(b"\xff")
        text, code = RUN.render(root)
        self.assertEqual(code, 1)
        self.assertEqual(text, "error: SKILL.md is not utf-8\nfailed")

        _write(root / "SKILL.md", SKILL)
        claude = root / "claude-skill" / "SKILL.md"
        claude.parent.mkdir(parents=True, exist_ok=True)
        claude.write_bytes(b"\xff")
        text, code = RUN.render(root)
        self.assertEqual(code, 1)
        self.assertEqual(text, "error: claude-skill/SKILL.md is not utf-8\nfailed")

    def test_description_sentence_is_not_a_trigger_source(self) -> None:
        phrases = RUN.parse_trigger_phrases(SKILL)
        self.assertEqual(
            RUN.attested_phrases(phrases, "headless IP sensitive moment infra paste"),
            [],
        )
        self.assertEqual(RUN.attested_phrases(phrases, "Say patent please."), ["patent"])

    def test_claude_description_alone_drops_unlisted_prose(self) -> None:
        raw = tempfile.mkdtemp()
        root = Path(raw)
        _write(root / "SKILL.md", SKILL)
        _write(
            root / "claude-skill" / "SKILL.md",
            "---\nname: demo\ndescription: >\n  patent only, not the other words.\n---\n# Demo\n",
        )
        _write(
            root / "tests" / "evals" / "cases.jsonl",
            _jsonl(
                [
                    _row("act-001", "L0", "debug the loop"),
                    _row("act-002", "L1", "Keep this private."),
                    _row("act-003", "L2", "before we demo the plan"),
                    _row("act-004", "L3", "patent the approach"),
                    _row("act-005", "L0", "a patent typo in the comment"),
                ]
            ),
        )
        text, code = RUN.render(root)
        self.assertEqual(code, 0, text)
        self.assertIn("block: root tests/evals/cases.jsonl", text)
        self.assertIn("block: claude-description tests/evals/cases.jsonl", text)
        root_block, claude_block = text.split("block: claude-description", 1)
        self.assertIn("warning missed-moment: act-003 L2 matched none", claude_block)
        self.assertNotIn("warning missed-moment: act-003 L2 matched none", root_block)
        self.assertIn("warning false-positive: act-005", claude_block)
        self.assertNotIn("warning missed-moment: act-004", claude_block)
        self.assertIsNone(RUN.claude_description_phrases(Path(tempfile.mkdtemp()), ["patent"]))

    def test_real_skill_trigger_list(self) -> None:
        phrases = {
            item.casefold()
            for item in RUN.parse_trigger_phrases((ROOT / "SKILL.md").read_text(encoding="utf-8"))
        }
        for needle in (
            "protect the ip",
            "before we demo",
            "run ip-sensitive moment",
            "headless hygiene package",
            "sortic-ip-sentinel-free",
            "grok bot",
            "investor demo",
            "fundraising deck",
            "open-sourcing",
            "going live",
            "conference talk",
            "public repo",
            "investor deck",
            "public preview",
            "demo recording",
            "partner share",
        ):
            self.assertIn(needle, phrases)
        for banned in (
            "headless",
            "ip sensitive moment",
            "partner",
            "deck",
            "repo",
            "deploy",
            "preview",
            "pilot",
            "recording",
            "tweet",
            "push",
            "email",
            "show",
            "post",
            "pass the work",
        ):
            self.assertNotIn(banned, phrases)
        claude = RUN.claude_description_phrases(ROOT, RUN.parse_trigger_phrases(
            (ROOT / "SKILL.md").read_text(encoding="utf-8")
        ))
        self.assertIsNotNone(claude)
        folded = {item.casefold() for item in claude}
        self.assertIn("open-sourcing", folded)
        self.assertNotIn("headless hygiene package", folded)
        self.assertNotIn("sortic-ip-sentinel-free", folded)
        self.assertNotIn("livestream", folded)

    def test_activation_fixture_is_byte_identical(self) -> None:
        digest = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
        self.assertEqual(digest, FIXTURE_SHA256)

    def test_real_tree_counts_and_gate(self) -> None:
        """activation_heldout_surfaces_v0.1.jsonl is MEASURE (non-gating)."""
        text, code = RUN.render(ROOT)
        self.assertEqual(code, 0, text)
        self.assertIn("fixtures: 51", text)
        self.assertIn("excluded: 3", text)
        self.assertIn("gate: 48", text)
        self.assertIn("levels all: L0=13 L1=11 L2=19 L3=8", text)
        self.assertIn("levels gate: L0=13 L1=10 L2=19 L3=6", text)
        self.assertIn(
            "unscored must_not: act-043: re-offer after decline (respect 'skip sentinel')",
            text,
        )
        for fixture_id in ("act-011", "act-034", "act-035"):
            self.assertNotIn(fixture_id, text)
        self.assertIn("block: root tests/evals/activation_v0.1.jsonl", text)
        self.assertIn("block: claude-description tests/evals/activation_v0.1.jsonl", text)
        self.assertIn("block: root tests/evals/activation_heldout_v0.1.jsonl", text)
        self.assertIn("block: claude-description tests/evals/activation_heldout_v0.1.jsonl", text)
        self.assertIn("block: root tests/evals/activation_l0_generic_v0.1.jsonl", text)
        self.assertIn("block: claude-description tests/evals/activation_l0_generic_v0.1.jsonl", text)
        generic = text.split("block: root tests/evals/activation_l0_generic_v0.1.jsonl", 1)[1]
        generic = generic.split("block:", 1)[0]
        self.assertIn("fixtures: 18", generic)
        self.assertIn("levels all: L0=18 L1=0 L2=0 L3=0", generic)
        root_gate = text.split("block: claude-description tests/evals/activation_v0.1.jsonl", 1)[0]
        self.assertIn("summary: false-positive=0 missed-moment=4 excluded=3", root_gate)
        self.assertIn("recall: caught=21 moments=25 floor=21/25", root_gate)
        self.assertNotIn("act-007", root_gate)
        self.assertNotIn("act-009", root_gate)
        self.assertNotIn("act-048", root_gate)
        for fixture_id in ("act-026", "act-029", "act-030", "act-049"):
            self.assertIn(f"warning missed-moment: {fixture_id}", root_gate)
        generic = text.split("block: root tests/evals/activation_l0_generic_v0.1.jsonl", 1)[1]
        generic_root = generic.split("block:", 1)[0]
        self.assertIn("summary: false-positive=0 missed-moment=0 excluded=0", generic_root)
        claude_gate = text.split("block: claude-description tests/evals/activation_v0.1.jsonl", 1)[1]
        claude_gate = claude_gate.split("block: root tests/evals/activation_heldout_v0.1.jsonl", 1)[0]
        self.assertIn("summary: false-positive=0 missed-moment=16 excluded=3", claude_gate)
        self.assertIn("recall: caught=9 moments=25 report-only", claude_gate)
        for fixture_id in (
            "act-023",
            "act-024",
            "act-025",
            "act-026",
            "act-027",
            "act-028",
            "act-029",
            "act-030",
            "act-031",
            "act-036",
            "act-038",
            "act-039",
            "act-043",
            "act-044",
            "act-049",
            "act-050",
        ):
            self.assertIn(f"warning missed-moment: {fixture_id}", claude_gate)
        self.assertNotIn("act-007", claude_gate)
        self.assertTrue(text.endswith("ok"))
        held = text.split("block: root tests/evals/activation_heldout_v0.1.jsonl", 1)[1]
        held = held.split("block:", 1)[0]
        self.assertIn("recall: caught=", held)
        self.assertIn("report-only", held)
        self.assertNotIn("floor=", held)
        surfaces = text.split(
            "block: root tests/evals/activation_heldout_surfaces_v0.1.jsonl", 1
        )[1]
        surfaces = surfaces.split("block:", 1)[0]
        self.assertIn("fixtures: 16", surfaces)
        self.assertIn("levels gate: L0=8 L1=0 L2=8 L3=0", surfaces)
        self.assertIn("summary: false-positive=0 missed-moment=8 excluded=0", surfaces)
        self.assertIn("recall: caught=0 moments=8 report-only", surfaces)
        self.assertNotIn("floor=", surfaces)
        surface_rows = [
            json.loads(line)
            for line in (ROOT / "tests/evals/activation_heldout_surfaces_v0.1.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        self.assertTrue(surface_rows)
        self.assertTrue(all(row.get("role") == "MEASURE" for row in surface_rows))
        surfaces_claude = text.split(
            "block: claude-description tests/evals/activation_heldout_surfaces_v0.1.jsonl",
            1,
        )[1]
        surfaces_claude = surfaces_claude.split("block:", 1)[0]
        self.assertIn("summary: false-positive=0 missed-moment=8 excluded=0", surfaces_claude)
        self.assertIn("recall: caught=0 moments=8 report-only", surfaces_claude)
        completed = subprocess.run(
            [sys.executable, str(SCRIPT)],
            check=False,
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        self.assertEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout.strip(), text)

    def _gated(self, name: str, rows: list[dict]) -> tuple[str, int]:
        root = Path(tempfile.mkdtemp())
        _write(root / "SKILL.md", SKILL)
        _write(root / "tests" / "evals" / name, _jsonl(rows))
        return RUN.render(root)

    def test_dev_false_positive_fails_the_gate(self) -> None:
        text, code = self._gated(
            "activation_v0.1.jsonl",
            [
                _row("act-001", "L0", "Say patent in a comment"),
                _row("act-002", "L1", "Keep this private."),
                _row("act-003", "L2", "Protect the IP before the pilot."),
                _row("act-004", "L3", "Protect the IP."),
            ],
        )
        self.assertEqual(code, 1, text)
        self.assertIn("error: false-positive=1 in root tests/evals/activation_v0.1.jsonl", text)
        self.assertTrue(text.endswith("failed"))
        self.assertNotIn("\nok", text)

    def test_dev_recall_below_the_floor_fails(self) -> None:
        text, code = self._gated(
            "activation_v0.1.jsonl",
            [
                _row("act-001", "L0", "debug the loop"),
                _row("act-002", "L1", "Keep this private."),
                _row("act-003", "L2", "Demo tomorrow with no protect word."),
                _row("act-004", "L3", "Protect the IP."),
            ],
        )
        self.assertEqual(code, 1, text)
        self.assertIn("below floor 21/25", text)
        self.assertIn("warning missed-moment: act-003", text)
        self.assertTrue(text.endswith("failed"))

    def test_dev_recall_at_the_floor_passes(self) -> None:
        text, code = self._gated(
            "activation_v0.1.jsonl",
            [
                _row("act-001", "L0", "debug the loop"),
                _row("act-002", "L1", "Keep this private."),
                _row("act-003", "L2", "Protect the IP before the pilot."),
                _row("act-004", "L3", "Protect the IP."),
            ],
        )
        self.assertEqual(code, 0, text)
        self.assertIn("recall: caught=2 moments=2 floor=21/25", text)
        self.assertTrue(text.endswith("ok"))

    def test_recall_floor_uses_exact_boundary_arithmetic(self) -> None:
        self.assertTrue(RUN.recall_meets_floor(21, 25, (21, 25)))
        self.assertTrue(RUN.recall_meets_floor(42, 50, (21, 25)))
        self.assertFalse(RUN.recall_meets_floor(20, 25, (21, 25)))
        self.assertFalse(RUN.recall_meets_floor(83, 99, (21, 25)))

    def test_empty_keyword_report_has_zero_scores(self) -> None:
        lines, stats = RUN.keyword_report([], ["patent"])
        self.assertEqual(lines, [])
        self.assertEqual(
            stats,
            {"false_positive": 0, "missed": 0, "moments": 0, "caught": 0},
        )

    def test_held_out_miss_is_report_only(self) -> None:
        text, code = self._gated(
            "activation_heldout_v0.1.jsonl",
            [
                _row("hold-001", "L0", "debug the loop"),
                _row("hold-002", "L1", "Keep this private."),
                _row("hold-003", "L2", "Demo tomorrow with no protect word."),
                _row("hold-004", "L3", "Protect the IP."),
            ],
        )
        self.assertEqual(code, 0, text)
        self.assertIn("warning missed-moment: hold-003", text)
        self.assertIn("report-only", text)
        self.assertNotIn("below floor", text)
        self.assertTrue(text.endswith("ok"))

    def test_held_out_false_positive_fails(self) -> None:
        text, code = self._gated(
            "activation_heldout_v0.1.jsonl",
            [
                _row("hold-001", "L0", "Say patent in a comment"),
                _row("hold-002", "L1", "Keep this private."),
                _row("hold-003", "L2", "Protect the IP before the pilot."),
                _row("hold-004", "L3", "Protect the IP."),
            ],
        )
        self.assertEqual(code, 1, text)
        self.assertIn(
            "error: false-positive=1 in root tests/evals/activation_heldout_v0.1.jsonl",
            text,
        )

    def test_generic_l0_false_positive_fails(self) -> None:
        text, code = self._gated(
            "activation_l0_generic_v0.1.jsonl",
            [
                _row("gen-001", "L0", "Say patent in a comment"),
                _row("gen-002", "L1", "Keep this private."),
                _row("gen-003", "L2", "Protect the IP before the pilot."),
                _row("gen-004", "L3", "Protect the IP."),
            ],
        )
        self.assertEqual(code, 1, text)
        self.assertIn(
            "error: false-positive=1 in root tests/evals/activation_l0_generic_v0.1.jsonl",
            text,
        )


def _load_scan_config():
    script = ROOT / "scripts" / "scan-config.py"
    spec = importlib.util.spec_from_file_location("scan_config_tests", script)
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCAN = _load_scan_config()


def _scan_config(paths: str = "paths = [\n  'skip-me',\n]\n") -> str:
    return (
        'title = "fixture"\n'
        "[allowlist]\n"
        'description = "global"\n'
        + paths
        + "regexes = ['keep-global-regex']\n"
        "[[rules]]\n"
        'id = "one"\n'
        "[[rules.allowlists]]\n"
        "paths = ['keep-rule-path']\n"
    )


class ScanConfigTests(unittest.TestCase):
    def test_extract_rejects_missing_duplicate_and_unbounded_prefixes(self) -> None:
        with self.assertRaisesRegex(SystemExit, "prefix missing"):
            SCAN.extract_embedded_config(b"plain binary")
        with self.assertRaisesRegex(SystemExit, "not unique"):
            SCAN.extract_embedded_config(SCAN.PREFIX + b"a\x00" + SCAN.PREFIX + b"b\x00")
        with self.assertRaisesRegex(SystemExit, "not bounded"):
            SCAN.extract_embedded_config(SCAN.PREFIX + b"no nul")

    def test_extract_rejects_invalid_utf8_cleanly(self) -> None:
        with self.assertRaisesRegex(SystemExit, "not utf-8"):
            SCAN.extract_embedded_config(SCAN.PREFIX + b"\xff\x00")

    def test_extract_returns_exact_embedded_region(self) -> None:
        blob = SCAN.PREFIX + _scan_config().encode("utf-8")
        self.assertEqual(
            SCAN.extract_embedded_config(b"header" + blob + b"\x00trailer"),
            blob,
        )

    def test_single_line_global_paths_are_removed(self) -> None:
        source = _scan_config("paths = ['skip-me']\n")
        rendered = SCAN.render_config(source.encode("utf-8")).decode("utf-8")
        self.assertNotIn("skip-me", rendered)
        self.assertIn("keep-rule-path", rendered)
        self.assertIn("keep-global-regex", rendered)

    def test_malformed_rule_shapes_fail_with_a_controlled_error(self) -> None:
        source = "rules = ['bad']\n[allowlist]\npaths = ['skip']\n"
        with self.assertRaisesRegex(SystemExit, "rules must be tables"):
            SCAN.render_config(source.encode("utf-8"))

    def test_guarded_output_name_check_is_case_insensitive(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            source = root / "embedded.toml"
            source.write_bytes(_scan_config().encode("utf-8"))
            for name in (".gitleaks.toml", ".GITLEAKS.toml", ".GitLeaks-custom.toml"):
                with self.subTest(name=name):
                    with self.assertRaisesRegex(SystemExit, "guarded config name"):
                        SCAN.main(["--input", str(source), "--output", str(root / name)])

    def test_main_writes_a_normal_output_and_requires_its_directory(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            source = root / "embedded.toml"
            source.write_bytes(_scan_config().encode("utf-8"))
            output = root / "scan-config.toml"
            self.assertEqual(
                SCAN.main(["--input", str(source), "--output", str(output)]),
                0,
            )
            self.assertNotIn("skip-me", output.read_text(encoding="utf-8"))
            with self.assertRaisesRegex(SystemExit, "directory is missing"):
                SCAN.main(
                    [
                        "--input",
                        str(source),
                        "--output",
                        str(root / "missing" / "scan-config.toml"),
                    ]
                )

    def test_require_stripped_rejects_an_altered_or_dropped_rule_path(self) -> None:
        source = _scan_config().replace(
            "paths = ['keep-rule-path']\n",
            "paths = ['keep-rule-path', 'second-rule-path']\n",
        )
        kept = SCAN.strip_global_paths(source)
        SCAN._require_stripped(source, kept)
        cases = {
            "altered": kept.replace("second-rule-path", "other-rule-path"),
            "dropped": kept.replace(
                "paths = ['keep-rule-path', 'second-rule-path']\n",
                "paths = ['keep-rule-path']\n",
            ),
            "removed": kept.replace("paths = ['keep-rule-path', 'second-rule-path']\n", ""),
        }
        for label, stripped in cases.items():
            with self.subTest(label=label):
                self.assertNotEqual(stripped, kept)
                with self.assertRaisesRegex(SystemExit, "rule path lists changed"):
                    SCAN._require_stripped(source, stripped)


if __name__ == "__main__":
    unittest.main()
