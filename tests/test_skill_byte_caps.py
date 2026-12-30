"""Per-file SKILL.md byte caps in scripts/check-hygiene.py."""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SKILL_PATHS = (
    "SKILL.md",
    "chatgpt-skill/SKILL.md",
    "claude-skill/SKILL.md",
    "claude-code-skill/SKILL.md",
    "cursor-skill/SKILL.md",
    "grok-skill/SKILL.md",
)


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_hygiene_skill_byte_caps",
        SCRIPTS / "check-hygiene.py",
    )
    if spec is None or spec.loader is None:
        raise AssertionError("cannot load check-hygiene.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


HYGIENE = _load()


def _write_capped_files(root: Path, *, sizes: dict[str, int] | None = None) -> None:
    for rel, cap in HYGIENE.SKILL_MD_BYTE_CAPS.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        size = cap if sizes is None else sizes.get(rel, cap)
        path.write_bytes(b"a" * size)


def _repo_copy(tmp: Path) -> Path:
    dest = tmp / "repo"
    shutil.copytree(
        ROOT,
        dest,
        symlinks=True,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    return dest


def _run_hygiene(repo: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("HYGIENE_STRICT_CHANGELOG", None)
    env.pop("IPS_EXTRA_PATTERNS_FILE", None)
    return subprocess.run(
        [sys.executable, "scripts/check-hygiene.py"],
        cwd=repo,
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )


class SkillByteCapTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_cap_keys_equal_the_six_skill_paths(self) -> None:
        self.assertEqual(set(HYGIENE.SKILL_MD_BYTE_CAPS), set(SKILL_PATHS))
        self.assertEqual(len(HYGIENE.SKILL_MD_BYTE_CAPS), 6)

    def test_at_cap_passes(self) -> None:
        _write_capped_files(self.root)
        self.assertEqual(HYGIENE.skill_md_byte_cap_findings(self.root), [])

    def test_cap_plus_one_fails_with_file_bytes_and_cap(self) -> None:
        for rel, cap in HYGIENE.SKILL_MD_BYTE_CAPS.items():
            with self.subTest(path=rel):
                case = Path(tempfile.mkdtemp())
                self.addCleanup(lambda path=case: shutil.rmtree(path, ignore_errors=True))
                _write_capped_files(case, sizes={rel: cap + 1})
                findings = HYGIENE.skill_md_byte_cap_findings(case)
                self.assertEqual(
                    findings,
                    [f"{rel} is {cap + 1} bytes (cap {cap})"],
                )

    def test_missing_file_fails_closed(self) -> None:
        for rel in SKILL_PATHS:
            with self.subTest(path=rel):
                case = Path(tempfile.mkdtemp())
                self.addCleanup(lambda path=case: shutil.rmtree(path, ignore_errors=True))
                _write_capped_files(case)
                (case / rel).unlink()
                findings = HYGIENE.skill_md_byte_cap_findings(case)
                self.assertEqual(findings, [f"{rel} is missing"])

    def test_real_repo_passes(self) -> None:
        self.assertEqual(HYGIENE.skill_md_byte_cap_findings(ROOT), [])
        completed = subprocess.run(
            [sys.executable, "scripts/check-hygiene.py", "--strict-changelog"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        blob = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 0, blob)
        self.assertIn("hygiene check OK:", completed.stdout)

    def test_cli_grown_skill_exits_nonzero_with_cap_message(self) -> None:
        repo = _repo_copy(self.root)
        path = repo / "grok-skill" / "SKILL.md"
        path.write_bytes(path.read_bytes() + b"x")
        cap = HYGIENE.SKILL_MD_BYTE_CAPS["grok-skill/SKILL.md"]
        size = path.stat().st_size
        self.assertEqual(size, cap + 1)
        completed = _run_hygiene(repo)
        blob = completed.stdout + completed.stderr
        self.assertNotEqual(completed.returncode, 0, blob)
        self.assertIn("hygiene check FAILED", completed.stdout)
        self.assertIn(f"grok-skill/SKILL.md is {size} bytes (cap {cap})", completed.stdout)
