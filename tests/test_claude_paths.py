"""claude.ai upload pack versus the Claude Code pack."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load {filename}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


HYGIENE = _load("check_hygiene_claude_paths", "check-hygiene.py")
BUILD = _load("build_packs_claude_paths", "build-packs.py")

_CLAUDE_AI_EXTENSIONS = (
    "when_to_use",
    "when-to-use",
    "user-invocable",
    "disable-model-invocation",
    "argument-hint",
)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


_CLAUDE_CODE_INSTALL_MARKERS = ("cp -r", "cp -R", "rsync")
_I2_SENTENCE = (
    "The name + description-only rule is for `claude-skill/` (claude.ai / Skills API); "
    "`claude-code-skill/` adds `when_to_use`."
)
_SKILL_MD_FILES = (
    "SKILL.md",
    "chatgpt-skill/SKILL.md",
    "claude-skill/SKILL.md",
    "claude-code-skill/SKILL.md",
    "cursor-skill/SKILL.md",
    "grok-skill/SKILL.md",
)
_CLAUDE_AI_ZIP_UNZIP = (
    "unzip sortic-ip-sentinel-free.zip",
    "unzip dist/sortic-ip-sentinel-free.zip",
    "unzip the claude.ai zip",
    "unzip the claude zip into claude code",
)


def _claude_ai_zip_unzip_hits(text: str) -> list[str]:
    """Needles that tell a reader to unzip the claude.ai zip. Compared lowercased."""
    lowered = text.lower()
    return [needle for needle in _CLAUDE_AI_ZIP_UNZIP if needle in lowered]


_STALE_CLAUDE_SKILL_INSTALL = (
    "cp -r claude-skill",
    "cp -R claude-skill",
    "cp -r sortic-ip-sentinel-free/claude-skill",
    "cp -R sortic-ip-sentinel-free/claude-skill",
    "rsync -a claude-skill",
    "rsync -a claude-skill/",
)


def _stale_claude_code_install_lines(text: str) -> list[str]:
    """Lines that install Claude Code from claude-skill rather than claude-code-skill."""
    stale: list[str] = []
    for line in text.splitlines():
        if any(needle in line for needle in _STALE_CLAUDE_SKILL_INSTALL):
            stale.append(line)
            continue
        if "claude-skill" not in line:
            continue
        if any(marker in line for marker in _CLAUDE_CODE_INSTALL_MARKERS):
            # Keep the older catch for a marker plus claude-skill when the
            # code pack is not the install source.
            if "claude-code-skill" not in line:
                stale.append(line)
    return stale


def _assert_no_stale_claude_code_install(text: str, rel: str) -> None:
    stale_lines = _stale_claude_code_install_lines(text)
    if stale_lines:
        raise AssertionError(
            f"{rel} points a Claude Code install at claude-skill: {stale_lines[0]}"
        )


def _folded_skill(description: str, extra: str = "") -> str:
    return (
        "---\n"
        "name: sortic-ip-sentinel-free\n"
        "description: >\n"
        f"  {description}\n"
        f"{extra}"
        "---\n"
        "body\n"
    )


class ClaudePathTests(unittest.TestCase):
    def test_claude_ai_pack_keeps_name_and_description_only(self) -> None:
        skill = ROOT / "claude-skill" / "SKILL.md"
        keys = HYGIENE.frontmatter_keys(skill)
        self.assertEqual(keys, ["name", "description"])
        self.assertEqual(HYGIENE.claude_ai_frontmatter_errors(skill), [])
        desc = HYGIENE.description_text(skill)
        self.assertLessEqual(len(desc), 1024)
        text = skill.read_text(encoding="utf-8")
        self.assertNotIn("when_to_use:", text)
        self.assertNotIn("when-to-use:", text)

    def test_claude_ai_rejects_each_extension_key(self) -> None:
        for key in _CLAUDE_AI_EXTENSIONS:
            with self.subTest(key=key):
                with tempfile.TemporaryDirectory() as raw:
                    skill = Path(raw) / "SKILL.md"
                    extra = f"{key}: planted\n"
                    if key in {"when_to_use", "when-to-use"}:
                        extra = f"{key}: >\n  Triggers: protect the IP.\n"
                    _write(skill, _folded_skill("short description", extra))
                    errors = HYGIENE.claude_ai_frontmatter_errors(skill)
                    self.assertTrue(errors, key)
                    joined = "\n".join(errors)
                    self.assertIn(key, joined)

    def test_claude_ai_description_of_1025_fails(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            skill = Path(raw) / "SKILL.md"
            _write(skill, _folded_skill("x" * 1025))
            errors = HYGIENE.claude_ai_frontmatter_errors(skill)
            self.assertTrue(any("1025" in item and "1024" in item for item in errors), errors)
            desc = HYGIENE.description_text(skill)
            self.assertEqual(len(desc), 1025)

    def test_claude_ai_description_of_1024_passes_length(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            skill = Path(raw) / "SKILL.md"
            _write(skill, _folded_skill("x" * 1024))
            errors = HYGIENE.claude_ai_frontmatter_errors(skill)
            self.assertEqual(errors, [])
            self.assertEqual(len(HYGIENE.description_text(skill)), 1024)

    def test_claude_code_pack_ships_when_to_use(self) -> None:
        skill = ROOT / "claude-code-skill" / "SKILL.md"
        keys = HYGIENE.frontmatter_keys(skill)
        self.assertEqual(keys, ["name", "description", "when_to_use"])
        self.assertEqual(HYGIENE.claude_code_frontmatter_errors(skill), [])
        desc = HYGIENE.description_text(skill)
        when = HYGIENE.folded_field(skill, "when_to_use")
        self.assertEqual(len(desc), 999)
        self.assertEqual(len(when), 522)
        self.assertEqual(len(desc) + len(when), 1521)
        self.assertLessEqual(len(desc) + len(when), 1536)
        self.assertTrue(when.startswith("Triggers:"))
        self.assertEqual(
            (ROOT / "claude-code-skill" / "LICENSE.md").read_bytes(),
            (ROOT / "LICENSE.md").read_bytes(),
        )
        self.assertTrue((ROOT / "claude-code-skill" / "README.md").is_file())
        self.assertTrue((ROOT / "claude-code-skill" / "references").is_dir())
        readme = (ROOT / "claude-code-skill" / "README.md").read_text(encoding="utf-8")
        self.assertIn("v0.5.83-free", readme)
        self.assertIn("Not legal advice. No guarantees. Free only.", readme)
        self.assertIn("UNVERIFIED / pending owner run", readme)

    def test_claude_code_rejects_missing_when_to_use(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            skill = Path(raw) / "SKILL.md"
            _write(skill, _folded_skill("short description"))
            errors = HYGIENE.claude_code_frontmatter_errors(skill)
            self.assertTrue(any("missing when_to_use" in item for item in errors), errors)

    def test_claude_code_rejects_hyphenated_when_to_use(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            skill = Path(raw) / "SKILL.md"
            extra = "when-to-use: >\n  Triggers: protect the IP.\n"
            _write(skill, _folded_skill("short description", extra))
            errors = HYGIENE.claude_code_frontmatter_errors(skill)
            joined = "\n".join(errors)
            self.assertIn("when-to-use", joined)
            self.assertIn("when_to_use", joined)

    def test_claude_code_combined_1536_passes(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            skill = Path(raw) / "SKILL.md"
            extra = "when_to_use: >\n  " + ("y" * 536) + "\n"
            _write(skill, _folded_skill("x" * 1000, extra))
            desc = HYGIENE.description_text(skill)
            when = HYGIENE.folded_field(skill, "when_to_use")
            self.assertEqual(len(desc) + len(when), 1536)
            self.assertEqual(HYGIENE.claude_code_frontmatter_errors(skill), [])

    def test_claude_code_combined_1537_fails(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            skill = Path(raw) / "SKILL.md"
            extra = "when_to_use: >\n  " + ("y" * 537) + "\n"
            _write(skill, _folded_skill("x" * 1000, extra))
            desc = HYGIENE.description_text(skill)
            when = HYGIENE.folded_field(skill, "when_to_use")
            self.assertEqual(len(desc) + len(when), 1537)
            errors = HYGIENE.claude_code_frontmatter_errors(skill)
            self.assertTrue(any("1537" in item and "1536" in item for item in errors), errors)

    def test_packs_stay_synced_with_root(self) -> None:
        completed = subprocess.run(
            [sys.executable, "scripts/sync-packs.py", "--check"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        root_body = HYGIENE.body_after_frontmatter(ROOT / "SKILL.md")
        code_body = HYGIENE.body_after_frontmatter(ROOT / "claude-code-skill" / "SKILL.md")
        self.assertEqual(code_body, root_body)
        self.assertEqual(
            HYGIENE.description_text(ROOT / "claude-code-skill" / "SKILL.md"),
            HYGIENE.description_text(ROOT / "SKILL.md"),
        )

    def test_zip_names_stay_on_the_two_claude_paths(self) -> None:
        skill = BUILD.read_skill_name(ROOT / "claude-skill")
        self.assertEqual(BUILD.zip_name("claude-skill", HYGIENE.VERSION, skill), f"{skill}.zip")
        self.assertEqual(
            BUILD.zip_name("claude-code-skill", HYGIENE.VERSION),
            f"free-ip-sentinel-claude-code-v{HYGIENE.VERSION}.zip",
        )
        members, folder = BUILD.zip_members("claude-skill", ROOT / "claude-skill")
        self.assertEqual(folder, skill)
        self.assertTrue(all(name.startswith(skill + "/") for name in members))
        code_members, code_folder = BUILD.zip_members(
            "claude-code-skill", ROOT / "claude-code-skill"
        )
        self.assertIsNone(code_folder)
        self.assertIn("SKILL.md", code_members)

    def test_docs_separate_the_two_paths(self) -> None:
        for rel in (
            "claude-skill/README.md",
            "claude-skill/SETUP.md",
            "claude-code-skill/README.md",
        ):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("claude-skill/", text, rel)
            self.assertIn("claude-code-skill/", text, rel)
            self.assertIn("sortic-ip-sentinel-free.zip", text, rel)
            self.assertIn("when_to_use", text, rel)
            self.assertIn("1,024", text, rel)
            self.assertIn("1,536", text, rel)
            self.assertIn("UNVERIFIED / pending owner run", text, rel)
            self.assertIn("~/.claude/skills/sortic-ip-sentinel-free/", text, rel)
            self.assertIn(".claude/skills/sortic-ip-sentinel-free/", text, rel)

    def test_claude_code_install_docs_use_the_code_pack(self) -> None:
        files = (
            "README.md",
            "LAUNCH.md",
            "EXEC-SUMMARY.md",
            "HITL-LUNCH.md",
            "claude-skill/README.md",
            "claude-skill/SETUP.md",
            "claude-code-skill/README.md",
        )
        stale = (
            "cp -r claude-skill ",
            "cp -r sortic-ip-sentinel-free/claude-skill ",
        )
        texts = {}
        for rel in files:
            text = (ROOT / rel).read_text(encoding="utf-8")
            texts[rel] = text
            for needle in stale:
                self.assertNotIn(needle, text, rel)
            for line in text.splitlines():
                if "cp -r" in line and "claude-skill" in line and "claude-code-skill" not in line:
                    self.fail(f"{rel} points a Claude Code cp -r install at claude-skill: {line}")
            _assert_no_stale_claude_code_install(text, rel)
            hits = _claude_ai_zip_unzip_hits(text)
            self.assertEqual(hits, [], rel)
            lowered = text.lower()
            if "unzip" in lowered and "sortic-ip-sentinel-free.zip" in text and "claude code" in lowered:
                self.fail(f"{rel} tells Claude Code to unzip the claude.ai zip")
        self.assertIn("cp -r claude-code-skill ~/.claude/skills/sortic-ip-sentinel-free", texts["README.md"])
        self.assertIn(
            "cp -r sortic-ip-sentinel-free/claude-code-skill ~/.claude/skills/sortic-ip-sentinel-free",
            texts["LAUNCH.md"],
        )
        self.assertIn(
            "cp -r claude-code-skill ~/.claude/skills/sortic-ip-sentinel-free",
            texts["EXEC-SUMMARY.md"],
        )
        self.assertIn(
            "cp -r sortic-ip-sentinel-free/claude-code-skill ~/.claude/skills/sortic-ip-sentinel-free",
            texts["claude-skill/README.md"],
        )
        self.assertIn(
            "cp -r claude-code-skill ~/.claude/skills/sortic-ip-sentinel-free",
            texts["HITL-LUNCH.md"],
        )
        self.assertIn("claude-skill/", texts["README.md"])
        self.assertIn("claude-skill/", texts["EXEC-SUMMARY.md"])
        sync = (
            "Skills enabled on a claude.ai account sync into Claude Code terminal "
            "sessions (v2.1.273+) from the claude.ai upload pack."
        )
        self.assertIn(sync, texts["LAUNCH.md"])
        self.assertIn(sync, texts["claude-skill/README.md"])
        self.assertIn("does not auto-upload", texts["LAUNCH.md"])
        self.assertIn("does not auto-upload", texts["claude-skill/README.md"])
        self.assertIn("does not auto-sync", texts["LAUNCH.md"])
        for rel in (
            "README.md",
            "LAUNCH.md",
            "claude-skill/README.md",
            "claude-skill/SETUP.md",
            "claude-code-skill/README.md",
        ):
            self.assertIn("UNVERIFIED / pending owner run", texts[rel], rel)

    def test_planted_cp_R_claude_skill_install_fails(self) -> None:
        planted = "cp -R claude-skill ~/.claude/skills/sortic-ip-sentinel-free"
        with self.assertRaises(AssertionError) as caught:
            _assert_no_stale_claude_code_install(planted, "planted")
        self.assertIn("claude-skill", str(caught.exception))
        self.assertIn("cp -R claude-skill", str(caught.exception))

    def test_planted_rsync_claude_skill_install_fails(self) -> None:
        planted = "rsync -a claude-skill/ ~/.claude/skills/sortic-ip-sentinel-free"
        with self.assertRaises(AssertionError) as caught:
            _assert_no_stale_claude_code_install(planted, "planted")
        self.assertIn("claude-skill", str(caught.exception))
        self.assertIn("rsync -a claude-skill/", str(caught.exception))

    def test_hitl_table_keeps_the_claude_code_zip_row(self) -> None:
        text = (ROOT / "HITL-LUNCH.md").read_text(encoding="utf-8")
        self.assertIn(
            "| `dist/free-ip-sentinel-claude-code-v0.5.83-free.zip` (`claude-code-skill/`) | Claude Code |",
            text,
        )
        self.assertIn("python3 scripts/build-packs.py", text)
        self.assertIn("free-ip-sentinel-chatgpt-v0.5.83-free.zip", text)
        self.assertIn("sortic-ip-sentinel-free.zip", text)
        self.assertIn("free-ip-sentinel-cursor-v0.5.83-free.zip", text)
        self.assertIn("free-ip-sentinel-grok-v0.5.83-free.zip", text)

    def test_readme_claude_code_link_uses_the_code_pack(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        claude_code_line = next(
            line for line in readme.splitlines() if line.startswith("**Claude Code.**")
        )
        self.assertIn("[`claude-code-skill/`](claude-code-skill/)", claude_code_line)
        self.assertNotIn("[`claude-skill/`](claude-skill/)", claude_code_line)
        self.assertNotIn("[`claude-skill/`](claude-code-skill/)", readme)
        claude_readme = (ROOT / "claude-skill" / "README.md").read_text(encoding="utf-8")
        claude_code_readme_line = next(
            line
            for line in claude_readme.splitlines()
            if line.startswith("**Claude Code.** Use the repo folder")
        )
        self.assertIn("`claude-code-skill/`", claude_code_readme_line)
        self.assertNotIn("`claude-skill/`", claude_code_readme_line)
        self.assertIn("free-ip-sentinel-claude-code-v0.5.83-free.zip", claude_readme)

    def test_stale_claude_skill_command_fails_even_with_code_pack_named(self) -> None:
        planted = (
            "cp -r claude-skill ~/.claude/skills/sortic-ip-sentinel-free"
            "  # not claude-code-skill"
        )
        with self.assertRaises(AssertionError) as caught:
            _assert_no_stale_claude_code_install(planted, "planted")
        self.assertIn("cp -r claude-skill", str(caught.exception))

    def test_planted_claude_code_unzip_line_fails_and_repo_docs_pass(self) -> None:
        planted = "Claude Code users: unzip the Claude zip into Claude Code."
        hits = _claude_ai_zip_unzip_hits(planted)
        self.assertTrue(hits, planted)
        self.assertIn("unzip the claude zip into claude code", hits)
        files = (
            "README.md",
            "LAUNCH.md",
            "EXEC-SUMMARY.md",
            "HITL-LUNCH.md",
            "claude-skill/README.md",
            "claude-skill/SETUP.md",
            "claude-code-skill/README.md",
        )
        for rel in files:
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertEqual(_claude_ai_zip_unzip_hits(text), [], rel)

    def test_claude_code_docs_do_not_unzip_the_claude_ai_zip(self) -> None:
        files = (
            "README.md",
            "LAUNCH.md",
            "HITL-LUNCH.md",
            "claude-skill/README.md",
            "claude-skill/SETUP.md",
            "claude-code-skill/README.md",
        )
        for rel in files:
            text = (ROOT / rel).read_text(encoding="utf-8")
            lowered = text.lower()
            self.assertNotIn("unzip sortic-ip-sentinel-free.zip", lowered, rel)
            if "claude code" in lowered:
                self.assertNotRegex(
                    text,
                    r"(?i)unzip[^\n]{0,80}sortic-ip-sentinel-free\.zip[^\n]{0,80}claude code",
                    rel,
                )

    def test_document_scan_calls_the_stale_install_helper(self) -> None:
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertGreaterEqual(source.count("_assert_no_stale_claude_code_install(text, rel)"), 2)
        scan = source.split("def test_claude_code_install_docs_use_the_code_pack", 1)[1]
        scan = scan.split("def test_planted_cp_R_claude_skill_install_fails", 1)[0]
        self.assertIn("_assert_no_stale_claude_code_install(text, rel)", scan)
        planted = {"README.md": "cp -r claude-skill ~/.claude/skills/sortic-ip-sentinel-free"}
        with self.assertRaises(AssertionError):
            _assert_no_stale_claude_code_install(planted["README.md"], "README.md")

    def test_i2_sentence_is_pinned_in_all_six_skill_files(self) -> None:
        for rel in _SKILL_MD_FILES:
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn(_I2_SENTENCE, text, rel)


if __name__ == "__main__":
    unittest.main()
