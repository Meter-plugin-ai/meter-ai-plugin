#!/usr/bin/env python3
"""Turn one retained METER Planning campaign response into a ledger scenario; no network access.

The campaign response is the client's saved result of meter_planning_campaign_get (or of a
calculate call, which returns the whole campaign). The helper reads back the saved city leg,
checks it against the ledger brief and emits the request/result objects the ledger expects.
City OTS/LTS stay in the documented Planning unit (thousands); per-surface values keep an
explicitly unverified scale until a control comparison establishes it.
"""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import re
import sys


def load_helper(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ledger_module = load_helper("campaign-ledger")
diagnostics = load_helper("diagnose")
require = ledger_module.require
LedgerError = ledger_module.LedgerError


def unwrap(document):
    """Accept a raw campaign, an MCP structuredContent envelope or a CallToolResult."""
    require(isinstance(document, dict) and document.get("isError", False) is False
            and document.get("error") is None, "the retained tool result is an error")
    wrapped = "structuredContent" in document or "content" in document
    document = diagnostics.unwrap(document)
    require(isinstance(document, dict), "missing or conflicting saved campaign responses")
    if wrapped or "ok" in document or "operation" in document:
        require(document.get("ok") is True and document.get("error") is None
                and document.get("operation") in (None, "meter_planning_campaign_get",
                                                  "meter_planning_campaign_calculate", "meter_planning_leg_calculate")
                and (type(document.get("status", 200)) is int and 200 <= document.get("status", 200) < 300)
                and isinstance(document.get("data"), dict),
                "the retained tool result is an error or has no campaign data")
        document = document["data"]
    require(isinstance(document.get("legs"), list), "response does not contain campaign legs")
    return document


# Documented Planning units for city results; responses may echo them in results.units.
DOCUMENTED_UNITS = {"ots": "thousand_contacts", "lts": "thousand_contacts", "reach1": "people",
                    "universe": "people", "reach1Pct": "fraction_of_universe",
                    "frequency": "fraction_of_universe", "scope": "city"}

# Only the public result checks have a meaning here. Keep a warning for
# unfamiliar issues without copying upstream free text into a saved report.
RESULT_ISSUE = re.compile(
    r"inconsistent:(?:reach1_exceeds_universe|reach1_pct|surfaces_count)|"
    r"invalid:results\.(?:ots|lts|reach1|reach1Pct|universe|total|calculatedAt|gender|income|age|haveKids|urbanRural|incomeBounds|"
    r"frequency(?:\.(?:ots|lts))?|distribution(?:\.(?:ots|lts))?|surfaces(?:\.(?:ots|lts|rating))?)")


def finite(value, label, minimum=0):
    require(type(value) in (int, float) and math.isfinite(value) and value >= minimum, f"{label}: expected a finite number")
    return value


def convert(campaign, ledger, source_reference, expected_ids=None):
    ledger_module.no_secrets(ledger)
    brief = ledger["brief"]
    parameters = brief["parameters"]
    start, end, days = ledger_module.validate_parameters(parameters)
    ledger_module.validate_planned_period(brief.get("planned_period"), days)
    objective = brief["objective"]
    frequency, basis = objective["frequency"], objective["contact_basis"]
    require(isinstance(source_reference, str) and source_reference.strip(), "source reference required")
    ledger_module.no_secrets(source_reference, "source reference")
    checks = []

    def same(label, actual, expected):
        require(ledger_module.canonical(actual) == ledger_module.canonical(expected),
                f"saved campaign {label} differs from the ledger brief")
        checks.append(label)

    require(isinstance(campaign.get("id"), str) and ledger_module.UUID.fullmatch(campaign["id"]), "campaign id must be a Planning UUID")
    version = campaign.get("version")
    require(type(version) is int and version >= 1, "campaign version must be a positive integer")
    same("country", campaign.get("country"), parameters["country"])
    same("dateFrom", campaign.get("dateFrom"), parameters["dateFrom"])
    same("dateTo", campaign.get("dateTo"), parameters["dateTo"])
    # Unset optional filters may be echoed as null; they are equivalent to absent fields.
    audience = {k: v for k, v in (campaign.get("audience") or {}).items() if v is not None}
    if isinstance(audience.get("income"), list):
        audience["income"] = sorted(audience["income"])
    same("audience", audience, parameters["audience"])
    same("spotDuration", campaign.get("spotDuration"), parameters["spotDuration"])
    legs = [leg for leg in campaign["legs"] if isinstance(leg, dict) and leg.get("city") == parameters["city"]]
    require(len(legs) == 1, "the saved campaign has no unique leg for the ledger city")
    leg = legs[0]
    same("otsVersion", leg.get("otsVersion"), parameters["otsVersion"])
    same("reachModel", leg.get("reachModel"), parameters["reachModel"])
    surface_ids = leg.get("surfaceIds")
    ledger_module.ids(surface_ids, "saved surfaceIds", False)
    require(len(surface_ids) <= ledger_module.MAX_CITY_SURFACES, "saved city has more than 200 surfaces")
    order_preserved = None
    if expected_ids is not None:
        ledger_module.ids(expected_ids, "expected surface IDs", False)
        require(set(surface_ids) == set(expected_ids), "saved city roster differs from the submitted surface IDs")
        order_preserved = surface_ids == expected_ids
        checks.append("surfaceIds")
    results = leg.get("results")
    require(isinstance(results, dict) and leg.get("calculated") is not False,
            "the city has no current saved results: calculate it after the last change")
    # Responses may label their units; a label that contradicts the documented unit is rejected, never rescaled.
    labels = results.get("units") if isinstance(results.get("units"), dict) else {}
    for key, expected_label in DOCUMENTED_UNITS.items():
        if key in labels:
            require(labels[key] == expected_label, f"results.units.{key} is not the documented {expected_label}")
    if labels:
        checks.append("units")
    universe = finite(results.get("universe"), "results.universe")
    require(universe > 0, "results.universe must be positive")
    series = results.get("frequency", {}).get(basis) if isinstance(results.get("frequency"), dict) else None
    fraction = series.get(str(frequency)) if isinstance(series, dict) else None
    require(fraction is not None, f"Reach {frequency}+ ({basis}) is unavailable in this response; it is not zero")
    finite(fraction, f"frequency.{basis}.{frequency}")
    require(fraction <= 1, "Reach N+ must be a fraction of Universe")
    result = {"scope": "city", "frequency": frequency, "contact_basis": basis, "reach_fraction": fraction,
              "universe": universe, "calculated_at": results.get("calculatedAt"), "source_reference": source_reference}
    if frequency == 1 and basis == "ots" and results.get("reach1") is not None:
        result["reach_people"] = finite(results["reach1"], "results.reach1")
    for key in ("ots", "lts"):
        if results.get(key) is not None:
            result[key] = finite(results[key], "results." + key)
    if "ots" in result or "lts" in result:
        result["contact_units"] = "thousands"
    derived = results.get("derived") if isinstance(results.get("derived"), dict) else {}
    for key, name in (("ots", "otsContacts"), ("lts", "ltsContacts")):
        if key in result and derived.get(name) is not None:
            # The server's own conversion must agree with thousands x 1000 (it may round to whole contacts).
            require(abs(finite(derived[name], "results.derived." + name) - result[key] * 1000) <= 0.5,
                    f"results.derived.{name} disagrees with {key} x 1000")
            checks.append("derived." + name)
    if results.get("total") is not None:
        result["measured_surfaces"] = results["total"]
    request = {**json.loads(json.dumps(parameters)), "surfaceIds": list(surface_ids)}
    rows = []
    for row in results.get("surfaces") or []:
        require(isinstance(row, dict) and type(row.get("id")) is int and row["id"] in surface_ids,
                "per-surface results contain an ID outside the saved city")
        metrics = {key: finite(row[key], "surface " + key) if row.get(key) is not None else None for key in ("ots", "lts")}
        rows.append({"id": row["id"], **metrics})
    require(len({r["id"] for r in rows}) == len(rows), "per-surface results contain duplicate IDs")
    scenario = {"request": request, "campaign": {"id": campaign["id"], "version": version}, "status": "ok", "result": result}
    # Validate the produced result exactly as the ledger will.
    ledger_module.validate_result("readback", result, objective, len(surface_ids), start, end)
    limitations = []
    if order_preserved is False:
        limitations.append("Planning returned the roster in a different order; the ledger uses the saved order.")
    if result.get("measured_surfaces") is not None and result["measured_surfaces"] < len(surface_ids):
        limitations.append(f"Planning measured {result['measured_surfaces']} of {len(surface_ids)} surfaces.")
    issues = results.get("issues")
    if issues:
        require(isinstance(issues, list), "invalid result issues")
        codes = [i.get("code") if isinstance(i, dict) else i for i in issues]
        safe = {code if isinstance(code, str) and RESULT_ISSUE.fullmatch(code) else "unrecognized" for code in codes}
        limitations.append("Planning reported result issues: " + ", ".join(sorted(safe)) + ".")
    # Additivity is evidence about the scale, not proof of it: report it, keep the unit unverified.
    surface_sums = None
    if rows and len(rows) == len(surface_ids):
        surface_sums = {}
        for key in ("ots", "lts"):
            values = [r[key] for r in rows]
            if key in result and all(type(v) in (int, float) and math.isfinite(v) for v in values):
                surface_sums[key] = {"sum": round(math.fsum(values), 9), "city": result[key],
                                     "matches_city": abs(math.fsum(values) - result[key]) <= 1e-6 * max(1, result[key])}
    surface_metrics = None
    if rows:
        # Even a server label such as "unverified_scale" is not a unit; the scale stays unverified.
        surface_metrics = {"request": request, "source_reference": source_reference, "units": "unverified", "rows": rows}
        limitations.append("Per-surface OTS/LTS scale is not documented; keep units=unverified until a control comparison establishes it.")
    return {"schema_version": 2, "scenario": scenario, "surface_metrics": surface_metrics,
            "checks": checks, "order_preserved": order_preserved, "surface_sums": surface_sums,
            "campaign_status": campaign.get("status") if campaign.get("status") in ("draft", "calculated") else None,
            "limitations": limitations}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("campaign", type=Path, help="Retained campaign response JSON")
    parser.add_argument("ledger", type=Path, help="Campaign ledger JSON with the brief")
    parser.add_argument("--source-reference", required=True, help="Reference to the retained response")
    parser.add_argument("--expected-ids", type=Path, help="JSON list of surface IDs submitted with leg PUT")
    args = parser.parse_args()
    try:
        expected = json.loads(args.expected_ids.read_text()) if args.expected_ids else None
        output = convert(unwrap(json.loads(args.campaign.read_text(encoding="utf-8"))),
                         json.loads(args.ledger.read_text(encoding="utf-8")), args.source_reference, expected)
        print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))
    except LedgerError as exc:
        print(f"Cannot use campaign response: {exc}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError, AttributeError, OSError, OverflowError, RecursionError):
        print("Cannot read the campaign response. Check the files, schema and value types.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
