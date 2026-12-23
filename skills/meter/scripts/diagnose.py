#!/usr/bin/env python3
"""Classify local METER observations without calling, retrying or changing a service."""
import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
import sys

PACKAGES = {"meter@meter-public", "meter@meter-plugins"}
CATALOG = json.loads(Path(__file__).resolve().parents[1].joinpath("references/planning-operations.json").read_text())
CONNECTION_TOOL = CATALOG["connection_tool"]["tool"]
ALL_TOOLS = [CATALOG["status_tool"], CATALOG["connection_tool"], *CATALOG["operations"]]
NON_READ_TOOLS = {op["tool"] for op in ALL_TOOLS if op["effect"] != "read"}
TOOLS = {op["tool"] for op in ALL_TOOLS}
# Names of the retired v4 catalog. A call from an older client gets a tool_migrated answer.
RETIRED_TOOLS = {"meter_query_surfaces", "meter_collect_surfaces", "meter_universe", "meter_calc_2media",
                 "meter_mock_campaign", "meter_ots_reach", "meter_ots_reach_by_surface", "meter_ots_reach_with_broadcast",
                 "meter_ots_report", "meter_statistic_profile_rate", "meter_new_ots", "meter_new_ots_reach",
                 "meter_new_ots_reach_by_surface", "meter_new_ots_reach_with_broadcast", "meter_new_ots_profile_rate"}
FEATURES = {"generate", "conversion", "ots_switch", "ots_model_switch", "long_period"}
# Controlled copy only. A diagnostic snapshot is not a source of instructions,
# even when the server returned a reason and a proposed nextAction.
REASONS = {
    "payment_pending": ("wait", "Waiting for payment confirmation and subscription activation. No second payment is needed."),
    "profile_pending": ("wait", "Payment is confirmed. Planning is setting up your profile. No second payment is needed."),
    "country_pending": ("wait", "Your subscription country is being checked. Check connection status later."),
    "profile_ready": ("offer_connection_preview", "Your personal group is set up. You can ask to connect your METER account in chat. Review the preview before confirming."),
    "connection_required": ("offer_connection_preview", "You can ask to connect your METER account in chat. Review the preview before confirming."),
    "account_unavailable": ("contact_support", "Contact METER support with the request ID to check your account."),
    "subscription_required": ("contact_support", "An active paid Wallet subscription for the plugin is required for each user, including agency members. Check existing access with your administrator."),
    "access_changed": ("check_connection", "Access changed. Check your METER connection before continuing."),
    "quota_exceeded": ("wait_until_retry_at_without_loop", "The group has used its API allowance. Wait for the window to reset."),
    "quota_disabled": ("report_disabled_allowance_without_retry", "API calls are disabled for this group. Contact a METER administrator."),
    "planning_unavailable": ("retry_later", "Planning is temporarily unavailable. Check status later."),
}
CONNECTION_ERRORS = {
    "issuance_paused": ("wait", "New connections and rotations are paused. Check meter_status later."),
    "operation_pending": ("wait", "A previous change is pending. Check meter_status later without repeating it."),
    "connection_changed": ("check_connection", "The connection changed. Discard the preview and check meter_status."),
    "confirmation_invalid": ("check_connection", "Discard this confirmation. Check meter_status before requesting a fresh preview and approval."),
}
GROUPS = {
    "personal": "Only you can see saved campaigns in your personal group and use its API units.",
    "work": "Work team members can see saved campaigns in Planning and share the API allowance. Each member needs paid plugin access. Use only paid countries also available to the team. The plugin checks campaign permissions separately.",
}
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
    "city_catalog_required": ("method_setting_unavailable", "choose_setting_from_city_catalog", "failed"),
    "no_pois": ("invalid_arguments", "correct_same_request", "failed"),
    "too_many_pois": ("invalid_arguments", "correct_same_request", "failed"),
    "unknown_pois": ("invalid_arguments", "use_poi_ids_from_city_listing", "failed"),
    "date_range_invalid": ("period_invalid", "choose_supported_historical_period", "failed"),
    "period_required": ("period_required", "provide_both_dates", "failed"),
    "period_invalid": ("period_invalid", "correct_period_dates", "failed"),
    "no_panel_data": ("no_panel_data", "choose_period_with_panel_data", "unavailable"),
    "no_legs": ("campaign_composition_invalid", "add_city_roster_before_calculation", "failed"),
    "leg_empty": ("campaign_composition_invalid", "add_city_roster_before_calculation", "failed"),
    "too_many_surfaces": ("campaign_composition_invalid", "reduce_city_roster_to_200", "failed"),
    "no_alternative": ("no_alternative", "keep_current_roster", "unavailable"),
    "conversion_rejected": ("conversion_unavailable", "report_unavailable_conversion", "unavailable"),
    "stale_write": ("stale_write", "reload_campaign_and_review_change", "failed"),
    "lock_held": ("lock_held", "check_own_edit_token_and_reread_or_wait", "failed"),
    "lock_not_held": ("lock_not_held", "reread_and_acquire_normally_if_needed", "failed"),
    "lock_state_uncertain": ("campaign_writes_suspended", "retry_later_without_write", "failed"),
    "campaign_store_unavailable": ("campaign_writes_suspended", "retry_later_without_write", "failed"),
    "campaign_busy": ("campaign_busy", "retry_later", "failed"),
    "confirmation_required": ("confirmation_required", "show_effect_and_obtain_explicit_confirmation", "not_established"),
    "list_too_large": ("list_too_large", "narrow_listing", "failed"),
    "list_incomplete": ("list_incomplete", "retry_listing_later_without_partial_answer", "failed"),
    "checks_timeout": ("checks_timeout", "retry_later_once", "failed"),
    "outcome_unknown": ("outcome_unknown", "reconcile_state_before_any_retry", "unknown"),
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
    "access_denied": ("access_denied", "check_existing_country_access", "failed"),
}
# Only these failures can be reported by Planning's preflight. In particular,
# nested data cannot request a retry, a confirmation or a different identity.
PREFLIGHT_CODES = {
    "date_range_invalid", "feature_not_enabled", "no_legs", "leg_empty", "too_many_surfaces",
    "not_found", "leg_not_calculated", "conversion_window_closed", "city_catalog_required", "ots_version_unavailable",
    "reach_model_unavailable", "lock_not_held",
}
PERIOD_REASONS = {
    "date_range_invalid": ("dates_required", "date_to_before_date_from", "date_to_too_recent",
                           "date_from_too_old", "period_too_long"),
    "feature_not_enabled": ("period_too_long", "date_from_too_old"),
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
# Only the public MCP correlation UUID is meant for support. An arbitrary
# upstream ID, request path or group derived from a subject is not one.
REQUEST_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
INSTANT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?(?:Z|[+-][0-9]{2}:[0-9]{2})")


class DiagnosticError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise DiagnosticError(message)


def provenance(value):
    require(isinstance(value, dict), "observation must be an object")
    require(isinstance(value.get("source_reference"), str) and value["source_reference"].strip(), "source_reference required")
    try:
        require(isinstance(value.get("observed_at"), str) and INSTANT.fullmatch(value["observed_at"]),
                "invalid observation time")
        timestamp = datetime.fromisoformat(value["observed_at"].replace("Z", "+00:00"))
        require(timestamp.utcoffset() is not None, "observed_at requires a timezone")
    except (KeyError, AttributeError, ValueError):
        raise DiagnosticError("observed_at must be an ISO timestamp with timezone") from None


def version(value):
    if value is None:
        return None
    provenance(value)
    raw = value.get("value")
    require(isinstance(raw, str) and len(raw) <= 80 and not re.search(r"[a-fA-F0-9]{64}", raw)
            and re.fullmatch(r"v?[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.-]+)?(?:\+[A-Za-z0-9.-]+)?", raw),
            "invalid version observation")
    return raw


def unwrap(response):
    """Structured content is authoritative; conflicting JSON text is not ignored."""
    if not isinstance(response, dict):
        return None
    candidates = []
    if "structuredContent" in response:
        if not isinstance(response["structuredContent"], dict):
            return None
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
        # JSON true and 1 compare equal as Python values but give different access decisions.
        if len(candidates) > 1 and len({json.dumps(item, sort_keys=True) for item in candidates}) != 1:
            return None
        return candidates[0]
    return response if "content" not in response else None


def countries(value):
    return isinstance(value, list) and bool(value) and all(
        isinstance(code, str) and re.fullmatch("[A-Z]{2}", code) for code in value)


def record_date(evidence, name, value):
    if isinstance(value, str) and (INSTANT.fullmatch(value) or re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", value)):
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
            evidence[name] = value
        except ValueError:
            pass


def preflight_issues(error, evidence):
    """Keep the outer error code, then explain distinct blockers in server order."""
    if error.get("code") not in ("precondition_failed", "feature_not_enabled") or not isinstance(error.get("issues"), list):
        return []
    issues = []
    for item in error["issues"]:
        code = item.get("code") if isinstance(item, dict) else None
        if not isinstance(code, str) or code not in PREFLIGHT_CODES:
            continue
        if error["code"] == "feature_not_enabled" and code != "feature_not_enabled":
            continue
        issue = {"code": code, "next_action": CODES[code][1]}
        reason = item.get("reason")
        if reason in PERIOD_REASONS.get(code, ()):
            issue["reason"] = reason
        if code == "feature_not_enabled":
            feature = item.get("feature")
            if isinstance(feature, str) and feature in FEATURES:
                issue["feature"] = feature
        if issue.get("reason") == "date_from_too_old":
            record_date(evidence, "earliest_date_from", item.get("earliestDateFrom"))
        elif code == "date_range_invalid" and reason == "date_to_too_recent":
            record_date(evidence, "latest_date_to", item.get("latestDateTo"))
        elif code == "conversion_window_closed":
            record_date(evidence, "available_on", item.get("availableOn"))
        if issue not in issues:
            issues.append(issue)
    return issues


def retry_time(evidence, error, observed_at):
    """Render a reset in the observation's local offset, never the host's timezone."""
    seconds = error.get("retryAfterSeconds")
    if type(seconds) is int and 0 <= seconds < 10**9:
        evidence["retry_after_seconds"] = seconds
    raw = error.get("retryAt")
    try:
        observed = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
        if isinstance(raw, str) and INSTANT.fullmatch(raw):
            reset = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            evidence["retry_at"] = raw
        elif "retry_after_seconds" in evidence:
            reset = observed + timedelta(seconds=seconds)
        else:
            return
        evidence["retry_at_local"] = reset.astimezone(observed.tzinfo).isoformat()
    except (ValueError, OverflowError):
        pass


def planning_reason(result, reason, error, observation, planning=None):
    evidence = result["safe_evidence"]
    action, message = REASONS[reason]
    evidence["code"] = reason
    if planning is not None:
        evidence["planning_reason"] = reason
        group = planning.get("group")
        # A verified country before connection is display-only. Never promote
        # it to the root countries used to authorize data operations.
        if (reason, group) in (("profile_ready", "personal"), ("connection_required", "work")) and countries(planning.get("countries")):
            evidence.update(group=group, connection_countries=planning["countries"])
            label = "Personal group" if group == "personal" else "Work team"
            message = f"{label} ({', '.join(planning['countries'])}). " + message
    if reason == "quota_exceeded":
        retry_time(evidence, error, observation["observed_at"])
        if "retry_at_local" in evidence:
            message += " Retry at " + evidence["retry_at_local"] + "."
    if reason == "account_unavailable" and "request_id" not in evidence:
        message = "Contact METER support to check your account."
    result.update(kind=reason, next_action=action, message=message)
    if observation.get("tool") != "meter_status":
        result["calculation"] = "failed"
    return result


def classify_status(result, response, observation):
    data = response.get("data")
    evidence = result["safe_evidence"]
    result.update(kind="unrecognized_status_response", next_action="check_connection",
                  message="Planning access could not be verified. Check the current connection.")
    if not isinstance(data, dict):
        return result
    if data.get("subscription") == "required":
        return planning_reason(result, "subscription_required", {}, observation)
    planning = data.get("planning")
    if not isinstance(planning, dict) or type(data.get("ready")) is not bool:
        return result
    status = planning.get("status")
    if status in ("ready", "team_inactive", "error"):
        evidence["planning_status"] = status
    reason = planning.get("reason")
    error = planning.get("error") if isinstance(planning.get("error"), dict) else {}
    # /me can return a quota failure inside a generic status error.
    if reason is None and isinstance(error.get("code"), str) and error["code"] in REASONS:
        reason = error["code"]
    elif reason == "planning_unavailable" and error.get("code") in ("quota_disabled", "quota_exceeded"):
        reason = error["code"]
    if isinstance(reason, str) and reason in REASONS:
        if reason in ("profile_ready", "connection_required"):
            expected_group = "personal" if reason == "profile_ready" else "work"
            if (data["ready"] or data.get("countries") != [] or data.get("features") != [] or status != "error"
                    or planning.get("nextAction", "connect") != "connect"
                    or planning.get("group", expected_group) != expected_group
                    or ("countries" in planning and not countries(planning["countries"]))):
                return result
        return planning_reason(result, reason, error, observation, planning)
    group, team, mcp = planning.get("group"), data.get("team"), data.get("mcp")
    if (data["ready"] and status == "ready" and reason is None and planning.get("error") is None
            and planning.get("nextAction") is None and group in ("personal", "work")
            and isinstance(mcp, dict) and mcp.get("status") == "connected" and mcp.get("access") == "active"
            and isinstance(team, dict) and team.get("status") == "active" and countries(data.get("countries"))
            and isinstance(data.get("features"), list) and all(isinstance(f, str) for f in data["features"])):
        evidence.update(group=group, countries=data["countries"], features=sorted(FEATURES.intersection(data["features"])))
        result.update(kind="planning_ready", api_probe="planning_connection_ready",
                      next_action="validate_requested_operation", message=GROUPS[group])
    elif not data["ready"] and status in ("team_inactive", "error") and reason is None:
        result.update(kind="planning_not_ready", next_action="contact_support",
                      message="Planning is unavailable for this connection. Contact METER support.")
    return result


def api_windows(data):
    """Project both simultaneous windows without inferring a group from shared=team."""
    api = data.get("api") if isinstance(data, dict) else None
    if not isinstance(api, dict) or type(api.get("enforced")) is not bool or type(data.get("custom")) is not bool:
        return None
    windows = api.get("windows")
    if not isinstance(windows, list) or len(windows) != 2:
        return None
    safe = {}
    for window in windows:
        if not isinstance(window, dict):
            return None
        kind, state = window.get("kind"), window.get("state")
        if kind not in ("5h", "7d") or kind in safe or state not in ("idle", "active", "exhausted", "disabled", "unlimited"):
            return None
        row = {"kind": kind, "state": state}
        for field in ("limit", "remaining", "used"):
            value = window.get(field)
            if state == "unlimited" and field != "used":
                if field not in window or value is not None:
                    return None
            elif type(value) is not int or value < 0:
                return None
            row[field] = value
        if (state == "disabled") != (row["limit"] == 0):
            return None
        for field in ("startsAt", "resetsAt"):
            value = window.get(field)
            if value is not None:
                if not isinstance(value, str) or not INSTANT.fullmatch(value):
                    return None
                try:
                    datetime.fromisoformat(value.replace("Z", "+00:00"))
                except ValueError:
                    return None
            row[field] = value
        safe[kind] = row
    return {"custom": data["custom"], "enforced": api["enforced"], "windows": list(safe.values())}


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

    def uncertain_connection():
        result["message"] = ("Check meter_status. Do not repeat the action. "
                             "A connected status alone cannot confirm rotation.")
        return set_kind("outcome_unknown", "check_meter_status_without_replay", "unknown")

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
        if tool in NON_READ_TOOLS and (status in (0, 408) or status >= 500):
            if tool == CONNECTION_TOOL:
                return uncertain_connection()
            result["message"] = "The outcome is unknown. Do not repeat the action. Check access and the outcome first."
            return set_kind("outcome_unknown", "reconcile_state_before_any_retry", "unknown")
        if status == 429 or status >= 500:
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
        if code == -32601:
            return set_kind("tool_not_found", "use_tools_from_current_tool_list")
        if code == -32600 and message == "Tool access denied.":
            return set_kind("access_denied", "inspect_request_scope_then_access")
        if code == -32600 and message == "Wallet subscription verification is unavailable. Retry shortly.":
            return set_kind("subscription_verification_unavailable", "retry_subscription_check_later")
        access_message = "METER access is not available for this account and country. Contact your METER account administrator."
        if code == -32600 and message in (access_message, "MCP error -32600: " + access_message):
            return planning_reason(result, "subscription_required", {}, observation)
        return set_kind("mcp_rpc_error", "inspect_retained_observation")
    if tool in RETIRED_TOOLS:
        # An older client called a v4 name; the new catalog replaces it.
        return set_kind("retired_tool", "use_planning_tools_from_current_tool_list")
    ok = response.get("ok")
    if type(ok) is not bool:
        return result
    wrapper = observation.get("response")
    if (("isError" in wrapper and (type(wrapper["isError"]) is not bool or wrapper["isError"] == ok))
            or response.get("operation", tool) != tool or (ok and response.get("error") is not None)
            or (ok and "status" in response and (type(response["status"]) is not int or not 200 <= response["status"] < 300))):
        return set_kind("inconsistent_envelope", "inspect_retained_observation")
    evidence = result["safe_evidence"]
    request_id = response.get("requestId")
    if isinstance(request_id, str) and REQUEST_ID.fullmatch(request_id):
        evidence["request_id"] = request_id
    status = response.get("status")
    if type(status) is int and 0 <= status <= 599:
        result["safe_evidence"]["http_status"] = status
    if ok:
        if tool == "meter_status":
            return classify_status(result, response, observation)
        if tool == CONNECTION_TOOL:
            data = response.get("data")
            if (not isinstance(data, dict) or not {"state", "reason", "group", "countries"} <= data.keys()
                    or data["state"] not in ("connected", "disconnected")
                    or data["group"] not in ("personal", "work", None)
                    or (data["countries"] != [] and not countries(data["countries"]))
                    or (data["state"] == "connected" and (data["reason"] is not None
                                                         or not data["group"] or not data["countries"]))):
                return uncertain_connection()
            # The state alone cannot establish readiness or prove a rotation.
            evidence["connection_state"] = data["state"]
            return set_kind("connection_state_observed", "check_meter_status_and_refresh_tools")
        if "data" not in response:
            return result
        if tool == "meter_planning_limits":
            limits = api_windows(response["data"])
            if limits is None:
                return set_kind("limits_unverified", "check_both_api_windows")
            evidence["limits"] = limits
            return set_kind("limits_observed", "compare_both_api_windows")
        if type(response.get("verificationUnits")) is int and response["verificationUnits"] >= 0:
            result["safe_evidence"]["units_spent"] = response["verificationUnits"]
        if tool in NON_READ_TOOLS:
            return set_kind("tool_response_received", "reread_saved_state_before_reporting", "response_received")
        return set_kind("tool_response_received", "validate_result_before_reporting", "response_received")
    error = response.get("error")
    if not isinstance(error, dict):
        return set_kind("inconsistent_envelope", "inspect_retained_observation")
    code, kind = error.get("code"), error.get("kind")
    if type(error.get("status")) is int and 0 <= error["status"] <= 599:
        evidence["http_status"] = error["status"]
    if isinstance(code, str) and (code in CODES or code in REASONS):
        evidence["code"] = code
    spent = error.get("unitsSpent", error.get("verificationUnits"))
    if type(spent) is int and spent >= 0:
        evidence["units_spent"] = spent
    if error.get("outcome") in ("failed", "unknown"):
        evidence["outcome"] = error["outcome"]
    if error.get("audience") in ("operator", "user"):
        evidence["audience"] = error["audience"]
    # A change may already have succeeded. Ignore retry hints until it is reconciled.
    if error.get("outcome") == "unknown" or code == "outcome_unknown":
        if tool == CONNECTION_TOOL:
            return uncertain_connection()
        if tool == "meter_planning_lock_acquire" and code == "outcome_unknown":
            # Tokens stay in the requesting session. A redacted snapshot need
            # not contain one for the helper to explain both recovery paths.
            result["message"] = ("The lock may have been acquired. Do not repeat the action. "
                                 "Check access and re-read the campaign first. "
                                 "Only the requesting session may use the returned edit token to renew or release "
                                 "this lock. Without it, wait for release or expiry. Never take over your own lock.")
            return set_kind("outcome_unknown", "verify_lock_then_renew_or_release_with_own_token_or_wait", "unknown")
        result["message"] = "The outcome is unknown. Do not repeat the action. Verify access and check the saved state first."
        return set_kind("outcome_unknown", "reconcile_state_before_any_retry", "unknown")
    if tool == CONNECTION_TOOL and isinstance(code, str) and code in CONNECTION_ERRORS:
        action, result["message"] = CONNECTION_ERRORS[code]
        return set_kind(code, action)
    if tool == CONNECTION_TOOL and code == "confirmation_required":
        # A redacted snapshot never supplies authority to perform an action.
        result["message"] = ("Review the action, group type and countries in the live preview. "
                             "Wait for explicit approval before changing the connection.")
        return set_kind("confirmation_required", "show_effect_and_obtain_explicit_confirmation")
    if code not in ("quota_disabled", "quota_exceeded"):
        retry_time(evidence, error, observation["observed_at"])
    if isinstance(code, str) and code in REASONS:
        return planning_reason(result, code, error, observation)
    record_date(evidence, "available_on", error.get("availableOn"))
    issues = preflight_issues(error, evidence)
    features = [error.get("feature")] + [issue["feature"] for issue in issues if "feature" in issue]
    if isinstance(error.get("features"), list):
        features.extend(error["features"])
    named = sorted({f for f in features if isinstance(f, str) and f in FEATURES})
    if named:
        evidence["features"] = named
        if len(named) == 1:
            evidence["feature"] = named[0]
    if code in ("period_required", "period_invalid", "date_range_invalid") or any(
            issue["code"] == "date_range_invalid" or "reason" in issue for issue in issues):
        result["message"] = ("Supply both dateFrom and dateTo in YYYY-MM-DD format. Use at most 90 calendar days "
                             "inclusive, starting within the last 13 months (UTC). Keep the requested audience and model.")
    if "long_period" in named and code in ("feature_not_enabled", "feature_unavailable", "precondition_failed"):
        result["message"] = (result.get("message", "") + " Paid access includes long_period by default. "
                             "Check this key's effective permissions before continuing.").strip()
    if issues:
        evidence["issues"] = issues
        return set_kind(*CODES[issues[0]["code"]])
    if code == "lock_held":
        result["message"] = ("A missing or stale edit token can cause this even on your own lock. "
                             "Check this session's token, access and the current campaign version before editing. "
                             "If ownership is unclear, wait for release or expiry.")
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
                       "A status response does not validate inventory, campaign changes or calculations; no action was executed."]}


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
