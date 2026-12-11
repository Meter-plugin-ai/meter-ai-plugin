#!/usr/bin/env python3
"""Generate exact reviewer cases from the submission source, never test evidence."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def render(submission):
    lines = [
        "# Reviewer test and demo runbook", "",
        "Generated from `chatgpt-app-submission.json`; update that source, then run `python3 scripts/build-reviewer-runbook.py`. These instructions are not evidence of passed tests.", "",
        "## Setup and pass criteria", "",
        "Use the exact submitted plugin version and public OAuth MCP endpoint with the dedicated reviewer account and its existing Uzbekistan access. Credentials belong only in the private portal field. Do not use the owner's existing login as proof of reviewer access. Do not store credentials, tokens or raw authorization exchanges in evidence or recordings.", "",
        "Replay every case below in fresh ChatGPT web and mobile sessions, as required by the review. Record client/version, plugin version, account alias, actual arguments, returned campaign ID and version, units spent, preserved warnings and pass/fail for each surface. Direct MCP probes, responsive desktop layouts and unit tests do not establish mobile-client replay. A status success is not a calculation success; access/service errors or missing results do not pass positive cases.", "",
        "Use the real returned IDs, not a hard-coded roster. These are analytics records of sellable inventory, not confirmed bookings. Client prefixes may vary; expected tool names identify the method rather than an exact call count. A status probe is optional once reachability has already been checked.", "",
        "Planning API units come from the team that owns the connection's API key and are shared by all users of the connection: check the remaining 5-hour and 7-day windows before the calculation case. City OTS and LTS arrive in thousands and are reported as contacts after one conversion; Reach 1+ people come from the saved result. Per-surface values have an undocumented scale and must not be summed into Reach. Calculations cover historical periods only; nothing is presented as a forecast or broadcast plan.", "",
        "The calculation case creates a real saved campaign; the connection operator's team can see it in the Meter.Planning app, other plugin users cannot. Delete it after the review only through the delete tool with its confirmation step, and never use the segment export tool during review.", "",
    ]
    for key, prefix, title in (("test_cases", "P", "Positive cases"), ("negative_test_cases", "N", "Negative cases")):
        lines += ["## " + title, ""]
        for n, case in enumerate(submission[key], 1):
            lines += [f"### {prefix}{n}: {case['description']}", "", "**Prompt**", "", "> " + case["user_prompt"], "", "**Expected result**", "", case["expected_output"], "", "**Expected tools:** " + (case.get("tools_triggered") or "No operational tool; an optional reachability probe is acceptable.") + ".", ""]
    lines += [
        "## Additional regression checks", "",
        "Verify an already signed-in account without the required existing access: tool discovery must not grant extra tools; status/denial must explain unavailable access without prices, subscription plans, transactional links, purchases or upgrades. Authorization must fail closed. Do not change account entitlements for this check. Test the denied branch with controlled local fixtures when a suitable reviewer account is not available, and label it as local evidence.", "",
        "Test sensitivity to dates and audience with the same surface IDs, OTS version and reach model. Retain submitted arguments and the saved campaign version as evidence. A change attempted without the current version or edit lock must fail without changing the campaign, and a lost response to a change is reconciled by reading the campaign, not by repeating the change.", "",
        "## Demo and reviewer notes", "",
        "Record the actual submitted version in ChatGPT Developer Mode using reviewer-authorized data. Run every positive and negative case with tool inputs/results visible, omit credential entry, and keep source warnings and calculation assumptions visible. Show only analytical functionality and existing-account sign-in, with no purchase/upgrade workflow. Use a reviewer-accessible video URL and verify playback without the owner's session. An older recording must be checked for behavior and version drift; it is not evidence of a corrected live replay.", "",
        "## Release gate", "",
        "Before resubmitting, verify the exact ZIP, source commit, dedicated reviewer OAuth/access, complete web/mobile replay, deployed neutral MCP instructions and denied responses, metadata/skill checks and MCP scan. Preserve all failed or unperformed checks in a separate readiness report. Package validation or an available submission button alone does not establish readiness. Submission and publication are separate actions.", "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = render(json.loads((ROOT / "chatgpt-app-submission.json").read_text()))
    target = ROOT / "docs/reviewer-test-runbook.md"
    if args.check:
        if target.read_text() != expected:
            raise SystemExit("Reviewer runbook differs from canonical submission cases")
        print("PASS: reviewer runbook matches the canonical submission cases")
    else:
        target.write_text(expected)
