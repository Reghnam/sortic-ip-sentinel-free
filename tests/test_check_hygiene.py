"""Banned-pattern scan for scripts/check-hygiene.py.

Samples are assembled from pieces so this file does not store a banned token,
an address, a host name, or a secret value.
"""

from __future__ import annotations

import ast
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


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_hygiene_banned",
        SCRIPTS / "check-hygiene.py",
    )
    if spec is None or spec.loader is None:
        raise AssertionError("cannot load check-hygiene.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


HYGIENE = _load()

# One piece list per class. Joined text is the token the script matches.
_PAID_PARTS = {
    "card": ("str", "ipe"),
    "checkout": ("checkout.", "str", "ipe"),
    "intent": ("payment", " ", "intent"),
    "subscribe": ("subscribe", " ", "now"),
    "price": ("$", "99"),
}
_PAID_NEAR = {
    "card": "strap",
    "checkout": "checkout card",
    "intent": "payment note",
    "subscribe": "subscribe later",
    "price": "$9",
}
_SECRET_PARTS = {
    "assign": ("api_", "key="),
    "prefix": ("sk", "-"),
    "hook": ("wh", "sec"),
    "scheme": ("bear", "er "),
}
_SECRET_NEAR = {
    "assign": "".join(('"api_', 'keys": []')),
    "prefix": "prefix sk",
    "hook": "whse",
    "scheme": "bearer",
}


def _paid(kind: str) -> str:
    return "".join(_PAID_PARTS[kind]).upper()


def _secret(kind: str) -> str:
    return "".join(_SECRET_PARTS[kind]).upper()


def _share(tmp_path: Path) -> Path:
    share = tmp_path / "grok-bot-share"
    share.mkdir()
    return share


def _calls(function_name: str) -> set[str]:
    tree = ast.parse((SCRIPTS / "check-hygiene.py").read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or node.name != function_name:
            continue
        for child in ast.walk(node):
            if isinstance(child, ast.Call) and isinstance(child.func, ast.Name):
                found.add(child.func.id)
    return found


class BannedPatternTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp_path = Path(self._tmp.name)

    def _root(self, name: str) -> Path:
        root = self.tmp_path / name
        root.mkdir()
        return root

    def test_paid_fixtures_cover_every_class(self) -> None:
        self.assertEqual({_paid(kind).lower() for kind in _PAID_PARTS}, set(HYGIENE.BANNED))

    def test_secret_fixtures_cover_every_class(self) -> None:
        self.assertEqual(
            {_secret(kind).lower() for kind in _SECRET_PARTS},
            set(HYGIENE.SECRET_SHAPES),
        )

    def test_near_miss_fixtures_contain_no_banned_class(self) -> None:
        blob = "\n".join([*_PAID_NEAR.values(), *_SECRET_NEAR.values()]).lower()
        for token in (*HYGIENE.BANNED, *HYGIENE.SECRET_SHAPES):
            self.assertNotIn(token, blob)

    def test_paid_class_is_caught(self) -> None:
        for kind in _PAID_PARTS:
            with self.subTest(kind=kind):
                root = self._root(kind)
                token = _paid(kind).lower()
                (root / "SKILL.md").write_text(_paid(kind) + "\n", encoding="utf-8")
                findings = HYGIENE.scan_banned(root)
                self.assertIn(f"SKILL.md contains banned paid language: {token}", findings)

    def test_secret_class_is_caught(self) -> None:
        for kind in _SECRET_PARTS:
            with self.subTest(kind=kind):
                root = self._root(kind)
                token = _secret(kind).lower()
                tail = "Zz9" * 4
                share = _share(root)
                (share / "profile.md").write_text(_secret(kind) + tail + "\n", encoding="utf-8")
                findings = HYGIENE.scan_banned(root)
                self.assertEqual(findings, [f"profile.md contains secret-shaped token: {token}"])
                self.assertNotIn(tail, "\n".join(findings))

    def test_paid_near_miss_is_not_flagged(self) -> None:
        for kind in _PAID_PARTS:
            with self.subTest(kind=kind):
                root = self._root(kind)
                (root / "SKILL.md").write_text(_PAID_NEAR[kind] + "\n", encoding="utf-8")
                self.assertEqual(HYGIENE.scan_banned(root), [])

    def test_secret_near_miss_is_not_flagged(self) -> None:
        for kind in _SECRET_PARTS:
            with self.subTest(kind=kind):
                root = self._root(kind)
                share = _share(root)
                (share / "profile.md").write_text(_SECRET_NEAR[kind] + "\n", encoding="utf-8")
                self.assertEqual(HYGIENE.scan_banned(root), [])
                self.assertEqual(HYGIENE.banned_exit_code(root), 0)

    def test_binary_text_check_is_skipped(self) -> None:
        cases = (
            ("pixel.png", b"plain-text"),
            ("notes.txt", b"note\x00plain"),
            ("notes.md", b"\xff\xfeplain"),
        )
        for name, payload in cases:
            with self.subTest(name=name):
                root = self._root(name)
                share = _share(root)
                path = share / name
                path.write_bytes(payload)
                self.assertIsNone(HYGIENE.share_text(path))
                self.assertEqual(HYGIENE.scan_banned(root), [])
                self.assertEqual(HYGIENE.banned_exit_code(root), 0)

    def test_secret_shape_survives_binary_disguise(self) -> None:
        token = _secret("prefix")
        shape = token.lower()
        tail = "Zz9" * 4
        body = (token + tail).encode("ascii")
        header = b"\x89PNG\r\n\x1a\n"
        cases = (
            ("suffix-png", "note.png", b"plain-text\n" + body),
            ("suffix-zip", "note.zip", b"plain-text\n" + body),
            ("suffix-bin", "note.bin", b"plain-text\n" + body),
            ("nul-byte", "notes.txt", b"x\x00" + body),
            ("png-header", "graphic.dat", header + body),
        )
        for label, name, payload in cases:
            with self.subTest(case=label):
                root = self._root(label)
                share = _share(root)
                path = share / name
                path.write_bytes(payload)
                self.assertIsNone(HYGIENE.share_text(path))
                findings = HYGIENE.scan_banned(root)
                self.assertIn(f"{name} contains secret-shaped token: {shape}", findings)
                self.assertNotIn(tail, "\n".join(findings))
                self.assertEqual(HYGIENE.banned_exit_code(root), 1)

    def test_undecodable_paid_doc_is_skipped(self) -> None:
        path = self.tmp_path / "LAUNCH.md"
        path.write_bytes(b"\xff" + _paid("card").encode())
        self.assertIsNone(HYGIENE.share_text(path))
        self.assertEqual(HYGIENE.scan_banned(self.tmp_path), [])
        self.assertEqual(HYGIENE.banned_exit_code(self.tmp_path), 0)

    def test_binary_neighbor_does_not_hide_a_text_hit(self) -> None:
        text_token = _secret("scheme").lower()
        binary_token = _secret("prefix").lower()
        share = _share(self.tmp_path)
        (share / "pixel.png").write_bytes(b"\x89PNG\x00" + _secret("prefix").encode())
        (share / "profile.md").write_text(_secret("scheme") + "\n", encoding="utf-8")
        findings = HYGIENE.scan_banned(self.tmp_path)
        self.assertCountEqual(
            findings,
            [
                f"pixel.png contains secret-shaped token: {binary_token}",
                f"profile.md contains secret-shaped token: {text_token}",
            ],
        )
        self.assertEqual(HYGIENE.banned_exit_code(self.tmp_path), 1)

    def test_clean_tree_exits_zero(self) -> None:
        paid = "".join(line + "\n" for line in _PAID_NEAR.values())
        (self.tmp_path / "SKILL.md").write_text(paid, encoding="utf-8")
        (self.tmp_path / "LAUNCH.md").write_text("free notes\n", encoding="utf-8")
        share = _share(self.tmp_path)
        secret = "".join(line + "\n" for line in _SECRET_NEAR.values())
        (share / "profile.md").write_text(secret, encoding="utf-8")
        (share / "pixel.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00")
        self.assertEqual(HYGIENE.scan_banned(self.tmp_path), [])
        self.assertEqual(HYGIENE.banned_exit_code(self.tmp_path), 0)

    def test_dirty_tree_exits_one(self) -> None:
        for kind in ("card", "assign"):
            with self.subTest(kind=kind):
                root = self._root(kind)
                if kind in _PAID_PARTS:
                    (root / "SKILL.md").write_text(_paid(kind) + "\n", encoding="utf-8")
                else:
                    share = _share(root)
                    (share / "profile.md").write_text(_secret(kind) + "\n", encoding="utf-8")
                self.assertTrue(HYGIENE.scan_banned(root))
                self.assertEqual(HYGIENE.banned_exit_code(root), 1)

    def test_nested_share_secret_fails(self) -> None:
        text_token = _secret("hook")
        text_shape = text_token.lower()
        binary_token = _secret("prefix")
        binary_shape = binary_token.lower()
        share = _share(self.tmp_path)
        skill = share / "skills" / "x" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text(text_token + "\n", encoding="utf-8")
        png = share / "skills" / "x" / "img" / "pixel.png"
        png.parent.mkdir(parents=True)
        png.write_bytes(b"\x89PNG\r\n\x1a\n\x00" + binary_token.encode("ascii"))
        self.assertIsNone(HYGIENE.share_text(png))
        findings = HYGIENE.scan_banned(self.tmp_path)
        self.assertIn(f"SKILL.md contains secret-shaped token: {text_shape}", findings)
        self.assertIn(f"pixel.png contains secret-shaped token: {binary_shape}", findings)
        self.assertEqual(HYGIENE.banned_exit_code(self.tmp_path), 1)
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertNotIn(text_token, source)
        self.assertNotIn(text_shape, source)
        self.assertNotIn(binary_token, source)
        self.assertNotIn(binary_shape, source)

    def test_secret_constant_matches_the_scanner_loop(self) -> None:
        tree = ast.parse((SCRIPTS / "check-hygiene.py").read_text(encoding="utf-8"))
        definitions = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Tuple) or not node.elts:
                continue
            if not all(isinstance(elt, ast.Constant) and isinstance(elt.value, str) for elt in node.elts):
                continue
            values = tuple(elt.value for elt in node.elts)
            if values == HYGIENE.SECRET_SHAPES:
                definitions.append(values)
        self.assertEqual(definitions, [HYGIENE.SECRET_SHAPES])
        loop = None
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef) or node.name != "secret_shape_findings":
                continue
            for child in ast.walk(node):
                if isinstance(child, ast.For):
                    loop = child
        self.assertIsNotNone(loop)
        self.assertIsInstance(loop.iter, ast.Name)
        self.assertEqual(loop.iter.id, "SECRET_SHAPES")

    def test_symlink_in_share_fails(self) -> None:
        probe = self.tmp_path / "probe"
        probe.write_text("probe\n", encoding="utf-8")
        probe_link = self.tmp_path / "probe-link"
        try:
            probe_link.symlink_to(probe)
        except (OSError, NotImplementedError) as exc:
            self.skipTest("os cannot create symlinks: " + str(exc))
        probe_link.unlink()
        cases = (
            ("file", "linked.md", False, "hook"),
            ("directory", "linked-dir", True, "prefix"),
        )
        for label, name, is_dir, kind in cases:
            with self.subTest(case=label):
                root = self._root(label)
                token = _secret(kind)
                shape = token.lower()
                outside = root / "outside"
                if is_dir:
                    outside.mkdir()
                    target = outside / "note.md"
                else:
                    target = outside
                target.write_text(token + "\n", encoding="utf-8")
                share = _share(root)
                link = share / "skills" / "x" / name
                link.parent.mkdir(parents=True)
                link.symlink_to(target, target_is_directory=is_dir)
                findings = HYGIENE.scan_banned(root)
                self.assertEqual(
                    findings,
                    [f"grok-bot-share/skills/x/{name} is a symlink"],
                )
                self.assertNotIn(shape, "\n".join(findings))
                self.assertNotIn(token, "\n".join(findings))
                self.assertEqual(HYGIENE.banned_exit_code(root), 1)

    def test_share_scan_walks_every_subdirectory(self) -> None:
        tree = ast.parse((SCRIPTS / "check-hygiene.py").read_text(encoding="utf-8"))
        walks = []
        lstats = []
        link_checks = []
        share_fn = None
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef) or node.name != "share_files":
                continue
            share_fn = node
            for child in ast.walk(node):
                if isinstance(child, ast.Attribute) and child.attr == "S_ISLNK":
                    link_checks.append(child)
                func = child.func if isinstance(child, ast.Call) else None
                if not isinstance(func, ast.Attribute) or not isinstance(func.value, ast.Name):
                    continue
                if func.value.id == "os" and func.attr == "walk":
                    walks.append(child)
                if func.value.id == "os" and func.attr == "lstat":
                    lstats.append(child)
        self.assertIsNotNone(share_fn)
        self.assertEqual(len(walks), 1)
        keywords = {keyword.arg: keyword.value for keyword in walks[0].keywords}
        self.assertIsInstance(keywords.get("followlinks"), ast.Constant)
        self.assertIs(keywords["followlinks"].value, False)
        self.assertGreaterEqual(len(lstats), 1)
        self.assertGreaterEqual(len(link_checks), 1)
        self.assertIn("share_files", _calls("scan_banned"))
        self.assertIn("share_files", _calls("_hygiene"))

    def test_paid_file_list_matches_the_cli_loop(self) -> None:
        tree = ast.parse((SCRIPTS / "check-hygiene.py").read_text(encoding="utf-8"))
        found = False
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef) or node.name != "_hygiene":
                continue
            for child in ast.walk(node):
                if not isinstance(child, ast.For) or not isinstance(child.iter, ast.Tuple):
                    continue
                values = tuple(elt.value for elt in child.iter.elts if isinstance(elt, ast.Constant))
                if values == HYGIENE.PAID_LANGUAGE_FILES:
                    found = True
        self.assertTrue(found)

    def test_cli_loop_uses_the_shared_scanners(self) -> None:
        calls = _calls("_hygiene")
        secret_calls = _calls("secret_shape_findings")
        self.assertTrue({"paid_language_findings", "secret_shape_findings"} <= calls)
        self.assertNotIn("share_text", calls)
        self.assertIn("secret_scan_text", secret_calls)
        self.assertNotIn("share_text", secret_calls)


def _repo_copy(tmp: Path) -> Path:
    """Full repo copy, including ``.git``, so the CLI's tracked-file reads work."""
    dest = tmp / "repo"
    shutil.copytree(
        ROOT,
        dest,
        symlinks=True,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    return dest


def _run_hygiene(repo: Path, *, strict: bool = False) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("HYGIENE_STRICT_CHANGELOG", None)
    env.pop("IPS_EXTRA_PATTERNS_FILE", None)
    command = [sys.executable, "scripts/check-hygiene.py"]
    if strict:
        command.append("--strict-changelog")
    return subprocess.run(
        command,
        cwd=repo,
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )


def _inside(repo: Path, path: Path) -> None:
    if not path.resolve().is_relative_to(repo.resolve()):
        raise AssertionError("plant resolved outside the temp repo")


class HygieneCliBehaviourTests(unittest.TestCase):
    """Drive the CLI, which calls ``_hygiene``, against plants in a temp copy.

    A flat share scan, dropped symlink findings, or a removed share-root
    symlink branch each let one of these plants through.
    """

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp_path = Path(self._tmp.name)

    def test_cli_clean_nested_share_passes(self) -> None:
        repo = _repo_copy(self.tmp_path)
        note = repo / "grok-bot-share" / "skills" / "x" / "note.md"
        note.parent.mkdir(parents=True)
        note.write_text("nested note\n", encoding="utf-8")
        _inside(repo, note)
        completed = _run_hygiene(repo)
        blob = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 0, blob)
        self.assertIn("hygiene check OK:", completed.stdout)

    def test_cli_nested_share_secret_fails(self) -> None:
        token = _secret("assign")
        shape = token.lower()
        repo = _repo_copy(self.tmp_path)
        note = repo / "grok-bot-share" / "skills" / "x" / "note.md"
        note.parent.mkdir(parents=True)
        note.write_text(token + "\n", encoding="utf-8")
        _inside(repo, note)
        completed = _run_hygiene(repo)
        blob = completed.stdout + completed.stderr
        self.assertNotEqual(completed.returncode, 0, blob)
        self.assertIn(f"note.md contains secret-shaped token: {shape}", completed.stdout)
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertNotIn(token, source)
        self.assertNotIn(shape, source)

    def test_cli_symlink_inside_share_fails(self) -> None:
        repo = _repo_copy(self.tmp_path)
        outside = repo / "plain-note.md"
        outside.write_text("plain\n", encoding="utf-8")
        link = repo / "grok-bot-share" / "skills" / "x" / "linked.md"
        link.parent.mkdir(parents=True)
        try:
            link.symlink_to(Path("../../../plain-note.md"))
        except (OSError, NotImplementedError) as exc:
            self.skipTest("os cannot create symlinks: " + str(exc))
        _inside(repo, link)
        _inside(repo, outside)
        completed = _run_hygiene(repo)
        blob = completed.stdout + completed.stderr
        self.assertNotEqual(completed.returncode, 0, blob)
        self.assertIn("grok-bot-share/skills/x/linked.md is a symlink", completed.stdout)

    def test_cli_share_root_symlink_fails(self) -> None:
        repo = _repo_copy(self.tmp_path)
        share = repo / "grok-bot-share"
        target = repo / "share-target"
        share.rename(target)
        try:
            share.symlink_to(target.name, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest("os cannot create symlinks: " + str(exc))
        template = target / "bot-template.json"
        text = template.read_text(encoding="utf-8")
        gate = '"do_not_publish_live": true'
        self.assertIn(gate, text)
        template.write_text(text.replace(gate, '"kept_gate": true', 1), encoding="utf-8")
        token = _secret("hook")
        shape = token.lower()
        hidden = target / "skills" / "x" / "note.md"
        hidden.parent.mkdir(parents=True)
        hidden.write_text(token + "\n", encoding="utf-8")
        _inside(repo, share)
        _inside(repo, hidden)
        completed = _run_hygiene(repo)
        blob = completed.stdout + completed.stderr
        self.assertNotEqual(completed.returncode, 0, blob)
        self.assertIn("grok-bot-share is a symlink", completed.stdout)
        # The root-symlink branch must not fall through into the directory
        # gates or the nested secret scan. share_files still reports the
        # root link if that branch is removed, so the gate is the difference.
        self.assertNotIn("missing do_not_publish_live", completed.stdout)
        self.assertNotIn(f"contains secret-shaped token: {shape}", completed.stdout)
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertNotIn(token, source)
        self.assertNotIn(shape, source)

    def test_cli_pack_directory_symlink_fails(self) -> None:
        repo = _repo_copy(self.tmp_path)
        pack = repo / "claude-skill"
        target = repo / "claude-skill-renamed"
        pack.rename(target)
        try:
            pack.symlink_to(target.name, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest("os cannot create symlinks: " + str(exc))
        self.assertTrue(pack.is_symlink())
        self.assertTrue((pack / "SKILL.md").is_file())
        _inside(repo, target)
        for strict in (False, True):
            with self.subTest(strict=strict):
                completed = _run_hygiene(repo, strict=strict)
                blob = completed.stdout + completed.stderr
                self.assertEqual(completed.returncode, 1, blob)
                self.assertNotIn("Traceback", blob)
                self.assertIn("hygiene check FAILED", completed.stdout)
                self.assertIn("claude-skill is a symlink", completed.stdout)
        findings = HYGIENE.pack_dir_path_findings(repo)
        self.assertEqual(findings, ["claude-skill is a symlink"])

    def test_cli_planted_positive_claim_fails(self) -> None:
        plants = (
            ("guarantee", "We guarantee patent approval.", "claim rule guaranteed in README.md:"),
            ("verified", "Sources verified for all links.", "claim rule verified-claim in README.md:"),
        )
        for label, sentence, needle in plants:
            with self.subTest(plant=label):
                case_tmp = Path(tempfile.mkdtemp())
                self.addCleanup(lambda path=case_tmp: shutil.rmtree(path, ignore_errors=True))
                repo = _repo_copy(case_tmp)
                readme = repo / "README.md"
                original = readme.read_text(encoding="utf-8")
                readme.write_text(original + "\n" + sentence + "\n", encoding="utf-8")
                _inside(repo, readme)
                completed = _run_hygiene(repo)
                blob = completed.stdout + completed.stderr
                self.assertNotEqual(completed.returncode, 0, blob)
                self.assertIn("hygiene check FAILED", completed.stdout)
                self.assertIn(needle, completed.stdout)
                self.assertNotIn("WARNING claim allow-list", completed.stdout)

    def test_cli_strict_changelog_real_tree_has_no_claim_warnings(self) -> None:
        env = os.environ.copy()
        env.pop("HYGIENE_STRICT_CHANGELOG", None)
        env.pop("IPS_EXTRA_PATTERNS_FILE", None)
        completed = subprocess.run(
            [sys.executable, "scripts/check-hygiene.py", "--strict-changelog"],
            cwd=ROOT,
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )
        blob = completed.stdout + completed.stderr
        self.assertEqual(completed.returncode, 0, blob)
        self.assertNotIn("WARNING claim allow-list", completed.stdout)
        self.assertNotIn("claim allow-list warnings:", completed.stdout)
        self.assertIn("hygiene check OK:", completed.stdout)


def _host_read_tree(root: Path) -> None:
    (root / "docs" / "host-reads" / "archive").mkdir(parents=True)
    (root / "docs" / "host-reads.md").write_text("Public host reads.\n", encoding="utf-8")
    (root / "docs" / "host-reads" / "ROLLING.md").write_text(
        "Latest is still 0.178.0.\n", encoding="utf-8"
    )
    (root / "docs" / "host-reads" / "archive" / "2026-11.md").write_text(
        "GitHub Latest is 0.172.0.\n", encoding="utf-8"
    )


class HostReadHygieneTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        _host_read_tree(self.root)

    def test_operator_vectors_fail_with_file_line_and_phrase(self) -> None:
        samples = {
            "sidecar": "A sidecar check is not a merge.",
            "watchdog": "A watchdog red is recorded.",
            "landed ticks": "Those landed ticks stay internal.",
            "landed tick": "One landed tick stays internal.",
            "chat export": "Do not invent a chat export.",
            "chat exports": "Two chat exports stay internal.",
            "queue depth": "Do not copy a queue depth.",
            "low queue": "A low queue is not silence.",
            "writer went silent": "The writer went silent.",
            "writer is still silent": "The writer is still silent.",
            "stall flag": "The earlier stall flag stays.",
            "stall note": "A closed stall note is not a merge.",
            "not a stall": "A red check is not a stall.",
            "refill": "An unlocked successor is not a refill.",
            "credit wall": "A credit wall is not a transcript.",
            "live-loop": "Do not rewrite the live-loop rule.",
            "loop is alive": "The loop is alive.",
            "truncated automation digest": "A truncated automation digest is not a transcript.",
            "token-refresh timeout": "A token-refresh timeout is not a transcript.",
        }
        path = self.root / "docs" / "host-reads" / "ROLLING.md"
        for phrase, sentence in samples.items():
            with self.subTest(phrase=phrase):
                path.write_text(sentence + "\n", encoding="utf-8")
                findings = HYGIENE.host_read_ops_findings(self.root)
                self.assertTrue(findings, phrase)
                self.assertTrue(
                    any(
                        item.startswith("docs/host-reads/ROLLING.md:1: host-read operator phrase:")
                        and phrase in item.lower()
                        for item in findings
                    ),
                    findings,
                )

    def test_archive_and_host_reads_md_are_scanned(self) -> None:
        (self.root / "docs" / "host-reads.md").write_text(
            "Watchdog state stays out.\n", encoding="utf-8"
        )
        (self.root / "docs" / "host-reads" / "archive" / "2026-12.md").write_text(
            "plain\nA sidecar note.\n", encoding="utf-8"
        )
        findings = HYGIENE.host_read_ops_findings(self.root)
        self.assertTrue(any(item.startswith("docs/host-reads.md:1:") for item in findings))
        self.assertTrue(
            any(item.startswith("docs/host-reads/archive/2026-12.md:2:") for item in findings)
        )

    def test_ordinary_public_prose_has_zero_false_positives(self) -> None:
        prose = "\n".join(
            (
                "Install notes stay in the README.",
                "A protected lane check is hygiene, not a product.",
                "Backup is not publish; project export is owner-desk.",
                "Latest is still 0.178.0 dated 15 Dec.",
                "This curl of the public changelog returned 403.",
                "A truncated digest is not a transcript.",
                "Marketplace stays Hold. Evals stay 281.",
            )
        )
        (self.root / "docs" / "host-reads.md").write_text(prose + "\n", encoding="utf-8")
        (self.root / "docs" / "host-reads" / "ROLLING.md").write_text(prose + "\n", encoding="utf-8")
        (self.root / "docs" / "host-reads" / "archive" / "2026-11.md").write_text(
            prose + "\n", encoding="utf-8"
        )
        self.assertEqual(HYGIENE.host_read_ops_findings(self.root), [])

    def test_rolling_byte_cap_allows_40960_and_rejects_one_more(self) -> None:
        path = self.root / "docs" / "host-reads" / "ROLLING.md"
        path.write_bytes(b"a" * HYGIENE.ROLLING_BYTE_CAP)
        self.assertEqual(path.stat().st_size, 40960)
        self.assertEqual(HYGIENE.rolling_byte_cap_findings(self.root), [])
        path.write_bytes(b"a" * (HYGIENE.ROLLING_BYTE_CAP + 1))
        findings = HYGIENE.rolling_byte_cap_findings(self.root)
        self.assertEqual(len(findings), 1)
        self.assertIn("40961 bytes", findings[0])
        self.assertIn("cap 40960", findings[0])

