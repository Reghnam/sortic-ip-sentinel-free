"""Pack sync copies body, references, and knowledge, and stamps edition slots."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_sync():
    spec = importlib.util.spec_from_file_location("sync_packs", ROOT / "scripts" / "sync-packs.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["sync_packs"] = module
    spec.loader.exec_module(module)
    return module


SYNC = _load_sync()
SOURCE_PACK_DIRS = {
    "claude-skill",
    "cursor-skill",
    "grok-skill",
    "chatgpt-skill",
    "openai-gpt-package",
}


def _eval_headings(root: Path) -> int:
    return (root / "references" / "evals.md").read_text(encoding="utf-8").count("## Eval ")


def _knowledge_copies(root: Path) -> int:
    names = {path.name for path in (root / "references").iterdir() if path.is_file()}
    knowledge = root / "openai-gpt-package" / "knowledge"
    if not knowledge.is_dir():
        return 0
    return sum(1 for path in knowledge.iterdir() if path.is_file() and path.name in names)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fixture(tmp: Path) -> None:
    _write(
        tmp / "scripts" / "check-hygiene.py",
        'VERSION = "0.5.48-free"\nPACKS = ("chatgpt-skill",)\n',
    )
    _write(
        tmp / "SKILL.md",
        "---\n"
        "name: demo\n"
        "description: >\n"
        "  alpha line\n"
        "  beta line\n"
        'version: "0.5.47-free"\n'
        "---\n"
        "# Demo Free Edition (v0.5.47-free)\n"
        "\n"
        "Body from root.\n"
        "Mailed pack v0.5.25-free is stale.\n",
    )
    _write(tmp / "references" / "note.md", "hello root\n")
    _write(
        tmp / "references" / "headless-hygiene-package.md",
        '"edition": "0.5.47-free"\n',
    )
    _write(
        tmp / "chatgpt-skill" / "SKILL.md",
        "---\n"
        "name: demo\n"
        "description: >\n"
        "  old line\n"
        'version: "0.5.47-free"\n'
        "extra: keep\n"
        "---\n"
        "old body\n",
    )
    _write(tmp / "chatgpt-skill" / "references" / "note.md", "old note\n")
    _write(tmp / "chatgpt-skill" / "references" / "extra.md", "drop me\n")
    _write(
        tmp / "chatgpt-skill" / "README.md",
        "# Host pack v0.5.47-free\n",
    )
    _write(tmp / "openai-gpt-package" / "knowledge" / "note.md", "old knowledge\n")
    _write(tmp / "openai-gpt-package" / "knowledge" / "other.md", "keep me\n")
    _write(tmp / "CHANGELOG.md", "## [0.5.47-free]\nkept\n")
    _write(tmp / "LICENSE.md", "# License Notice (v0.5.1-free)\n")
    _write(
        tmp / "README.md",
        "# Demo\n\nhygiene sentinel (**v0.5.47-free**).\n- slogan (v0.5.47-free)\n",
    )


class SyncPackTests(unittest.TestCase):
    def test_sync_updates_slots_and_is_idempotent(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _fixture(root)
            before = SYNC.main(["--check", "--root", str(root)])
            self.assertEqual(before, 1)
            wrote = SYNC.main(["--root", str(root)])
            self.assertEqual(wrote, 0)
            skill = (root / "chatgpt-skill" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("Body from root.", skill)
            self.assertIn("alpha line", skill)
            self.assertIn("extra: keep", skill)
            self.assertIn('version: "0.5.48-free"', skill)
            self.assertIn("Free Edition (v0.5.48-free)", skill)
            self.assertIn("v0.5.25-free is stale", skill)
            self.assertEqual(
                (root / "chatgpt-skill" / "references" / "note.md").read_text(encoding="utf-8"),
                "hello root\n",
            )
            self.assertFalse((root / "chatgpt-skill" / "references" / "extra.md").exists())
            self.assertEqual(
                (root / "references" / "headless-hygiene-package.md").read_text(encoding="utf-8"),
                '"edition": "0.5.48-free"\n',
            )
            self.assertEqual(
                (root / "openai-gpt-package" / "knowledge" / "note.md").read_text(encoding="utf-8"),
                "hello root\n",
            )
            self.assertEqual(
                (root / "openai-gpt-package" / "knowledge" / "other.md").read_text(encoding="utf-8"),
                "keep me\n",
            )
            self.assertEqual((root / "CHANGELOG.md").read_text(encoding="utf-8"), "## [0.5.47-free]\nkept\n")
            self.assertIn("0.5.1-free", (root / "LICENSE.md").read_text(encoding="utf-8"))
            readme = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("v0.5.48-free", readme)
            self.assertIn("v0.5.48-free", (root / "chatgpt-skill" / "README.md").read_text(encoding="utf-8"))
            again = SYNC.main(["--check", "--root", str(root)])
            self.assertEqual(again, 0)
            second = SYNC.main(["--root", str(root)])
            self.assertEqual(second, 0)
            self.assertEqual(SYNC.build_plan(root).diffs(), [])

    def test_disagreeing_slots_stop(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _fixture(root)
            skill = (root / "SKILL.md").read_text(encoding="utf-8")
            skill = skill.replace('version: "0.5.47-free"', 'version: "0.5.40-free"', 1)
            (root / "SKILL.md").write_text(skill, encoding="utf-8")
            head = (root / "references" / "headless-hygiene-package.md").read_text(encoding="utf-8")
            head = head.replace("0.5.47-free", "0.5.41-free")
            (root / "references" / "headless-hygiene-package.md").write_text(head, encoding="utf-8")
            with self.assertRaises(SystemExit):
                SYNC.build_plan(root)

    def test_split_skill_keeps_dashes_inside_frontmatter(self) -> None:
        text = (
            "---\n"
            "name: demo\n"
            "description: >\n"
            "  a --- token stays in frontmatter\n"
            "note: keep\n"
            "---\n"
            "body keeps a --- token too\n"
        )
        front, body = SYNC.split_skill(text)
        self.assertIn("a --- token stays in frontmatter", front)
        self.assertIn("note: keep", front)
        self.assertEqual(body, "\nbody keeps a --- token too\n")
        self.assertEqual(front + body, text)
        real = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        real_front, real_body = SYNC.split_skill(real)
        self.assertEqual(real_front + real_body, real)

    def test_setup_md_outside_claude_is_removed(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _fixture(root)
            _write(root / "chatgpt-skill" / "SETUP.md", "paste\n")
            plan = SYNC.build_plan(root)
            self.assertIn("chatgpt-skill/SETUP.md", plan.deletes)
            self.assertNotIn("chatgpt-skill/SETUP.md", plan.writes)
            SYNC.apply_plan(root, plan)
            self.assertFalse((root / "chatgpt-skill" / "SETUP.md").exists())
            self.assertEqual(SYNC.main(["--check", "--root", str(root)]), 0)

    def test_real_tree_check_is_clean(self) -> None:
        plan = SYNC.build_plan(ROOT)
        self.assertEqual(plan.diffs(), [])
        self.assertTrue((ROOT / "claude-skill" / "SETUP.md").is_file())
        for pack in plan.packs:
            if pack == "claude-skill":
                continue
            self.assertFalse((ROOT / pack / "SETUP.md").exists())
        self.assertEqual(plan.version, SYNC.read_version(ROOT))
        self.assertEqual(len(plan.packs), len(SYNC.read_packs(ROOT)))
        self.assertEqual(plan.knowledge_count, _knowledge_copies(ROOT))
        code = SYNC.main(["--check", "--root", str(ROOT)])
        self.assertEqual(code, 0)

    def test_invalid_pack_name_is_rejected_before_write(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _fixture(root)
            hygiene = (root / "scripts" / "check-hygiene.py").read_text(encoding="utf-8")
            hygiene = hygiene.replace(
                'PACKS = ("chatgpt-skill",)',
                'PACKS = ("Bad-Name",)',
            )
            (root / "scripts" / "check-hygiene.py").write_text(hygiene, encoding="utf-8")
            dest = root / "Bad-Name"
            dest.mkdir()
            (dest / "SKILL.md").write_text(
                (root / "chatgpt-skill" / "SKILL.md").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            before = (dest / "SKILL.md").read_text(encoding="utf-8")
            with self.assertRaises(SystemExit) as caught:
                SYNC.main(["--root", str(root)])
            self.assertIn("pack name must match", str(caught.exception))
            self.assertEqual((dest / "SKILL.md").read_text(encoding="utf-8"), before)
            self.assertTrue((root / "chatgpt-skill" / "references" / "extra.md").is_file())

    def test_hygiene_still_reports_current_edition(self) -> None:
        completed = subprocess.run(
            [sys.executable, "scripts/check-hygiene.py"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        version = SYNC.read_version(ROOT)
        evals = _eval_headings(ROOT)
        self.assertIn(f"hygiene check OK: {version}", completed.stdout)
        self.assertIn(f"{evals} evals", completed.stdout)


class SyncPackEdgeCaseTests(unittest.TestCase):
    def test_pack_manifest_rejects_path_traversal_before_tree_access(self) -> None:
        entries = ("../escape-skill", "nested/escape-skill", r"..\escape-skill", "/escape-skill")
        for entry in entries:
            with self.subTest(entry=entry), tempfile.TemporaryDirectory() as raw:
                base = Path(raw)
                root = base / "repo"
                marker = base / "marker.txt"
                marker.write_text("unchanged\n", encoding="utf-8")
                _write(
                    root / "scripts" / "check-hygiene.py",
                    f'VERSION = "0.0.0-free"\nPACKS = ("{entry}",)\n',
                )
                message = re.escape("pack name must match ^[a-z0-9-]+-skill$")
                with self.assertRaisesRegex(SystemExit, message):
                    SYNC.build_plan(root)
                self.assertEqual(marker.read_text(encoding="utf-8"), "unchanged\n")
                self.assertFalse((root / "SKILL.md").exists())

    def test_sync_reports_required_missing_files(self) -> None:
        cases = (
            ("root-skill", "root SKILL.md is missing"),
            ("references", "references/ is missing"),
            ("pack-skill", "chatgpt-skill/SKILL.md is missing"),
        )
        for missing, message in cases:
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as raw:
                root = Path(raw) / "repo"
                _fixture(root)
                if missing == "root-skill":
                    (root / "SKILL.md").unlink()
                elif missing == "references":
                    for path in (root / "references").iterdir():
                        path.unlink()
                    (root / "references").rmdir()
                else:
                    (root / "chatgpt-skill" / "SKILL.md").unlink()
                with self.assertRaisesRegex(SystemExit, re.escape(message)):
                    SYNC.build_plan(root)

    def test_plan_diff_output_is_stably_sorted(self) -> None:
        plan = SYNC.Plan(
            version="0.0.0-free",
            packs=("demo-skill",),
            ref_names=("note.md",),
            knowledge_count=0,
            writes={"z.txt": b"z", "a.txt": b"a"},
            deletes=["demo-skill/references/z.md", "demo-skill/references/a.md"],
        )
        expected = [
            "drift: a.txt",
            "drift: z.txt",
            "delete: demo-skill/references/a.md (absent from root references/)",
            "delete: demo-skill/references/z.md (absent from root references/)",
        ]
        reversed_plan = SYNC.Plan(
            version=plan.version,
            packs=plan.packs,
            ref_names=plan.ref_names,
            knowledge_count=plan.knowledge_count,
            writes=dict(reversed(tuple(plan.writes.items()))),
            deletes=list(reversed(plan.deletes)),
        )
        self.assertEqual(plan.diffs(), expected)
        self.assertEqual(reversed_plan.diffs(), expected)

    def test_all_distribution_source_directories_are_checked(self) -> None:
        skill_packs = set(SYNC.read_packs(ROOT))
        self.assertEqual(skill_packs | {"openai-gpt-package"}, SOURCE_PACK_DIRS)
        self.assertTrue(all((ROOT / name).is_dir() for name in SOURCE_PACK_DIRS))
        references = {
            path.name: path.read_bytes()
            for path in (ROOT / "references").iterdir()
            if path.is_file()
        }
        knowledge = ROOT / "openai-gpt-package" / "knowledge"
        synced = [path for path in knowledge.iterdir() if path.is_file() and path.name in references]
        self.assertTrue(synced)
        self.assertEqual(
            {path.name: path.read_bytes() for path in synced},
            {path.name: references[path.name] for path in synced},
        )


if __name__ == "__main__":
    unittest.main()
