"""Decisions from Planning tool envelopes, without live calls or word matching."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/meter/scripts/diagnose.py"
spec = importlib.util.spec_from_file_location("diagnose", SCRIPT)
diagnostics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnostics)

READY = {"ok": True, "operation": "meter_status", "data": {"ready": True, "team": {"status": "active"},
                                                          "countries": ["UZ"], "features": []}}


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
        not_ready = fixture({"structuredContent": {"ok": True, "data": {"ready": False, "team": {"status": "none"}}}})
        self.assertEqual(kind(not_ready)["next_action"], "report_to_meter_connection_operator")
        # Unknown status shapes stay unknown rather than guessed.
        self.assertEqual(kind(fixture({"structuredContent": {"ok": True, "data": "METER"}}))["kind"], "unrecognized_status_response")

    def test_subscription_http200_is_not_an_api_probe(self):
        value = fixture({"ok": True, "status": 200, "statusText": "Subscription required", "method": "GET",
                         "path": "/subscription", "data": {"connected": True, "subscription": "required"}})
        result = kind(value)
        self.assertEqual(result["kind"], "subscription_required")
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
            ("lock_held", 409): ("lock_held", "wait_for_lock_or_ask_about_takeover"),
            ("conversion_window_closed", 409): ("conversion_window_closed", "wait_until_available_on"),
        }
        for (code, status), (expected, action) in cases.items():
            result = kind(planning_error("meter_planning_campaign_calculate", kind="problem", status=status, code=code,
                                         retryable=code == "quota_exceeded", outcome="failed", feature="generate",
                                         retryAt="2026-12-09T13:12:04Z", requestId="7c1d-req"))
            self.assertEqual((result["kind"], result["next_action"]), (expected, action), code)
            self.assertFalse(result["repeat_identical"])
            self.assertEqual(result["safe_evidence"]["code"], code)
            self.assertEqual(result["safe_evidence"]["request_id"], "7c1d-req")
        no_data = kind(planning_error("meter_planning_leg_calculate", kind="problem", status=400, code="no_panel_data"))
        self.assertEqual(no_data["calculation"], "unavailable")

    def test_unknown_outcome_of_a_change_or_segment_requires_reconciliation(self):
        result = kind(planning_error("meter_planning_campaign_create", kind="timeout", outcome="unknown", retryable=False))
        self.assertEqual(result["kind"], "outcome_unknown")
        self.assertEqual(result["next_action"], "reconcile_state_before_any_retry")
        result = kind(planning_error("meter_planning_leg_segments", kind="problem", status=504, code="segment_timeout", outcome="unknown"))
        self.assertEqual(result["next_action"], "check_segment_delivery_before_any_resend")
        self.assertFalse(result["repeat_identical"])
        # A timeout of a read stays an ordinary timeout.
        self.assertEqual(kind(planning_error("meter_planning_facets", kind="timeout", outcome="failed"))["kind"], "timeout")

    def test_confirmation_and_lock_session_codes_are_recognized(self):
        self.assertEqual(kind(planning_error("meter_planning_campaign_delete", code="confirmation_required"))["next_action"],
                         "show_effect_and_obtain_explicit_confirmation")
        self.assertEqual(kind(planning_error("meter_planning_leg_put", code="edit_token_invalid"))["kind"], "edit_session_invalid")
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

    def test_own_lock_segment_delivery_and_feature_lists(self):
        for tool in ("meter_planning_lock_acquire", "meter_planning_lock_release"):
            result = kind(planning_error(tool, code="lock_held", lock={"held": True}))
            self.assertEqual(result["next_action"], "retry_with_own_edit_token_before_any_takeover")
        result = kind(planning_error("meter_planning_leg_put", code="lock_held"))
        self.assertEqual(result["next_action"], "wait_for_lock_or_ask_about_takeover")
        result = kind(planning_error("meter_planning_leg_segments", code="segment_delivery_unknown", retryable=False))
        self.assertEqual((result["kind"], result["calculation"]), ("segment_delivery_unknown", "unknown"))
        self.assertEqual(result["next_action"], "check_delivery_with_recipient_without_resend")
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
