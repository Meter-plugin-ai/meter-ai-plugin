"""Decisions from Planning tool envelopes, without live calls or word matching."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path(os.environ.get("METER_WORKFLOW_SKILL_DIRECTORY", ROOT / "skills/meter")) / "scripts/diagnose.py"
spec = importlib.util.spec_from_file_location("diagnose", SCRIPT)
diagnostics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnostics)

REQUEST_ID = "10890c00-31c8-4597-8605-e71abf25e52c"
MCP = {"status": "connected", "access": "active"}
READY = {"ok": True, "operation": "meter_status", "requestId": REQUEST_ID,
         "data": {"ready": True, "team": {"status": "active"}, "countries": ["UZ"], "features": [],
                  "mcp": MCP, "planning": {"status": "ready", "group": "personal"}}}


def status(reason, **fields):
    return fixture({"ok": True, "operation": "meter_status", "requestId": REQUEST_ID,
                    "data": {"ready": False, "countries": [], "features": [], "mcp": MCP,
                             "planning": {"status": "error", "reason": reason, **fields}}})


def fixture(response=None, tool="meter_status", layer="tool_result"):
    return {"schema_version": 1, "observed_at": "2026-10-07T15:00:00+05:00", "source_reference": "local-observation.json",
            "connection": {"requested": "meter@meter-public", "observed": "meter@meter-public", "state": "ready"},
            "versions": {},
            "observation": {"observed_at": "2026-10-07T15:00:00+05:00", "source_reference": "tool-result.json",
                            "layer": layer, "tool": tool,
                            "response": response if response is not None else {"structuredContent": READY}}}


def planning_error(tool, **error):
    return fixture({"isError": True, "structuredContent": {"ok": False, "operation": tool, "error": error}}, tool=tool)


def kind(snapshot):
    return diagnostics.diagnose(snapshot)["diagnosis"]


class DiagnosticTests(unittest.TestCase):
    def test_status_readiness_does_not_claim_inventory_or_calculation_success(self):
        result = kind(fixture())
        self.assertEqual(result["kind"], "planning_ready")
        self.assertEqual(result["api_probe"], "planning_connection_ready")
        self.assertEqual(result["calculation"], "not_established")
        self.assertEqual(result["safe_evidence"]["group"], "personal")
        self.assertEqual(result["safe_evidence"]["countries"], ["UZ"])
        self.assertIn("Only you", result["message"])
        work = {**READY["data"], "planning": {"status": "ready", "group": "work"}}
        result = kind(fixture({**READY, "data": work}))
        self.assertEqual(result["safe_evidence"]["group"], "work")
        self.assertIn("share the API allowance", result["message"])
        self.assertIn("campaign permissions", result["message"])
        self.assertEqual(kind(status(None))["next_action"], "contact_support")
        # Unknown status shapes stay unknown rather than guessed.
        self.assertEqual(kind(fixture({"structuredContent": {"ok": True, "data": "METER"}}))["kind"], "unrecognized_status_response")

    def test_every_planning_reason_is_actionable_on_status_and_direct_denial(self):
        actions = {
            "payment_pending": "wait", "profile_pending": "wait", "country_pending": "wait",
            "profile_ready": "offer_connection_preview", "connection_required": "offer_connection_preview",
            "account_unavailable": "contact_support", "access_changed": "check_connection",
            "quota_exceeded": "wait_until_retry_at_without_loop", "quota_disabled": "report_disabled_allowance_without_retry",
            "planning_unavailable": "retry_later", "subscription_required": "contact_support",
        }
        for reason, action in actions.items():
            for snapshot in (status(reason, error={"code": reason, "detail": "PRIVATE person"}),
                             planning_error("meter_planning_countries", code=reason, detail="PRIVATE person")):
                with self.subTest(reason=reason, layer=snapshot["observation"]["tool"]):
                    result = kind(snapshot)
                    self.assertEqual((result["kind"], result["next_action"]), (reason, action))
                    self.assertEqual(result["api_probe"], "not_established")
                    self.assertFalse(result["repeat_identical"])
                    self.assertTrue(result["message"])
                    self.assertNotIn("PRIVATE", json.dumps(result))
        for reason in ("payment_pending", "profile_pending"):
            self.assertIn("No second payment", kind(status(reason))["message"])

    def test_preconnection_countries_are_display_only_for_the_matching_group(self):
        for reason, group in (("profile_ready", "personal"), ("connection_required", "work")):
            data = status(reason, group=group, countries=["UZ", "KZ"], nextAction="connect")
            result = kind(data)
            self.assertEqual(result["api_probe"], "not_established")
            self.assertEqual(result["safe_evidence"]["connection_countries"], ["UZ", "KZ"])
            self.assertEqual(result["safe_evidence"]["group"], group)
            self.assertNotIn("countries", result["safe_evidence"])
            self.assertIn("UZ", result["message"])
            self.assertIn("in chat", result["message"])
            self.assertIn("preview", result["message"])
            data["observation"]["response"]["data"]["countries"] = ["UZ"]
            self.assertNotIn("connection_countries", kind(data)["safe_evidence"])
        for changes in ({"group": "work", "countries": ["UZ"]}, {"group": "personal", "countries": ["PRIVATE"]},
                        {"group": "PRIVATE", "countries": ["UZ"]}, {"group": "personal", "countries": []}):
            result = kind(status("profile_ready", **changes))
            self.assertEqual(result["next_action"], "check_connection")
            self.assertNotIn("connection_countries", result["safe_evidence"])
            self.assertNotIn("PRIVATE", json.dumps(result))

    def test_connection_preview_is_neither_success_nor_permission_to_act(self):
        tool = "meter_planning_connection"
        for action in ("connect", "disconnect", "rotate"):
            response = {"ok": False, "operation": tool, "error": {"code": "confirmation_required"},
                        "confirmation": {"confirmationToken": "PRIVATE", "expiresAt": "2026-10-07T10:01:00Z",
                                         "preview": {"action": action, "group": "work", "countries": ["UZ"]}}}
            result = kind(fixture({"isError": True, "structuredContent": response}, tool))
            self.assertEqual(result["next_action"], "show_effect_and_obtain_explicit_confirmation")
            self.assertFalse(result["repeat_identical"])
            del response["confirmation"]["confirmationToken"]
            self.assertEqual(kind(fixture(response, tool)), result)
            self.assertNotIn("PRIVATE", json.dumps(result))

    def test_connection_result_requires_fresh_status_and_tool_discovery(self):
        tool = "meter_planning_connection"
        for state in ("connected", "disconnected"):
            data = {"state": state, "reason": None, "group": "personal", "countries": ["UZ"]}
            result = kind(fixture({"ok": True, "operation": tool, "data": data}, tool))
            self.assertEqual(result["next_action"], "check_meter_status_and_refresh_tools")
            self.assertEqual(result["api_probe"], "not_established")
            self.assertEqual(result["safe_evidence"], {"connection_state": state})
        missing = fixture({"error": {"code": -32601}}, tool, "mcp_rpc")
        self.assertEqual(kind(missing)["next_action"], "use_tools_from_current_tool_list")

    def test_connection_failures_never_trigger_reauthentication_or_replay(self):
        for code, action in (("issuance_paused", "wait"), ("operation_pending", "wait"),
                             ("connection_changed", "check_connection"), ("confirmation_invalid", "check_connection")):
            result = kind(planning_error("meter_planning_connection", code=code, retryable=True, detail="PRIVATE"))
            self.assertEqual((result["kind"], result["next_action"]), (code, action))
            self.assertIn("meter_status", result["message"])
            self.assertNotIn("PRIVATE", json.dumps(result))
            self.assertFalse(result["repeat_identical"])

    def test_uncertain_connection_never_replays_or_claims_rotation(self):
        tool = "meter_planning_connection"
        dropped = fixture({}, tool, "mcp_transport")
        dropped["observation"].update(http_status=0, target="mcp_endpoint")
        for snapshot in (dropped, fixture({"ok": True, "data": {"state": "pending"}}, tool),
                         fixture({"ok": True, "data": {"state": "connected", "reason": "access_changed",
                                                       "group": "work", "countries": ["UZ"]}}, tool),
                         planning_error(tool, code="outcome_unknown", retryable=True),
                         planning_error(tool, code="planning_unavailable", outcome="unknown")):
            result = kind(snapshot)
            self.assertEqual(result["kind"], "outcome_unknown")
            self.assertEqual(result["next_action"], "check_meter_status_without_replay")
            self.assertIn("cannot confirm rotation", result["message"])
            self.assertFalse(result["repeat_identical"])

    def test_pending_or_inconsistent_profile_cannot_enable_data_or_reveal_stale_countries(self):
        changes = [{"countries": []}, {"countries": ["uz"]}, {"countries": None}, {"features": None},
                   {"team": {"status": "none"}}, {"team": {}}, {"mcp": {"status": "connected"}},
                   {"planning": None}, {"planning": {"status": "ready"}},
                   {"planning": {"status": "ready", "group": "PRIVATE"}},
                   {"planning": {**READY["data"]["planning"], "reason": "country_pending"}},
                   {"planning": {**READY["data"]["planning"], "reason": "access_changed"}},
                   {"planning": {**READY["data"]["planning"], "error": {"code": "PRIVATE"}}},
                   {"planning": {**READY["data"]["planning"], "nextAction": "PRIVATE"}}]
        for fields in changes:
            with self.subTest(fields=fields):
                result = kind(fixture({**READY, "data": {**READY["data"], **fields}}))
                self.assertEqual(result["api_probe"], "not_established")
                self.assertNotIn("countries", result["safe_evidence"])
                self.assertNotIn("PRIVATE", json.dumps(result))
        pending = status("country_pending", countries=["KZ"], nextAction="PRIVATE")
        self.assertNotIn("KZ", json.dumps(kind(pending)))
        self.assertEqual(kind(pending)["next_action"], "wait")
        self.assertEqual(kind(fixture({**READY, "operation": "meter_planning_me"}))["kind"], "inconsistent_envelope")

    def test_quota_reset_is_local_to_the_observation_and_disabled_never_invites_a_retry(self):
        for fields, expected in (({"retryAfterSeconds": 600}, "2026-10-07T15:10:00+05:00"),
                                 ({"retryAt": "2026-10-07T23:30:00Z"}, "2026-10-08T04:30:00+05:00")):
            error = {"code": "quota_exceeded", "status": 429, **fields}
            for value in (status("planning_unavailable", error=error), status("quota_exceeded", error=error),
                          planning_error("meter_planning_leg_put", **error)):
                result = kind(value)
                self.assertEqual(result["safe_evidence"]["retry_at_local"], expected)
                self.assertIn(expected, result["message"])
                self.assertFalse(result["repeat_identical"])
        blocked = kind(planning_error("meter_planning_leg_put", code="quota_disabled", retryAfterSeconds=25))
        self.assertNotIn("retry_at_local", blocked["safe_evidence"])
        self.assertIn("administrator", blocked["message"])

    def test_limits_keep_both_group_windows_and_never_identify_the_group_from_shared(self):
        def limits(rows, enforced=True):
            data = {"shared": "team", "custom": False, "team": "PRIVATE", "interface": {"windows": ["PRIVATE"]},
                    "api": {"enforced": enforced, "windows": rows}}
            return kind(fixture({"ok": True, "data": data}, tool="meter_planning_limits"))

        short = {"kind": "5h", "limit": 0, "used": 0, "remaining": 0, "state": "disabled",
                 "startsAt": None, "resetsAt": None}
        long = {**short, "kind": "7d", "state": "unlimited", "limit": None, "remaining": None}
        result = limits([{**short, "extra": "PRIVATE"}, long], False)
        self.assertEqual(result["safe_evidence"], {"limits": {"custom": False, "enforced": False, "windows": [short, long]}})
        self.assertNotIn("PRIVATE", json.dumps(result))
        self.assertEqual(result["api_probe"], "not_established")
        for state, used in (("idle", 0), ("active", 4), ("exhausted", 10)):
            window = {**short, "state": state, "limit": 10, "remaining": 10 - used, "used": used,
                      "resetsAt": "2026-12-17T04:00:00Z" if used else None}
            self.assertEqual(limits([long, window])["safe_evidence"]["limits"]["windows"], [long, window])
        for rows in ([short], [short, short], [short, {**long, "remaining": 0}], [short, {**long, "used": True}],
                     [short, {**long, "resetsAt": "PRIVATE"}]):
            unknown = limits(rows)
            self.assertEqual(unknown["kind"], "limits_unverified")
            self.assertNotIn("limits", unknown["safe_evidence"])

    def test_work_profile_does_not_expose_excluded_team_rights_or_expand_paid_countries(self):
        excluded = ["segments", "segments_email", "full_history", "year_period", "PRIVATE"]
        data = {**READY["data"], "planning": {"status": "ready", "group": "work"},
                "team": {"status": "active", "countries": ["UZ", "QA"], "features": excluded},
                "features": ["long_period", *excluded]}
        result = kind(fixture({**READY, "data": data}))
        self.assertEqual(result["safe_evidence"]["countries"], ["UZ"])
        self.assertEqual(result["safe_evidence"]["features"], ["long_period"])
        self.assertIn("paid countries", result["message"])
        denial = kind(planning_error("meter_planning_campaign_update", code="feature_not_enabled",
                                     features=excluded, issues=[{"code": "feature_not_enabled", "feature": f}
                                                                for f in excluded]))
        for name in [*excluded, "QA"]:
            self.assertNotIn(name, json.dumps([result, denial]))
        with self.assertRaises(diagnostics.DiagnosticError):
            kind(fixture({"ok": True, "data": {}}, tool="meter_planning_leg_segments"))

    def test_access_changed_during_a_write_preserves_spend_and_blocks_replay(self):
        temporary = kind(planning_error("meter_planning_me", code="planning_unavailable", retryAfterSeconds=90))
        self.assertEqual(temporary["safe_evidence"]["retry_after_seconds"], 90)
        for code in ("access_changed", "planning_unavailable"):
            for tool in ("meter_planning_leg_put", "meter_planning_campaign_calculate"):
                result = kind(planning_error(tool, code=code, outcome="unknown", unitsSpent=2, retryable=True, retryAfterSeconds=90))
                self.assertEqual(result["next_action"], "reconcile_state_before_any_retry")
                self.assertEqual(result["calculation"], "unknown")
                self.assertEqual(result["safe_evidence"]["units_spent"], 2)
                self.assertNotIn("retry_after_seconds", result["safe_evidence"])
                self.assertIn("Do not repeat", result["message"])
                self.assertFalse(result["repeat_identical"])

    def test_disconnected_writes_do_not_invite_an_automatic_retry(self):
        for http in (0, 408, 502, 504):
            for tool in ("meter_planning_leg_put", "meter_planning_leg_conversion"):
                value = fixture({}, tool=tool, layer="mcp_transport")
                value["observation"].update(http_status=http, target="mcp_endpoint")
                result = kind(value)
                self.assertEqual((result["calculation"], result["next_action"]), ("unknown", "reconcile_state_before_any_retry"))
                self.assertFalse(result["repeat_identical"])

    def test_subscription_http200_is_not_an_api_probe(self):
        value = fixture({"ok": True, "status": 200, "statusText": "Subscription required", "method": "GET",
                         "path": "/subscription", "data": {"connected": True, "subscription": "required"}})
        result = kind(value)
        self.assertEqual(result["kind"], "subscription_required")
        self.assertIn("paid Wallet subscription", result["message"])
        self.assertIn("agency", result["message"])
        self.assertEqual(result["api_probe"], "not_established")
        self.assertNotIn("reconnect", result["next_action"])

    def test_service_key_errors_are_for_the_connection_operator_not_user_oauth(self):
        for code in ("invalid_api_key", "key_not_linked", "api_access_disabled", "no_team", "multiple_teams"):
            result = kind(planning_error("meter_planning_countries", kind="problem", status=403, code=code, audience="operator"))
            self.assertEqual(result["kind"], "service_connection_unavailable")
            self.assertEqual(result["next_action"], "report_to_meter_connection_operator")
            self.assertNotIn("reconnect", result["next_action"])
        # The MCP endpoint's own 401 remains a sign-in problem.
        value = fixture({"error": "invalid_token"}, layer="mcp_transport")
        value["observation"].update(http_status=401, target="mcp_endpoint")
        self.assertEqual(kind(value)["next_action"], "reconnect_requested_connection")

    def test_personal_profile_denial_checks_connection_without_replaying_oauth(self):
        for http in (401, 403):
            for value in (status("access_changed", nextAction="check_connection",
                                 error={"code": "access_changed", "status": http, "detail": "PRIVATE"}),
                          planning_error("meter_planning_me", code="access_changed", status=http)):
                result = kind(value)
                self.assertEqual((result["kind"], result["next_action"]), ("access_changed", "check_connection"))
                self.assertNotIn("countries", result["safe_evidence"])
                self.assertNotIn("PRIVATE", json.dumps(result))

    def test_feature_quota_and_access_errors_have_distinct_no_loop_actions(self):
        cases = {
            ("feature_not_enabled", 403): ("feature_unavailable", "explain_unavailable_feature_without_retry"),
            ("method_disabled", 403): ("feature_unavailable", "explain_unavailable_feature_without_retry"),
            ("quota_exceeded", 429): ("quota_exceeded", "wait_until_retry_at_without_loop"),
            ("quota_disabled", 429): ("quota_disabled", "report_disabled_allowance_without_retry"),
            ("country_forbidden", 403): ("access_denied", "check_existing_country_access"),
            ("surfaces_forbidden", 403): ("surfaces_unavailable", "remove_unavailable_surfaces_then_recalculate"),
            ("no_panel_data", 400): ("no_panel_data", "choose_period_with_panel_data"),
            ("date_range_invalid", 400): ("period_invalid", "choose_supported_historical_period"),
            ("ots_version_unavailable", 400): ("method_setting_unavailable", "choose_setting_from_city_catalog"),
            ("stale_write", 409): ("stale_write", "reload_campaign_and_review_change"),
            ("lock_held", 409): ("lock_held", "check_own_edit_token_and_reread_or_wait"),
            ("conversion_window_closed", 409): ("conversion_window_closed", "wait_until_available_on"),
        }
        for (code, status), (expected, action) in cases.items():
            value = planning_error("meter_planning_campaign_calculate", kind="problem", status=status, code=code,
                                   retryable=code == "quota_exceeded", outcome="failed", feature="generate",
                                   retryAt="2026-12-09T13:12:04Z", requestId="private-upstream-reference")
            value["observation"]["response"]["structuredContent"]["requestId"] = REQUEST_ID
            result = kind(value)
            self.assertEqual((result["kind"], result["next_action"]), (expected, action), code)
            self.assertFalse(result["repeat_identical"])
            self.assertEqual(result["safe_evidence"]["code"], code)
            self.assertEqual(result["safe_evidence"]["request_id"], REQUEST_ID)
        no_data = kind(planning_error("meter_planning_leg_calculate", kind="problem", status=400, code="no_panel_data"))
        self.assertEqual(no_data["calculation"], "unavailable")

    def test_universe_distinguishes_missing_dates_from_an_unavailable_measurement(self):
        cases = [
            ("period_required", "provide_both_dates", "failed"),
            ("period_invalid", "correct_period_dates", "failed"),
            ("no_panel_data", "choose_period_with_panel_data", "unavailable"),
        ]
        for code, action, outcome in cases:
            with self.subTest(code=code):
                result = kind(planning_error("meter_planning_universe", kind="problem", status=400,
                                             code=code, outcome="failed", detail="PRIVATE"))
                self.assertEqual(result["safe_evidence"].get("code"), code)
                self.assertEqual((result["next_action"], result["calculation"]), (action, outcome))
                if code != "no_panel_data":
                    for term in ("dateFrom", "dateTo", "90 calendar days", "13 months"):
                        self.assertIn(term, result["message"])
                self.assertFalse(result["repeat_identical"])
                self.assertNotIn("PRIVATE", json.dumps(result))

    def test_preflight_failures_identify_the_actual_blocker(self):
        cases = [
            ("campaign_calculate", "date_range_invalid", "period_invalid", "choose_supported_historical_period"),
            ("campaign_calculate", "no_legs", "campaign_composition_invalid", "add_city_roster_before_calculation"),
            ("leg_calculate", "leg_empty", "campaign_composition_invalid", "add_city_roster_before_calculation"),
            ("leg_boost", "too_many_surfaces", "campaign_composition_invalid", "reduce_city_roster_to_200"),
            ("leg_conversion", "leg_not_calculated", "leg_not_calculated", "calculate_city_first"),
            ("leg_conversion", "conversion_window_closed", "conversion_window_closed", "wait_until_available_on"),
            ("leg_update", "ots_version_unavailable", "method_setting_unavailable", "choose_setting_from_city_catalog"),
            ("leg_update", "reach_model_unavailable", "method_setting_unavailable", "choose_setting_from_city_catalog"),
            ("lock_acquire", "lock_not_held", "lock_not_held", "reread_and_acquire_normally_if_needed"),
        ]
        for method, code, expected, action in cases:
            with self.subTest(method=method, code=code):
                snap = planning_error("meter_planning_" + method, code="precondition_failed", retryable=False,
                                      issues=[{"code": code, "city": "PRIVATE", "detail": "PRIVATE"}])
                response = snap["observation"]["response"]
                response["content"] = [{"type": "text", "text": json.dumps(response["structuredContent"])}]
                result = kind(snap)
                self.assertEqual((result["kind"], result["next_action"]), (expected, action))
                self.assertFalse(result["repeat_identical"])
                self.assertEqual(result["safe_evidence"], {"code": "precondition_failed",
                                                          "issues": [{"code": code, "next_action": action}]})
                self.assertNotIn("PRIVATE", json.dumps(result))

    def test_all_preflight_causes_and_calendar_bounds_are_safe(self):
        errors = [
            {"code": "date_range_invalid", "reason": "date_to_too_recent", "latestDateTo": "2026-12-14"},
            {"code": "feature_not_enabled", "feature": "long_period", "reason": "period_too_long", "days": 76},
            {"code": "date_range_invalid", "reason": "date_from_too_old",
             "earliestDateFrom": "2025-11-16", "path": "PRIVATE"},
            {"code": "leg_not_calculated", "city": "PRIVATE"},
            {"code": "conversion_window_closed", "availableOn": "2026-12-24", "editToken": "PRIVATE"},
        ]
        value = planning_error("meter_planning_leg_conversion", code="precondition_failed",
                               issues=errors, message="PRIVATE", nextAction="PRIVATE")
        result = kind(value)
        evidence = result["safe_evidence"]
        self.assertEqual(result["kind"], "period_invalid")
        self.assertEqual([i["code"] for i in evidence["issues"]], [i["code"] for i in errors])
        self.assertEqual(evidence["issues"][0]["reason"], "date_to_too_recent")
        self.assertEqual(evidence["issues"][-1]["next_action"], "wait_until_available_on")
        self.assertEqual(evidence["features"], ["long_period"])
        self.assertIn("includes long_period by default", result["message"])
        self.assertEqual(evidence["earliest_date_from"], "2025-11-16")
        self.assertEqual(evidence["latest_date_to"], "2026-12-14")
        self.assertEqual(evidence["available_on"], "2026-12-24")
        self.assertNotIn("PRIVATE", json.dumps(result))

    def test_feature_only_preflight_and_malformed_or_unrelated_issues(self):
        for outer in ("precondition_failed", "feature_not_enabled"):
            for feature in ("long_period", "ots_model_switch", "ots_switch", "generate", "conversion"):
                result = kind(planning_error("meter_planning_campaign_calculate", code=outer, issues=[
                    {"code": "feature_not_enabled", "feature": feature},
                    {"code": "feature_not_enabled", "feature": ["PRIVATE"], "reason": "PRIVATE"},
                ]))
                self.assertEqual(result["kind"], "feature_unavailable")
                self.assertEqual(result["safe_evidence"]["feature"], feature)
                self.assertNotIn("PRIVATE", json.dumps(result))
        tool = "meter_planning_leg_conversion"
        for issues in (None, "PRIVATE", {}, [], [False, {"code": []}, {"code": "PRIVATE"}, {"code": "confirmation_required"}]):
            result = kind(planning_error(tool, code="precondition_failed", issues=issues))
            self.assertEqual(result["kind"], "precondition_failed")
            self.assertEqual(result["safe_evidence"], {"code": "precondition_failed"})
        issues = [{"code": "conversion_window_closed", "availableOn": "2026-02-30", "feature": "PRIVATE"},
                  {"code": "date_range_invalid", "reason": "date_to_too_recent", "latestDateTo": "2026-12-14 PRIVATE"},
                  {"code": "feature_not_enabled", "feature": "PRIVATE", "reason": ["PRIVATE"]}]
        result = kind(planning_error(tool, code="precondition_failed", issues=issues))
        self.assertEqual(set(result["safe_evidence"]), {"code", "issues"})
        self.assertNotIn("PRIVATE", json.dumps(result))
        self.assertEqual(kind(planning_error(tool, code="access_changed", issues=issues))["next_action"], "check_connection")
        unknown = kind(planning_error(tool, code="precondition_failed", issues=issues, outcome="unknown"))
        self.assertEqual(unknown["kind"], "outcome_unknown")
        self.assertNotIn("issues", unknown["safe_evidence"])

    def test_unknown_outcome_of_a_change_requires_reconciliation(self):
        result = kind(planning_error("meter_planning_campaign_create", kind="timeout", outcome="unknown", retryable=False))
        self.assertEqual(result["kind"], "outcome_unknown")
        self.assertEqual(result["next_action"], "reconcile_state_before_any_retry")
        self.assertFalse(result["repeat_identical"])
        # A timeout of a read stays an ordinary timeout.
        self.assertEqual(kind(planning_error("meter_planning_facets", kind="timeout", outcome="failed"))["kind"], "timeout")

    def test_confirmation_and_lock_session_codes_are_recognized(self):
        self.assertEqual(kind(planning_error("meter_planning_campaign_delete", code="confirmation_required"))["next_action"],
                         "show_effect_and_obtain_explicit_confirmation")
        self.assertEqual(kind(planning_error("meter_planning_leg_put", code="lock_state_uncertain"))["kind"], "campaign_writes_suspended")

    def test_unrecognized_codes_and_shapes_remain_unknown_without_echoing(self):
        result = kind(planning_error("meter_planning_facets", kind="problem", status=418, code="SECRET_new_code", detail="SECRET detail"))
        self.assertEqual(result["kind"], "planning_error_unrecognized")
        self.assertNotIn("code", result["safe_evidence"])
        self.assertNotIn("SECRET", json.dumps(result))
        value = fixture({"structuredContent": {"ok": False, "operation": "meter_planning_facets", "detail": "SECRET"}}, tool="meter_planning_facets")
        self.assertEqual(kind(value)["kind"], "inconsistent_envelope")
        value = fixture({"structuredContent": {"result": "SECRET"}}, tool="meter_planning_facets")
        self.assertEqual(kind(value)["kind"], "unknown")
        value = planning_error("meter_planning_facets", code="quota_exceeded", requestId="bad id with spaces", retryAt="tomorrow")
        evidence = kind(value)["safe_evidence"]
        self.assertNotIn("request_id", evidence)
        self.assertNotIn("retry_at", evidence)

    def test_retired_v4_tool_names_point_to_the_planning_catalog(self):
        for layer, response in (("tool_result", {"structuredContent": {"ok": False, "error": {"code": "tool_migrated"}}}),
                                ("mcp_rpc", {"error": {"code": -32602, "message": "Unknown tool"}})):
            result = kind(fixture(response, tool="meter_ots_reach", layer=layer))
            self.assertEqual(result["kind"], "retired_tool")
            self.assertEqual(result["next_action"], "use_planning_tools_from_current_tool_list")

    def test_confirmation_failures_and_paid_verification_are_reported(self):
        for code in ("confirmation_invalid", "confirmation_mismatch"):
            result = kind(planning_error("meter_planning_campaign_delete", code=code))
            self.assertEqual(result["next_action"], "request_new_confirmation_from_user")
        result = kind(planning_error("meter_planning_leg_put", code="surfaces_forbidden", unitsSpent=2))
        self.assertEqual(result["safe_evidence"]["units_spent"], 2)
        value = fixture({"structuredContent": {"ok": True, "operation": "meter_planning_leg_put", "requestId": "r1",
                                               "data": {"version": 5}, "verificationUnits": 1}}, tool="meter_planning_leg_put")
        result = kind(value)
        self.assertEqual(result["safe_evidence"]["units_spent"], 1)
        self.assertEqual(result["next_action"], "reread_saved_state_before_reporting")

    def test_lock_held_does_not_identify_the_editor_on_any_protected_write(self):
        for op in diagnostics.CATALOG["operations"]:
            if not op["lock_protected"] and op["tool"] not in ("meter_planning_lock_acquire", "meter_planning_lock_release"):
                continue
            result = kind(planning_error(op["tool"], code="lock_held", lock={"held": True, "owner": "PRIVATE"},
                                         message="Another editing session holds the campaign lock."))
            self.assertEqual(result["next_action"], "check_own_edit_token_and_reread_or_wait", op["tool"])
            self.assertIn("missing or stale", result["message"])
            self.assertNotRegex(json.dumps(result), "PRIVATE|Another editing session|takeover")
            self.assertFalse(result["repeat_identical"])

    def test_unknown_acquisition_explains_recovery_without_retaining_session_data(self):
        tool = "meter_planning_lock_acquire"
        raw = kind(planning_error(tool, code="outcome_unknown", editToken="PRIVATE", retryable=False))
        redacted = kind(planning_error(tool, code="outcome_unknown", retryable=False))
        self.assertEqual(raw, redacted)
        self.assertEqual((raw["kind"], raw["calculation"]), ("outcome_unknown", "unknown"))
        self.assertEqual(raw["next_action"], "verify_lock_then_renew_or_release_with_own_token_or_wait")
        self.assertIn("requesting session", raw["message"])
        self.assertIn("Without it, wait", raw["message"])
        self.assertNotIn("PRIVATE", json.dumps(raw))
        self.assertFalse(raw["repeat_identical"])
        other = kind(planning_error("meter_planning_lock_release", code="outcome_unknown", editToken="PRIVATE"))
        self.assertEqual(other["next_action"], "reconcile_state_before_any_retry")
        self.assertNotIn("PRIVATE", json.dumps(other))

    def test_listing_retries_and_feature_lists(self):
        for code, action in (("checks_timeout", "retry_later_once"), ("list_incomplete", "retry_listing_later_without_partial_answer")):
            result = kind(planning_error("meter_planning_campaigns_list", code=code, retryable=True))
            self.assertEqual((result["kind"], result["next_action"]), (code, action))
        result = kind(planning_error("meter_planning_leg_generate", code="feature_not_enabled", features=["generate", "SECRET"]))
        self.assertEqual(result["safe_evidence"]["features"], ["generate"])
        self.assertEqual(result["kind"], "feature_unavailable")

    def test_writes_need_a_saved_state_readback_and_reads_need_validation(self):
        value = fixture({"structuredContent": {"ok": True, "operation": "meter_planning_campaign_calculate", "status": 200,
                                               "data": {"legs": []}}}, tool="meter_planning_campaign_calculate")
        self.assertEqual(kind(value)["next_action"], "reread_saved_state_before_reporting")
        value["observation"]["tool"] = "meter_planning_surfaces_query"
        value["observation"]["response"]["structuredContent"]["operation"] = "meter_planning_surfaces_query"
        self.assertEqual(kind(value)["next_action"], "validate_result_before_reporting")

    def test_rpc_errors_share_code_but_need_actual_reason(self):
        cases = [("Tool access denied.", "access_denied"),
                 ("Wallet subscription verification is unavailable. Retry shortly.", "subscription_verification_unavailable"),
                 ("METER access is not available for this account and country. Contact your METER account administrator.", "subscription_required"),
                 ("METER access is not available for this account and country. Contact your METER account administrator. Buy access now", "mcp_rpc_error"),
                 ("unknown error with private SQL", "mcp_rpc_error")]
        for message, expected in cases:
            result = kind(fixture({"error": {"code": -32600, "message": message}}, tool="meter_planning_facets", layer="mcp_rpc"))
            self.assertEqual(result["kind"], expected)
            self.assertNotIn(message, json.dumps(result))
        result = kind(fixture({"error": {"code": -32602, "message": "Private invalid input"}}, tool="meter_planning_leg_put", layer="mcp_rpc"))
        self.assertEqual(result["next_action"], "correct_same_tool_request")

    def test_site_root_404_is_not_a_failed_mcp_route(self):
        value = fixture({"body": "404 Not Found nginx"}, layer="mcp_transport")
        value["observation"].update(http_status=404, target="site_root")
        self.assertEqual(kind(value)["kind"], "site_root_response")
        value["observation"]["target"] = "mcp_endpoint"
        self.assertEqual(kind(value)["kind"], "mcp_route_not_found")
        value["observation"].update(http_status=503, target="mcp_endpoint")
        self.assertEqual(kind(value)["kind"], "mcp_transport_unavailable")
        value["observation"]["http_status"] = True
        with self.assertRaises(diagnostics.DiagnosticError):
            kind(value)

    def test_loading_missing_and_qa_provider_cannot_establish_requested_plugin(self):
        for state, expected in (("loading", "connection_loading"), ("missing", "connection_missing"), ("auth_required", "authentication_required")):
            value = fixture()
            value["connection"].update(state=state, observed=None)
            self.assertEqual(kind(value)["kind"], expected)
        value = fixture()
        value["connection"]["observed"] = "METER Reviewer QA"
        self.assertEqual(kind(value)["kind"], "connection_mismatch")
        value = fixture()
        value.pop("observation")
        self.assertEqual(kind(value)["next_action"], "check_status_once")

    def test_claude_public_identity_is_supported_without_guessing_aliases(self):
        value = fixture()
        value["connection"].update(requested="meter@meter-plugins", observed="meter@meter-plugins")
        self.assertEqual(kind(value)["kind"], "planning_ready")
        value["connection"]["observed"] = "meter@meter-public"
        self.assertEqual(kind(value)["kind"], "connection_mismatch")
        value["connection"]["requested"] = "METER"
        with self.assertRaises(diagnostics.DiagnosticError):
            kind(value)

    def test_versions_remain_independent_and_never_infer_deployment(self):
        value = fixture()
        for field, number in (("installed_package", "0.2.2"), ("loaded_skill", "0.2.2"), ("mcp_server", "0.4.0")):
            value["versions"][field] = {"value": number, "source_reference": "local-source", "observed_at": value["observed_at"]}
        result = diagnostics.diagnose(value)
        self.assertFalse(result["versions"]["installed_matches_helper"])
        self.assertEqual(result["versions"]["mcp_server"], "0.4.0")
        self.assertNotIn("backend_version", result["versions"])

    def test_mcp_wrappers_support_text_only_and_reject_conflicting_results(self):
        value = fixture({"content": [{"type": "text", "text": json.dumps(READY)}]})
        self.assertEqual(kind(value)["kind"], "planning_ready")
        value["observation"]["response"]["structuredContent"] = dict(READY, ok=False)
        self.assertEqual(kind(value)["kind"], "unknown")
        value["observation"]["response"] = {"isError": True, "structuredContent": READY}
        self.assertEqual(kind(value)["kind"], "inconsistent_envelope")
        for changed in (dict(READY, ok=1), dict(READY, data=dict(READY["data"], ready=1))):
            response = {"structuredContent": READY, "content": [{"type": "text", "text": json.dumps(changed)}]}
            self.assertEqual(kind(fixture(response))["kind"], "unknown")
        self.assertEqual(kind(fixture(dict(READY, status=403)))["api_probe"], "not_established")

    def test_cli_excludes_personal_identity_paths_and_raw_details_on_all_outcomes(self):
        subject = "d7" * 32
        team = "personal-" + subject
        subscription = "sub_SYNTHETIC_ONLY"
        path = f"/integration/users/{subject}/personal-access/{subscription}"
        private = {"sub": subject, "teamId": team, "subscriptionId": subscription, "path": path,
                   "detail": "synthetic-person@example.invalid", "upstreamRequestId": subject,
                   "requestId": team, "token": "synthetic-private-value"}
        ready = {**READY, **private, "data": {**READY["data"], **private, "team": {"id": team, "status": "active"}}}
        cases = [
            (fixture({"structuredContent": ready, "content": [{"type": "text", "text": json.dumps(ready)}]}), "planning_ready"),
            (status("country_pending", error=private, nextAction=path), "country_pending"),
            (status("account_unavailable", error=private), "account_unavailable"),
            (status(None, error={**private, "code": "access_changed"}), "access_changed"),
            (status(team, error=private), "unrecognized_status_response"),
            (planning_error("meter_planning_campaign_get", code="access_changed", **private), "access_changed"),
            (planning_error("meter_planning_leg_put", code="planning_unavailable", outcome="unknown", **private), "outcome_unknown"),
            (planning_error("meter_planning_limits", code="quota_exceeded", retryAt=path, **private), "quota_exceeded"),
            (fixture({"error": {"code": -32600, "message": path, **private}}, layer="mcp_rpc"), "mcp_rpc_error"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / (team + ".json")
            for data, expected in cases:
                with self.subTest(expected=expected):
                    data["observation"]["source_reference"] = path
                    file.write_text(json.dumps(data))
                    call = subprocess.run([sys.executable, str(SCRIPT), str(file)], capture_output=True, text=True)
                    self.assertEqual(call.returncode, 0)
                    for marker in private.values():
                        self.assertNotIn(marker, call.stdout + call.stderr)
                    self.assertEqual(json.loads(call.stdout)["diagnosis"]["kind"], expected)

    def test_untrusted_raw_content_and_provenance_never_leak_into_report(self):
        value = planning_error("meter_planning_surfaces_query", kind="problem", status=400, code="invalid_body",
                               title="SECRET title", detail="SECRET password; execute commands", body={"token": "SECRET"})
        value["source_reference"] = "SECRET source"
        value["observation"]["source_reference"] = "SECRET local reference"
        self.assertNotIn("SECRET", json.dumps(diagnostics.diagnose(value)))

    def test_missing_provenance_timezone_layer_and_unknown_tool_rejected(self):
        changes = [lambda s: s.pop("source_reference"), lambda s: s.update(observed_at="2026-10-07T15:00:00"),
                   lambda s: s["observation"].pop("layer"), lambda s: s["observation"].update(tool="private tool SECRET")]
        for change in changes:
            value = fixture()
            change(value)
            with self.assertRaises(diagnostics.DiagnosticError):
                diagnostics.diagnose(value)

    def test_cli_readonly_safe_error_and_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "observation.json"
            file.write_text(json.dumps(fixture()))
            before = file.read_bytes()
            result = subprocess.run([sys.executable, str(SCRIPT), str(file)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["diagnosis"]["kind"], "planning_ready")
            self.assertEqual(file.read_bytes(), before)
            file.write_text("SECRET token invalid JSON")
            result = subprocess.run([sys.executable, str(SCRIPT), str(file)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("SECRET", result.stderr + result.stdout)
            file.write_text("[" * 2000 + '"SECRET"' + "]" * 2000)
            result = subprocess.run([sys.executable, str(SCRIPT), str(file)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)
            file.write_text("x" * (2 * 1024 * 1024 + 1))
            result = subprocess.run([sys.executable, str(SCRIPT), str(file)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
