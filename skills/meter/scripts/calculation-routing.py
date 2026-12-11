#!/usr/bin/env python3
"""Choose a city's OTS version and reach model from a retained Planning city catalog; no service access.

Input is the client's saved meter_planning_cities result. The helper never maps OTS 1/2 to the
retired v4 methods, never substitutes an unavailable setting and grants no account feature.
"""
import argparse
import json
from pathlib import Path
import sys


FEATURES = {"generate", "conversion", "segments", "segments_email", "ots_switch", "ots_model_switch",
            "long_period", "year_period", "full_history"}


class RoutingError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise RoutingError(message)


def unwrap(document):
    if isinstance(document, dict) and isinstance(document.get("structuredContent"), dict):
        document = document["structuredContent"]
    if isinstance(document, dict) and "ok" in document:
        require(document["ok"] is True, "the retained cities result is an error")
        document = document.get("data")
    require(isinstance(document, dict) and isinstance(document.get("cities"), list), "expected a cities catalog")
    return document["cities"]


def reach_option(value, label):
    require(isinstance(value, dict) and isinstance(value.get("model"), str) and value["model"].strip()
            and isinstance(value.get("version"), str), label + ": expected {model, version}")
    return {"model": value["model"], "version": value["version"]}


def recommend(cities, city_id, ots_version=None, reach_model=None, features=None, audience_filters=()):
    require(isinstance(city_id, str) and city_id == city_id.strip().lower() and city_id, "use the exact lowercase Planning city ID")
    matches = [c for c in cities if isinstance(c, dict) and c.get("id") == city_id]
    require(len(matches) == 1, "city ID is not unique in the retained catalog; take it from meter_planning_cities")
    city = matches[0]
    ots = city.get("ots")
    require(isinstance(ots, dict) and isinstance(ots.get("versions"), list) and ots.get("default") in (1, 2),
            "the catalog entry has no usable OTS versions")
    versions = sorted({v for v in ots["versions"] if v in (1, 2) and type(v) is int})
    require(ots["default"] in versions, "the catalog default OTS version is not among its versions")
    reach = city.get("reach") if isinstance(city.get("reach"), dict) else None
    options = [reach_option(o, "reach.options") for o in reach.get("options", [])] if reach else []
    default_model = reach_option(reach["default"], "reach.default") if reach and reach.get("default") is not None else None
    if features is not None:
        require(isinstance(features, list) and all(isinstance(f, str) for f in features), "features must be a list of names")
    if ots_version is not None:
        require(ots_version in (1, 2) and type(ots_version) is int, "ots_version must be 1 or 2")
    selected = ots_version if ots_version is not None else ots["default"]
    blocked, required = [], []
    if selected not in versions:
        blocked.append("ots_version_unavailable")
    if selected != ots["default"]:
        required.append("ots_switch")
    model = None
    if reach_model is not None:
        model = reach_option(reach_model, "reach_model")
        if selected != 1:
            blocked.append("reach_model_requires_ots_1")
        elif model not in options:
            blocked.append("reach_model_unavailable")
        elif model != default_model:
            required.append("ots_model_switch")
    for name in audience_filters:
        require(name in ("haveKids", "urbanRural"), "audience filter must be haveKids or urbanRural")
        if selected != 2:
            blocked.append("ots_filter_unsupported")
            break
    missing = None if features is None else [f for f in required if f not in features]
    if missing:
        blocked.append("feature_not_available:" + ",".join(missing))
    return {
        "city": city_id, "country": city.get("country"), "name": city.get("name"),
        "ots_versions": versions, "ots_default": ots["default"], "selected_ots_version": selected,
        "selection": "explicit" if ots_version is not None else "city_default",
        "reach_options": options, "reach_default": default_model,
        "selected_reach_model": model, "required_features": required,
        "missing_features": missing, "features_checked": features is not None,
        # A new leg starts with the city default; a different setting needs one leg PATCH.
        "leg_patch_needed": selected != ots["default"] or model is not None,
        "usable": not blocked, "blocked_reasons": blocked,
        "policy": "Settings come only from this city's catalog. OTS 1/2 are not the retired v4 methods; "
                  "a blocked setting is reported, never replaced. Features listed here grant no access.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cities", type=Path, help="Retained meter_planning_cities result (JSON)")
    parser.add_argument("city", help="Exact Planning city ID")
    parser.add_argument("--ots-version", type=int, choices=(1, 2), help="Explicitly requested OTS version")
    parser.add_argument("--reach-model", help="Explicit OTS 1 reach model as MODEL or MODEL:VERSION")
    parser.add_argument("--feature", action="append", choices=sorted(FEATURES),
                        help="A feature reported by meter_planning_me; repeat for each (omit when unknown)")
    parser.add_argument("--no-features", action="store_true", help="meter_planning_me reported no features")
    parser.add_argument("--audience-filter", action="append", default=[], choices=("haveKids", "urbanRural"))
    args = parser.parse_args()
    try:
        model = None
        if args.reach_model is not None:
            name, _, version = args.reach_model.partition(":")
            model = {"model": name, "version": version}
        features = [] if args.no_features else args.feature
        result = recommend(unwrap(json.loads(args.cities.read_text(encoding="utf-8"))), args.city,
                           args.ots_version, model, features, args.audience_filter)
    except (RoutingError, ValueError, OSError, KeyError, TypeError):
        print("Invalid routing input or catalog; use a retained meter_planning_cities result and an exact city ID.", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
