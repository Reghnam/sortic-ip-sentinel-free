"""Banned-pattern scan for scripts/check-hygiene.py.

Samples are assembled from pieces so this file does not store a banned token,
an address, a host name, or a secret value.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

try:
    import pytest
except ModuleNotFoundError:
    # unittest discover imports this module. Pytest is optional for that import.
    class _Mark:
        def parametrize(self, *_args, **_kwargs):
            def deco(fn):
                return fn

            return deco

    class _Pytest:
        mark = _Mark()

    pytest = _Pytest()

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


def test_paid_fixtures_cover_every_class() -> None:
    assert {_paid(kind).lower() for kind in _PAID_PARTS} == set(HYGIENE.BANNED)


def test_secret_fixtures_cover_every_class() -> None:
    assert {_secret(kind).lower() for kind in _SECRET_PARTS} == set(HYGIENE.SECRET_SHAPES)


def test_near_miss_fixtures_contain_no_banned_class() -> None:
    blob = "\n".join([*_PAID_NEAR.values(), *_SECRET_NEAR.values()]).lower()
    for token in (*HYGIENE.BANNED, *HYGIENE.SECRET_SHAPES):
        assert token not in blob


@pytest.mark.parametrize("kind", list(_PAID_PARTS))
def test_paid_class_is_caught(tmp_path: Path, kind: str) -> None:
    token = _paid(kind).lower()
    (tmp_path / "SKILL.md").write_text(_paid(kind) + "\n", encoding="utf-8")
    findings = HYGIENE.scan_banned(tmp_path)
    assert f"SKILL.md contains banned paid language: {token}" in findings


@pytest.mark.parametrize("kind", list(_SECRET_PARTS))
def test_secret_class_is_caught(tmp_path: Path, kind: str) -> None:
    token = _secret(kind).lower()
    tail = "Zz9" * 4
    share = _share(tmp_path)
    (share / "profile.md").write_text(_secret(kind) + tail + "\n", encoding="utf-8")
    findings = HYGIENE.scan_banned(tmp_path)
    assert findings == [f"profile.md contains secret-shaped token: {token}"]
    assert tail not in "\n".join(findings)


@pytest.mark.parametrize("kind", list(_PAID_PARTS))
def test_paid_near_miss_is_not_flagged(tmp_path: Path, kind: str) -> None:
    (tmp_path / "SKILL.md").write_text(_PAID_NEAR[kind] + "\n", encoding="utf-8")
    assert HYGIENE.scan_banned(tmp_path) == []


@pytest.mark.parametrize("kind", list(_SECRET_PARTS))
def test_secret_near_miss_is_not_flagged(tmp_path: Path, kind: str) -> None:
    share = _share(tmp_path)
    (share / "profile.md").write_text(_SECRET_NEAR[kind] + "\n", encoding="utf-8")
    assert HYGIENE.scan_banned(tmp_path) == []
    assert HYGIENE.banned_exit_code(tmp_path) == 0


@pytest.mark.parametrize(
    "name, payload",
    [
        ("pixel.png", b"plain-text"),
        ("notes.txt", b"note\x00plain"),
        ("notes.md", b"\xff\xfeplain"),
    ],
)
def test_binary_file_is_skipped(tmp_path: Path, name: str, payload: bytes) -> None:
    share = _share(tmp_path)
    secret = _secret("prefix").encode()
    path = share / name
    path.write_bytes(payload + secret)
    assert HYGIENE.share_text(path) is None
    assert HYGIENE.scan_banned(tmp_path) == []
    assert HYGIENE.banned_exit_code(tmp_path) == 0


def test_undecodable_paid_doc_is_skipped(tmp_path: Path) -> None:
    path = tmp_path / "LAUNCH.md"
    path.write_bytes(b"\xff" + _paid("card").encode())
    assert HYGIENE.share_text(path) is None
    assert HYGIENE.scan_banned(tmp_path) == []
    assert HYGIENE.banned_exit_code(tmp_path) == 0


def test_binary_neighbor_does_not_hide_a_text_hit(tmp_path: Path) -> None:
    token = _secret("scheme").lower()
    share = _share(tmp_path)
    (share / "pixel.png").write_bytes(b"\x89PNG\x00" + _secret("prefix").encode())
    (share / "profile.md").write_text(_secret("scheme") + "\n", encoding="utf-8")
    findings = HYGIENE.scan_banned(tmp_path)
    assert findings == [f"profile.md contains secret-shaped token: {token}"]
    assert HYGIENE.banned_exit_code(tmp_path) == 1


def test_clean_tree_exits_zero(tmp_path: Path) -> None:
    paid = "".join(line + "\n" for line in _PAID_NEAR.values())
    (tmp_path / "SKILL.md").write_text(paid, encoding="utf-8")
    (tmp_path / "LAUNCH.md").write_text("free notes\n", encoding="utf-8")
    share = _share(tmp_path)
    secret = "".join(line + "\n" for line in _SECRET_NEAR.values())
    (share / "profile.md").write_text(secret, encoding="utf-8")
    (share / "pixel.png").write_bytes(b"\x00" + _secret("hook").encode())
    assert HYGIENE.scan_banned(tmp_path) == []
    assert HYGIENE.banned_exit_code(tmp_path) == 0


@pytest.mark.parametrize("kind", ["card", "assign"])
def test_dirty_tree_exits_one(tmp_path: Path, kind: str) -> None:
    if kind in _PAID_PARTS:
        (tmp_path / "SKILL.md").write_text(_paid(kind) + "\n", encoding="utf-8")
    else:
        share = _share(tmp_path)
        (share / "profile.md").write_text(_secret(kind) + "\n", encoding="utf-8")
    assert HYGIENE.scan_banned(tmp_path)
    assert HYGIENE.banned_exit_code(tmp_path) == 1


def test_secret_constant_matches_the_scanner_loop() -> None:
    tree = ast.parse((SCRIPTS / "check-hygiene.py").read_text(encoding="utf-8"))
    found = None
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or node.name != "secret_shape_findings":
            continue
        for child in ast.walk(node):
            if not isinstance(child, ast.For) or not isinstance(child.iter, ast.Tuple):
                continue
            values = tuple(elt.value for elt in child.iter.elts if isinstance(elt, ast.Constant))
            if values:
                found = values
    assert found == HYGIENE.SECRET_SHAPES


def test_paid_file_list_matches_the_cli_loop() -> None:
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
    assert found


def test_cli_loop_uses_the_shared_scanners() -> None:
    tree = ast.parse((SCRIPTS / "check-hygiene.py").read_text(encoding="utf-8"))
    calls: set[str] = set()
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or node.name != "_hygiene":
            continue
        for child in ast.walk(node):
            if isinstance(child, ast.Call) and isinstance(child.func, ast.Name):
                calls.add(child.func.id)
    assert {"paid_language_findings", "secret_shape_findings", "share_text"} <= calls
