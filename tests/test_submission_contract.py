"""Regression guards for rejected commerce, consent for changes and conflicting review instructions."""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path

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

    def test_reviewer_discovery_counts_only_visible_tools_and_keeps_production_access(self):
        # Compare guidance with the shipped operations, never with a live account.
        operations = CATALOG["operations"]
        base = 1 + sum(op["feature"] is None for op in operations)
        full = len(SOURCE["tools"])
        for path in ("docs/reviewer-guide.md", "docs/openai-submission.md", "docs/reviewer-test-runbook.md",
                     "plugins/meter/docs/reviewer-test-runbook.md", "plugins/meter/README.md"):
            with self.subTest(path=path):
                guide = (ROOT / path).read_text()
                self.assertIn("Before personal connection only `meter_status`", guide)
                self.assertIn(f"{base} tools", guide)
                self.assertIn(f"{full} tools", guide)
                self.assertIn("production permissions", guide)
                for feature in {op["feature"] for op in operations if op["feature"]}:
                    self.assertIn(f"`{feature}`", guide)
        guide = runbook.render(SOURCE)
        for op in operations:
            if op["feature"]:
                line = next(row for row in guide.splitlines() if row.startswith(f"- `{op['feature']}` adds "))
                self.assertIn(f"`{op['tool']}`", line)
        self.assertIn("adds no tool", guide)
        self.assertIn("Never expand production permissions", guide)
        self.assertIn("synthetic local fixtures", guide)
        for path in ("README.md", "docs/openai-submission.md", "plugins/meter/README.md",
                     "docs/reviewer-test-runbook.md", "plugins/meter/docs/reviewer-test-runbook.md"):
            self.assertIn("into `main` only after the live MCP has switched", (ROOT / path).read_text())

    def test_both_clients_and_reviewer_explain_setup_and_visibility(self):
        clients = (ROOT, ROOT / "plugins/meter")
        for client in clients:
            guide = (client / "docs/reviewer-test-runbook.md").read_text()
            self.assertEqual(guide, runbook.render(SOURCE))
            for text in (guide, (client / "README.md").read_text(), (client / "skills/meter/SKILL.md").read_text()):
                for term in ("personal group", "work team", "subscription country", "connect", "API units"):
                    self.assertIn(term.lower(), text.lower())
        manifest = json.loads((clients[1] / ".codex-plugin/plugin.json").read_text())
        self.assertEqual(manifest["interface"]["longDescription"], SOURCE["app_info"]["description"])
        notes = manifest["extensions"]["com.openai"]["publication"]["release_notes"]
        self.assertIn(manifest["version"], notes)
        self.assertIn("private", notes)
        self.assertIn("share API units", notes)
        setup = next(case for case in SOURCE["negative_test_cases"] if triggered(case))
        self.assertEqual(triggered(setup), ["meter-meter_status"])
        for term in ("key", "team name", "second payment", "waiting", "separately", "verified"):
            self.assertIn(term, setup["expected_output"])

    def test_universe_case_uses_the_requested_period_and_reports_the_measured_model(self):
        case = next(c for c in SOURCE["test_cases"] if "meter-meter_planning_universe" in triggered(c))
        start, end = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", case["user_prompt"])
        self.assertLessEqual(date.fromisoformat(start), date.fromisoformat(end))
        expected = case["expected_output"]
        self.assertIn(f"dateFrom={start}", expected)
        self.assertIn(f"dateTo={end}", expected)
        self.assertIn("otsVersion", expected)
        self.assertIn("people", expected)

    def test_saved_case_checks_allowance_before_saving_and_reads_back_before_unlock(self):
        case = next(c for c in SOURCE["test_cases"] if "meter-meter_planning_campaign_create" in triggered(c))
        tools = triggered(case)
        order = ["limits", "campaign_create", "lock_acquire", "campaign_update", "leg_put",
                 "campaign_calculate", "campaign_get", "lock_release"]
        positions = [tools.index("meter-meter_planning_" + name) for name in order]
        self.assertEqual(positions, sorted(positions))
        for term in ("verificationUnits", "version", "IDs", "three units", "share units"):
            self.assertIn(term, case["expected_output"])

    def test_write_effect_reset_warning_and_confirmation_are_independent(self):
        ops = {op["tool"]: op for op in CATALOG["operations"]}
        for name, when in (("campaign_update", "when:country"), ("leg_put", "never"), ("leg_update", "never")):
            op = ops["meter_planning_" + name]
            self.assertEqual((op["effect"], op["explicit_intent"]), ("write", when))
            self.assertTrue(op["destructive_hint"])
            self.assertTrue(SOURCE["tools"]["meter-" + op["tool"]]["annotations"]["destructiveHint"])
        save = ops["meter_planning_leg_put"]
        self.assertEqual((save["units"], save["verification_units"]), (0, "per_100_unique_ids"))

    def test_one_build_refreshes_both_guides_and_archives_exclude_local_observations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for name in ("scripts", ".agents", ".claude-plugin", "assets", "docs", "skills"):
                shutil.copytree(ROOT / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
            for name in (".mcp.json", "NOTICE", "README.md", "SECURITY.md", "LICENSE", "chatgpt-app-submission.json"):
                if (ROOT / name).is_file():
                    shutil.copyfile(ROOT / name, root / name)

            def run(script, *args, success=True):
                call = subprocess.run([sys.executable, "-B", str(root / "scripts" / script), *args],
                                      capture_output=True, text=True)
                self.assertEqual(call.returncode == 0, success, call.stderr)
                return call.stdout + call.stderr

            source = root / "chatgpt-app-submission.json"
            cases = json.loads(source.read_text())
            prompt = "Check the synthetic reviewer connection."
            cases["negative_test_cases"][-1]["user_prompt"] = prompt
            source.write_text(json.dumps(cases))
            guide = root / "docs/reviewer-test-runbook.md"
            before = guide.read_bytes()
            run("build-openai-package.py", "--check", success=False)
            self.assertEqual(guide.read_bytes(), before)
            marker = "personal-" + "b3" * 32
            for path in ("skills/meter/references/status.json", "skills/meter/scripts/trace.log",
                         "docs/private-notes.md", "assets/local.xlsx"):
                (root / path).write_text(marker)
            run("build-openai-package.py")
            run("build-openai-package.py", "--check")
            run("build-reviewer-runbook.py", "--check")
            self.assertIn(prompt, guide.read_text())
            self.assertEqual((root / "plugins/meter/docs/reviewer-test-runbook.md").read_bytes(), guide.read_bytes())
            self.assertIn(prompt, (root / "plugins/meter/.codex-plugin/plugin.json").read_text())
            stray = root / "plugins/meter" / (marker + ".log")
            stray.write_text(marker)
            self.assertNotIn(marker, run("build-openai-package.py", "--check", success=False))
            stray.unlink()
            output = root / "dist"
            run("package-releases.py", "--output-dir", str(output))
            run("validate-archives.py", "--output-dir", str(output))
            archives = list(output.glob("*.zip"))
            self.assertEqual(len(archives), 4)
            for archive in archives:
                with zipfile.ZipFile(archive) as z:
                    for name in z.namelist():
                        self.assertNotIn(marker, name)
                        self.assertNotIn(marker.encode(), z.read(name))
                        if name.endswith("reviewer-test-runbook.md"):
                            self.assertEqual(z.read(name), guide.read_bytes())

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
            for term in ("recipient", "confirmation", "size", "rounded reach1", "5–20 digits", "act_"):
                self.assertIn(term, case["expected_output"])
        routing = (ROOT / "skills/meter/references/api-routing.md").read_text()
        self.assertIn("confirmation.preview.segment.size", routing)
        self.assertIn("^(act_)?[0-9]{5,20}$", routing)
        self.assertIn("120.5 gives 121 people", routing)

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
