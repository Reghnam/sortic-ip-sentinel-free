#!/usr/bin/env python3
"""Fail-closed path scope for host-read pull requests.

A branch whose name starts with cursor/host-read- or host-read- may change
only docs/host-reads.md, docs/host-reads/ROLLING.md, and a .md file directly
inside docs/host-reads/archive/. Any other path, a path traversal, a failed
git diff, or an empty or unparseable diff fails the check. Every
``git diff --raw`` record must use only regular-file modes: ``000000``
(absent side of an addition or deletion) and ``100644`` (regular
non-executable file) on both ``old_mode`` and ``new_mode``. Any other mode,
including ``120000`` (symlink), ``100755`` (executable), ``160000``
(gitlink/submodule), or a malformed mode, fails closed. Other pull-request
branches exit 0.
"""

from __future__ import annotations

import argparse
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_EXACT = frozenset(
    {
        "docs/host-reads.md",
        "docs/host-reads/ROLLING.md",
    }
)
_ARCHIVE_MD = re.compile(r"^docs/host-reads/archive/[^/]+\.md$")
_HOST_READ_REF = re.compile(r"^(?:cursor/)?host-read-")
_SHA = re.compile(r"^[0-9a-f]{40}$")
_STATUS = re.compile(r"^[ACDMRTUXB][0-9]*$")
_RAW_MODE = re.compile(r"^[0-7]{6}$")
_ALLOWED_RAW_MODES = frozenset({"000000", "100644"})
_SYMLINK_MODE = "120000"


def is_host_read_ref(head_ref: str) -> bool:
    """True when the PR head branch is a host-read branch."""
    return bool(head_ref) and _HOST_READ_REF.match(head_ref) is not None


def path_error(path: str) -> str | None:
    """Return a diagnostic when ``path`` is outside the host-read allowlist."""
    if path == "":
        return "empty path"
    if "\0" in path or "\\" in path:
        return f"unparseable path: {path!r}"
    if path.startswith("/") or path.startswith("~"):
        return f"absolute path is outside the allowlist: {path}"
    parts = path.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        return f"path traversal is not allowed: {path}"
    if path in ALLOWED_EXACT or _ARCHIVE_MD.fullmatch(path):
        return None
    return f"path is outside the host-read allowlist: {path}"


def parse_name_status(raw: bytes) -> list[tuple[str, tuple[str, ...]]]:
    """Parse ``git diff --name-status -z``. Raise ValueError when unparseable."""
    if raw == b"":
        raise ValueError("git diff returned empty status")
    fields = raw.split(b"\0")
    if fields and fields[-1] == b"":
        fields = fields[:-1]
    if not fields:
        raise ValueError("git diff returned empty status")
    records: list[tuple[str, tuple[str, ...]]] = []
    index = 0
    while index < len(fields):
        try:
            status = fields[index].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("git diff status is not UTF-8") from exc
        if not _STATUS.fullmatch(status):
            raise ValueError(f"git diff status is unparseable: {status!r}")
        kind = status[0]
        width = 2 if kind in {"R", "C"} else 1
        if index + width >= len(fields):
            raise ValueError("git diff status is truncated")
        paths: list[str] = []
        for offset in range(1, width + 1):
            try:
                path = fields[index + offset].decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError("git diff path is not UTF-8") from exc
            if path == "":
                raise ValueError("git diff returned an empty path")
            paths.append(path)
        records.append((status, tuple(paths)))
        index += width + 1
    if not records:
        raise ValueError("git diff returned empty status")
    return records


def parse_raw_modes(raw: bytes) -> list[tuple[str, str, tuple[str, ...]]]:
    """Parse ``git diff --raw -z``. Raise ValueError when unparseable."""
    if raw == b"":
        raise ValueError("git diff returned empty raw status")
    fields = raw.split(b"\0")
    if fields and fields[-1] == b"":
        fields = fields[:-1]
    records: list[tuple[str, str, tuple[str, ...]]] = []
    index = 0
    while index < len(fields):
        try:
            meta = fields[index].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("git diff raw status is not UTF-8") from exc
        if not meta.startswith(":"):
            raise ValueError(f"git diff raw status is unparseable: {meta!r}")
        parts = meta[1:].split()
        if len(parts) != 5:
            raise ValueError(f"git diff raw status is unparseable: {meta!r}")
        old_mode, new_mode, _old_sha, _new_sha, status = parts
        if not _STATUS.fullmatch(status):
            raise ValueError(f"git diff raw status is unparseable: {status!r}")
        kind = status[0]
        width = 2 if kind in {"R", "C"} else 1
        if index + width >= len(fields):
            raise ValueError("git diff raw status is truncated")
        paths: list[str] = []
        for offset in range(1, width + 1):
            try:
                path = fields[index + offset].decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError("git diff raw path is not UTF-8") from exc
            paths.append(path)
        mode_error = raw_mode_error(old_mode, new_mode, tuple(paths))
        if mode_error:
            raise ValueError(mode_error)
        records.append((old_mode, new_mode, tuple(paths)))
        index += width + 1
    if not records:
        raise ValueError("git diff returned empty raw status")
    return records


def _run_git(root: Path, args: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        check=False,
        capture_output=True,
    )


def raw_mode_error(old_mode: str, new_mode: str, paths: tuple[str, ...]) -> str | None:
    """Return a diagnostic when a raw diff mode is malformed or not allowlisted."""
    shown = " -> ".join(paths) if paths else "<missing path>"
    problems: list[str] = []
    saw_symlink = False
    for label, mode in (("old_mode", old_mode), ("new_mode", new_mode)):
        if not _RAW_MODE.fullmatch(mode):
            problems.append(f"malformed {label} {mode!r}")
            continue
        if mode not in _ALLOWED_RAW_MODES:
            problems.append(f"disallowed {label} {mode}")
            if mode == _SYMLINK_MODE:
                saw_symlink = True
    if not problems:
        return None
    detail = "; ".join(problems)
    if saw_symlink:
        return f"symlink is not allowed: {shown} ({detail})"
    return f"disallowed file mode is not allowed: {shown} ({detail})"


def _symlink_error(root: Path, rel: str) -> str | None:
    path = root / rel
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return None
    except OSError:
        return f"could not inspect path: {rel}"
    if stat.S_ISLNK(info.st_mode):
        return f"symlink is not allowed: {rel}"
    if stat.S_ISDIR(info.st_mode) and rel not in ALLOWED_EXACT:
        return f"directory is not allowed: {rel}"
    return None


def scope_errors(
    root: Path,
    *,
    head_ref: str,
    base_sha: str,
    head_sha: str,
) -> list[str]:
    """Return fail-closed diagnostics for one pull request."""
    if not is_host_read_ref(head_ref):
        return []
    errors: list[str] = []
    if not _SHA.fullmatch(base_sha or ""):
        errors.append("host-read scope check needs a 40-character base sha")
    if not _SHA.fullmatch(head_sha or ""):
        errors.append("host-read scope check needs a 40-character head sha")
    if errors:
        return errors

    name_status = _run_git(
        root,
        [
            "diff",
            "--name-status",
            "-z",
            "-M",
            "-C",
            f"{base_sha}...{head_sha}",
        ],
    )
    if name_status.returncode != 0:
        detail = name_status.stderr.decode("utf-8", "replace").strip()
        return [f"git diff failed: {detail or 'non-zero exit'}"]
    try:
        records = parse_name_status(name_status.stdout)
    except ValueError as exc:
        return [str(exc)]

    raw = _run_git(
        root,
        [
            "diff",
            "--raw",
            "-z",
            "-M",
            "-C",
            f"{base_sha}...{head_sha}",
        ],
    )
    if raw.returncode != 0:
        detail = raw.stderr.decode("utf-8", "replace").strip()
        return [f"git diff --raw failed: {detail or 'non-zero exit'}"]
    try:
        raw_records = parse_raw_modes(raw.stdout)
    except ValueError as exc:
        return [str(exc)]

    seen: set[str] = set()
    for status, paths in records:
        for path in paths:
            seen.add(path)
            message = path_error(path)
            if message:
                errors.append(f"{status}: {message}")
            inspected = _symlink_error(root, path)
            if inspected:
                errors.append(inspected)
    for old_mode, new_mode, paths in raw_records:
        mode_error = raw_mode_error(old_mode, new_mode, paths)
        if mode_error:
            errors.append(mode_error)
    if not seen:
        errors.append("git diff returned empty status")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Host-read pull request path scope.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--head-ref", default=os.environ.get("HEAD_REF", ""))
    parser.add_argument("--base-sha", default=os.environ.get("BASE_SHA", ""))
    parser.add_argument("--head-sha", default=os.environ.get("HEAD_SHA", ""))
    args = parser.parse_args(argv)
    errors = scope_errors(
        Path(args.root),
        head_ref=args.head_ref,
        base_sha=args.base_sha,
        head_sha=args.head_sha,
    )
    if errors:
        print("host-read scope check FAILED")
        for item in errors:
            print(f"- {item}")
        return 1
    if is_host_read_ref(args.head_ref):
        print("host-read scope check OK")
    else:
        print("host-read scope check skipped: branch is not a host-read branch")
    return 0


if __name__ == "__main__":
    sys.exit(main())
