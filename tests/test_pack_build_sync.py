"""Deterministic pack archives, missing inputs, and manifest traversal.

Fixtures stay inside a temporary directory. Payloads are generic and are
not host paths.
"""

from __future__ import annotations

import importlib.util
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import headless_pointer  # noqa: E402

SOURCE_DIRS = (
    "claude-skill",
    "claude-code-skill",
    "cursor-skill",
    "grok-skill",
    "chatgpt-skill",
    "openai-gpt-package",
)
SKILL_PACKS = (
    "claude-skill",
    "claude-code-skill",
    "cursor-skill",
    "grok-skill",
    "chatgpt-skill",
)
MANIFEST_PAYLOADS = (
    "../escape-skill",
    "nested/escape-skill",
    "..\\escape-skill",
    "/escape-skill",
    "..-skill",
)
SKILL_NAME_PAYLOADS = (
    "../escape",
    "nested/escape",
    "..\\escape",
    "/escape",
    ".",
    "..",
)
PACK_NAME_MESSAGE = re.escape("pack name must match ^[a-z0-9-]+-skill$")
ESCAPE_MESSAGE = "pack path escapes the repo"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load {filename}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


BUILD = _load("build_packs_lane", "build-packs.py")
SYNC = _load("sync_packs_lane", "sync-packs.py")


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _skill(version: str, body: str) -> str:
    return (
        "---\n"
        "name: demo\n"
        "description: >\n"
        "  fixture line\n"
        f'version: "{version}"\n'
        "---\n"
        f"# Demo Free Edition (v{version})\n"
        "\n"
        f"{body}"
    )


def _hygiene(root: Path, packs: tuple[str, ...], version: str = "0.0.2-free") -> None:
    quoted = ", ".join(f'"{pack}"' for pack in packs)
    _write(
        root / "scripts" / "check-hygiene.py",
        f'VERSION = "{version}"\nPACKS = ({quoted},)\n',
    )


def _plain_skill(name: str = "demo") -> str:
    return f"---\nname: {name}\n---\nfixture body\n"


def _chatgpt_skill(version: str, body: str) -> str:
    return (
        "---\n"
        "name: demo\n"
        "description: >\n"
        "  fixture line\n"
        "license: fixture\n"
        "metadata:\n"
        f'  version: "{version}"\n'
        "---\n"
        f"# Demo Free Edition (v{version})\n"
        "\n"
        f"{body}"
    )


def _tree_files(directory: Path) -> dict[str, bytes]:
    found: dict[str, bytes] = {}
    for path in directory.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        rel = path.relative_to(directory).as_posix()
        if "__pycache__" in rel.split("/"):
            continue
        found[rel] = path.read_bytes()
    return found


def _sync_tree(root: Path) -> None:
    _hygiene(root, ("chatgpt-skill",))
    _write(root / "SKILL.md", _skill("0.0.1-free", "Body from root.\n"))
    _write(root / "references" / "note.md", "hello root\n")
    _write(root / "references" / "fresh.md", "fresh root\n")
    _write(root / "chatgpt-skill" / "SKILL.md", _chatgpt_skill("0.0.1-free", "old body\n"))
    _write(root / "chatgpt-skill" / "references" / "note.md", "old note\n")
    _write(root / "chatgpt-skill" / "references" / "extra.md", "drop me\n")
    _write(root / "openai-gpt-package" / "knowledge" / "note.md", "old knowledge\n")
    _write(root / "openai-gpt-package" / "knowledge" / "other.md", "keep me\n")


def _snapshot(root: Path) -> dict[str, bytes]:
    found: dict[str, bytes] = {}
    for path in root.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        found[path.relative_to(root).as_posix()] = path.read_bytes()
    return found


class BuildPackLaneTests(unittest.TestCase):
    def test_zip_bytes_and_order_do_not_depend_on_insertion(self) -> None:
        members = {
            "references/z.md": b"last\n",
            "SKILL.md": b"skill\n",
            "references/a.md": b"first\n",
        }
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            first = base / "first.zip"
            second = base / "second.zip"
            BUILD.write_deterministic_zip(first, members)
            BUILD.write_deterministic_zip(second, dict(reversed(tuple(members.items()))))
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with zipfile.ZipFile(first) as archive:
                self.assertEqual(archive.namelist(), sorted(members))
                for info in archive.infolist():
                    self.assertEqual(info.date_time, BUILD.FIXED_TIME)
                    self.assertEqual(info.create_system, 0)
                    self.assertEqual(info.compress_type, zipfile.ZIP_DEFLATED)
                    # ZipFile replaces a zero attribute before it writes the member.
                    self.assertEqual(info.external_attr, 0o600 << 16)

    def test_two_fixture_builds_match_each_other_and_the_source_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "repo"
            _hygiene(root, ("chatgpt-skill", "claude-skill"), version="0.0.0-free")
            for pack in ("chatgpt-skill", "claude-skill"):
                _write(root / pack / "SKILL.md", _plain_skill())
                _write(root / pack / "references" / "note.md", "reference fixture\n")
            first = root / "dist-one"
            second = root / "dist-two"
            self.assertEqual(BUILD.build(root, first), 0)
            self.assertEqual(BUILD.build(root, second), 0)
            names = sorted(path.name for path in first.glob("*.zip"))
            self.assertEqual(names, sorted(path.name for path in second.glob("*.zip")))
            self.assertEqual(names, ["demo.zip", "free-ip-sentinel-chatgpt-v0.0.0-free.zip"])
            for name in names:
                self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())
            self._assert_zip_matches_disk(root, first, "chatgpt-skill", None)
            self._assert_zip_matches_disk(root, first, "claude-skill", "demo")

    def _assert_zip_matches_disk(
        self, root: Path, dist: Path, pack: str, skill_folder: str | None
    ) -> None:
        disk = _tree_files(root / pack)
        if skill_folder:
            disk = {f"{skill_folder}/{rel}": data for rel, data in disk.items()}
        archive_path = dist / BUILD.zip_name(pack, "0.0.0-free", skill_folder)
        with zipfile.ZipFile(archive_path) as archive:
            self.assertEqual(archive.namelist(), sorted(disk))
            for name in archive.namelist():
                self.assertEqual(archive.read(name), disk[name], name)
                info = archive.getinfo(name)
                self.assertEqual(info.date_time, BUILD.FIXED_TIME)

    def test_missing_inputs_fail_before_a_dist_directory_is_created(self) -> None:
        cases = (
            ("hygiene", "scripts/check-hygiene.py is missing", False),
            ("version", "scripts/check-hygiene.py is missing VERSION", True),
            ("packs", "scripts/check-hygiene.py is missing PACKS", True),
            ("empty", "scripts/check-hygiene.py PACKS is empty", True),
            ("directory", "is missing", True),
            ("skill", "has no SKILL.md", True),
            ("name", "SKILL.md is missing name", True),
        )
        for kind, message, write_hygiene in cases:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as raw:
                root = Path(raw) / "repo"
                packs = ("claude-skill",) if kind == "name" else ("chatgpt-skill",)
                if write_hygiene:
                    if kind == "version":
                        _write(root / "scripts" / "check-hygiene.py", 'PACKS = ("chatgpt-skill",)\n')
                    elif kind == "packs":
                        _write(root / "scripts" / "check-hygiene.py", 'VERSION = "0.0.0-free"\n')
                    elif kind == "empty":
                        _write(
                            root / "scripts" / "check-hygiene.py",
                            'VERSION = "0.0.0-free"\nPACKS = ()\n',
                        )
                    else:
                        _hygiene(root, packs, version="0.0.0-free")
                if kind == "skill":
                    (root / "chatgpt-skill").mkdir(parents=True)
                elif kind == "name":
                    _write(root / "claude-skill" / "SKILL.md", "---\n---\n")
                dist = root / "dist"
                with self.assertRaisesRegex(SystemExit, message):
                    BUILD.build(root, dist)
                self.assertFalse(dist.exists())

    def test_manifest_payloads_are_refused_before_any_zip_is_written(self) -> None:
        for payload in MANIFEST_PAYLOADS:
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as raw:
                base = Path(raw)
                root = base / "repo"
                sentinel = base / "sentinel.txt"
                sentinel.write_text("keep\n", encoding="utf-8")
                _write(root / "chatgpt-skill" / "SKILL.md", "old body\n")
                _hygiene(root, ("chatgpt-skill", payload), version="0.0.0-free")
                dist = root / "dist"
                with self.assertRaisesRegex(SystemExit, PACK_NAME_MESSAGE) as caught:
                    BUILD.build(root, dist)
                self.assertNotIn(payload, str(caught.exception))
                self.assertFalse(dist.exists())
                self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep\n")
                self.assertEqual((root / "chatgpt-skill" / "SKILL.md").read_text(encoding="utf-8"), "old body\n")

    def test_skill_folder_payloads_are_refused_before_any_zip_is_written(self) -> None:
        for payload in SKILL_NAME_PAYLOADS:
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as raw:
                base = Path(raw)
                root = base / "repo"
                sentinel = base / "sentinel.txt"
                sentinel.write_text("keep\n", encoding="utf-8")
                _hygiene(root, ("claude-skill",), version="0.0.0-free")
                _write(root / "claude-skill" / "SKILL.md", f"---\nname: {payload}\n---\n")
                dist = root / "dist"
                with self.assertRaisesRegex(SystemExit, "skill name is not a single folder") as caught:
                    BUILD.build(root, dist)
                message = str(caught.exception)
                if payload in {".", ".."}:
                    self.assertNotIn(f"name: {payload}", message)
                else:
                    self.assertNotIn(payload, message)
                self.assertFalse(dist.exists())
                self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep\n")

    def test_symlinks_are_not_packed_and_outside_bytes_stay_put(self) -> None:
        modes = ("pack", "directory", "file", "broken")
        for mode in modes:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as raw:
                base = Path(raw)
                outside = base / "outside"
                outside.mkdir()
                sentinel = outside / "secret.txt"
                sentinel.write_text("outside-sentinel\n", encoding="utf-8")
                root = base / "repo"
                _hygiene(root, ("chatgpt-skill",), version="0.0.0-free")
                pack = root / "chatgpt-skill"
                if mode == "pack":
                    (outside / "SKILL.md").write_text(_plain_skill(), encoding="utf-8")
                    pack.symlink_to(outside, target_is_directory=True)
                else:
                    pack.mkdir(parents=True)
                    _write(pack / "SKILL.md", _plain_skill())
                    if mode == "directory":
                        (pack / "nested").symlink_to(outside, target_is_directory=True)
                    elif mode == "file":
                        (pack / "alias.md").symlink_to(sentinel)
                    else:
                        (pack / "alias.md").symlink_to(outside / "missing.txt")
                dist = root / "dist"
                with self.assertRaisesRegex(SystemExit, "symlink not packed") as caught:
                    BUILD.build(root, dist)
                self.assertNotIn("outside-sentinel", str(caught.exception))
                self.assertFalse(dist.exists())
                self.assertEqual(sentinel.read_text(encoding="utf-8"), "outside-sentinel\n")


class SyncPackLaneTests(unittest.TestCase):
    def test_plan_diffs_are_sorted_for_either_insertion_order(self) -> None:
        writes = {"z.txt": b"z", "a.txt": b"a"}
        deletes = ["demo-skill/references/z.md", "demo-skill/references/a.md"]
        expected = [
            "drift: a.txt",
            "drift: z.txt",
            "delete: demo-skill/references/a.md (absent from root references/)",
            "delete: demo-skill/references/z.md (absent from root references/)",
        ]
        forward = SYNC.Plan("0.0.0-free", ("demo-skill",), ("note.md",), 0, writes, deletes)
        reverse = SYNC.Plan(
            "0.0.0-free",
            ("demo-skill",),
            ("note.md",),
            0,
            dict(reversed(tuple(writes.items()))),
            list(reversed(deletes)),
        )
        self.assertEqual(forward.diffs(), expected)
        self.assertEqual(reverse.diffs(), expected)

    def test_sync_output_is_stable_after_the_first_apply(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _sync_tree(root)
            self.assertEqual(SYNC.main(["--root", str(root)]), 0)
            skill = (root / "chatgpt-skill" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("Body from root.", skill)
            self.assertIn('version: "0.0.2-free"', skill)
            self.assertEqual(
                (root / "chatgpt-skill" / "references" / "note.md").read_text(encoding="utf-8"),
                "hello root\n",
            )
            self.assertEqual(
                (root / "chatgpt-skill" / "references" / "fresh.md").read_text(encoding="utf-8"),
                "fresh root\n",
            )
            self.assertFalse((root / "chatgpt-skill" / "references" / "extra.md").exists())
            self.assertEqual(
                (root / "openai-gpt-package" / "knowledge" / "note.md").read_text(encoding="utf-8"),
                "hello root\n",
            )
            self.assertEqual(
                (root / "openai-gpt-package" / "knowledge" / "other.md").read_text(encoding="utf-8"),
                "keep me\n",
            )
            first = _snapshot(root)
            self.assertEqual(SYNC.build_plan(root).diffs(), [])
            self.assertEqual(SYNC.main(["--check", "--root", str(root)]), 0)
            self.assertEqual(SYNC.main(["--root", str(root)]), 0)
            self.assertEqual(_snapshot(root), first)

    def test_missing_inputs_name_the_missing_piece(self) -> None:
        cases = (
            "hygiene",
            "version",
            "packs",
            "empty",
            "references",
            "empty-references",
            "root-skill",
            "pack-skill",
            "knowledge",
        )
        expected = {
            "hygiene": "scripts/check-hygiene.py is missing",
            "version": "scripts/check-hygiene.py is missing VERSION",
            "packs": "scripts/check-hygiene.py is missing PACKS",
            "empty": "scripts/check-hygiene.py PACKS is empty",
            "references": "references/ is missing",
            "empty-references": "references/ has no files",
            "root-skill": "root SKILL.md is missing",
            "pack-skill": "chatgpt-skill/SKILL.md is missing",
        }
        for kind in cases:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as raw:
                root = Path(raw) / "repo"
                if kind != "hygiene":
                    _sync_tree(root)
                if kind == "version":
                    _write(root / "scripts" / "check-hygiene.py", 'PACKS = ("chatgpt-skill",)\n')
                elif kind == "packs":
                    _write(root / "scripts" / "check-hygiene.py", 'VERSION = "0.0.2-free"\n')
                elif kind == "empty":
                    _write(
                        root / "scripts" / "check-hygiene.py",
                        'VERSION = "0.0.2-free"\nPACKS = ()\n',
                    )
                elif kind == "references":
                    for path in (root / "references").iterdir():
                        path.unlink()
                    (root / "references").rmdir()
                elif kind == "empty-references":
                    for path in (root / "references").iterdir():
                        path.unlink()
                elif kind == "root-skill":
                    (root / "SKILL.md").unlink()
                elif kind == "pack-skill":
                    (root / "chatgpt-skill" / "SKILL.md").unlink()
                elif kind == "knowledge":
                    (root / "openai-gpt-package" / "knowledge" / "note.md").unlink()
                    (root / "openai-gpt-package" / "knowledge" / "other.md").unlink()
                    (root / "openai-gpt-package" / "knowledge").rmdir()
                    (root / "openai-gpt-package").rmdir()
                if kind == "knowledge":
                    plan = SYNC.build_plan(root)
                    self.assertEqual(plan.knowledge_count, 0)
                    self.assertNotIn("openai-gpt-package/knowledge/note.md", plan.writes)
                    continue
                with self.assertRaisesRegex(SystemExit, expected[kind]):
                    SYNC.build_plan(root)

    def test_manifest_payloads_do_not_rewrite_the_tree(self) -> None:
        for payload in MANIFEST_PAYLOADS:
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as raw:
                base = Path(raw)
                root = base / "repo"
                sentinel = base / "sentinel.txt"
                sentinel.write_text("keep\n", encoding="utf-8")
                _sync_tree(root)
                before = _snapshot(root)
                hygiene = (root / "scripts" / "check-hygiene.py").read_text(encoding="utf-8")
                hygiene = hygiene.replace(
                    'PACKS = ("chatgpt-skill",)',
                    f'PACKS = ("chatgpt-skill", "{payload}",)',
                )
                (root / "scripts" / "check-hygiene.py").write_text(hygiene, encoding="utf-8")
                before["scripts/check-hygiene.py"] = hygiene.encode("utf-8")
                with self.assertRaisesRegex(SystemExit, PACK_NAME_MESSAGE) as caught:
                    SYNC.build_plan(root)
                self.assertNotIn(payload, str(caught.exception))
                self.assertEqual(_snapshot(root), before)
                self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep\n")

    def test_symlink_paths_are_refused_before_outside_bytes_change(self) -> None:
        modes = ("hygiene", "references", "pack", "file", "knowledge")
        for mode in modes:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as raw:
                base = Path(raw)
                outside = base / "outside"
                outside.mkdir()
                sentinel = outside / "sentinel.txt"
                sentinel.write_text("outside-sentinel\n", encoding="utf-8")
                root = base / "repo"
                _sync_tree(root)
                if mode == "hygiene":
                    target = base / "hygiene.py"
                    target.write_text(
                        'VERSION = "9.9.9-free"\nPACKS = ("chatgpt-skill",)\n',
                        encoding="utf-8",
                    )
                    link = root / "scripts" / "check-hygiene.py"
                    link.unlink()
                    link.symlink_to(target)
                elif mode == "references":
                    for path in (root / "references").iterdir():
                        path.unlink()
                    (root / "references").rmdir()
                    (outside / "note.md").write_text("outside-sentinel\n", encoding="utf-8")
                    (root / "references").symlink_to(outside, target_is_directory=True)
                elif mode == "pack":
                    (root / "chatgpt-skill" / "references" / "note.md").unlink()
                    (root / "chatgpt-skill" / "references" / "extra.md").unlink()
                    (root / "chatgpt-skill" / "references").rmdir()
                    (root / "chatgpt-skill" / "SKILL.md").unlink()
                    (root / "chatgpt-skill").rmdir()
                    (outside / "SKILL.md").write_text("outside-sentinel\n", encoding="utf-8")
                    (root / "chatgpt-skill").symlink_to(outside, target_is_directory=True)
                elif mode == "file":
                    target = base / "linked-note.md"
                    target.write_text("outside-sentinel\n", encoding="utf-8")
                    note = root / "chatgpt-skill" / "references" / "note.md"
                    note.unlink()
                    note.symlink_to(target)
                else:
                    (root / "openai-gpt-package" / "knowledge" / "note.md").unlink()
                    (root / "openai-gpt-package" / "knowledge" / "other.md").unlink()
                    (root / "openai-gpt-package" / "knowledge").rmdir()
                    (outside / "note.md").write_text("outside-sentinel\n", encoding="utf-8")
                    (root / "openai-gpt-package" / "knowledge").symlink_to(
                        outside, target_is_directory=True
                    )
                with self.assertRaisesRegex(SystemExit, ESCAPE_MESSAGE) as caught:
                    SYNC.build_plan(root)
                self.assertNotIn("outside-sentinel", str(caught.exception))
                self.assertNotIn("9.9.9-free", str(caught.exception))
                self.assertEqual(sentinel.read_text(encoding="utf-8"), "outside-sentinel\n")
                if mode == "hygiene":
                    self.assertIn('VERSION = "9.9.9-free"', target.read_text(encoding="utf-8"))
                if mode == "file":
                    self.assertEqual(target.read_text(encoding="utf-8"), "outside-sentinel\n")

    def test_apply_plan_refuses_paths_that_leave_the_repo(self) -> None:
        payloads = ("../marker.txt", "nested/../../marker.txt", "..\\marker.txt", "/pack-escape-marker.txt")
        for payload in payloads:
            for action in ("write", "delete"):
                with self.subTest(payload=payload, action=action), tempfile.TemporaryDirectory() as raw:
                    base = Path(raw)
                    root = base / "repo"
                    root.mkdir()
                    marker = base / "marker.txt"
                    marker.write_text("keep\n", encoding="utf-8")
                    absolute = Path("/pack-escape-marker.txt")
                    absolute_existed = absolute.exists()
                    writes = {payload: b"changed\n"} if action == "write" else {}
                    deletes = [payload] if action == "delete" else []
                    plan = SYNC.Plan("0.0.0-free", ("demo-skill",), ("note.md",), 0, writes, deletes)
                    try:
                        with self.assertRaisesRegex(SystemExit, ESCAPE_MESSAGE) as caught:
                            SYNC.apply_plan(root, plan)
                        self.assertNotIn(payload, str(caught.exception))
                        self.assertEqual(marker.read_text(encoding="utf-8"), "keep\n")
                        self.assertEqual(absolute.exists(), absolute_existed)
                        self.assertFalse(any(path.name == "..\\marker.txt" for path in root.rglob("*")))
                    finally:
                        if not absolute_existed and absolute.exists():
                            absolute.unlink()


class HeadlessAndZipLaneTests(unittest.TestCase):
    def test_missing_contract_text_is_deterministic_and_does_not_echo_the_payload(self) -> None:
        expected = [
            "headless field list is missing",
            "headless pointer example must be one JSON object",
            "headless package example must be one JSON object",
        ]
        expected.extend(
            f"headless contract is missing pointer rule {rule_id}"
            for rule_id, _snippet in headless_pointer.RULE_SNIPPETS
        )
        payload = "see ../secret-fixture in this contract"
        self.assertEqual(headless_pointer.contract_errors(""), expected)
        self.assertEqual(headless_pointer.contract_errors(""), expected)
        echoed = headless_pointer.contract_errors(payload)
        self.assertEqual(echoed, expected)
        self.assertEqual(echoed, headless_pointer.contract_errors(payload))
        self.assertNotIn(payload, "\n".join(echoed))
        self.assertNotIn("../secret-fixture", "\n".join(echoed))

    def test_zip_members_match_skill_dirs_and_the_package_copies(self) -> None:
        for name in SOURCE_DIRS:
            self.assertTrue((ROOT / name).is_dir(), name)
        with tempfile.TemporaryDirectory() as raw:
            dist = Path(raw)
            self.assertEqual(BUILD.build(ROOT, dist), 0)
            sync = BUILD._load_sync()
            version = sync.read_version(ROOT)
            packs = sync.read_packs(ROOT)
            self.assertEqual(set(packs), set(SKILL_PACKS))
            archives = sorted(dist.glob("*.zip"))
            self.assertEqual(len(archives), len(packs))
            zip_names: set[str] = set()
            zip_bytes: dict[str, dict[str, bytes]] = {}
            for pack in packs:
                disk = _tree_files(ROOT / pack)
                skill_folder = BUILD.read_skill_name(ROOT / pack) if pack == "claude-skill" else None
                expected = disk
                if skill_folder:
                    expected = {f"{skill_folder}/{rel}": data for rel, data in disk.items()}
                archive_path = dist / BUILD.zip_name(pack, version, skill_folder)
                with zipfile.ZipFile(archive_path) as archive:
                    names = archive.namelist()
                    self.assertEqual(names, sorted(expected))
                    loaded = {name: archive.read(name) for name in names}
                    self.assertEqual(loaded, expected)
                    for info in archive.infolist():
                        self.assertEqual(info.date_time, BUILD.FIXED_TIME)
                        self.assertEqual(info.create_system, 0)
                zip_names.update(loaded)
                zip_bytes[pack] = loaded
            package = ROOT / "openai-gpt-package"
            for path in package.rglob("*"):
                if path.is_symlink() or not path.is_file():
                    continue
                rel = path.relative_to(package).as_posix()
                for name in zip_names:
                    self.assertNotEqual(name, rel)
                    self.assertFalse(name.endswith("/" + rel))
            references = _tree_files(ROOT / "references")
            knowledge = ROOT / "openai-gpt-package" / "knowledge"
            overlap = sorted(
                path.name
                for path in knowledge.iterdir()
                if path.is_file() and not path.is_symlink() and path.name in references
            )
            self.assertIn("headless-hygiene-package.md", overlap)
            for name in overlap:
                source = references[name]
                self.assertEqual((knowledge / name).read_bytes(), source)
                for pack, loaded in zip_bytes.items():
                    member = f"references/{name}"
                    if pack == "claude-skill":
                        skill_folder = BUILD.read_skill_name(ROOT / pack)
                        member = f"{skill_folder}/references/{name}"
                    self.assertEqual(loaded[member], source, f"{pack}:{member}")
            headless = references["headless-hygiene-package.md"].decode("utf-8")
            window = headless_pointer.contract_errors(headless)
            self.assertEqual(window, [])
            self.assertEqual(headless_pointer.contract_errors(headless), window)


if __name__ == "__main__":
    unittest.main()
