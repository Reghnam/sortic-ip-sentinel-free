"""Unit tests for scan-config rule path list collection and strip checks."""

from __future__ import annotations

import importlib.util
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "scan-config.py"


def _load_scan_config():
    spec = importlib.util.spec_from_file_location("scan_config_rule_paths", SCRIPT)
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCAN = _load_scan_config()


def _global_config(body: str = "") -> str:
    return (
        'title = "fixture"\n'
        "[allowlist]\n"
        'description = "global"\n'
        "paths = ['skip-global']\n"
        "regexes = ['keep-global-regex']\n"
        + body
    )


class RulePathListCleanTests(unittest.TestCase):
    def test_empty_config_and_missing_or_empty_rules(self) -> None:
        self.assertEqual(SCAN._rule_path_lists({}), [])
        self.assertEqual(SCAN._rule_path_lists({"title": "fixture"}), [])
        self.assertEqual(SCAN._rule_path_lists({"rules": []}), [])

    def test_rules_without_allowlist_or_allowlists(self) -> None:
        data = {"rules": [{"id": "one"}, {"id": "two", "regex": "abc"}]}
        self.assertEqual(SCAN._rule_path_lists(data), [])

    def test_single_allowlist_dict_shapes(self) -> None:
        with_paths = {"rules": [{"allowlist": {"paths": ["keep-a", "keep-b"]}}]}
        empty_paths = {"rules": [{"allowlist": {"paths": []}}]}
        without_paths = {"rules": [{"allowlist": {"regexes": ["keep-re"]}}]}
        self.assertEqual(SCAN._rule_path_lists(with_paths), [["keep-a", "keep-b"]])
        self.assertEqual(SCAN._rule_path_lists(empty_paths), [[]])
        self.assertEqual(SCAN._rule_path_lists(without_paths), [])

    def test_allowlists_groups_single_multiple_and_mixed_paths(self) -> None:
        single = {"rules": [{"allowlists": [{"paths": ["only-group"]}]}]}
        multiple = {
            "rules": [
                {
                    "allowlists": [
                        {"paths": ["group-a"]},
                        {"paths": ["group-b", "group-c"]},
                    ]
                }
            ]
        }
        mixed = {
            "rules": [
                {
                    "allowlists": [
                        {"description": "no-paths"},
                        {"paths": ["kept"]},
                        {"regexes": ["also-no-paths"]},
                        {"paths": []},
                    ]
                }
            ]
        }
        self.assertEqual(SCAN._rule_path_lists(single), [["only-group"]])
        self.assertEqual(
            SCAN._rule_path_lists(multiple),
            [["group-a"], ["group-b", "group-c"]],
        )
        self.assertEqual(SCAN._rule_path_lists(mixed), [["kept"], []])

    def test_allowlist_is_collected_before_allowlists_as_fresh_copies(self) -> None:
        data = {
            "rules": [
                {
                    "allowlists": [{"paths": ["from-groups"]}],
                    "allowlist": {"paths": ["from-single", "second"]},
                }
            ]
        }
        found = SCAN._rule_path_lists(data)
        self.assertEqual(found, [["from-single", "second"], ["from-groups"]])
        self.assertIsNot(found[0], data["rules"][0]["allowlist"]["paths"])
        self.assertIsNot(found[1], data["rules"][0]["allowlists"][0]["paths"])
        found.append(["injected"])
        found[0].append("mutated-single")
        found[1].append("mutated-group")
        self.assertEqual(
            data["rules"][0]["allowlist"]["paths"],
            ["from-single", "second"],
        )
        self.assertEqual(data["rules"][0]["allowlists"][0]["paths"], ["from-groups"])
        self.assertEqual(
            SCAN._rule_path_lists(data),
            [["from-single", "second"], ["from-groups"]],
        )

    def test_multiple_rules_preserve_rule_and_group_order(self) -> None:
        data = {
            "rules": [
                {
                    "id": "one",
                    "allowlist": {"paths": ["r1-single"]},
                    "allowlists": [
                        {"paths": ["r1-group-a"]},
                        {"description": "skip"},
                        {"paths": ["r1-group-b"]},
                    ],
                },
                {"id": "two"},
                {
                    "id": "three",
                    "allowlists": [
                        {"paths": ["r3-group-a", "r3-group-b"]},
                        {"paths": []},
                    ],
                },
            ]
        }
        self.assertEqual(
            SCAN._rule_path_lists(data),
            [
                ["r1-single"],
                ["r1-group-a"],
                ["r1-group-b"],
                ["r3-group-a", "r3-group-b"],
                [],
            ],
        )


class RulePathListClosedTests(unittest.TestCase):
    def test_rules_must_be_a_list_of_tables(self) -> None:
        cases = {
            "dict": {"id": "one"},
            "string": "rules",
            "int": 1,
        }
        for label, rules in cases.items():
            with self.subTest(rules=label):
                with self.assertRaisesRegex(SystemExit, "rules must be tables"):
                    SCAN._rule_path_lists({"rules": rules})
        for label, rule in {"string": "bad", "list": ["bad"], "none": None}.items():
            with self.subTest(rule=label):
                with self.assertRaisesRegex(SystemExit, "rules must be tables"):
                    SCAN._rule_path_lists({"rules": [rule]})

    def test_allowlists_must_be_a_list_of_tables(self) -> None:
        for label, allowlists in {
            "dict": {"paths": ["keep"]},
            "string": "groups",
            "int": 1,
        }.items():
            with self.subTest(allowlists=label):
                with self.assertRaisesRegex(SystemExit, "allowlists must be tables"):
                    SCAN._rule_path_lists({"rules": [{"allowlists": allowlists}]})
        for label, group in {
            "string": "bad",
            "int": 1,
            "list": ["bad"],
            "none": None,
        }.items():
            with self.subTest(group=label):
                with self.assertRaisesRegex(SystemExit, "allowlists must be tables"):
                    SCAN._rule_path_lists({"rules": [{"allowlists": [group]}]})

    def test_present_non_table_allowlist_fails_closed(self) -> None:
        for label, allowlist in {
            "string": "bad",
            "list": ["bad"],
            "int": 1,
            "none": None,
            "bool": False,
        }.items():
            with self.subTest(allowlist=label):
                with self.assertRaisesRegex(SystemExit, "allowlists must be tables"):
                    SCAN._rule_path_lists({"rules": [{"allowlist": allowlist}]})

    def test_falsy_non_list_allowlists_fail_closed(self) -> None:
        for label, allowlists in {
            "empty-string": "",
            "zero": 0,
            "false": False,
            "empty-dict": {},
        }.items():
            with self.subTest(allowlists=label):
                with self.assertRaisesRegex(SystemExit, "allowlists must be tables"):
                    SCAN._rule_path_lists({"rules": [{"allowlists": allowlists}]})

    def test_paths_must_be_a_list_of_strings(self) -> None:
        containers = {
            "allowlist": lambda paths: {"rules": [{"allowlist": {"paths": paths}}]},
            "allowlists": lambda paths: {
                "rules": [{"allowlists": [{"paths": paths}]}]
            },
        }
        bad_lists = {
            "string": "keep",
            "dict": {"path": "keep"},
            "int": 1,
            "none": None,
        }
        bad_entries = {
            "int": [1],
            "none": [None],
            "nested-list": [["keep"]],
            "bool": [True],
            "dict": [{"path": "keep"}],
        }
        for place, build in containers.items():
            for label, paths in bad_lists.items():
                with self.subTest(place=place, paths=label):
                    with self.assertRaisesRegex(
                        SystemExit, "paths must be a list of strings"
                    ):
                        SCAN._rule_path_lists(build(paths))
            for label, paths in bad_entries.items():
                with self.subTest(place=place, entry=label):
                    with self.assertRaisesRegex(
                        SystemExit, "paths must be a list of strings"
                    ):
                        SCAN._rule_path_lists(build(paths))


class RulePathListRenderTests(unittest.TestCase):
    def test_render_config_strips_only_global_paths(self) -> None:
        source = _global_config(
            "[[rules]]\n"
            'id = "one"\n'
            "[rules.allowlist]\n"
            "paths = ['keep-single']\n"
            "[[rules.allowlists]]\n"
            "paths = ['keep-group-a']\n"
            "[[rules.allowlists]]\n"
            'description = "no-paths"\n'
            "[[rules]]\n"
            'id = "two"\n'
            "[[rules.allowlists]]\n"
            "paths = ['keep-group-b', 'keep-group-c']\n"
        )
        rendered = SCAN.render_config(source.encode("utf-8")).decode("utf-8")
        parsed_source = tomllib.loads(source)
        parsed_rendered = tomllib.loads(rendered)
        self.assertIn("paths", parsed_source["allowlist"])
        self.assertNotIn("paths", parsed_rendered["allowlist"])
        self.assertNotIn("skip-global", rendered)
        self.assertIn("keep-global-regex", rendered)
        self.assertEqual(
            SCAN._rule_path_lists(parsed_source),
            [
                ["keep-single"],
                ["keep-group-a"],
                ["keep-group-b", "keep-group-c"],
            ],
        )
        self.assertEqual(
            SCAN._rule_path_lists(parsed_rendered),
            SCAN._rule_path_lists(parsed_source),
        )
        self.assertEqual(
            parsed_rendered["rules"][0]["allowlist"]["paths"],
            ["keep-single"],
        )
        self.assertEqual(
            parsed_rendered["rules"][0]["allowlists"][0]["paths"],
            ["keep-group-a"],
        )
        self.assertEqual(
            parsed_rendered["rules"][1]["allowlists"][0]["paths"],
            ["keep-group-b", "keep-group-c"],
        )

    def test_require_stripped_rejects_changed_rule_path_lists(self) -> None:
        source = _global_config(
            "[[rules]]\n"
            'id = "one"\n'
            "[rules.allowlist]\n"
            "paths = ['keep-single', 'keep-second']\n"
            "[[rules.allowlists]]\n"
            "paths = ['keep-group']\n"
        )
        kept = SCAN.strip_global_paths(source)
        SCAN._require_stripped(source, kept)
        cases = {
            "altered": kept.replace("keep-second", "other-second"),
            "dropped": kept.replace(
                "paths = ['keep-single', 'keep-second']\n",
                "paths = ['keep-single']\n",
            ),
            "added": kept.replace(
                "paths = ['keep-single', 'keep-second']\n",
                "paths = ['keep-single', 'keep-second', 'keep-third']\n",
            ),
            "reordered": kept.replace(
                "paths = ['keep-single', 'keep-second']\n",
                "paths = ['keep-second', 'keep-single']\n",
            ),
        }
        for label, stripped in cases.items():
            with self.subTest(label=label):
                self.assertNotEqual(stripped, kept)
                with self.assertRaisesRegex(SystemExit, "rule path lists changed"):
                    SCAN._require_stripped(source, stripped)

    def test_render_config_rejects_invalid_rule_path_types(self) -> None:
        cases = {
            "allowlist-string-paths": _global_config(
                "[[rules]]\n"
                'id = "one"\n'
                "[rules.allowlist]\n"
                'paths = "keep-single"\n'
            ),
            "allowlists-int-entry": _global_config(
                "[[rules]]\n"
                'id = "one"\n'
                "[[rules.allowlists]]\n"
                "paths = [1]\n"
            ),
            "allowlist-non-table": _global_config(
                "[[rules]]\n"
                'id = "one"\n'
                'allowlist = "bad"\n'
            ),
            "allowlists-empty-string": _global_config(
                "[[rules]]\n"
                'id = "one"\n'
                'allowlists = ""\n'
            ),
        }
        for label, source in cases.items():
            with self.subTest(label=label):
                with self.assertRaises(SystemExit):
                    SCAN.render_config(source.encode("utf-8"))


if __name__ == "__main__":
    unittest.main()
