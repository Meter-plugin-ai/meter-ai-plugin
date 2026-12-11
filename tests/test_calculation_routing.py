"""City-catalog methodology routing without live calls or v4 method mapping."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/meter/scripts/calculation-routing.py"
spec = importlib.util.spec_from_file_location("calculation_routing", SCRIPT)
routing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(routing)

# Shape of the documented GET /countries/{country}/cities example.
DOHA = {"id": "doha", "country": "QA", "name": "Doha", "lat": 25.28, "lng": 51.52, "population": 1200000, "capital": True,
        "ots": {"default": 2, "versions": [1, 2]},
        "reach": {"default": {"model": "legacy", "version": ""},
                  "options": [{"model": "legacy", "version": ""}, {"model": "legacy", "version": "legacy-v4"}]}}
ONLY_TWO = {"id": "lusail", "country": "QA", "name": "Lusail", "ots": {"default": 2, "versions": [2]}}


class RoutingTests(unittest.TestCase):
    def test_city_default_needs_no_patch_or_feature(self):
        result = routing.recommend([DOHA, ONLY_TWO], "doha")
        self.assertEqual(result["selected_ots_version"], 2)
        self.assertEqual(result["selection"], "city_default")
        self.assertFalse(result["leg_patch_needed"])
        self.assertEqual(result["required_features"], [])
        self.assertTrue(result["usable"])

    def test_explicit_non_default_settings_need_patch_and_named_features(self):
        result = routing.recommend([DOHA], "doha", 1, {"model": "legacy", "version": "legacy-v4"}, features=["ots_switch"])
        self.assertTrue(result["leg_patch_needed"])
        self.assertEqual(result["required_features"], ["ots_switch", "ots_model_switch"])
        self.assertEqual(result["missing_features"], ["ots_model_switch"])
        self.assertFalse(result["usable"])
        unknown = routing.recommend([DOHA], "doha", 1, features=None)
        self.assertIsNone(unknown["missing_features"])
        self.assertFalse(unknown["features_checked"])

    def test_unavailable_settings_are_reported_never_substituted(self):
        result = routing.recommend([ONLY_TWO], "lusail", 1)
        self.assertEqual(result["selected_ots_version"], 1)
        self.assertIn("ots_version_unavailable", result["blocked_reasons"])
        result = routing.recommend([DOHA], "doha", 2, {"model": "legacy", "version": ""})
        self.assertIn("reach_model_requires_ots_1", result["blocked_reasons"])
        result = routing.recommend([DOHA], "doha", 1, {"model": "nbd-dirichlet", "version": ""})
        self.assertIn("reach_model_unavailable", result["blocked_reasons"])
        result = routing.recommend([DOHA], "doha", 1, audience_filters=["haveKids"])
        self.assertIn("ots_filter_unsupported", result["blocked_reasons"])

    def test_city_must_be_an_exact_catalog_id(self):
        for city in ("Doha", " doha", "дoha", "qatar"):
            with self.subTest(city=city), self.assertRaises(routing.RoutingError):
                routing.recommend([DOHA], city)
        with self.assertRaises(routing.RoutingError):
            routing.recommend([DOHA, DOHA], "doha")

    def test_cli_accepts_mcp_wrapper_is_read_only_and_does_not_echo_bad_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cities.json"
            path.write_text(json.dumps({"structuredContent": {"ok": True, "data": {"cities": [DOHA]}}}))
            before = path.read_bytes()
            result = subprocess.run([sys.executable, str(SCRIPT), str(path), "doha", "--ots-version", "1",
                                     "--reach-model", "legacy:legacy-v4", "--feature", "ots_switch", "--feature", "ots_model_switch"],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = json.loads(result.stdout)
            self.assertTrue(output["usable"])
            self.assertEqual(output["selected_reach_model"], {"model": "legacy", "version": "legacy-v4"})
            self.assertEqual(path.read_bytes(), before)
            result = subprocess.run([sys.executable, str(SCRIPT), str(path), "SECRET-city"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("SECRET", result.stderr + result.stdout)

    def test_generated_codex_resources_match_source(self):
        for relative in ("scripts/calculation-routing.py", "references/planning-operations.json", "references/package-version.json"):
            source = ROOT / "skills/meter" / relative
            packaged = ROOT / "plugins/meter/skills/meter" / relative
            self.assertEqual(packaged.read_bytes(), source.read_bytes(), relative)


if __name__ == "__main__":
    unittest.main()
