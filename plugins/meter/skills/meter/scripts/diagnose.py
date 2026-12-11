#!/usr/bin/env python3
"""Classify local METER observations without calling, retrying or changing a service."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys

PACKAGES = {"meter@meter-public", "meter@meter-plugins"}
CATALOG = json.loads(Path(__file__).resolve().parents[1].joinpath("references/planning-operations.json").read_text())
PLANNING_TOOLS = {op["tool"] for op in CATALOG["operations"]}
NON_READ_TOOLS = {op["tool"] for op in CATALOG["operations"] if op["effect"] != "read"}
TOOLS = PLANNING_TOOLS | {CATALOG["status_tool"]["tool"]}
# Names of the retired v4 catalog. A call from an older client gets a tool_migrated answer.
RETIRED_TOOLS = {"meter_query_surfaces", "meter_collect_surfaces", "meter_universe", "meter_calc_2media",
                 "meter_mock_campaign", "meter_ots_reach", "meter_ots_reach_by_surface", "meter_ots_reach_with_broadcast",
                 "meter_ots_report", "meter_statistic_profile_rate", "meter_new_ots", "meter_new_ots_reach",
                 "meter_new_ots_reach_by_surface", "meter_new_ots_reach_with_broadcast", "meter_new_ots_profile_rate"}
FEATURES = {"generate", "conversion", "segments", "segments_email", "ots_switch", "ots_model_switch",
            "long_period", "year_period", "full_history"}
# Planning problem codes and plugin-side codes -> (diagnosis, next action, calculation state).
CODES = {
    "invalid_api_key": ("service_connection_unavailable", "report_to_meter_connection_operator", "failed"),
    "key_not_linked": ("service_connection_unavailable", "report_to_meter_connection_operator", "failed"),
    "api_access_disabled": ("service_connection_unavailable", "report_to_meter_connection_operator", "failed"),
    "account_disabled": ("service_connection_unavailable", "report_to_meter_connection_operator", "failed"),
    "no_team": ("service_connection_unavailable", "report_to_meter_connection_operator", "failed"),
    "multiple_teams": ("service_connection_unavailable", "report_to_meter_connection_operator", "failed"),
    "method_disabled": ("feature_unavailable", "explain_unavailable_feature_without_retry", "unavailable"),
    "feature_not_enabled": ("feature_unavailable", "explain_unavailable_feature_without_retry", "unavailable"),
    "feature_unavailable": ("feature_unavailable", "explain_unavailable_feature_without_retry", "unavailable"),
    "country_forbidden": ("access_denied", "check_existing_country_access", "failed"),
    "country_unavailable": ("access_denied", "check_existing_country_access", "failed"),
    "city_unavailable": ("access_denied", "use_city_id_from_authorized_catalog", "failed"),
    "city_forbidden": ("access_denied", "use_city_id_from_authorized_catalog", "failed"),
    "surfaces_forbidden": ("surfaces_unavailable", "remove_unavailable_surfaces_then_recalculate", "failed"),
    "unknown_surfaces": ("surfaces_unavailable", "remove_unavailable_surfaces_then_recalculate", "failed"),
    "forbidden": ("action_forbidden", "explain_campaign_permission", "failed"),
    "forbidden_action": ("action_forbidden", "explain_campaign_permission", "failed"),
    "not_found": ("not_found", "verify_ids_from_listing", "failed"),
    "quota_exceeded": ("quota_exceeded", "wait_until_retry_at_without_loop", "failed"),
    "quota_disabled": ("quota_disabled", "report_disabled_allowance_without_retry", "failed"),
    "body_too_large": ("request_too_large", "split_request", "failed"),
    "request_too_large": ("request_too_large", "split_request", "failed"),
    "too_many_ids": ("request_too_large", "split_request", "failed"),
    "result_too_large": ("result_too_large", "use_query_pages_without_repeating_paid_call", "failed"),
    "invalid_body": ("invalid_arguments", "correct_same_request", "failed"),
    "invalid_input": ("invalid_arguments", "correct_same_request", "failed"),
    "invalid_arguments": ("invalid_arguments", "correct_same_request", "failed"),
    "version_required": ("invalid_arguments", "read_campaign_version_then_retry_change", "failed"),
    "country_required": ("invalid_arguments", "correct_same_request", "failed"),
    "audience_invalid": ("invalid_arguments", "correct_same_request", "failed"),
    "generate_invalid": ("invalid_arguments", "correct_same_request", "failed"),
    "leg_patch_empty": ("invalid_arguments", "correct_same_request", "failed"),
    "ots_version_invalid": ("method_setting_unavailable", "choose_setting_from_city_catalog", "failed"),
    "ots_version_unavailable": ("method_setting_unavailable", "choose_setting_from_city_catalog", "failed"),
    "ots_filter_unsupported": ("method_setting_unavailable", "choose_setting_from_city_catalog", "failed"),
    "reach_model_invalid": ("method_setting_unavailable", "choose_setting_from_city_catalog", "failed"),
    "reach_model_unavailable": ("method_setting_unavailable", "choose_setting_from_city_catalog", "failed"),
    "segment_types_invalid": ("invalid_arguments", "correct_same_request", "failed"),
    "segment_destination_required": ("invalid_arguments", "correct_same_request", "failed"),
    "segment_ages_invalid": ("invalid_arguments", "correct_same_request", "failed"),
    "meta_ad_account_invalid": ("invalid_arguments", "correct_same_request", "failed"),
    "email_invalid": ("invalid_arguments", "correct_same_request", "failed"),
    "segment_rejected": ("segment_rejected", "report_rejection_without_retry", "failed"),
    "no_pois": ("invalid_arguments", "correct_same_request", "failed"),
    "too_many_pois": ("invalid_arguments", "correct_same_request", "failed"),
    "unknown_pois": ("invalid_arguments", "use_poi_ids_from_city_listing", "failed"),
    "date_range_invalid": ("period_invalid", "choose_supported_historical_period", "failed"),
    "no_panel_data": ("no_panel_data", "choose_period_with_panel_data", "unavailable"),
    "no_legs": ("campaign_composition_invalid", "add_city_roster_before_calculation", "failed"),
    "leg_empty": ("campaign_composition_invalid", "add_city_roster_before_calculation", "failed"),
    "too_many_surfaces": ("campaign_composition_invalid", "reduce_city_roster_to_200", "failed"),
    "no_alternative": ("no_alternative", "keep_current_roster", "unavailable"),
    "conversion_rejected": ("conversion_unavailable", "report_unavailable_conversion", "unavailable"),
    "stale_write": ("stale_write", "reload_campaign_and_review_change", "failed"),
    "lock_held": ("lock_held", "wait_for_lock_or_ask_about_takeover", "failed"),
    "segment_delivery_unknown": ("segment_delivery_unknown", "check_delivery_with_recipient_without_resend", "unknown"),
    "edit_token_invalid": ("edit_session_invalid", "reacquire_lock_then_reread", "failed"),
    "lock_state_uncertain": ("campaign_writes_suspended", "retry_later_without_write", "failed"),
    "campaign_store_unavailable": ("campaign_writes_suspended", "retry_later_without_write", "failed"),
    "campaign_busy": ("campaign_busy", "retry_later", "failed"),
    "confirmation_required": ("confirmation_required", "show_effect_and_obtain_explicit_confirmation", "not_established"),
    "list_too_large": ("list_too_large", "narrow_listing", "failed"),
    "list_incomplete": ("list_incomplete", "retry_listing_later_without_partial_answer", "failed"),
    "checks_timeout": ("checks_timeout", "retry_later_once", "failed"),
    "outcome_unknown": ("outcome_unknown", "reconcile_state_before_any_retry", "unknown"),
    "segment_timeout": ("outcome_unknown", "check_segment_delivery_before_any_resend", "unknown"),
    "leg_not_calculated": ("leg_not_calculated", "calculate_city_first", "failed"),
    "conversion_window_closed": ("conversion_window_closed", "wait_until_available_on", "unavailable"),
    "poi_not_measurable": ("poi_not_measurable", "choose_calibrated_poi", "unavailable"),
    "stale_owner_grant": ("inventory_grant_stale", "contact_meter_manager", "failed"),
    "conversion_busy": ("conversion_busy", "wait_retry_after", "failed"),
    "upstream_unavailable": ("planning_unavailable", "retry_later_once", "failed"),
    "service_unavailable": ("planning_unavailable", "retry_later_once", "failed"),
    "calculation_timeout": ("timeout", "reread_campaign_before_retry", "failed"),
    "gateway_timeout": ("timeout", "reread_campaign_before_retry", "failed"),
    "internal_error": ("planning_internal_error", "report_request_id", "failed"),
    "upstream_invalid": ("planning_response_invalid", "report_without_repeating_paid_call", "failed"),
    "tool_migrated": ("retired_tool", "use_planning_tools_from_current_tool_list", "not_established"),
    "confirmation_invalid": ("confirmation_invalid", "request_new_confirmation_from_user", "failed"),
    "confirmation_mismatch": ("confirmation_invalid", "request_new_confirmation_from_user", "failed"),
    "precondition_failed": ("precondition_failed", "reread_campaign_and_review_change", "failed"),
    "planning_unavailable": ("planning_unavailable", "retry_later_once", "failed"),
    "access_denied": ("access_denied", "check_existing_country_access", "failed"),
}
KINDS = {
    "timeout": ("timeout", "retain_request_and_check_service", "failed"),
    "aborted": ("cancelled", "retain_request_without_retry", "cancelled"),
    "network": ("api_connection_failed", "check_service_availability", "failed"),
    "redirect": ("planning_response_invalid", "report_to_meter_connection_operator", "failed"),
    "invalid_response": ("planning_response_invalid", "report_without_repeating_paid_call", "failed"),
    "response_too_large": ("result_too_large", "use_query_pages_without_repeating_paid_call", "failed"),
    "request_too_large": ("request_too_large", "split_request", "failed"),
    "configuration": ("service_connection_unavailable", "report_to_meter_connection_operator", "failed"),
}
SAFE_ID = re.compile(r"[A-Za-z0-9._:-]{1,128}")


class DiagnosticError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise DiagnosticError(message)


def provenance(value):
    require(isinstance(value, dict), "observation must be an object")
    require(isinstance(value.get("source_reference"), str) and value["source_reference"].strip(), "source_reference required")
    try:
        timestamp = datetime.fromisoformat(value["observed_at"].replace("Z", "+00:00"))
        require(timestamp.utcoffset() is not None, "observed_at requires a timezone")
    except (KeyError, AttributeError, ValueError):
        raise DiagnosticError("observed_at must be an ISO timestamp with timezone") from None


def version(value):
    if value is None:
        return None
    provenance(value)
    raw = value.get("value")
    require(isinstance(raw, str) and len(raw) <= 80 and re.fullmatch(r"v?\d+\.\d+\.\d+(?:-[A-Za-z0-9.-]+)?(?:\+[A-Za-z0-9.-]+)?", raw), "invalid version observation")
    return raw


def unwrap(response):
    """Structured content is authoritative; conflicting JSON text is not ignored."""
    if not isinstance(response, dict):
        return None
    candidates = []
    if isinstance(response.get("structuredContent"), dict):
        candidates.append(response["structuredContent"])
    if "content" in response:
        for item in response["content"] if isinstance(response["content"], list) else []:
            if isinstance(item, dict) and item.get("type") == "text":
                try:
                    parsed = json.loads(item.get("text", ""))
                    if isinstance(parsed, dict):
                        candidates.append(parsed)
                except (ValueError, TypeError):
                    pass
    if candidates:
        if any(candidate != candidates[0] for candidate in candidates[1:]):
            return None
        return candidates[0]
    return response if "content" not in response else None


def classify(observation):
    layer = observation.get("layer")
    require(layer in ("mcp_transport", "mcp_rpc", "tool_result"), "observation layer must be explicit")
    tool = observation.get("tool")
    require(tool is None or (isinstance(tool, str) and tool in TOOLS | RETIRED_TOOLS), "use a canonical tool name")
    if layer == "tool_result":
        require(tool in TOOLS | RETIRED_TOOLS, "tool_result needs a canonical tool name")
    result = {"kind": "unknown", "layer": layer, "tool": tool, "api_probe": "not_established",
              "calculation": "not_established", "next_action": "inspect_retained_observation",
              "repeat_identical": False, "safe_evidence": {}}

    def set_kind(kind, action, calculation="not_established"):
        result.update(kind=kind, next_action=action, calculation=calculation)
        return result

    if layer == "mcp_transport":
        status = observation.get("http_status")
        require(type(status) is int and 0 <= status <= 599, "transport http_status required")
        result["safe_evidence"]["http_status"] = status
        target = observation.get("target")
        require(target in ("mcp_endpoint", "site_root", "unknown"), "transport target must be explicit")
        if target != "mcp_endpoint":
            return set_kind("site_root_response" if target == "site_root" else "unknown_transport_target", "check_requested_connection")
        if status == 401:
            return set_kind("authentication_required", "reconnect_requested_connection")
        if status == 403:
            return set_kind("access_denied", "check_account_and_country_access")
        if status == 404:
            return set_kind("mcp_route_not_found", "verify_configured_mcp_endpoint")
        if status in (429, 502, 503, 504) or status >= 500:
            return set_kind("mcp_transport_unavailable", "check_transport_then_retry_later")
        if status == 0:
            return set_kind("mcp_connection_failed", "check_client_transport")
        return set_kind("mcp_transport_response", "inspect_rpc_or_tool_result")
    response = unwrap(observation.get("response"))
    if response is None:
        return result
    if layer == "mcp_rpc":
        error = response.get("error")
        if not isinstance(error, dict):
            return result
        code, message = error.get("code"), error.get("message")
        if type(code) is not int:
            return set_kind("mcp_rpc_error", "inspect_retained_observation")
        result["safe_evidence"]["rpc_code"] = code
        if tool in RETIRED_TOOLS:
            return set_kind("retired_tool", "use_planning_tools_from_current_tool_list")
        if code == -32602:
            return set_kind("invalid_arguments", "correct_same_tool_request")
        if code == -32601 and tool in RETIRED_TOOLS | {None}:
            return set_kind("tool_not_found", "use_tools_from_current_tool_list")
        if code == -32600 and message == "Tool access denied.":
            return set_kind("access_denied", "inspect_request_scope_then_access")
        if code == -32600 and message == "Wallet subscription verification is unavailable. Retry shortly.":
            return set_kind("subscription_verification_unavailable", "retry_subscription_check_later")
        access_message = "METER access is not available for this account and country. Contact your METER account administrator."
        if code == -32600 and message in (access_message, "MCP error -32600: " + access_message):
            return set_kind("subscription_required", "check_subscription_for_signed_in_user_and_country")
        return set_kind("mcp_rpc_error", "inspect_retained_observation")
    if tool in RETIRED_TOOLS:
        # An older client called a v4 name; the new catalog replaces it.
        return set_kind("retired_tool", "use_planning_tools_from_current_tool_list")
    ok = response.get("ok")
    if type(ok) is not bool:
        return result
    wrapper = observation.get("response")
    if isinstance(wrapper, dict) and wrapper.get("isError") is True and ok:
        return set_kind("inconsistent_envelope", "inspect_retained_observation")
    status = response.get("status")
    if type(status) is int and 0 <= status <= 599:
        result["safe_evidence"]["http_status"] = status
    if ok:
        if tool == "meter_status":
            data = response.get("data")
            if response.get("path") == "/subscription" and isinstance(data, dict) and data.get("subscription") == "required":
                return set_kind("subscription_required", "check_subscription_for_signed_in_user_and_country")
            if isinstance(data, dict) and type(data.get("ready")) is bool:
                planning = data.get("planning") if isinstance(data.get("planning"), dict) else {}
                if planning.get("status") in ("ready", "team_inactive", "error"):
                    result["safe_evidence"]["planning_status"] = planning["status"]
                if data["ready"]:
                    result["api_probe"] = "planning_connection_ready"
                    return set_kind("planning_ready", "validate_requested_operation")
                return set_kind("planning_not_ready", "report_to_meter_connection_operator")
            return set_kind("unrecognized_status_response", "inspect_retained_observation")
        if "data" not in response:
            return result
        if type(response.get("verificationUnits")) is int and response["verificationUnits"] >= 0:
            result["safe_evidence"]["units_spent"] = response["verificationUnits"]
        if tool in NON_READ_TOOLS:
            return set_kind("tool_response_received", "reread_saved_state_before_reporting", "response_received")
        return set_kind("tool_response_received", "validate_result_before_reporting", "response_received")
    error = response.get("error")
    if not isinstance(error, dict):
        return set_kind("inconsistent_envelope", "inspect_retained_observation")
    code, kind = error.get("code"), error.get("kind")
    evidence = result["safe_evidence"]
    if type(error.get("status")) is int and 0 <= error["status"] <= 599:
        evidence["http_status"] = error["status"]
    if isinstance(code, str) and code in CODES:
        evidence["code"] = code
    for source, target in (("requestId", "request_id"), ("upstreamRequestId", "upstream_request_id")):
        if isinstance(error.get(source), str) and SAFE_ID.fullmatch(error[source]):
            evidence[target] = error[source]
    if type(error.get("retryAfterSeconds")) is int and error["retryAfterSeconds"] >= 0:
        evidence["retry_after_seconds"] = error["retryAfterSeconds"]
    for source, target in (("retryAt", "retry_at"), ("availableOn", "available_on")):
        try:
            if isinstance(error.get(source), str):
                datetime.fromisoformat(error[source].replace("Z", "+00:00"))
                evidence[target] = error[source]
        except ValueError:
            pass
    if isinstance(error.get("feature"), str) and error["feature"] in FEATURES:
        evidence["feature"] = error["feature"]
    features = error.get("features")
    if isinstance(features, list):
        named = sorted({f for f in features if isinstance(f, str) and f in FEATURES})
        if named:
            evidence["features"] = named
            if len(named) == 1:
                evidence.setdefault("feature", named[0])
    for source, target in (("unitsSpent", "units_spent"), ("verificationUnits", "units_spent")):
        if type(error.get(source)) is int and error[source] >= 0:
            evidence[target] = error[source]
    if error.get("outcome") in ("failed", "unknown"):
        evidence["outcome"] = error["outcome"]
    if error.get("audience") in ("operator", "user"):
        evidence["audience"] = error["audience"]
    # An unknown outcome of a change or external send must be reconciled before anything else.
    if code == "segment_delivery_unknown":
        return set_kind(*CODES[code])
    # The server recognises the lock holder only by its editToken: a lock_held answer to renewing
    # or releasing one's own lock means the token was missing, not that someone else holds it.
    if code == "lock_held" and tool in ("meter_planning_lock_acquire", "meter_planning_lock_release"):
        return set_kind("lock_held", "retry_with_own_edit_token_before_any_takeover", "failed")
    if error.get("outcome") == "unknown" or code in ("outcome_unknown", "segment_timeout"):
        action = "check_segment_delivery_before_any_resend" if tool == "meter_planning_leg_segments" or code == "segment_timeout" \
            else "reconcile_state_before_any_retry"
        return set_kind("outcome_unknown", action, "unknown")
    if isinstance(code, str) and code in CODES:
        return set_kind(*CODES[code])
    if error.get("audience") == "operator":
        return set_kind("service_connection_unavailable", "report_to_meter_connection_operator", "failed")
    if isinstance(kind, str) and kind in KINDS:
        return set_kind(*KINDS[kind])
    return set_kind("planning_error_unrecognized", "inspect_retained_observation", "failed")


def diagnose(snapshot):
    require(isinstance(snapshot, dict) and type(snapshot.get("schema_version")) is int and snapshot["schema_version"] == 1, "unsupported diagnostic schema")
    provenance(snapshot)
    connection = snapshot.get("connection")
    require(isinstance(connection, dict) and isinstance(connection.get("requested"), str) and connection["requested"] in PACKAGES,
            "requested connection must identify the public Codex or Claude package")
    requested = connection["requested"]
    state = connection.get("state")
    require(state in ("ready", "loading", "missing", "auth_required", "unknown"), "invalid connection state")
    observed = connection.get("observed")
    require(observed is None or isinstance(observed, str), "observed connection must be a client-reported identity or null")
    facts = snapshot.get("versions", {})
    require(isinstance(facts, dict), "versions must be an object")
    helper_version = json.loads(Path(__file__).parent.parent.joinpath("references/package-version.json").read_text())["version"]
    versions = {"helper_package": helper_version, "installed_package": version(facts.get("installed_package")),
                "loaded_skill": version(facts.get("loaded_skill")), "mcp_server": version(facts.get("mcp_server")),
                "installed_matches_helper": None}
    if observed == requested and versions["installed_package"] is not None:
        versions["installed_matches_helper"] = versions["installed_package"] == helper_version
    diagnosis = {"kind": "connection_unknown", "layer": "client", "tool": None, "api_probe": "not_established",
                 "calculation": "not_established", "next_action": "discover_requested_connection",
                 "repeat_identical": False, "safe_evidence": {}}
    if observed is not None and observed != requested:
        diagnosis.update(kind="connection_mismatch", next_action="select_requested_connection")
    elif state in ("loading", "missing", "auth_required"):
        diagnosis.update(kind={"loading": "connection_loading", "missing": "connection_missing", "auth_required": "authentication_required"}[state],
                         next_action={"loading": "finish_discovery_then_check_once", "missing": "check_requested_plugin_installation", "auth_required": "reconnect_requested_connection"}[state])
    elif state == "ready" and observed == requested:
        observation = snapshot.get("observation")
        if observation is not None:
            provenance(observation)
            diagnosis = classify(observation)
        else:
            diagnosis.update(kind="connection_ready_no_observation", next_action="check_status_once")
    return {"schema_version": 1, "versions": versions, "diagnosis": diagnosis,
            "limits": ["Observations are client-reported, not independently authenticated.",
                       "Helper/package, loaded skill and MCP server versions describe different components; no deployment version or incompatibility is inferred.",
                       "A status response does not validate inventory, campaign changes or calculations; no retry or external action was executed."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    try:
        require(args.snapshot.stat().st_size <= 2 * 1024 * 1024, "diagnostic input exceeds 2 MiB; retain full results separately")
        result = diagnose(json.loads(args.snapshot.read_text()))
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    except (DiagnosticError, ValueError, KeyError, TypeError, OSError, RecursionError, OverflowError):
        # Do not echo malformed input, file paths, backend messages or credentials.
        print("Invalid diagnostic observation; check schema, timestamp, provenance and supported fields.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
