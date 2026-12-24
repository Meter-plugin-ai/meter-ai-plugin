"""Readback of a saved Planning campaign into ledger, export bundle and saved-cell units; offline."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/meter/scripts"


def helper(name):
    spec = importlib.util.spec_from_file_location("readback_" + name.replace("-", "_"), SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


readback = helper("planning-result")
ledger_helper = helper("campaign-ledger")
export = helper("prepare-export")
CAMPAIGN_ID = "0b7f3c1e-2a4d-4e5f-8a9b-1c2d3e4f5a6b"
PARAMETERS = {"country": "QA", "city": "doha", "dateFrom": "2026-09-01", "dateTo": "2026-09-07",
              "audience": {"gender": "all", "ageFrom": 18, "ageTo": 60, "income": ["A", "B", "C"]},
              "spotDuration": 10, "otsVersion": 2, "reachModel": None}


def campaign():
    """Synthetic campaign in the documented campaign_get shape, incl. optional unit labels."""
    return {"id": CAMPAIGN_ID, "status": "calculated", "country": "QA", "dateFrom": "2026-09-01", "dateTo": "2026-09-07",
            "spotDuration": 10, "version": 4, "audience": {"gender": "all", "ageFrom": 18, "ageTo": 60, "income": ["C", "A", "B"],
                                                         "haveKids": None},
            "legs": [{"city": "doha", "otsVersion": 2, "reachModel": None, "surfaceIds": [7, 3, 11], "calculated": True,
                      "results": {"ots": 48210.5, "lts": 9120.3, "reach1": 812400.0, "reach1Pct": 0.443, "universe": 1834000,
                                  "total": 3, "calculatedAt": "2026-12-01T10:00:00Z",
                                  "frequency": {"ots": {"1": 0.443, "2": 0.31, "5": 0.12}, "lts": {}},
                                  "surfaces": [{"id": 7, "ots": 30000.25, "lts": 6000.1, "rating": 9.1},
                                               {"id": 3, "ots": 10000.25, "lts": 2000.1, "rating": 3.0},
                                               {"id": 11, "ots": 8210.0, "lts": 1120.1, "rating": 2.5}],
                                  "derived": {"otsContacts": 48210500, "ltsContacts": 9120300},
                                  "units": {"ots": "thousand_contacts", "lts": "thousand_contacts", "reach1": "people",
                                            "universe": "people", "frequency": "fraction_of_universe", "scope": "city",
                                            "surfaces": "unverified_scale"},
                                  "issues": []}}]}


def brief(frequency=1, basis="ots"):
    return {"schema_version": 2,
            "brief": {"parameters": deepcopy(PARAMETERS), "planned_period": None,
                      "objective": {"metric": "city_reach_n_plus", "frequency": frequency, "contact_basis": basis},
                      "constraints": {"max_surfaces": 3, "budget_limit": None, "currency": "QAR", "required_ids": [], "excluded_ids": []},
                      "budget_mode": "none"},
            "inventory": {"eligible_ids": [3, 7, 11], "coverage": "partial", "source_reference": "surfaces-get.json"},
            "search": {"evaluation_limit": 1, "stop_reason": "fixed_roster"}, "scenarios": [], "final_scenario": None}


class ReadbackTests(unittest.TestCase):
    def test_readback_cannot_relabel_a_week_as_a_longer_campaign(self):
        request = brief()
        planned = {"dateFrom": "2027-01-01", "dateTo": "2027-01-07", "basis": "same duration"}
        request["brief"]["planned_period"] = planned
        readback.convert(campaign(), request, "saved.json")
        planned["dateTo"] = "2027-04-01"
        with self.assertRaisesRegex(readback.LedgerError, "90 calendar days"):
            readback.convert(campaign(), request, "saved.json")

    def test_calculation_window_uses_utc_day_of_saved_result(self):
        saved = campaign()
        results = saved["legs"][0]["results"]
        results["calculatedAt"] = "2026-09-09T05:00:00+05:00"
        readback.convert(saved, brief(), "saved.json")
        for stamp in ("2026-09-09T04:59:59+05:00", "2027-10-02T00:00:00Z"):
            results["calculatedAt"] = stamp
            with self.subTest(stamp=stamp), self.assertRaises(readback.LedgerError):
                readback.convert(saved, brief(), "saved.json")

    def test_conflicting_or_denied_campaign_readback_cannot_restore_cached_results(self):
        payload = {"ok": True, "operation": "meter_planning_campaign_get", "data": campaign()}
        denial = {"ok": False, "error": {"code": "access_changed", "detail": "PRIVATE"}}
        text = lambda data: [{"type": "text", "text": json.dumps(data)}]
        self.assertEqual(readback.unwrap({"content": text(payload)}), campaign())
        for document in ({"isError": True, "structuredContent": payload},
                         {"content": text(denial), "structuredContent": payload},
                         {**payload, **denial}, {**payload, "error": denial["error"]},
                         {**payload, "status": 403}, {**payload, "operation": "meter_status"}):
            with self.subTest(keys=list(document)), self.assertRaises(readback.LedgerError):
                readback.unwrap(document)

    def test_result_issues_keep_public_codes_without_untrusted_fields(self):
        saved = campaign()
        private = "personal-" + "bc" * 32
        saved.update(status=private, ownerSub=private)
        results = saved["legs"][0]["results"]
        results["issues"] = ["inconsistent:reach1_pct", {"code": private, "detail": private}, "invalid:results.surfaces.lts"]
        output = readback.convert(saved, brief(), "saved.json")
        self.assertNotIn(private, json.dumps(output))
        for code in ("inconsistent:reach1_pct", "invalid:results.surfaces.lts", "unrecognized"):
            self.assertIn(code, " ".join(output["limitations"]))
        with self.assertRaises(readback.LedgerError):
            readback.convert(saved, brief(), private + "/saved.json")
        results["surfaces"][0]["ots"] = {"detail": private}
        with self.assertRaises(readback.LedgerError):
            readback.convert(saved, brief(), "saved.json")

    def test_optional_profile_breakdowns_are_separate_from_roster_and_targeting(self):
        saved = campaign()
        baseline = readback.convert(saved, brief(), "saved.json")
        results = saved["legs"][0]["results"]
        results.update(haveKids={"have_kids": 0.6, "no_kids": 0.3, "unknown": 0.1},
                       urbanRural={"urban": 0.7, "suburban": 0.2, "rural": 0.1},
                       incomeBounds={"A": "upper", "B": "middle", "C": "lower"})
        self.assertEqual(readback.convert(saved, brief(), "saved.json"), baseline)
        results["issues"] = ["invalid:results." + name for name in ("haveKids", "urbanRural", "incomeBounds")]
        warnings = readback.convert(saved, brief(), "saved.json")["limitations"]
        for code in results["issues"]:
            self.assertIn(code, " ".join(warnings))

    def test_saved_campaign_becomes_ledger_scenario_in_documented_units(self):
        output = readback.convert(campaign(), brief(), "campaign-get.json", [3, 7, 11])
        result = output["scenario"]["result"]
        self.assertEqual(result["reach_people"], 812400.0)  # reach1 is taken literally, never recomputed
        self.assertEqual((result["ots"], result["lts"], result["contact_units"]), (48210.5, 9120.3, "thousands"))
        self.assertEqual(output["scenario"]["campaign"], {"id": CAMPAIGN_ID, "version": 4})
        self.assertEqual(output["scenario"]["request"]["surfaceIds"], [7, 3, 11])
        self.assertIs(output["order_preserved"], False)
        self.assertIn("derived.otsContacts", output["checks"])
        self.assertEqual(output["surface_metrics"]["units"], "unverified")
        self.assertTrue(output["surface_sums"]["ots"]["matches_city"])

    def test_readback_flows_to_export_with_single_thousands_conversion(self):
        output = readback.convert(campaign(), brief(), "campaign-get.json")
        ledger = brief()
        ledger["scenarios"].append({"name": "final", "purpose": "final_validation", "units": 3,
                                    "surface_metrics": output["surface_metrics"], **output["scenario"]})
        ledger["final_scenario"] = "final"
        records = [{"id": i, "city": "doha", "type": "Billboard", "owner": "Synthetic", "address": f"Synthetic {i}",
                    "dimension": "4x12", "digital": False, "lat": 25.2 + i / 1000, "lng": 51.5} for i in (3, 7, 11)]
        model = {"schema_version": 1, "inventory_source_reference": "surfaces-get.json", "model_source_reference": "none",
                 "dimension_unit": "m", "inventory_country_code": "QA", "records": records,
                 "campaign": {"parameters": deepcopy(PARAMETERS), "currency": "QAR"},
                 "selected_ids": [7, 3, 11], "required_components": ["media"], "price_rules": []}
        bundle = export.prepare(ledger, model)
        self.assertEqual((bundle["contacts"]["ots"], bundle["contacts"]["lts"]), (48210500, 9120300))
        self.assertEqual([r["metrics"]["ots"] for r in bundle["rows"]], [30000.25, 10000.25, 8210.0])
        model["inventory_country_code"] = "AE"
        with self.assertRaisesRegex(ValueError, "country"):
            export.prepare(ledger, model)

    def test_mismatched_or_incomplete_readback_is_rejected(self):
        cases = {
            "country": lambda c: c.update(country="AE"),
            "dateTo": lambda c: c.update(dateTo="2026-09-08"),
            "audience": lambda c: c["audience"].update(ageTo=55),
            "otsVersion": lambda c: c["legs"][0].update(otsVersion=1),
            "roster": lambda c: c["legs"][0].update(surfaceIds=[7, 3, 12]),
            "current": lambda c: c["legs"][0].update(calculated=False),
            "unavailable": lambda c: c["legs"][0]["results"]["frequency"]["ots"].pop("1"),
            "units": lambda c: c["legs"][0]["results"]["units"].update(ots="contacts"),
            "derived": lambda c: c["legs"][0]["results"]["derived"].update(otsContacts=48210),
            "foreign surface": lambda c: c["legs"][0]["results"]["surfaces"].append({"id": 99, "ots": 1}),
            "id": lambda c: c.update(id="not-a-uuid"),
        }
        for name, change in cases.items():
            with self.subTest(name=name):
                document = campaign()
                change(document)
                with self.assertRaises(readback.LedgerError):
                    readback.convert(document, brief(), "campaign-get.json", [3, 7, 11])

    def test_lts_reach_that_planning_did_not_return_is_unavailable_not_zero(self):
        with self.assertRaisesRegex(readback.LedgerError, "unavailable"):
            readback.convert(campaign(), brief(1, "lts"), "campaign-get.json")

    def test_cli_accepts_mcp_envelope_and_rejects_secrets(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / "campaign.json").write_text(json.dumps({"structuredContent": {"ok": True, "operation": "meter_planning_campaign_get",
                                                                                    "status": 200, "data": campaign()}}))
            (base / "ledger.json").write_text(json.dumps(brief()))
            command = [sys.executable, str(SCRIPTS / "planning-result.py"), str(base / "campaign.json"), str(base / "ledger.json"),
                       "--source-reference", "campaign-get.json"]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["scenario"]["result"]["universe"], 1834000)
            leaked = brief()
            leaked["brief"]["editToken"] = "x"
            (base / "ledger.json").write_text(json.dumps(leaked))
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
