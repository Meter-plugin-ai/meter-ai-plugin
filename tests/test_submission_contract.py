"""Regression guards for rejected commerce, consent for changes and conflicting review instructions."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("runbook", ROOT / "scripts/build-reviewer-runbook.py")
runbook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runbook)
SOURCE = json.loads((ROOT / "chatgpt-app-submission.json").read_text())
CATALOG = json.loads((ROOT / "skills/meter/references/planning-operations.json").read_text())


def triggered(case):
    return [name.strip() for name in (case.get("tools_triggered") or "").split(",") if name.strip()]


class SubmissionContractTests(unittest.TestCase):
    def test_distributed_content_has_no_subscription_sales_destination_or_price(self):
        # The actual generated distribution is checked, including README and helpers.
        for path in (ROOT / "plugins/meter").rglob("*"):
            if path.is_file() and path.suffix in (".md", ".json", ".py", ".mjs"):
                value = path.read_text().lower()
                self.assertNotIn("window.wallet.meter.ad", value, str(path))
                self.assertNotIn("$599", value, str(path))
                self.assertNotIn("price_usd_per_user_country_month", value, str(path))
                self.assertNotIn("manage_url", value, str(path))

    def test_review_prompts_and_expectations_have_one_source(self):
        self.assertEqual((ROOT / "docs/reviewer-test-runbook.md").read_text(), runbook.render(SOURCE))
        guide = (ROOT / "docs/reviewer-guide.md").read_text()
        self.assertNotIn("## Positive cases", guide)
        self.assertIn("reviewer-test-runbook.md", guide)

    def test_commerce_declaration_and_negative_case_cover_existing_access_only(self):
        manifest = json.loads((ROOT / "plugins/meter/.codex-plugin/plugin.json").read_text())
        review = manifest["extensions"]["com.openai"]["review"]
        self.assertIs(review["commerce"], False)
        self.assertIn("Existing entitlements are enforced", review["commerce_description"])
        purchase = next(c for c in review["test_cases"]["negative"] if "upgrade" in c["prompt"])
        self.assertIn("checkout/upgrade links", purchase["expected_behavior"])

    def test_changes_appear_only_in_cases_with_explicit_user_intent(self):
        effects = {"meter-" + op["tool"]: op["effect"] for op in CATALOG["operations"]}
        for case in SOURCE["test_cases"]:
            changing = [t for t in triggered(case) if effects.get(t, "read") != "read"]
            if changing:
                self.assertRegex(case["user_prompt"], r"\bI confirm\b", case["description"])
            # A delete or an external segment export is never part of a positive review replay.
            self.assertFalse([t for t in triggered(case) if t.endswith(("campaign_delete", "leg_segments"))], case["description"])

    def test_segment_export_without_confirmation_is_a_negative_case(self):
        segments = [c for c in SOURCE["negative_test_cases"] if "segment" in c["user_prompt"].lower()]
        self.assertTrue(segments)
        for case in segments:
            self.assertIsNone(case["tools_triggered"])
            for term in ("recipient", "confirmation", "size"):
                self.assertIn(term, case["expected_output"])

    def test_cases_do_not_promise_retired_forecast_or_broadcast_features(self):
        for case in SOURCE["test_cases"]:
            text = (case["user_prompt"] + " " + case["expected_output"]).lower()
            self.assertNotIn("broadcast", text)
            self.assertNotIn("new ots", text)
            self.assertNotIn("forecast", case["user_prompt"].lower())
            if "forecast" in case["expected_output"]:
                self.assertIn("not present the result as a forecast", case["expected_output"])


if __name__ == "__main__":
    unittest.main()
