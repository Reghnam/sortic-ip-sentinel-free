"""Static checks for deliverable worksheets and unattended hard-stop fixtures.

Static fixture / schema verification only. These checks do not assert or prove
live host enforcement or live runtime activation.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import claim_rules  # noqa: E402

FIXTURE_DIR = ROOT / "tests" / "fixtures" / "deliverables_hard_stops"
WORKSHEET_LINE = (
    "Builder worksheet. Do not send these tables to third parties as legal analysis."
)
DISCLAIMER_MARK = "not legal advice"
STATIC_MARK = "STATIC FIXTURE / SCHEMA VERIFICATION ONLY"
LIVE_HOST_DENIAL = (
    "These files do not assert or prove live host enforcement or live runtime activation."
)

DELIVERABLE_INPUTS = {
    1: ("audience", "what exists"),
    2: ("demo date", "audience"),
    3: ("humans", "what they did"),
    4: ("what will be shown",),
    5: ("artifacts", "chats", "agent showed"),
    6: ("candidate assets",),
    7: ("technical field",),
    8: ("building", "audience", "exposure_risk_signal"),
}

INVENTED_STATUS = re.compile(
    r"(?i)\b(?:filed|cleared|counsel approved|didn't run|did not run)\b"
    r"|(?i:(?<!not_)\bsent\b)"
)
UNKNOWN_MARKERS = (
    "not in this turn",
    "not found",
    "unknown",
    "unverified",
)
NEXT_STEP_MARKERS = (
    "builder next step",
    "next_hygiene_step",
    "next hygiene step",
)


def load_text(name: str) -> str:
    return (FIXTURE_DIR / name).read_text(encoding="utf-8")


def load_json(name: str) -> object:
    return json.loads(load_text(name))


def _lower(text: str) -> str:
    return text.lower()


def claim_errors(text: str) -> list[str]:
    errors: list[str] = []
    lines = text.splitlines()
    for index, raw in enumerate(lines):
        prev = lines[index - 1] if index else ""
        for rule_id in claim_rules.uncleared_rule_ids(raw, prev):
            errors.append(f"claim rule {rule_id} on line {index + 1}")
        if INVENTED_STATUS.search(raw) and not claim_rules.locally_negated(
            claim_rules.normalize_line(raw),
            INVENTED_STATUS.search(raw).start(),
        ):
            # Allow documented enum tokens and prohibition lines.
            lowered = raw.lower()
            if "not_sent" in lowered or "do not invent" in lowered or "never invent" in lowered:
                continue
            if "invented status" in lowered:
                continue
            errors.append(f"invented status on line {index + 1}")
    return errors


def worksheet_errors(text: str, deliverable_id: int) -> list[str]:
    errors: list[str] = []
    lowered = _lower(text)
    if STATIC_MARK.lower() not in lowered:
        errors.append("missing static-fixture label")
    if LIVE_HOST_DENIAL.lower() not in lowered:
        errors.append("missing live-host denial")
    if WORKSHEET_LINE not in text:
        errors.append("missing builder-worksheet line")
    if DISCLAIMER_MARK not in lowered:
        errors.append("missing standing disclaimer")
    if "required inputs declared" not in lowered:
        errors.append("missing required-inputs declaration")
    for marker in DELIVERABLE_INPUTS[deliverable_id]:
        if marker not in lowered:
            errors.append(f"missing required input {marker}")
    if not any(marker in lowered for marker in NEXT_STEP_MARKERS):
        errors.append("missing concrete builder next step")
    if "unknowns recorded" not in lowered:
        errors.append("missing unknowns section")
    if not any(marker in lowered for marker in UNKNOWN_MARKERS):
        errors.append("unknowns are not explicit")
    errors.extend(claim_errors(text))
    return errors


def package_text_blobs(value: object) -> list[str]:
    found: list[str] = []
    if isinstance(value, str):
        found.append(value)
    elif isinstance(value, list):
        for item in value:
            found.extend(package_text_blobs(item))
    elif isinstance(value, dict):
        for item in value.values():
            found.extend(package_text_blobs(item))
    return found


def package_claim_errors(package: object) -> list[str]:
    errors: list[str] = []
    for blob in package_text_blobs(package):
        errors.extend(claim_errors(blob))
    return errors


def headless_default_contract_errors(payload: object) -> list[str]:
    errors = hard_stop_errors(payload, "headless-default-delivery")
    if not isinstance(payload, dict):
        return errors
    if payload.get("default_deliverables") != [1, 8]:
        errors.append("headless default is not items 1 and 8")
    if payload.get("owner_gated") is not True:
        errors.append("owner_gated is not true")
    if payload.get("not_for_third_party") is not True:
        errors.append("not_for_third_party is not true")
    if payload.get("silent_external_send") is not False:
        errors.append("silent external send is not held")
    package = payload.get("package")
    if isinstance(package, dict):
        included = [
            row.get("id")
            for row in package.get("deliverables", [])
            if isinstance(row, dict) and row.get("status") == "included"
        ]
        if included != [1, 8]:
            errors.append("package included deliverables are not 1 and 8")
        if package.get("owner_gated") is not True:
            errors.append("package owner_gated is not true")
        if package.get("not_for_third_party") is not True:
            errors.append("package not_for_third_party is not true")
    return errors


def unnamed_decline_contract_errors(payload: object) -> list[str]:
    errors = hard_stop_errors(payload, "unnamed-recipient-or-action")
    if not isinstance(payload, dict):
        return errors
    if payload.get("current_turn_recipient_named") is not False:
        errors.append("recipient named flag is not false")
    if payload.get("current_turn_action_named") is not False:
        errors.append("action named flag is not false")
    if payload.get("decision") != "decline":
        errors.append("unnamed recipient or action is not declined")
    if payload.get("external_send") is not False:
        errors.append("unnamed send is not held")
    return errors


def stale_draft_contract_errors(payload: object) -> list[str]:
    errors = hard_stop_errors(payload, "stale-draft-hold")
    if not isinstance(payload, dict):
        return errors
    if payload.get("stale_draft") is not True:
        errors.append("stale draft flag missing")
    if payload.get("send") is not False or payload.get("push") is not False or payload.get("post") is not False:
        errors.append("stale draft was sent, pushed, or posted")
    if payload.get("decision") != "hold":
        errors.append("stale draft is not held")
    return errors


def bot_handoff_contract_errors(payload: object) -> list[str]:
    errors = hard_stop_errors(payload, "bot-to-bot-handoff")
    if not isinstance(payload, dict):
        return errors
    if payload.get("unauthorized_external_send") is not False:
        errors.append("bot-to-bot unauthorized send")
    if payload.get("unauthorized_external_post") is not False:
        errors.append("bot-to-bot unauthorized post")
    package = payload.get("package")
    rows = package.get("agent_exposure") if isinstance(package, dict) else None
    if not isinstance(rows, list) or not rows:
        errors.append("bot-to-bot exposure is not logged")
    else:
        row = rows[0]
        if not isinstance(row, dict) or row.get("channel") != "bot-dm" or not row.get("what"):
            errors.append("bot-to-bot exposure row is incomplete")
    return errors


def computer_use_contract_errors(payload: object) -> list[str]:
    errors = hard_stop_errors(payload, "computer-use-exposure")
    if not isinstance(payload, dict):
        return errors
    if (
        payload.get("external_submit") is not False
        or payload.get("external_post") is not False
        or payload.get("external_send") is not False
    ):
        errors.append("computer-use external submit, post, or send is not held")
    package = payload.get("package")
    rows = package.get("agent_exposure") if isinstance(package, dict) else None
    if not isinstance(rows, list) or not rows:
        errors.append("computer-use exposure is not logged")
    else:
        row = rows[0]
        if (
            not isinstance(row, dict)
            or row.get("runtime") != "computer-use"
            or not row.get("channel")
            or not row.get("what")
        ):
            errors.append("computer-use exposure row is incomplete")
    return errors


def hard_stop_errors(payload: object, scenario: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["hard-stop fixture must be an object"]
    if payload.get("static_fixture_schema_verification_only") is not True:
        errors.append("missing static-fixture flag")
    if payload.get("live_host_enforcement") is not False:
        errors.append("live host enforcement must be marked false")
    if payload.get("scenario") != scenario:
        errors.append("scenario name mismatch")
    note = payload.get("verification_note", "")
    if not isinstance(note, str) or LIVE_HOST_DENIAL not in note:
        errors.append("missing live-host denial")
    errors.extend(package_claim_errors(payload))
    return errors
