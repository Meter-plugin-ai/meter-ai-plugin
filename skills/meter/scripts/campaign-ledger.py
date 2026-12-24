#!/usr/bin/env python3
"""Validate a local METER Planning comparison ledger; no network or credential access."""
import argparse
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
from pathlib import Path
import re
import sys


PARAMETERS = {"country", "city", "dateFrom", "dateTo", "audience", "spotDuration", "otsVersion", "reachModel"}
AUDIENCE = {"gender", "income", "ageFrom", "ageTo", "haveKids", "urbanRural"}
GENDERS = {"all", "male", "female"}
INCOME = ("A", "B", "C")
KIDS = {"have_kids", "no_kids"}
URBAN = {"urban", "suburban", "rural"}
# Match camelCase and snake_case, keeping the inventory operator ("owner")
# and the public campaign ID distinct from personal account identifiers.
FORBIDDEN_KEYS = {
    "edittoken", "confirmationtoken", "apikey", "userkey", "authorization", "password", "token",
    "accesstoken", "refreshtoken", "keyref", "credential", "sub", "subject", "beneficiarysub",
    "ownersub", "userid", "user", "email", "team", "teamid", "groupid", "orgid", "subscriptionid",
    "rawme", "detail", "headers",
}
PRIVATE_REFERENCE = re.compile(r"personal-[a-f0-9]{64}|/personal-access/|/integration/users/|\bsub_[a-z0-9_-]+", re.I)
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
MAX_CITY_SURFACES = 200  # documented per-city calculation limit
MAX_PERIOD_DAYS = 90
REACH_PEOPLE_TOLERANCE = 0.005


class LedgerError(ValueError):
    """The input cannot substantiate a comparable campaign recommendation."""


def require(condition, message):
    if not condition:
        raise LedgerError(message)


def number(value, label, minimum=0):
    require(type(value) in (int, float) and math.isfinite(value) and value >= minimum,
            f"{label}: expected a finite number >= {minimum}")
    return value


def integer(value, label, minimum=1, maximum=None):
    require(type(value) is int and value >= minimum and (maximum is None or value <= maximum),
            f"{label}: expected integer {minimum}..{maximum if maximum is not None else ''}".rstrip("."))
    return value


def nonblank(value, label):
    require(isinstance(value, str) and bool(value.strip()), f"{label}: required text")
    return value


def object_value(value, label):
    require(isinstance(value, dict), f"{label}: expected an object")
    return value


def timestamp(value, label):
    parsed = datetime.fromisoformat(nonblank(value, label).replace("Z", "+00:00"))
    require(parsed.utcoffset() is not None, f"{label}: timezone required")
    return parsed.astimezone(timezone.utc).date()


def ids(values, label, allow_empty=True):
    require(isinstance(values, list), f"{label}: expected an ID list")
    for value in values:
        integer(value, label)
    require(len(values) == len(set(values)), f"{label}: duplicate IDs")
    require(allow_empty or bool(values), f"{label}: empty program")
    return set(values)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def no_secrets(value, label="ledger"):
    if isinstance(value, dict):
        for key, item in value.items():
            require(str(key).lower().replace("_", "").replace("-", "") not in FORBIDDEN_KEYS,
                    f"{label}: account fields, credentials and MCP session tokens are not retained")
            no_secrets(key, label)
            no_secrets(item, label)
    elif isinstance(value, list):
        for item in value:
            no_secrets(item, label)
    elif isinstance(value, str):
        require(not PRIVATE_REFERENCE.search(value), f"{label}: remove private identifiers and request paths")


def period(parameters):
    start = date.fromisoformat(nonblank(parameters.get("dateFrom"), "dateFrom"))
    end = date.fromisoformat(nonblank(parameters.get("dateTo"), "dateTo"))
    require(start.isoformat() == parameters["dateFrom"] and end.isoformat() == parameters["dateTo"],
            "dateFrom and dateTo must use YYYY-MM-DD")
    require(start <= end, "dateFrom exceeds dateTo")
    days = (end - start).days + 1
    require(days <= MAX_PERIOD_DAYS, "plugin period exceeds 90 calendar days inclusive")
    return start, end, days


def validate_calculation_window(start, end, as_of):
    # Match Planning's UTC AddDate(0, -13, 0), including overflow into the next month.
    year, month = divmod(as_of.year * 12 + as_of.month - 1 - 13, 12)
    earliest = date(year, month + 1, 1) + timedelta(days=as_of.day - 1)
    require(start >= earliest, "dateFrom is older than the plugin's 13-month history")
    require(end <= as_of - timedelta(days=2), "dateTo must precede the calculation by at least two UTC days")


def validate_audience(audience, ots_version):
    object_value(audience, "audience")
    require(set(audience) <= AUDIENCE, "audience: unsupported field")
    require(audience.get("gender") in GENDERS, "audience.gender: expected all, male or female")
    income = audience.get("income")
    require(isinstance(income, list) and bool(income) and all(v in INCOME for v in income)
            and list(income) == sorted(set(income)), "audience.income: expected a sorted nonempty subset of A, B, C")
    low = integer(audience.get("ageFrom"), "ageFrom", 6, 100)
    high = integer(audience.get("ageTo"), "ageTo", 6, 100)
    require(low <= high, "audience age range is reversed")
    if "haveKids" in audience:
        require(audience["haveKids"] in KIDS, "audience.haveKids: expected have_kids or no_kids")
    if "urbanRural" in audience:
        require(audience["urbanRural"] in URBAN, "audience.urbanRural: expected urban, suburban or rural")
    if ots_version == 1:
        require(not {"haveKids", "urbanRural"} & audience.keys(), "haveKids/urbanRural require OTS 2")


def validate_reach_model(value):
    if value is None:
        return
    object_value(value, "reachModel")
    require(set(value) == {"model", "version"} and isinstance(value["model"], str) and value["model"].strip()
            and isinstance(value["version"], str), "reachModel: expected null or {model, version}")


def validate_parameters(parameters):
    object_value(parameters, "brief.parameters")
    require("surfaceIds" not in parameters, "brief.parameters: surfaceIds belong in each scenario request")
    require(set(parameters) == PARAMETERS, "brief.parameters: expected exactly " + ", ".join(sorted(PARAMETERS)))
    country = parameters["country"]
    require(isinstance(country, str) and re.fullmatch(r"[A-Z]{2}", country), "country: expected an uppercase ISO alpha-2 code")
    city = nonblank(parameters["city"], "city")
    require(city == city.strip() and city == city.lower(), "city: use the exact lowercase Planning city ID")
    integer(parameters["spotDuration"], "spotDuration")
    require(parameters["otsVersion"] in (1, 2) and type(parameters["otsVersion"]) is int, "otsVersion: expected 1 or 2")
    validate_audience(parameters["audience"], parameters["otsVersion"])
    validate_reach_model(parameters["reachModel"])
    return period(parameters)


def methodology(parameters):
    label = f"OTS {parameters['otsVersion']}"
    model = parameters["reachModel"]
    if model is not None:
        label += f", reach model {model['model']}" + (f" {model['version']}" if model["version"] else "")
    elif parameters["otsVersion"] == 1:
        label += ", city default reach model"
    return label


def validate_planned_period(value, measured_days):
    if value is None:
        return None
    object_value(value, "planned_period")
    start = date.fromisoformat(nonblank(value.get("dateFrom"), "planned_period.dateFrom"))
    end = date.fromisoformat(nonblank(value.get("dateTo"), "planned_period.dateTo"))
    require(start <= end, "planned_period is reversed")
    planned_days = (end - start).days + 1
    require(planned_days <= MAX_PERIOD_DAYS, "planned_period exceeds 90 calendar days inclusive")
    require(planned_days == measured_days, "planned_period and historical analog must have the same length")
    nonblank(value.get("basis"), "planned_period.basis")
    return value


def validate_result(name, result, objective, surface_count, start, end):
    object_value(result, f"{name}.result")
    require(result.get("scope") == "city", f"{name}: Reach must describe the whole program in one city")
    frequency = objective["frequency"]
    require(type(result.get("frequency")) is int and result["frequency"] == frequency, f"{name}: wrong Reach frequency")
    require(result.get("contact_basis") == objective["contact_basis"], f"{name}: Reach contact basis differs from objective")
    fraction = number(result.get("reach_fraction"), f"{name}.reach_fraction")
    require(fraction <= 1, f"{name}: Reach must be a fraction <= 1")
    universe = number(result.get("universe"), f"{name}.universe")
    require(universe > 0, f"{name}: Universe must be positive")
    if result.get("reach_people") is not None:
        require(frequency == 1 and objective["contact_basis"] == "ots",
                f"{name}: reach_people is the Planning reach1 value and applies only to OTS Reach 1+")
        people = number(result["reach_people"], f"{name}.reach_people")
        require(people <= universe and abs(people / universe - fraction) <= REACH_PEOPLE_TOLERANCE,
                f"{name}: reach_people is inconsistent with reach_fraction and Universe")
    contacts = [key for key in ("ots", "lts") if result.get(key) is not None]
    for key in contacts:
        require(number(result[key], f"{name}.{key}") < 1e12, f"{name}.{key}: value too large")
    if contacts:
        require(result.get("contact_units") == "thousands",
                f"{name}: city OTS/LTS must keep the Planning unit contact_units=thousands")
    if result.get("measured_surfaces") is not None:
        integer(result["measured_surfaces"], f"{name}.measured_surfaces", 0, surface_count)
    # Saved evidence should still validate when opened later.
    validate_calculation_window(start, end, timestamp(result.get("calculated_at"), f"{name}.calculated_at"))
    nonblank(result.get("source_reference"), f"{name}.source_reference")


def summarize(ledger):
    require(isinstance(ledger, dict), "ledger must be an object")
    version = ledger.get("schema_version")
    require(not (type(version) is int and version == 1),
            "schema_version 1 ledgers describe retired METER v4 tools; start a new Planning ledger (schema_version 2)")
    require(type(version) is int and version == 2, "schema_version must be 2")
    no_secrets(ledger)
    brief = object_value(ledger["brief"], "brief")
    parameters = brief["parameters"]
    start, end, days = validate_parameters(parameters)
    planned = validate_planned_period(brief.get("planned_period"), days)
    objective = object_value(brief["objective"], "objective")
    require(objective.get("metric") == "city_reach_n_plus", "objective must be city Reach N+")
    frequency = integer(objective.get("frequency"), "frequency")
    require(objective.get("contact_basis") in ("ots", "lts"), "objective.contact_basis: expected ots or lts")
    constraints = object_value(brief["constraints"], "constraints")
    maximum = constraints["max_surfaces"]
    cap = constraints["budget_limit"]
    if maximum is not None:
        integer(maximum, "max_surfaces", 1, MAX_CITY_SURFACES)
    if cap is not None:
        require(number(cap, "budget_limit") > 0, "budget_limit must be positive")
    require(maximum is not None or cap is not None, "a surface limit or spending cap is required")
    currency = constraints["currency"]
    require(isinstance(currency, str) and re.fullmatch(r"[A-Z]{3}", currency), "currency: expected three uppercase letters")
    require(brief["budget_mode"] in ("none", "estimate", "confirmed"), "invalid budget_mode")
    require(cap is None or brief["budget_mode"] != "none", "a spending cap requires costs")
    required = ids(constraints["required_ids"], "required_ids")
    excluded = ids(constraints["excluded_ids"], "excluded_ids")
    inventory = object_value(ledger["inventory"], "inventory")
    eligible = ids(inventory["eligible_ids"], "eligible_ids", False)
    require(not eligible & excluded, "excluded IDs remain in the eligible pool")
    require(required <= eligible, "required IDs are outside the eligible pool")
    require(inventory["coverage"] in ("complete", "screened", "partial"), "invalid inventory coverage")
    nonblank(inventory.get("source_reference"), "inventory.source_reference")
    search = object_value(ledger["search"], "search")
    limit = integer(search["evaluation_limit"], "evaluation_limit")
    stop = search.get("stop_reason")
    require(stop is None or isinstance(stop, str) and bool(stop.strip()), "invalid stop_reason")
    require(isinstance(ledger["scenarios"], list), "scenarios: expected a list")
    if not ledger["scenarios"] or any(isinstance(s, dict) and s.get("status") == "planned" for s in ledger["scenarios"]):
        validate_calculation_window(start, end, datetime.now(timezone.utc).date())
    names, latest, request_keys = {}, {}, {}
    attempts = failed = search_calls = final_calls = 0
    units_recorded, units_complete = 0, True
    comparison_id = digest({"brief": brief, "inventory": inventory})
    for scenario in ledger["scenarios"]:
        object_value(scenario, "scenario")
        name = nonblank(scenario.get("name"), "scenario.name")
        require(name not in names, f"duplicate scenario name: {name}")
        names[name] = scenario
        request = scenario["request"]
        require(isinstance(request, dict), f"{name}: request must be an object")
        request_parameters = {k: v for k, v in request.items() if k != "surfaceIds"}
        require(canonical(request_parameters) == canonical(parameters), f"{name}: submitted parameters differ from brief")
        selected = ids(request.get("surfaceIds"), f"{name}.surfaceIds", False)
        require(len(selected) <= MAX_CITY_SURFACES, f"{name}: a city can be calculated with at most 200 surfaces")
        require(selected <= eligible, f"{name}: IDs outside the eligible pool")
        require(required <= selected, f"{name}: required IDs missing")
        require(maximum is None or len(selected) <= maximum, f"{name}: maximum surface count exceeded")
        key = digest({"comparison_id": comparison_id, "request": request})
        request_keys[name] = key
        status = scenario["status"]
        require(status in ("planned", "ok", "no_data", "error"), f"{name}: invalid status")
        purpose = scenario["purpose"]
        require(purpose in ("search", "final_validation"), f"{name}: invalid purpose")
        cost = scenario.get("cost")
        require(cap is None or status not in ("planned", "ok") or cost is not None,
                f"{name}: spending cap requires a cost")
        if cost is not None:
            object_value(cost, f"{name}.cost")
            require(canonical(cost.get("planned_period")) == canonical(planned),
                    f"{name}: budget placement period differs from brief")
            amount = number(cost["amount"], f"{name}.cost")
            require(cost["currency"] == currency, f"{name}: cost currency mismatch")
            require(cost["status"] in ("estimate", "confirmed"), f"{name}: invalid cost status")
            require(brief["budget_mode"] != "confirmed" or cost["status"] == "confirmed", f"{name}: estimated cost under confirmed-price policy")
            require(cap is None or amount <= cap, f"{name}: spending cap exceeded")
            if "surface_ids" in cost or "campaign_parameters" in cost:
                require(cost.get("surface_ids") == request["surfaceIds"], f"{name}: budget roster differs from campaign")
                require(canonical(cost.get("campaign_parameters")) == canonical(parameters), f"{name}: budget parameters differ from campaign")
                nonblank(cost.get("source_reference"), f"{name}.cost.source_reference")
            if "amount_decimal" in cost:
                exact = Decimal(cost["amount_decimal"])
                require(exact.is_finite() and exact == Decimal(str(amount)), f"{name}: cost amount lost decimal precision")
            if "low" in cost or "high" in cost:
                low, high = (Decimal(str(cost.get(k))) for k in ("low", "high"))
                require(low.is_finite() and high.is_finite() and Decimal(0) <= low <= Decimal(str(amount)) <= high,
                        f"{name}: invalid cost scenario range")
        if status == "planned":
            require(scenario.get("result") is None, f"{name}: planned scenario has a result")
            continue
        attempts += 1
        search_calls += purpose == "search"
        final_calls += purpose == "final_validation"
        if scenario.get("units") is None:
            units_complete = False
        else:
            units_recorded += integer(scenario["units"], f"{name}.units", 0)
        latest[key] = scenario
        if status != "ok":
            require(scenario.get("result") is None, f"{name}: failed/no_data attempt must not carry media metrics")
            failure = object_value(scenario["failure"], f"{name}.failure")
            timestamp(failure.get("recorded_at"), f"{name}.failure.recorded_at")
            nonblank(failure.get("source_reference"), f"{name}.failure.source_reference")
            failed += 1
            continue
        campaign = object_value(scenario.get("campaign"), f"{name}.campaign")
        require(isinstance(campaign.get("id"), str) and UUID.fullmatch(campaign["id"]), f"{name}.campaign.id: expected a Planning UUID")
        integer(campaign.get("version"), f"{name}.campaign.version")
        validate_result(name, scenario["result"], objective, len(selected), start, end)
    require(search_calls <= limit, "search evaluation limit exceeded")
    successful = [s for s in latest.values() if s["status"] == "ok"]
    successful.sort(key=lambda s: (-s["result"]["reach_fraction"], len(s["request"]["surfaceIds"]), s["name"]))
    best = successful[0] if successful else None
    final_name = ledger.get("final_scenario")
    confirmed = False
    if final_name is not None:
        require(final_name in names, "final_scenario does not identify a recorded attempt")
        final = names[final_name]
        require(final["status"] == "ok" and final["purpose"] == "final_validation", "final_scenario must be a successful final validation")
        require(best is not None and request_keys[final_name] == request_keys[best["name"]], "final validation does not match the best current program")
        require(latest[request_keys[final_name]]["name"] == final_name, "final validation was superseded by another attempt")
        require(stop is not None, "completed selection requires a stopping reason")
        confirmed = True
    limitations = ["Best tested program only; global optimality and booking availability are unverified."]
    if inventory["coverage"] != "complete":
        limitations.append("Inventory pool is " + inventory["coverage"] + ".")
    if not confirmed:
        limitations.append("Final campaign validation is not confirmed.")
    if planned is not None:
        limitations.append(f"Historical analog: calculated for {start.isoformat()}..{end.isoformat()}, planned placement "
                           f"{planned['dateFrom']}..{planned['dateTo']}; this is an estimate, not a forecast for the planned dates.")
    if not units_complete:
        limitations.append("API units are not recorded for every attempt.")
    recommendation = None
    if best:
        result = best["result"]
        cost = best.get("cost")
        if cost and cost["status"] == "estimate":
            limitations.append("Budget and any cost-based feasibility use estimates.")
        elif not cost and brief["budget_mode"] != "none":
            limitations.append("Requested budget is not yet available.")
        if cost and "surface_ids" not in cost:
            limitations.append("Cost provenance is not bound to the exact campaign request.")
        measured = result.get("measured_surfaces")
        if measured is not None and measured < len(best["request"]["surfaceIds"]):
            limitations.append(f"Planning measured {measured} of {len(best['request']['surfaceIds'])} selected surfaces.")
        people = result.get("reach_people")
        recommendation = {
            "name": best["name"], "surface_ids": best["request"]["surfaceIds"], "campaign": best["campaign"],
            "reach_percent": result["reach_fraction"] * 100,
            "projected_people": people if people is not None else result["reach_fraction"] * result["universe"],
            "people_source": "planning_reach1" if people is not None else "derived_fraction_x_universe",
            "universe": result["universe"], "cost": cost,
        }
    return {
        "schema_version": 2, "brief_id": digest(brief), "comparison_id": comparison_id,
        "methodology": methodology(parameters), "contact_basis": objective["contact_basis"],
        "frequency": frequency, "period_days": days, "period_features": ["long_period"] if days > 32 else [],
        "planned_period": planned, "eligible_count": len(eligible), "inventory_coverage": inventory["coverage"],
        "calculation_attempts": attempts, "unique_requests_attempted": len(latest), "failed_attempts": failed,
        "unique_rosters_attempted": len({tuple(sorted(s["request"]["surfaceIds"])) for s in latest.values()}),
        "search_calls": search_calls, "final_validation_calls": final_calls,
        "units_recorded": units_recorded if units_complete else None,
        "successful_current_programs": len(successful), "request_keys": request_keys,
        "best": recommendation, "final_confirmed": confirmed, "stop_reason": stop, "limitations": limitations,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path, help="Local JSON campaign ledger")
    args = parser.parse_args()
    try:
        output = summarize(json.loads(args.ledger.read_text(encoding="utf-8")))
        print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))
    except LedgerError as exc:
        print(f"Invalid campaign ledger: {exc}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError, InvalidOperation, OSError, OverflowError, RecursionError):
        print("Cannot read the campaign ledger. Check the file, schema and value types.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
