"""Banned-pattern scan for scripts/check-hygiene.py.

Samples are assembled from pieces so this file does not store a banned token,
an address, a host name, or a secret value.
"""

from __future__ import annotations

import ast
import importlib.util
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
