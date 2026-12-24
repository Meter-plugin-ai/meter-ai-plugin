#!/usr/bin/env python3
"""Build the OpenAI package from the reviewed public client files only."""
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
target = root / "plugins/meter"
args = argparse.ArgumentParser()
args.add_argument("--check", action="store_true", help="Fail when committed generated files differ")
check = args.parse_args().check
# Keep the copy shipped to both clients in sync with the same review cases.
runbook = subprocess.run([sys.executable, str(root / "scripts/build-reviewer-runbook.py"),
                          *(["--check"] if check else [])])
if runbook.returncode:
    raise SystemExit(runbook.returncode)
source_manifest = json.loads((root / ".claude-plugin/plugin.json").read_text())
submission = json.loads((root / "chatgpt-app-submission.json").read_text())
version_file = root / "skills/meter/references/package-version.json"
version_bytes = (json.dumps({"schema_version": 1, "package": "meter@meter-public", "version": source_manifest["version"]}, indent=2) + "\n").encode()
if check:
    if not version_file.is_file() or version_file.read_bytes() != version_bytes:
        raise SystemExit("Skill package-version.json differs from the source manifest")
else:
    version_file.write_bytes(version_bytes)
manifest = {k: source_manifest[k] for k in ("name", "version", "description", "author", "homepage", "repository", "keywords")}
catalog = json.loads((root / "skills/meter/references/planning-operations.json").read_text())
tools = [catalog["status_tool"], catalog["connection_tool"], *catalog["operations"]]
capabilities = ["Read"] + (["Write"] if any(op["effect"] != "read" for op in tools) else [])
manifest.update({
    "skills": "./skills/",
    "mcpServers": "./.mcp.json",
    "interface": {
        "displayName": submission["app_info"]["display_name"],
        "shortDescription": submission["app_info"]["subtitle"],
        "longDescription": submission["app_info"]["description"],
        "developerName": "METER",
        "category": "Data & Analytics",
        "capabilities": capabilities,
        "websiteURL": source_manifest["homepage"],
        "supportURL": "https://meter.ad",
        "privacyPolicyURL": "https://meter.ad/privacy-policy",
        "termsOfServiceURL": "https://meter.ad/terms-of-service?lang=en",
        "defaultPrompt": [
            "Check my Planning access and API units, then find sellable OOH/DOOH surfaces in my city.",
            "Calculate OTS and Reach for a historical period in a new campaign.",
            "Prepare an address program from my saved METER campaign."
        ],
        "brandColor": "#390050",
        "composerIcon": "./assets/meter-logo-square.png",
        "logo": "./assets/meter-logo-square.png"
    }
})
# Review scenarios are public instructions, not evidence of a passed replay.
# Credentials and the demo recording URL remain in the secure publisher portal.
def review_case(case):
    result = {"description": case["description"], "prompt": case["user_prompt"],
              "expected_behavior": case["expected_output"]}
    if case.get("tools_triggered"):
        result["tools_triggered"] = case["tools_triggered"]
    return result

manifest["extensions"] = {"com.openai": {"review": {"test_cases": {
    "positive": [review_case(case) for case in submission["test_cases"]],
    "negative": [review_case(case) for case in submission["negative_test_cases"]],
}}}}
manifest["extensions"]["com.openai"]["review"].update({
    "commerce": False,
    "commerce_description": "Analytical research for existing METER accounts. Each user, including agency members, needs an active paid Wallet subscription for the plugin. Existing entitlements are enforced. The plugin cannot serve ads, book placements, sell subscriptions or API units, promote upgrades, take payments or start checkout.",
})
manifest["extensions"]["com.openai"]["publication"] = {
    "release_notes": f"{source_manifest['version']} lets you connect, disconnect or rotate your Planning access directly in chat after a preview and confirmation. Every user, including agency members, needs an active paid Wallet subscription for the plugin. Personal group campaigns and API units are private. Work team members can see saved campaigns in Planning and share API units. Only paid countries also available to the team can be used. The plugin checks campaign permissions separately. Universe requires both dates for every model. Use up to 90 calendar days inclusive starting within 13 months. METER reports aggregate metrics only and cannot create or export targetable audiences. The previous v4 tools, forecasts and broadcast calculations are retired."
}
# Only include publisher-approved optional fields when supplied in the source.
if "license" in source_manifest:
    manifest["license"] = source_manifest["license"]
expected = {
    ".codex-plugin/plugin.json": (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode(),
    ".mcp.json": (root / ".mcp.json").read_bytes(),
}
# Never sweep local observations, logs, saved campaigns or exports into a release.
public_files = {
    "assets": ("meter-logo-square.png", "meter-logo-white.svg", "meter-logo.svg"),
    "skills/meter": ("SKILL.md",),
    "skills/meter/references": (
        "api-routing.md", "campaign-planning.md", "diagnostics.md", "excel-export.md", "export-builder.md",
        "inventory-budget.md", "inventory-requests.md", "methodology.md", "metrics.md", "package-version.json",
        "performance.md", "planning-operations.json"),
    "skills/meter/scripts": (
        "address-program.mjs", "calculation-routing.py", "campaign-ledger.py", "diagnose.py",
        "inventory-budget.py", "planning-result.py", "prepare-export.py", "verify-export.py"),
    "docs": ("data-handling.md", "verification.md", "openai-verification.md", "reviewer-test-runbook.md"),
    "": ("NOTICE", "SECURITY.md"),
}
for directory, names in public_files.items():
    for name in names:
        path = root / directory / name
        if path.resolve() != path:
            raise ValueError("Symlinks are not accepted in the distribution source")
        expected[str(path.relative_to(root))] = path.read_bytes()
expected["README.md"] = (root / "docs/openai-package.md").read_text().replace("(../", "(").encode()
if (root / "LICENSE").exists():
    expected["LICENSE"] = (root / "LICENSE").read_bytes()
if check:
    actual = set()
    for path in target.rglob("*"):
        if path.is_symlink():
            raise SystemExit("Unexpected symlink in generated package")
        if path.is_file():
            actual.add(str(path.relative_to(target)))
    if actual - expected.keys():
        raise SystemExit("Unexpected files in generated package")
    changed = sorted(k for k, content in expected.items() if k not in actual or (target / k).read_bytes() != content)
    if changed:
        raise SystemExit("Generated OpenAI package differs: " + ", ".join(changed))
    print("PASS: generated OpenAI package matches the reviewed source")
else:
    if target.exists():
        shutil.rmtree(target)
    for name, content in expected.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    print(f"Built OpenAI package: {len(expected)} files")
