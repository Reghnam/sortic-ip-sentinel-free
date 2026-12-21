"""Host-read pull request path scope. Fixture diffs and workflow pins."""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
WORKFLOW = ROOT / ".github" / "workflows" / "host-read-scope.yml"
SCRIPT = SCRIPTS / "check-host-read-scope.py"


def _load():
    spec = importlib.util.spec_from_file_location("check_host_read_scope", SCRIPT)
    if spec is None or spec.loader is None:
        raise AssertionError("cannot load check-host-read-scope.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


SCOPE = _load()


def _git(root: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise AssertionError(completed.stderr or completed.stdout)
    return completed.stdout.strip()


def _init_repo(root: Path) -> None:
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "scope@localhost")
    _git(root, "config", "user.name", "scope")
    (root / "README.md").write_text("base\n", encoding="utf-8")
    docs = root / "docs" / "host-reads" / "archive"
    docs.mkdir(parents=True)
    (root / "docs" / "host-reads.md").write_text("reads\n", encoding="utf-8")
    (root / "docs" / "host-reads" / "ROLLING.md").write_text("rolling\n", encoding="utf-8")
    (docs / "2026-11.md").write_text("archive\n", encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "base")


def _commit_all(root: Path, message: str) -> str:
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", message)
    return _git(root, "rev-parse", "HEAD")


def _run_cli(root: Path, head_ref: str, base: str, head: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["HEAD_REF"] = head_ref
    env["BASE_SHA"] = base
    env["HEAD_SHA"] = head
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root)],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


class HostReadScopeTests(unittest.TestCase):
    def test_allowlisted_paths_pass(self) -> None:
        allowed = (
            "docs/host-reads.md",
            "docs/host-reads/ROLLING.md",
            "docs/host-reads/archive/2026-11.md",
            "docs/host-reads/archive/2026-12.md",
        )
        for path in allowed:
            with self.subTest(path=path):
                self.assertIsNone(SCOPE.path_error(path))

    def test_allowlisted_fixture_diff_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo(root)
            base = _git(root, "rev-parse", "HEAD")
            (root / "docs" / "host-reads.md").write_text("reads updated\n", encoding="utf-8")
            (root / "docs" / "host-reads" / "ROLLING.md").write_text("rolling updated\n", encoding="utf-8")
            (root / "docs" / "host-reads" / "archive" / "2026-12.md").write_text(
                "december\n", encoding="utf-8"
            )
            head = _commit_all(root, "host read")
            errors = SCOPE.scope_errors(
                root,
                head_ref="cursor/host-read-daily",
                base_sha=base,
                head_sha=head,
            )
            self.assertEqual(errors, [])
            result = _run_cli(root, "host-read-daily", base, head)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("host-read scope check OK", result.stdout)

    def test_extra_added_path_fails_closed(self) -> None:
        self._assert_extra_path_fails("added", self._add_readme)

    def test_extra_modified_path_fails_closed(self) -> None:
        self._assert_extra_path_fails("modified", self._modify_readme)

    def test_extra_deleted_path_fails_closed(self) -> None:
        self._assert_extra_path_fails("deleted", self._delete_readme)

    def test_extra_renamed_path_fails_closed(self) -> None:
        self._assert_extra_path_fails("renamed", self._rename_readme)

    def test_path_traversal_fails_closed(self) -> None:
        self.assertIsNotNone(SCOPE.path_error("docs/host-reads/archive/../ROLLING.md"))
        self.assertIsNotNone(SCOPE.path_error("docs/host-reads/../host-reads.md"))
        self.assertIsNotNone(SCOPE.path_error("docs/host-reads/archive/nested/note.md"))
        self.assertIsNotNone(SCOPE.path_error("docs/host-reads/archive/note.txt"))

    def test_rename_out_of_allowlist_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo(root)
            base = _git(root, "rev-parse", "HEAD")
            _git(
                root,
                "mv",
                "docs/host-reads/ROLLING.md",
                "docs/rolling-moved.md",
            )
            head = _commit_all(root, "rename out")
            errors = SCOPE.scope_errors(
                root,
                head_ref="cursor/host-read-rename",
                base_sha=base,
                head_sha=head,
            )
            self.assertTrue(errors)
            self.assertTrue(any("docs/rolling-moved.md" in item for item in errors))
            result = _run_cli(root, "cursor/host-read-rename", base, head)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("host-read scope check FAILED", result.stdout)

    def test_rename_into_allowlist_from_outside_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo(root)
            base = _git(root, "rev-parse", "HEAD")
            _git(root, "mv", "README.md", "docs/host-reads/archive/from-readme.md")
            head = _commit_all(root, "rename in")
            errors = SCOPE.scope_errors(
                root,
                head_ref="host-read-rename-in",
                base_sha=base,
                head_sha=head,
            )
            self.assertTrue(any("README.md" in item for item in errors))

    def test_symlink_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo(root)
            base = _git(root, "rev-parse", "HEAD")
            target = root / "docs" / "host-reads" / "archive" / "2026-11.md"
            link = root / "docs" / "host-reads" / "archive" / "link.md"
            link.symlink_to(target.name)
            head = _commit_all(root, "symlink")
            errors = SCOPE.scope_errors(
                root,
                head_ref="cursor/host-read-symlink",
                base_sha=base,
                head_sha=head,
            )
            self.assertTrue(any("symlink" in item for item in errors), errors)

    def test_empty_diff_on_host_read_branch_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo(root)
            sha = _git(root, "rev-parse", "HEAD")
            errors = SCOPE.scope_errors(
                root,
                head_ref="cursor/host-read-empty",
                base_sha=sha,
                head_sha=sha,
            )
            self.assertTrue(errors)
            self.assertTrue(any("empty" in item for item in errors), errors)

    def test_failed_git_diff_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo(root)
            sha = _git(root, "rev-parse", "HEAD")
            missing = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
            errors = SCOPE.scope_errors(
                root,
                head_ref="cursor/host-read-missing",
                base_sha=missing,
                head_sha=sha,
            )
            self.assertTrue(errors)
            self.assertTrue(any("git diff failed" in item for item in errors), errors)

    def test_unparseable_status_fails_closed(self) -> None:
        with self.assertRaises(ValueError):
            SCOPE.parse_name_status(b"")
        with self.assertRaises(ValueError):
            SCOPE.parse_name_status(b"not-a-status\0docs/host-reads.md\0")
        with self.assertRaises(ValueError):
            SCOPE.parse_name_status(b"R100\0docs/host-reads.md\0")

    def test_non_host_read_branch_exits_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo(root)
            base = _git(root, "rev-parse", "HEAD")
            (root / "README.md").write_text("changed\n", encoding="utf-8")
            head = _commit_all(root, "normal pr")
            errors = SCOPE.scope_errors(
                root,
                head_ref="cursor/p0-1-host-read-gate-rolling-cap",
                base_sha=base,
                head_sha=head,
            )
            self.assertEqual(errors, [])
            result = _run_cli(root, "cursor/ordinary-change", base, head)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("skipped", result.stdout)

    def test_host_read_ref_matching(self) -> None:
        self.assertTrue(SCOPE.is_host_read_ref("cursor/host-read-17-dec"))
        self.assertTrue(SCOPE.is_host_read_ref("host-read-17-dec"))
        self.assertFalse(SCOPE.is_host_read_ref("cursor/host-reads"))
        self.assertFalse(SCOPE.is_host_read_ref("cursor/p0-1-host-read-gate-rolling-cap"))
        self.assertFalse(SCOPE.is_host_read_ref(""))

    def _add_readme(self, root: Path) -> None:
        (root / "NOTES.md").write_text("extra\n", encoding="utf-8")

    def _modify_readme(self, root: Path) -> None:
        (root / "README.md").write_text("changed\n", encoding="utf-8")

    def _delete_readme(self, root: Path) -> None:
        (root / "README.md").unlink()

    def _rename_readme(self, root: Path) -> None:
        _git(root, "mv", "README.md", "README-moved.md")

    def _assert_extra_path_fails(self, label: str, mutate) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo(root)
            base = _git(root, "rev-parse", "HEAD")
            (root / "docs" / "host-reads.md").write_text("reads updated\n", encoding="utf-8")
            mutate(root)
            head = _commit_all(root, label)
            errors = SCOPE.scope_errors(
                root,
                head_ref="cursor/host-read-extra",
                base_sha=base,
                head_sha=head,
            )
            self.assertTrue(errors, label)
            result = _run_cli(root, "cursor/host-read-extra", base, head)
            self.assertNotEqual(result.returncode, 0, label)
            self.assertIn("FAILED", result.stdout)


class HostReadScopeWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = WORKFLOW.read_text(encoding="utf-8")

    def test_pull_request_only(self) -> None:
        self.assertIn("name: host-read-scope", self.text)
        self.assertIn("pull_request:", self.text)
        self.assertNotIn("pull_request_target:", self.text)
        self.assertNotIn("push:", self.text)
        self.assertNotIn("workflow_dispatch:", self.text)
        self.assertNotIn("workflow_run:", self.text)

    def test_contents_read_is_the_only_permission(self) -> None:
        self.assertIn("permissions:", self.text)
        self.assertIn("contents: read", self.text)
        self.assertEqual(self.text.count("contents:"), 1)
        self.assertNotIn("secrets.", self.text)
        self.assertNotIn("issues: write", self.text)
        self.assertNotIn("pull-requests:", self.text)

    def test_actions_are_pinned_to_full_shas(self) -> None:
        uses = re.findall(r"uses:\s*(\S+)", self.text)
        at = chr(64)
        checkout = "3d3c42e5aac5ba805825da76410c181273ba90b1"
        setup = "6d4fd22b20465ccc0f7354476588e8df7c9ca0e0"
        self.assertEqual(
            uses,
            ["actions/checkout" + at + checkout, "actions/setup-python" + at + setup],
        )
        for item in uses:
            self.assertRegex(item, re.escape(at) + r"[0-9a-f]{40}$")
            self.assertNotIn(at + "main", item)
            self.assertNotIn(at + "master", item)
            self.assertNotRegex(item, re.escape(at) + r"v\d")
        self.assertIn("# v7.0.1", self.text)
        self.assertIn("# v7.1.0", self.text)
        self.assertIn("persist-credentials: false", self.text)
        self.assertIn("fetch-depth: 0", self.text)

    def test_run_script_does_not_inline_github_expressions(self) -> None:
        self.assertIn("HEAD_REF: ${{ github.head_ref }}", self.text)
        self.assertIn("BASE_SHA: ${{ github.event.pull_request.base.sha }}", self.text)
        self.assertIn("HEAD_SHA: ${{ github.event.pull_request.head.sha }}", self.text)
        self.assertIn("python3 scripts/check-host-read-scope.py", self.text)
        run_lines = [
            line.strip()
            for line in self.text.splitlines()
            if line.strip().startswith("run:")
        ]
        self.assertEqual(run_lines, ["run: python3 scripts/check-host-read-scope.py"])
        for line in run_lines:
            self.assertNotIn("${{", line)

    def test_workflow_has_no_continue_on_error_or_write(self) -> None:
        self.assertNotIn("continue-on-error", self.text)
        self.assertNotIn("git push", self.text)
        self.assertNotIn("upload-artifact", self.text)
        self.assertIn("timeout-minutes:", self.text)
        self.assertIn("ubuntu-latest", self.text)
        self.assertIn('python-version: "3.12"', self.text)


if __name__ == "__main__":
    unittest.main()
