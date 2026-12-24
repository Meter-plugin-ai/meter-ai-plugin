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
        personal = [CATALOG["status_tool"], CATALOG["connection_tool"]]
        base = len(personal) + sum(op["feature"] is None for op in operations)
        read = len(personal) + sum(op["effect"] == "read" for op in operations)
        full = len(SOURCE["tools"])
        for path in ("docs/reviewer-guide.md", "docs/openai-submission.md", "docs/reviewer-test-runbook.md",
                     "plugins/meter/docs/reviewer-test-runbook.md", "plugins/meter/README.md"):
            with self.subTest(path=path):
                guide = (ROOT / path).read_text()
                self.assertIn("Without a paid subscription only `meter_status`", guide)
                self.assertIn(CATALOG["connection_tool"]["tool"], guide)
                self.assertIn(f"{read} tools", guide)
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
                for term in ("personal group", "work team", "paid countries", "connect", "API units",
                             "paid Wallet subscription", "agency", "Only METER administrators manage teams"):
                    self.assertIn(term.lower(), text.lower())
        manifest = json.loads((clients[1] / ".codex-plugin/plugin.json").read_text())
        self.assertEqual(manifest["interface"]["longDescription"], SOURCE["app_info"]["description"])
        notes = manifest["extensions"]["com.openai"]["publication"]["release_notes"]
        self.assertIn(manifest["version"], notes)
        self.assertIn("private", notes)
        self.assertIn("share API units", notes)
        setup = guide.split("### Check status without authorizing changes", 1)[1].split("###", 1)[0]
        self.assertIn("Call only `meter_status`", setup)
        for term in ("key", "team name", "second payment", "waiting", "meter_planning_connection", "explicit approval", "verified"):
            self.assertIn(term, setup)

    def test_unsupported_review_requests_stop_before_discovery(self):
        cases = SOURCE["negative_test_cases"]
        for case in cases:
            self.assertFalse(triggered(case), case["description"])
        overlong = next(c for c in cases if "split" in c["user_prompt"])
        start, end = map(date.fromisoformat, re.findall(r"\d{4}-\d{2}-\d{2}", overlong["user_prompt"]))
        self.assertEqual((end - start).days + 1, 91)
        self.assertIn("90-day maximum", overlong["expected_output"])
        self.assertIn("no API units", overlong["expected_output"])
        audience = next(c for c in cases if "targetable audience" in c["user_prompt"])
        self.assertIn("Refuses to create or export", audience["expected_output"])

    def test_fresh_positive_cases_start_by_checking_access(self):
        for case in SOURCE["test_cases"]:
            with self.subTest(case=case["description"]):
                self.assertEqual(triggered(case)[0], "meter-" + CATALOG["status_tool"]["tool"])

    def test_connection_change_requires_explicit_preview_consent_in_both_clients(self):
        tool = CATALOG["connection_tool"]
        hints = SOURCE["tools"]["meter-" + tool["tool"]]["annotations"]
        self.assertFalse(hints["readOnlyHint"])
        self.assertTrue(hints["destructiveHint"])
        self.assertEqual(tool["explicit_intent"], "always")
        for client in (ROOT, ROOT / "plugins/meter"):
            skill = client / "skills/meter"
            guide = (client / "docs/reviewer-test-runbook.md").read_text()
            routing = (skill / "references/api-routing.md").read_text()
            for text in (guide, routing, (skill / "SKILL.md").read_text()):
                self.assertIn(tool["tool"], text)
                for action in tool["actions"]:
                    self.assertIn(f"`{action}`", text)
                self.assertIn("outcome_unknown", text)
                self.assertIn("meter_status", text)
                self.assertNotIn("planning.meter.ad/plugin", text)
            self.assertIn("confirmation_required", routing)
            self.assertIn("confirmationToken", routing)
            self.assertIn("explicit approval", routing)

    def test_universe_case_uses_the_requested_period_and_reports_the_measured_model(self):
        case = next(c for c in SOURCE["test_cases"] if "meter-meter_planning_universe" in triggered(c))
        start, end = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", case["user_prompt"])
        days = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
        self.assertTrue(1 <= days <= 90)
        expected = case["expected_output"]
        self.assertIn(f"dateFrom={start}", expected)
        self.assertIn(f"dateTo={end}", expected)
        for term in ("otsVersion", "people", "mandatory", "default", "OTS 1", "13 months", "90 calendar days"):
            self.assertIn(term, expected)
        for client in (ROOT, ROOT / "plugins/meter"):
            guide = (client / "docs/reviewer-test-runbook.md").read_text()
            self.assertIn(case["user_prompt"], guide)
            self.assertIn(expected, guide)
            self.assertIn("OTS 1, OTS 2 and omitted `otsVersion`", guide)
        manifest = json.loads((ROOT / "plugins/meter/.codex-plugin/plugin.json").read_text())
        cases = manifest["extensions"]["com.openai"]["review"]["test_cases"]["positive"]
        packaged = next(c for c in cases if c["prompt"] == case["user_prompt"])
        self.assertEqual(packaged["expected_behavior"], expected)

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
            opts = ("--output-dir", str(output), "--chatgpt-name", "example-upgrade")
            run("package-releases.py", *opts)
            run("validate-archives.py", *opts)
            archives = list(output.glob("*.zip"))
            self.assertEqual(len(archives), 4)
            for archive in archives:
                with zipfile.ZipFile(archive) as z:
                    if "chatgpt" in archive.name:
                        self.assertIn("plugin.json", z.namelist())
                        public = json.loads(z.read("plugin.json"))
                        legacy = json.loads(z.read(".codex-plugin/plugin.json"))
                        self.assertEqual(public["name"], "example-upgrade")
                        self.assertEqual(public["name"], legacy["name"])
                        ext = public["extensions"]["com.openai"]
                        self.assertEqual(ext["interface"], legacy["interface"])
                        self.assertEqual(ext["review"]["test_cases"]["negative"][-1]["prompt"], prompt)
                        self.assertEqual(ext["publication"], legacy["extensions"]["com.openai"]["publication"])
                        self.assertNotIn(".app.json", z.namelist())
                        for m in (public, legacy):
                            self.assertNotIn("apps", m)
                            self.assertNotIn("apps", m["extensions"]["com.openai"])
                        remote = json.loads(z.read("mcp.json"))["mcpServers"]
                        source = json.loads(z.read(".mcp.json"))["mcpServers"]
                        self.assertEqual({k: s["url"] for k, s in remote.items()}, {k: s["url"] for k, s in source.items()})
                    else:
                        self.assertNotIn("plugin.json", z.namelist())
                        self.assertNotIn("mcp.json", z.namelist())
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
            self.assertFalse([t for t in triggered(case) if t.endswith("_delete")], case["description"])

    def test_period_checks_follow_the_operation_without_hiding_it_from_discovery(self):
        routing = (ROOT / "skills/meter/references/api-routing.md").read_text()
        rows = {line.split("`")[1]: line.split("|") for line in routing.splitlines()
                if line.startswith("| `meter_planning_")}
        date_operations = {"universe", "campaign_update", "campaign_duplicate", "campaign_calculate",
                           "leg_calculate", "leg_generate", "leg_boost", "leg_conversion"}
        for op in CATALOG["operations"]:
            with self.subTest(tool=op["tool"]):
                name = op["tool"].removeprefix("meter_planning_")
                self.assertNotEqual(op["feature"], "long_period")
                self.assertEqual("long_period" in op["conditional_features"], name in date_operations)
                self.assertEqual("long_period" in rows[op["tool"]][6], name in date_operations)
                if name == "universe":
                    for field in ("dateFrom", "dateTo"):
                        self.assertIn(field, rows[op["tool"]][5])
                        self.assertIn(field, op["description"])

    def test_work_team_cannot_enable_audience_delivery_longer_history_or_client_administration(self):
        self.assertFalse(any(tool["annotations"]["openWorldHint"] for tool in SOURCE["tools"].values()))
        negative = next(c for c in SOURCE["negative_test_cases"] if "agency" in c["user_prompt"])
        self.assertIsNone(negative["tools_triggered"])
        for term in ("paid Wallet subscription", "paid countries", "Only METER administrators", "cannot change membership"):
            self.assertIn(term, negative["expected_output"])
        for op in CATALOG["operations"]:
            self.assertNotEqual(op["effect"], "external")
            self.assertNotIn("/team/", op["path"])
        for root in (ROOT / "skills/meter", ROOT / "plugins/meter"):
            for path in root.rglob("*"):
                if path.is_file() and path.suffix in (".md", ".json", ".py", ".mjs"):
                    self.assertNotRegex(path.read_text().lower(),
                                        r"segment|full_history|year_period|/plugin/team/|managed-team|x-planning-actor",
                                        str(path))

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
