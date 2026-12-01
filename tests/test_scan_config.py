"""Error handling and boundary coverage for the scan-config generator."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "scan-config.py"


def _load():
    spec = importlib.util.spec_from_file_location("scan_config_tests", SCRIPT)
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCAN = _load()


def _config(paths: str = "paths = [\n  'skip-me',\n]\n") -> str:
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
        blob = SCAN.PREFIX + _config().encode("utf-8")
        self.assertEqual(
            SCAN.extract_embedded_config(b"header" + blob + b"\x00trailer"),
            blob,
        )

    def test_single_line_global_paths_are_removed(self) -> None:
        source = _config("paths = ['skip-me']\n")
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
            source.write_bytes(_config().encode("utf-8"))
            for name in (".gitleaks.toml", ".GITLEAKS.toml", ".GitLeaks-custom.toml"):
                with self.subTest(name=name):
                    with self.assertRaisesRegex(SystemExit, "guarded config name"):
                        SCAN.main(["--input", str(source), "--output", str(root / name)])

    def test_main_writes_a_normal_output_and_requires_its_directory(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            source = root / "embedded.toml"
            source.write_bytes(_config().encode("utf-8"))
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


if __name__ == "__main__":
    unittest.main()
