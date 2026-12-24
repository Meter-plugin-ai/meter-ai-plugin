"""Behavioral checks for whole-program selection and retained request integrity."""
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/meter/scripts/campaign-ledger.py"
spec = importlib.util.spec_from_file_location("campaign_ledger", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


CAMPAIGN_ID = "3f6c1e2a-8a0b-4c8e-9d7f-1b2c3d4e5f60"


def fixture():
    return {
        "schema_version": 2,
        "brief": {
            "country_name": "Uzbekistan",
            "parameters": {
                "country": "UZ", "city": "tashkent", "dateFrom": "2026-08-01", "dateTo": "2026-08-31",
                "audience": {"gender": "all", "income": ["B", "C"], "ageFrom": 18, "ageTo": 55},
                "spotDuration": 10, "otsVersion": 2, "reachModel": None,
            },
            "planned_period": None,
            "objective": {"metric": "city_reach_n_plus", "frequency": 5, "contact_basis": "ots"},
            "constraints": {"max_surfaces": 80, "budget_limit": None, "currency": "UZS", "required_ids": [], "excluded_ids": []},
            "budget_mode": "estimate",
        },
        "inventory": {"eligible_ids": list(range(1, 101)), "coverage": "screened", "source_reference": "inventory.json"},
        "search": {"evaluation_limit": 40, "stop_reason": None},
        "scenarios": [], "final_scenario": None,
    }


def scenario(ledger, name, surface_ids, reach, cost=None, status="ok", purpose="search"):
    value = {
        "name": name,
        "request": {**deepcopy(ledger["brief"]["parameters"]), "surfaceIds": surface_ids},
        "purpose": purpose, "status": status, "units": 1,
    }
    if status == "ok":
        value["campaign"] = {"id": CAMPAIGN_ID, "version": 7}
        value["result"] = {
            "scope": "city", "frequency": ledger["brief"]["objective"]["frequency"], "contact_basis": "ots",
            "reach_fraction": reach, "universe": 1267819,
            "calculated_at": "2026-10-07T10:00:00+05:00", "source_reference": name + ".json",
        }
    elif status != "planned":
        value["failure"] = {"recorded_at": "2026-10-07T10:00:00+05:00", "source_reference": name + ".json"}
    if status == "planned":
        value.pop("units")
    if cost is not None:
        value["cost"] = {"amount": cost, "currency": "UZS", "status": "estimate"}
    ledger["scenarios"].append(value)
    return value


class CampaignLedgerTests(unittest.TestCase):
    def setUp(self):
        # Drafts use today's UTC date. Retained results carry their own timestamps.
        clock = patch.object(module, "datetime", wraps=datetime)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.clock.now.return_value = datetime(2026, 10, 7, tzinfo=timezone.utc)

    def test_best_campaign_can_have_fewer_than_maximum_surfaces(self):
        ledger = fixture()
        scenario(ledger, "filled", list(range(1, 81)), 0.40, 100)
        scenario(ledger, "smaller", list(range(1, 73)), 0.41, 200)
        result = module.summarize(ledger)
        self.assertEqual(result["best"]["name"], "smaller")
        self.assertEqual(len(result["best"]["surface_ids"]), 72)
        self.assertAlmostEqual(result["best"]["reach_percent"], 41)
        self.assertAlmostEqual(result["best"]["projected_people"], 0.41 * 1267819)
        self.assertFalse(result["final_confirmed"])

    def test_all_submitted_optional_parameters_are_compared(self):
        mutations = [
            lambda s: s["request"]["audience"].update(income=["A", "B", "C"]),
            lambda s: s["request"].update(dateTo="2026-08-30"),
            lambda s: s["request"].update(spotDuration=15),
            lambda s: s["request"].update(otsVersion=1),
            lambda s: s["request"].update(reachModel={"model": "legacy", "version": ""}),
            lambda s: s["request"].update(extraFilter="new"),
            lambda s: s["request"].update(country="KZ"),
        ]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                ledger = fixture()
                mutate(scenario(ledger, "changed", [1, 2], 0.4))
                with self.assertRaises(module.LedgerError):
                    module.summarize(ledger)

    def test_rejects_per_surface_wrong_frequency_and_percent_as_fraction(self):
        for changes in ({"scope": "surface"}, {"scope": "campaign"}, {"frequency": 1}, {"contact_basis": "lts"},
                        {"reach_fraction": 40.7}, {"universe": 0}, {"reach_fraction": float("nan")}):
            with self.subTest(changes=changes):
                ledger = fixture()
                scenario(ledger, "invalid", [1, 2], 0.4)["result"].update(changes)
                with self.assertRaises(module.LedgerError):
                    module.summarize(ledger)

    def test_zero_reach_is_valid_but_no_data_is_not_zero(self):
        ledger = fixture()
        scenario(ledger, "zero", [1], 0)
        scenario(ledger, "unavailable", [2], None, status="no_data")
        scenario(ledger, "failed", [3], None, status="error")
        result = module.summarize(ledger)
        self.assertEqual(result["best"]["name"], "zero")
        self.assertEqual(result["failed_attempts"], 2)
        self.assertEqual(result["calculation_attempts"], 3)
        ledger["scenarios"][1]["result"] = {"reach_fraction": 0}
        with self.assertRaises(module.LedgerError):
            module.summarize(ledger)

    def test_constraints_reject_duplicate_unknown_missing_required_and_over_limit_ids(self):
        for values in ([1, 1], [101], list(range(1, 82)), []):
            with self.subTest(values=values):
                ledger = fixture()
                scenario(ledger, "invalid", values, 0.4)
                with self.assertRaises(module.LedgerError):
                    module.summarize(ledger)
        ledger = fixture()
        ledger["brief"]["constraints"]["required_ids"] = [3]
        scenario(ledger, "missing", [1, 2], 0.4)
        with self.assertRaises(module.LedgerError):
            module.summarize(ledger)
        ledger = fixture()
        ledger["brief"]["constraints"]["excluded_ids"] = [1]
        with self.assertRaises(module.LedgerError):
            module.summarize(ledger)

    def test_budget_cap_requires_matching_feasible_cost_and_preserves_estimate(self):
        for cost in (None, 101):
            ledger = fixture()
            ledger["brief"]["constraints"]["budget_limit"] = 100
            scenario(ledger, "over", [1], 0.4, cost)
            with self.assertRaises(module.LedgerError):
                module.summarize(ledger)
        ledger = fixture()
        ledger["brief"]["constraints"].update(max_surfaces=None, budget_limit=100)
        row = scenario(ledger, "feasible", [1], 0.4, 100)
        self.assertEqual(module.summarize(ledger)["best"]["cost"]["status"], "estimate")
        row["cost"]["currency"] = "USD"
        with self.assertRaises(module.LedgerError):
            module.summarize(ledger)

    def test_stable_identity_includes_audience_frequency_and_ordered_schedule(self):
        ledger = fixture()
        row = scenario(ledger, "base", [1, 2], 0.4)
        first = module.summarize(ledger)
        row["request"] = dict(reversed(list(row["request"].items())))
        self.assertEqual(first["request_keys"], module.summarize(ledger)["request_keys"])
        row["request"]["surfaceIds"].reverse()
        self.assertNotEqual(first["request_keys"], module.summarize(ledger)["request_keys"])
        row["request"]["surfaceIds"].reverse()
        ledger["brief"]["parameters"]["audience"]["income"] = ["A", "B", "C"]
        row["request"]["audience"]["income"] = ["A", "B", "C"]
        self.assertNotEqual(first["brief_id"], module.summarize(ledger)["brief_id"])
        ledger["brief"]["objective"]["frequency"] = 3
        row["result"]["frequency"] = 3
        self.assertNotEqual(first["brief_id"], module.summarize(ledger)["brief_id"])

    def test_latest_failed_attempt_is_not_recommended_and_planned_does_not_erase_result(self):
        ledger = fixture()
        scenario(ledger, "winner", [1, 2], 0.5)
        scenario(ledger, "other", [3], 0.4)
        scenario(ledger, "planned", [1, 2], None, status="planned")
        self.assertEqual(module.summarize(ledger)["best"]["name"], "winner")
        scenario(ledger, "retry", [1, 2], None, status="error")
        result = module.summarize(ledger)
        self.assertEqual(result["best"]["name"], "other")
        self.assertEqual(result["unique_rosters_attempted"], 2)
        self.assertEqual(result["unique_requests_attempted"], 2)
        self.assertEqual(result["calculation_attempts"], 3)

    def test_final_confirmation_uses_latest_exact_roster_and_result(self):
        ledger = fixture()
        scenario(ledger, "start", [1, 2], 0.5)
        scenario(ledger, "other", [3], 0.4)
        scenario(ledger, "final", [1, 2], 0.49, purpose="final_validation")
        ledger["search"]["stop_reason"] = "evaluation_budget"
        ledger["final_scenario"] = "final"
        result = module.summarize(ledger)
        self.assertTrue(result["final_confirmed"])
        self.assertEqual(result["best"]["name"], "final")
        self.assertEqual(result["search_calls"], 2)
        self.assertEqual(result["final_validation_calls"], 1)
        ledger["scenarios"][-1]["result"]["reach_fraction"] = 0.3
        with self.assertRaises(module.LedgerError):
            module.summarize(ledger)

    def test_failed_calls_count_towards_search_limit_but_final_is_separate(self):
        ledger = fixture()
        ledger["search"]["evaluation_limit"] = 1
        scenario(ledger, "valid", [1], 0.4)
        scenario(ledger, "final", [1], 0.4, purpose="final_validation")
        self.assertEqual(module.summarize(ledger)["calculation_attempts"], 2)
        scenario(ledger, "failure", [2], None, status="error")
        with self.assertRaises(module.LedgerError):
            module.summarize(ledger)

    def test_planning_audience_and_settings_are_validated_not_coerced(self):
        mutations = [
            lambda p: p["audience"].update(income="abc"),          # v4 spelling
            lambda p: p["audience"].update(income=["C", "B"]),     # must stay canonical
            lambda p: p["audience"].update(income=[]),
            lambda p: p["audience"].update(gender="unknown"),
            lambda p: p["audience"].update(ageFrom=5),
            lambda p: p["audience"].update(ageTo=101),
            lambda p: p["audience"].update(ageFrom=40, ageTo=30),
            lambda p: p.update(otsVersion=3),
            lambda p: p.update(city="Ташкент"),                     # display name, not the Planning ID
            lambda p: p.update(city="Tashkent"),
            lambda p: p.update(country="uz"),
            lambda p: p.update(chrono=10),                         # retired v4 control
            lambda p: p.pop("spotDuration"),
            lambda p: p.update(reachModel="legacy"),
            lambda p: p.update(otsVersion=1) or p["audience"].update(haveKids="have_kids"),
            lambda p: p.update(dateFrom="2025-01-01", dateTo="2026-08-31"),
        ]
        for mutate in mutations:
            ledger = fixture()
            mutate(ledger["brief"]["parameters"])
            with self.subTest(mutate=mutate), self.assertRaises((module.LedgerError, ValueError)):
                module.summarize(ledger)
        ledger = fixture()
        ledger["brief"]["parameters"]["audience"].update(gender="female", haveKids="no_kids", urbanRural="urban")
        scenario(ledger, "targeted", [1], 0.4)
        self.assertIsNotNone(module.summarize(ledger)["best"])

    def test_city_limit_period_features_and_methodology_label(self):
        ledger = fixture()
        ledger["brief"]["constraints"]["max_surfaces"] = 201
        with self.assertRaisesRegex(module.LedgerError, "max_surfaces"):
            module.summarize(ledger)
        ledger = fixture()
        ledger["brief"]["constraints"]["max_surfaces"] = None
        ledger["brief"]["constraints"]["budget_limit"] = 10
        ledger["inventory"]["eligible_ids"] = list(range(1, 260))
        scenario(ledger, "too-many", list(range(1, 202)), 0.4, cost=1)
        with self.assertRaisesRegex(module.LedgerError, "at most 200"):
            module.summarize(ledger)
        ledger = fixture()
        ledger["brief"]["parameters"].update(dateFrom="2026-06-03", dateTo="2026-08-31", otsVersion=1,
                                             reachModel={"model": "legacy", "version": "legacy-v4"})
        summary = module.summarize(ledger)
        self.assertEqual(summary["period_days"], 90)
        self.assertEqual(summary["period_features"], ["long_period"])
        self.assertEqual(summary["methodology"], "OTS 1, reach model legacy legacy-v4")

    def test_planned_period_cannot_extend_the_historical_analog(self):
        ledger = fixture()
        ledger["brief"]["parameters"].update(dateFrom="2026-06-03", dateTo="2026-08-31")
        planned = {"dateFrom": "2027-01-01", "dateTo": "2027-03-31", "basis": "same duration"}
        ledger["brief"]["planned_period"] = planned
        self.assertEqual(module.summarize(ledger)["period_days"], 90)
        for end, reason in (("2027-04-01", "90 calendar days"), ("2027-03-30", "same length")):
            planned["dateTo"] = end
            with self.subTest(end=end), self.assertRaisesRegex(module.LedgerError, reason):
                module.summarize(ledger)

    def test_inclusive_period_and_paid_default_for_both_models(self):
        for version in (1, 2):
            for days in (1, 32, 33, 90, 91):
                with self.subTest(ots=version, days=days):
                    ledger = fixture()
                    end = date(2026, 10, 5)
                    start = end - timedelta(days=days - 1)
                    ledger["brief"]["parameters"].update(otsVersion=version, dateFrom=str(start), dateTo=str(end))
                    if days > 90:
                        with self.assertRaisesRegex(module.LedgerError, "90 calendar days"):
                            module.summarize(ledger)
                    else:
                        result = module.summarize(ledger)
                        self.assertEqual(result["period_days"], days)
                        self.assertEqual(result["period_features"], ["long_period"] if days > 32 else [])
        for start, end in (("", "2026-08-31"), ("2026-08-01", None), ("2026-08-02", "2026-08-01"),
                           ("20260801", "2026-08-31"), ("2026-10-05", "2026-10-06")):
            ledger = fixture()
            ledger["brief"]["parameters"].update(dateFrom=start, dateTo=end)
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                module.summarize(ledger)

    def test_go_calendar_overflow_at_13_month_boundary_and_saved_calculation_date(self):
        for today, earliest in (("2026-03-31", "2025-03-03"), ("2025-03-31", "2024-03-02"),
                                ("2026-01-01", "2024-12-01")):
            with self.subTest(today=today):
                ledger = fixture()
                self.clock.now.return_value = datetime.fromisoformat(today).replace(tzinfo=timezone.utc)
                params = ledger["brief"]["parameters"]
                params.update(dateFrom=earliest, dateTo=earliest)
                self.assertEqual(module.summarize(ledger)["period_days"], 1)
                params["dateFrom"] = str(date.fromisoformat(earliest) - timedelta(days=1))
                scenario(ledger, "draft", [1], None, status="planned")
                with self.assertRaisesRegex(module.LedgerError, "13-month"):
                    module.summarize(ledger)
        ledger = fixture()
        row = scenario(ledger, "saved", [1], 0.5)
        self.clock.now.return_value = datetime(2029, 1, 1, tzinfo=timezone.utc)
        self.assertIsNotNone(module.summarize(ledger)["best"])
        row["result"]["calculated_at"] = "2027-09-02T00:01:00Z"
        with self.assertRaisesRegex(module.LedgerError, "13-month"):
            module.summarize(ledger)

    def test_planning_reach1_people_and_thousands_unit_are_explicit(self):
        ledger = fixture()
        ledger["brief"]["objective"]["frequency"] = 1
        row = scenario(ledger, "doc-example", [1, 2, 3], 0.443)
        # Values from the official calculate example: reach1 is people, OTS/LTS are thousands.
        row["result"].update(universe=1834000, reach_people=812400, ots=48210.5, lts=9120.3,
                             contact_units="thousands", measured_surfaces=3)
        best = module.summarize(ledger)["best"]
        self.assertEqual(best["projected_people"], 812400)
        self.assertEqual(best["people_source"], "planning_reach1")
        for change in ({"contact_units": None}, {"contact_units": "contacts"}, {"reach_people": 812400000},
                       {"measured_surfaces": 4}):
            changed = deepcopy(ledger)
            changed["scenarios"][0]["result"].update(change)
            with self.subTest(change=change), self.assertRaises(module.LedgerError):
                module.summarize(changed)
        ledger = fixture()
        row = scenario(ledger, "reach5", [1], 0.12)
        row["result"]["reach_people"] = 152138
        with self.assertRaisesRegex(module.LedgerError, "reach1"):
            module.summarize(ledger)
        row["result"].pop("reach_people")
        self.assertEqual(module.summarize(ledger)["best"]["people_source"], "derived_fraction_x_universe")

    def test_partial_measurement_units_and_planned_analog_are_disclosed(self):
        ledger = fixture()
        row = scenario(ledger, "partial", [1, 2, 3], 0.2)
        row["result"]["measured_surfaces"] = 2
        ledger["brief"]["planned_period"] = {"dateFrom": "2027-03-01", "dateTo": "2027-03-31",
                                             "basis": "same month of the previous year agreed with the user"}
        row["request"] = {**deepcopy(ledger["brief"]["parameters"]), "surfaceIds": [1, 2, 3]}
        scenario(ledger, "no-units", [4], 0.1).pop("units")
        summary = module.summarize(ledger)
        text = " ".join(summary["limitations"])
        self.assertIn("measured 2 of 3", text)
        self.assertIn("Historical analog", text)
        self.assertIn("2027-03-01", text)
        self.assertIsNone(summary["units_recorded"])
        ledger["brief"]["planned_period"]["basis"] = " "
        with self.assertRaises(module.LedgerError):
            module.summarize(ledger)

    def test_tokens_credentials_and_v4_ledgers_are_rejected(self):
        for key in ("editToken", "confirmationToken", "apiKey", "team_id", "groupId", "subject", "beneficiary_sub",
                    "ownerSub", "subscriptionId", "sub", "detail", "access_token", "email", "keyRef"):
            ledger = fixture()
            row = scenario(ledger, "valid", [1], 0.4)
            row["campaign"][key] = "secret-value"
            with self.subTest(key=key), self.assertRaisesRegex(module.LedgerError, "tokens"):
                module.summarize(ledger)
        for ref in ("personal-" + "b3" * 32, "/integration/users/synthetic/personal-access/sub_example", "sub_example"):
            ledger = fixture()
            row = scenario(ledger, "valid", [1], 0.4)
            row["result"]["source_reference"] = ref
            with self.assertRaisesRegex(module.LedgerError, "private identifiers"):
                module.summarize(ledger)
        ledger = fixture()
        ledger["schema_version"] = 1
        with self.assertRaisesRegex(module.LedgerError, "retired METER v4"):
            module.summarize(ledger)
        ledger = fixture()
        scenario(ledger, "valid", [1], 0.4)["campaign"]["id"] = "not-a-uuid"
        with self.assertRaises(module.LedgerError):
            module.summarize(ledger)

    def test_recorded_units_are_summed_across_attempts(self):
        ledger = fixture()
        scenario(ledger, "a", [1], 0.4)
        scenario(ledger, "b", [2], None, status="error")
        scenario(ledger, "planned", [3], None, status="planned")
        self.assertEqual(module.summarize(ledger)["units_recorded"], 2)

    def test_cli_reads_artifact_without_modifying_it_and_reports_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "campaign.json"
            ledger = fixture()
            scenario(ledger, "valid", [1], 0.4077552229)
            path.write_text(json.dumps(ledger, ensure_ascii=False), encoding="utf-8")
            before = path.read_bytes()
            result = subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertAlmostEqual(json.loads(result.stdout)["best"]["reach_percent"], 40.77552229)
            self.assertEqual(path.read_bytes(), before)
            path.write_text("{}")
            invalid = subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True, text=True)
            self.assertEqual(invalid.returncode, 2)
            self.assertNotIn("Traceback", invalid.stderr)


if __name__ == "__main__":
    unittest.main()
