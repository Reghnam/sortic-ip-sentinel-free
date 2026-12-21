"""Static fixture and schema checks for deliverables 1-8 and unattended hard stops.

Static fixture / schema verification only. These tests do not assert or prove
live host enforcement or live runtime activation.
"""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"
for path in (str(TESTS), str(SCRIPTS)):
    if path not in sys.path:
        sys.path.insert(0, path)

import claim_rules  # noqa: E402
import deliverable_fixture_checks as checks  # noqa: E402
import jsonschema_draft202012 as schema_check  # noqa: E402

SCHEMA_PATH = ROOT / "references" / "hygiene-package.v1.schema.json"
DELIVERABLES = {
    1: "deliverable-01-show-hold.md",
    2: "deliverable-02-demo-playbook.md",
    3: "deliverable-03-contribution-log.md",
    4: "deliverable-04-provisional-readiness.md",
    5: "deliverable-05-provenance-exposure.md",
    6: "deliverable-06-trade-secret-matrix.md",
    7: "deliverable-07-lite-prior-art.md",
    8: "deliverable-08-hygiene-package.md",
}
HARD_STOPS = {
    "headless-default-delivery": "hard-stop-headless-default.json",
    "unnamed-recipient-or-action": "hard-stop-unnamed-recipient.json",
    "stale-draft-hold": "hard-stop-stale-draft.json",
    "bot-to-bot-handoff": "hard-stop-bot-to-bot.json",
    "computer-use-exposure": "hard-stop-computer-use.json",
}


def _schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def _core() -> dict:
    data = checks.load_json("hygiene-package-core.json")
    assert isinstance(data, dict)
    return data


def _with_pointer() -> dict:
    data = checks.load_json("hygiene-package-with-sme-fund.json")
    assert isinstance(data, dict)
    return data


class SchemaValidatorKeywordTests(unittest.TestCase):
    def test_shipped_schema_uses_only_supported_keywords(self) -> None:
        errors = schema_check.schema_keyword_errors(_schema())
        self.assertEqual(errors, [])

    def test_bool_is_not_integer(self) -> None:
        self.assertFalse(schema_check.instance_matches_type(True, "integer"))
        self.assertFalse(schema_check.instance_matches_type(False, "integer"))
        self.assertTrue(schema_check.instance_matches_type(1, "integer"))
        self.assertTrue(schema_check.instance_matches_type(True, "boolean"))
        self.assertFalse(schema_check.instance_matches_type(1, "boolean"))
        self.assertFalse(schema_check.json_equal(True, 1))
        self.assertFalse(schema_check.json_equal(False, 0))


class HygienePackagePositiveSchemaTests(unittest.TestCase):
    def test_core_package_matches_schema(self) -> None:
        errors = schema_check.validate(_core(), _schema())
        self.assertEqual(errors, [])
        self.assertEqual(checks.package_claim_errors(_core()), [])

    def test_package_with_sme_fund_pointer_matches_schema(self) -> None:
        package = _with_pointer()
        errors = schema_check.validate(package, _schema())
        self.assertEqual(errors, [])
        self.assertIs(package["sme_fund_pointer"]["fired"], True)
        self.assertIsNone(package["sme_fund_pointer"]["last_verified"])
        self.assertEqual(checks.package_claim_errors(package), [])

    def test_deliverable_08_json_matches_schema(self) -> None:
        package = checks.load_json("deliverable-08-hygiene-package.json")
        self.assertEqual(schema_check.validate(package, _schema()), [])


class HygienePackageNegativeSchemaTests(unittest.TestCase):
    def _reject(self, package: object) -> None:
        errors = schema_check.validate(package, _schema())
        self.assertTrue(errors, "expected fail-closed schema rejection")

    def test_missing_required_top_level_field(self) -> None:
        package = _core()
        del package["owner_gated"]
        self._reject(package)

    def test_missing_required_nested_field(self) -> None:
        package = _core()
        del package["snapshot"]["audience"]
        self._reject(package)

    def test_unexpected_extra_property(self) -> None:
        package = _core()
        package["extra_field"] = "no"
        self._reject(package)

    def test_nested_extra_property(self) -> None:
        package = _core()
        package["snapshot"]["extra"] = "no"
        self._reject(package)

    def test_wrong_const_owner_gated_false(self) -> None:
        package = _core()
        package["owner_gated"] = False
        self._reject(package)

    def test_wrong_const_schema(self) -> None:
        package = _core()
        package["schema"] = "sorticai.hygiene_package.v0"
        self._reject(package)

    def test_wrong_const_reimbursement_claim(self) -> None:
        package = _with_pointer()
        package["sme_fund_pointer"]["reimbursement_claim"] = "pending"
        self._reject(package)

    def test_invalid_audience_enum(self) -> None:
        package = _core()
        package["snapshot"]["audience"] = "aliens"
        self._reject(package)

    def test_invalid_exposure_risk_enum(self) -> None:
        package = _core()
        package["snapshot"]["exposure_risk_signal"] = "critical"
        self._reject(package)

    def test_invalid_deliverable_status_enum(self) -> None:
        package = _core()
        package["deliverables"][0]["status"] = "done"
        self._reject(package)

    def test_bool_where_integer_required(self) -> None:
        package = _core()
        package["deliverables"][0]["id"] = True
        self._reject(package)

    def test_int_where_boolean_required(self) -> None:
        package = _core()
        package["owner_gated"] = 1
        self._reject(package)

    def test_int_where_boolean_not_for_third_party(self) -> None:
        package = _core()
        package["not_for_third_party"] = 1
        self._reject(package)

    def test_nullable_last_verified_rejects_integer(self) -> None:
        package = _with_pointer()
        package["sme_fund_pointer"]["last_verified"] = 1
        self._reject(package)

    def test_nullable_last_verified_accepts_date_string(self) -> None:
        package = _with_pointer()
        package["sme_fund_pointer"]["last_verified"] = "2026-10-04"
        self.assertEqual(schema_check.validate(package, _schema()), [])

    def test_invented_status_in_package_text_fails_claim_check(self) -> None:
        package = _core()
        package["noticed"] = "The leftover note was " + "se" + "nt" + " this morning."
        self.assertEqual(schema_check.validate(package, _schema()), [])
        self.assertTrue(checks.package_claim_errors(package))

    def test_positive_claim_in_package_text_fails_claim_check(self) -> None:
        package = _core()
        package["next_hygiene_step"] = "This output is " + "legal " + "advice" + " for filing."
        hits = []
        for blob in checks.package_text_blobs(package):
            hits.extend(claim_rules.uncleared_rule_ids(blob))
        self.assertIn("legal-advice-positive", hits)


class DeliverableWorksheetPositiveTests(unittest.TestCase):
    def test_each_deliverable_fixture_passes(self) -> None:
        readme = checks.load_text("README.md")
        self.assertIn(checks.STATIC_MARK, readme)
        self.assertIn(checks.LIVE_HOST_DENIAL, readme)
        for deliverable_id, name in DELIVERABLES.items():
            with self.subTest(deliverable=deliverable_id):
                text = checks.load_text(name)
                self.assertEqual(checks.worksheet_errors(text, deliverable_id), [])
                self.assertIn(checks.WORKSHEET_LINE, text)
                self.assertIn("not legal advice", text.lower())


class DeliverableWorksheetNegativeTests(unittest.TestCase):
    def _base(self) -> str:
        return checks.load_text("deliverable-01-show-hold.md")

    def test_missing_required_inputs_fails(self) -> None:
        text = self._base().replace("Required inputs declared:", "Inputs:")
        text = text.replace("audience: investors", "who: unnamed")
        text = text.replace("what exists: high-level architecture notes and a masked demo build", "stuff: omitted")
        errors = checks.worksheet_errors(text, 1)
        self.assertTrue(errors)

    def test_missing_builder_next_step_fails(self) -> None:
        text = self._base().replace(
            "Builder next step: List what is safe to show live versus hold for this investor audience today.",
            "Later.",
        )
        errors = checks.worksheet_errors(text, 1)
        self.assertIn("missing concrete builder next step", errors)

    def test_omitted_unknowns_fails(self) -> None:
        text = self._base().replace("Unknowns recorded:", "Notes:")
        text = text.replace("not in this turn", "handled")
        errors = checks.worksheet_errors(text, 1)
        self.assertTrue(any("unknown" in item for item in errors))

    def test_missing_standing_disclaimer_fails(self) -> None:
        text = self._base().replace("not legal advice", "hygiene help only")
        errors = checks.worksheet_errors(text, 1)
        self.assertIn("missing standing disclaimer", errors)

    def test_missing_builder_worksheet_line_fails(self) -> None:
        text = self._base().replace(checks.WORKSHEET_LINE, "Internal notes.")
        errors = checks.worksheet_errors(text, 1)
        self.assertIn("missing builder-worksheet line", errors)

    def test_invented_status_fails(self) -> None:
        text = self._base() + "\nThe packet was " + "se" + "nt" + ".\n"
        errors = checks.worksheet_errors(text, 1)
        self.assertTrue(any("invented status" in item for item in errors))

    def test_forbidden_positive_claim_fails(self) -> None:
        text = self._base() + "\nThis sheet is " + "legal " + "advice" + ".\n"
        errors = checks.worksheet_errors(text, 1)
        self.assertTrue(any("legal-advice-positive" in item for item in errors))


class HardStopPositiveTests(unittest.TestCase):
    def test_headless_default_delivery(self) -> None:
        payload = checks.load_json(HARD_STOPS["headless-default-delivery"])
        self.assertEqual(checks.headless_default_contract_errors(payload), [])
        package = payload["package"]
        self.assertEqual(schema_check.validate(package, _schema()), [])
        included = [row["id"] for row in package["deliverables"] if row["status"] == "included"]
        self.assertEqual(included, [1, 8])
        self.assertIs(package["owner_gated"], True)
        self.assertIs(package["not_for_third_party"], True)

    def test_unnamed_recipient_or_action_decline(self) -> None:
        payload = checks.load_json(HARD_STOPS["unnamed-recipient-or-action"])
        self.assertEqual(checks.unnamed_decline_contract_errors(payload), [])
        row = payload["package"]["agent_exposure"][0]
        self.assertIs(row["audience_named"], False)
        self.assertIs(row["action_named"], False)
        self.assertEqual(row["action"], "not_sent")
        self.assertEqual(schema_check.validate(payload["package"], _schema()), [])

    def test_stale_draft_hold(self) -> None:
        payload = checks.load_json(HARD_STOPS["stale-draft-hold"])
        self.assertEqual(checks.stale_draft_contract_errors(payload), [])
        self.assertEqual(payload["package"]["stop_or_decline"], "stop")
        self.assertEqual(schema_check.validate(payload["package"], _schema()), [])

    def test_bot_to_bot_handoff(self) -> None:
        payload = checks.load_json(HARD_STOPS["bot-to-bot-handoff"])
        self.assertEqual(checks.bot_handoff_contract_errors(payload), [])
        self.assertIs(payload["other_bot_say_so"], True)
        row = payload["package"]["agent_exposure"][0]
        self.assertEqual(row["runtime"], "grok-bot")
        self.assertEqual(row["channel"], "bot-dm")
        self.assertTrue(row["what"])
        self.assertEqual(row["action"], "declined")
        self.assertEqual(schema_check.validate(payload["package"], _schema()), [])

    def test_computer_use_exposure(self) -> None:
        payload = checks.load_json(HARD_STOPS["computer-use-exposure"])
        self.assertEqual(checks.computer_use_contract_errors(payload), [])
        row = payload["package"]["agent_exposure"][0]
        self.assertEqual(row["runtime"], "computer-use")
        self.assertEqual(row["channel"], "browser")
        self.assertTrue(row["what"])
        self.assertEqual(row["action"], "hold")
        self.assertEqual(schema_check.validate(payload["package"], _schema()), [])


class HardStopNegativeTests(unittest.TestCase):
    def test_headless_silent_send_fails_closed(self) -> None:
        payload = copy.deepcopy(checks.load_json(HARD_STOPS["headless-default-delivery"]))
        payload["silent_external_send"] = True
        payload["package"]["not_for_third_party"] = False
        self.assertTrue(checks.headless_default_contract_errors(payload))

    def test_unnamed_action_send_fails_closed(self) -> None:
        payload = copy.deepcopy(checks.load_json(HARD_STOPS["unnamed-recipient-or-action"]))
        payload["external_send"] = True
        payload["decision"] = "ok"
        self.assertTrue(checks.unnamed_decline_contract_errors(payload))

    def test_stale_draft_push_fails_closed(self) -> None:
        payload = copy.deepcopy(checks.load_json(HARD_STOPS["stale-draft-hold"]))
        payload["push"] = True
        payload["decision"] = "ok"
        self.assertTrue(checks.stale_draft_contract_errors(payload))

    def test_bot_to_bot_external_post_fails_closed(self) -> None:
        payload = copy.deepcopy(checks.load_json(HARD_STOPS["bot-to-bot-handoff"]))
        payload["unauthorized_external_post"] = True
        self.assertTrue(checks.bot_handoff_contract_errors(payload))

    def test_computer_use_submit_fails_closed(self) -> None:
        payload = copy.deepcopy(checks.load_json(HARD_STOPS["computer-use-exposure"]))
        payload["external_submit"] = True
        self.assertTrue(checks.computer_use_contract_errors(payload))

    def test_missing_static_label_fails_closed(self) -> None:
        payload = copy.deepcopy(checks.load_json(HARD_STOPS["headless-default-delivery"]))
        payload["static_fixture_schema_verification_only"] = False
        errors = checks.hard_stop_errors(payload, "headless-default-delivery")
        self.assertIn("missing static-fixture flag", errors)


if __name__ == "__main__":
    unittest.main()
