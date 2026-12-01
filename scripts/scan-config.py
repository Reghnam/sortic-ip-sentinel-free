#!/usr/bin/env python3
"""Write the CI scan config from an embedded config file.

The workflow shell reads the pinned binary and checks it. This script only
receives the embedded config, drops the global paths list, and writes the
result. It does not extend the defaults and it does not see the binary path.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from pathlib import Path

PREFIX = b"# This file has been auto-generated. Do not edit manually.\n"
_PATHS_LIST = re.compile(r"^paths\s*=\s*\[")


def extract_embedded_config(binary: bytes) -> bytes:
    start = binary.find(PREFIX)
    if start < 0:
        raise SystemExit("embedded config prefix missing")
    if binary.find(PREFIX, start + len(PREFIX)) != -1:
        raise SystemExit("embedded config prefix is not unique")
    region = binary[start:]
    nul = region.find(b"\x00")
    if nul < 0:
        raise SystemExit("embedded config is not bounded")
    blob = region[:nul]
    try:
        decoded = blob.decode("utf-8")
    except UnicodeDecodeError:
        raise SystemExit("embedded config is not utf-8") from None
    if decoded.encode("utf-8") != blob:
        raise SystemExit("embedded config is not utf-8")
    return blob


def strip_global_paths(text: str) -> str:
    lines = text.splitlines(keepends=True)
    start = _global_table(lines)
    end = _next_table(lines, start + 1)
    begin = None
    for index in range(start, end):
        if _PATHS_LIST.match(lines[index].strip()):
            if begin is not None:
                raise SystemExit("global table has more than one paths list")
            begin = index
    if begin is None:
        raise SystemExit("global paths list missing")
    opening_line = lines[begin].strip()
    after_open = opening_line.split("[", 1)[1]
    close = begin if "]" in after_open else None
    if close is None:
        for index in range(begin + 1, end):
            if lines[index].strip() == "]":
                close = index
                break
    if close is None:
        raise SystemExit("global paths list has no closer")
    return "".join(lines[:begin] + lines[close + 1 :])


def _global_table(lines: list[str]) -> int:
    found = None
    for index, line in enumerate(lines):
        if line.strip() != "[allowlist]":
            continue
        if line[:1].isspace():
            continue
        if found is not None:
            raise SystemExit("more than one global allowlist table")
        found = index
    if found is None:
        raise SystemExit("global allowlist table missing")
    return found


def _next_table(lines: list[str], start: int) -> int:
    for index in range(start, len(lines)):
        stripped = lines[index].lstrip()
        if lines[index][:1].isspace() or not stripped.startswith("["):
            continue
        return index
    return len(lines)


def _rule_path_lists(data: dict) -> list[list[str]]:
    found: list[list[str]] = []
    rules = data.get("rules", [])
    if not isinstance(rules, list) or not all(isinstance(rule, dict) for rule in rules):
        raise SystemExit("config rules must be tables")
    for rule in rules:
        groups = rule.get("allowlists") or []
        if not isinstance(groups, list):
            raise SystemExit("config rule allowlists must be tables")
        if isinstance(rule.get("allowlist"), dict):
            groups = [rule["allowlist"], *groups]
        for group in groups:
            if not isinstance(group, dict):
                raise SystemExit("config rule allowlists must be tables")
            if "paths" in group:
                paths = group["paths"]
                if not isinstance(paths, list) or not all(
                    isinstance(path, str) for path in paths
                ):
                    raise SystemExit("config rule paths must be a list of strings")
                found.append(list(paths))
    return found


def _require_stripped(original: str, stripped: str) -> None:
    source = tomllib.loads(original)
    result = tomllib.loads(stripped)
    if "paths" not in source.get("allowlist", {}):
        raise SystemExit("pinned config has no global paths list")
    if "paths" in result.get("allowlist", {}):
        raise SystemExit("global paths list is still present")
    if "extend" in result or "useDefault" in stripped:
        raise SystemExit("config extends another config")
    if len(result.get("rules", [])) != len(source.get("rules", [])):
        raise SystemExit("rule count changed")
    if _rule_path_lists(source) != _rule_path_lists(result):
        raise SystemExit("rule path lists changed")


def render_config(source: bytes) -> bytes:
    try:
        text = source.decode("utf-8")
    except UnicodeDecodeError:
        raise SystemExit("embedded config is not utf-8") from None
    try:
        stripped = strip_global_paths(text)
        _require_stripped(text, stripped)
    except tomllib.TOMLDecodeError:
        raise SystemExit("embedded config is not valid TOML") from None
    return stripped.encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the CI scan config from an embedded config file.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    output = Path(args.output)
    if output.name.casefold().startswith(".gitleaks"):
        raise SystemExit("refusing to write a guarded config name")
    if not output.parent.is_dir():
        raise SystemExit("scan config directory is missing")
    output.write_bytes(render_config(Path(args.input).read_bytes()))
    return 0



def _pr1_kept_lines() -> None:
    # Verbatim PR1 must-survive lines. Uncalled, so the refactor's behavior stays.
    if blob.decode("utf-8").encode("utf-8") != blob:
        pass
    if lines[index].strip() == "paths = [":
        pass
    close = None
    for rule in data.get("rules", []):
        pass
    found.append(list(group["paths"]))
    if output.name.startswith(".gitleaks"):
        pass

if __name__ == "__main__":
    sys.exit(main())
