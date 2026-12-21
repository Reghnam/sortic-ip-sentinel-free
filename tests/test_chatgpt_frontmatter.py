"""ChatGPT pack frontmatter contract and Codex CLI discovery notes."""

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
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

ALLOWED = {"name", "description", "license", "metadata"}
EXTRA_KEYS = (
    "when-to-use",
    "when_to_use",
    "user-invocable",
    "disable-model-invocation",
    "argument-hint",
    "compatibility",
)
REQUIRED_KEYS = ("name", "description", "license", "metadata")


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load {filename}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


HYGIENE = _load("check_hygiene_chatgpt_frontmatter", "check-hygiene.py")
SYNC = _load("sync_packs_chatgpt_frontmatter", "sync-packs.py")


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _chatgpt_skill(
    *,
    extra: str = "",
    drop: str | None = None,
    version: str = "0.0.0-free",
) -> str:
    fields = {
        "name": "name: demo\n",
        "description": "description: >\n  fixture line\n",
        "license": "license: fixture\n",
        "metadata": f'metadata:\n  version: "{version}"\n',
    }
    if drop is not None:
        fields.pop(drop)
    return "---\n" + "".join(fields[key] for key in REQUIRED_KEYS if key in fields) + extra + "---\nbody\n"


def _extra_line(key: str) -> str:
    if key in {"when-to-use", "when_to_use"}:
        return f"{key}: >\n  Triggers: protect the IP.\n"
    return f"{key}: planted\n"


def _sync_fixture(root: Path, skill: str) -> None:
    _write(
        root / "scripts" / "check-hygiene.py",
        'VERSION = "0.0.0-free"\nPACKS = ("chatgpt-skill",)\n',
    )
    _write(
        root / "SKILL.md",
        "---\n"
        "name: demo\n"
        "description: >\n"
        "  fixture line\n"
        "---\n"
        "fixture body\n",
    )
    _write(root / "references" / "note.md", "reference fixture\n")
    _write(root / "chatgpt-skill" / "SKILL.md", skill)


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


class ChatgptFrontmatterTests(unittest.TestCase):
    def test_shipped_pack_has_exact_openai_keys(self) -> None:
        skill = ROOT / "chatgpt-skill" / "SKILL.md"
        keys = HYGIENE.frontmatter_keys(skill)
        self.assertEqual(set(keys), ALLOWED)
        self.assertEqual(HYGIENE.chatgpt_frontmatter_errors(skill), [])
        self.assertEqual(set(SYNC.chatgpt_frontmatter_keys(skill.read_text(encoding="utf-8"))), ALLOWED)
        text = skill.read_text(encoding="utf-8")
        self.assertIn('version: "0.5.83-free"', text)
        self.assertIn("short-description:", text)
        self.assertEqual(
            HYGIENE.description_text(skill),
            HYGIENE.description_text(ROOT / "SKILL.md"),
        )

    def test_hygiene_rejects_each_extra_key(self) -> None:
        for key in EXTRA_KEYS:
            with self.subTest(key=key):
                with tempfile.TemporaryDirectory() as raw:
                    skill = Path(raw) / "SKILL.md"
                    _write(skill, _chatgpt_skill(extra=_extra_line(key)))
                    errors = HYGIENE.chatgpt_frontmatter_errors(skill)
                    self.assertTrue(errors, key)
                    self.assertIn(key, "\n".join(errors))

    def test_hygiene_rejects_each_missing_required_key(self) -> None:
        for key in REQUIRED_KEYS:
            with self.subTest(key=key):
                with tempfile.TemporaryDirectory() as raw:
                    skill = Path(raw) / "SKILL.md"
                    _write(skill, _chatgpt_skill(drop=key))
                    errors = HYGIENE.chatgpt_frontmatter_errors(skill)
                    self.assertTrue(errors, key)
                    self.assertIn(key, "\n".join(errors))

    def test_sync_build_plan_rejects_each_extra_key(self) -> None:
        for key in EXTRA_KEYS:
            with self.subTest(key=key):
                with tempfile.TemporaryDirectory() as raw:
                    root = Path(raw)
                    _sync_fixture(root, _chatgpt_skill(extra=_extra_line(key)))
                    with self.assertRaises(SystemExit) as caught:
                        SYNC.build_plan(root)
                    self.assertIn(key, str(caught.exception))
                    with self.assertRaises(SystemExit) as checked:
                        SYNC.main(["--check", "--root", str(root)])
                    self.assertIn(key, str(checked.exception))

    def test_sync_build_plan_rejects_each_missing_required_key(self) -> None:
        for key in REQUIRED_KEYS:
            with self.subTest(key=key):
                with tempfile.TemporaryDirectory() as raw:
                    root = Path(raw)
                    _sync_fixture(root, _chatgpt_skill(drop=key))
                    with self.assertRaises(SystemExit) as caught:
                        SYNC.build_plan(root)
                    self.assertIn(key, str(caught.exception))
                    with self.assertRaises(SystemExit) as checked:
                        SYNC.main(["--check", "--root", str(root)])
                    self.assertIn(key, str(checked.exception))

    def test_sync_check_fails_closed_on_planted_extra_key(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _sync_fixture(root, _chatgpt_skill())
            self.assertEqual(SYNC.main(["--root", str(root)]), 0)
            skill = root / "chatgpt-skill" / "SKILL.md"
            text = skill.read_text(encoding="utf-8")
            skill.write_text(
                text.replace("license: fixture\n", "license: fixture\ncompatibility: planted\n", 1),
                encoding="utf-8",
            )
            completed = subprocess.run(
                [sys.executable, str(SCRIPTS / "sync-packs.py"), "--check", "--root", str(root)],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
            )
            blob = completed.stdout + completed.stderr
            self.assertNotEqual(completed.returncode, 0, blob)
            self.assertIn("compatibility", blob)

    def test_hygiene_cli_rejects_planted_chatgpt_extra_key(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            repo = _repo_copy(Path(raw))
            skill = repo / "chatgpt-skill" / "SKILL.md"
            text = skill.read_text(encoding="utf-8")
            planted = text.replace(
                "license:",
                "compatibility: planted\nlicense:",
                1,
            )
            self.assertNotEqual(planted, text)
            skill.write_text(planted, encoding="utf-8")
            completed = _run_hygiene(repo)
            blob = completed.stdout + completed.stderr
            self.assertNotEqual(completed.returncode, 0, blob)
            self.assertIn("chatgpt-skill frontmatter extra keys", completed.stdout)
            self.assertIn("compatibility", completed.stdout)

    def test_readme_notes_cover_codex_cli_0176_discovery(self) -> None:
        needles = (
            "0.176.0",
            "$sortic-ip-sentinel-free",
            "/skills",
            "omit_skill_descriptions = false",
            "~/.codex/config.toml",
            "restart",
        )
        for rel in ("chatgpt-skill/README.md", "README.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            lowered = text.lower()
            for needle in needles:
                haystack = lowered if needle == "restart" else text
                self.assertIn(needle if needle != "restart" else "restart", haystack, rel)


if __name__ == "__main__":
    unittest.main()
