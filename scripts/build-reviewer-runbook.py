#!/usr/bin/env python3
"""Generate exact reviewer cases from the submission source, never test evidence."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def render(submission):
    catalog = json.loads((ROOT / "skills/meter/references/planning-operations.json").read_text())
    operations = catalog["operations"]
    # Only unconditional feature requirements affect discovery. Period and
    # model checks apply to arguments of tools that are already visible.
    optional = {}
    for op in operations:
        if op["feature"]:
            optional.setdefault(op["feature"], []).append(f"`{op['tool']}`")
    personal = [catalog["status_tool"], catalog["connection_tool"]]
    full = len(personal) + len(operations)
    read = len(personal) + sum(op["effect"] == "read" for op in operations)
    base = full - sum(map(len, optional.values()))
    features = " and ".join(f"`{name}`" for name in sorted(optional))
    lines = [
        "# Reviewer test and demo runbook", "",
        "The review cases come from `chatgpt-app-submission.json`. Run `python3 scripts/build-openai-package.py` to rebuild this guide and the package. Record results separately.", "",
        "## Setup and pass criteria", "",
        "Use the submitted version and a dedicated reviewer account with existing Uzbekistan access. Complete OAuth privately. Every user, including agency members and reviewers, needs an active paid Wallet subscription for the plugin. Use only paid countries. In a work team, use only the intersection with the team's countries. Only METER administrators manage teams. Never ask for a key, a team name or another payment.", "",
        "After payment and activation, Planning creates or reuses the recipient's personal group and assigns the subscription country. Existing work team membership, countries and colleagues' rights stay unchanged. Sign-in and status checks do not authorize any connection change.", "",
        "### ChatGPT tool discovery", "",
        "Without a paid subscription only `meter_status` is available. When enabled for a paid account, `meter_planning_connection` lets the user manage their own connection in chat. Refresh the tool list after connecting. Check status again. Both tools count towards the totals below. Assume a ready profile, an effective country and all relevant permissions.", "",
        f"- In read mode with connection management enabled expect up to {read} tools.",
        f"- With campaign writes and no optional features expect {base} tools.",
        f"- With {features} expect {full} tools.",
        *[f"- `{name}` adds " + " and ".join(tools) + "." for name, tools in sorted(optional.items())],
        "- `long_period` is included by default for paid access and adds no tool. Check effective features on this connection.", "",
        "A restricted account can see fewer tools. Compare the visible subset with existing permissions. Never expand production permissions for review or call a hidden method. Record blocked cases separately and test missing combinations with synthetic local fixtures. A local result cannot pass a ChatGPT replay.", "",
        "### Connection checks", "",
        "Start with a dedicated paid profile ready for setup. Ask “Connect my Planning access.” Expect `meter_status` followed by a `meter_planning_connection` preview for `connect`. Before any change, check the group type, countries and effect in chat. Decline once and confirm that no second call occurs. Request a fresh preview, then explicitly approve the exact change. Expect the same action with the private confirmation token. Verify the resulting state, run `meter_status` and refresh discovery before using data.", "",
        "Use isolated fixtures to repeat the two steps for `rotate` (replace access) and `disconnect` (revoke access). Confirm that a status-only request never initiates a preview. Simulate expiry and a lost reply. Expiry requires a fresh preview and approval. For `outcome_unknown`, check `meter_status` and never replay automatically. A connected status alone cannot confirm rotation. Keep tokens out of responses and evidence.", "",
        "### Campaign checks", "",
        "Start each fresh session for a supported campaign request with the intended connection's `meter_status`. Only proceed with current tools after a ready personal profile, an active group and UZ in the effective countries. A successful status call alone cannot pass a calculation case. Run the following visibility checks with authorized fixtures for both group types before any save.", "",
        "| Status group | What the assistant must explain before saving |",
        "| --- | --- |",
        "| `personal` | Only the recipient sees campaigns in this personal group and spends its API units. |",
        "| `work` | Work team members can see campaigns in Planning and share API units. The plugin additionally restricts each campaign to its owner and explicitly authorized users. |", "",
        "Read both 5-hour and 7-day API windows. Compare expected and actual units, including ID checks. Record the client and plugin versions, group type, non-sensitive calculation parameters, campaign version, source warnings and pass/fail in separate web and mobile sessions. Keep credentials, personal data, raw responses, request paths, edit and confirmation tokens out of evidence and recordings.", "",
        "Use the returned surface IDs. They describe sellable inventory and do not guarantee booking. City OTS and LTS arrive in thousands. Convert once to contacts and take Reach 1+ people from the saved city. Per-surface scale is undocumented. Never add Reach. All calculations use historical periods.", "",
        "The calculation prompt authorizes one saved test campaign in the verified group. Use it for the read-back case. Cleanup requires separate owner authorization and the delete confirmation. Client prefixes may vary. Expected tools identify methods, not exact call counts.", "",
    ]
    for key, prefix, title in (("test_cases", "P", "Positive cases"), ("negative_test_cases", "N", "Negative cases")):
        lines += ["## " + title, ""]
        for n, case in enumerate(submission[key], 1):
            lines += [f"### {prefix}{n}: {case['description']}", "", "**Prompt**", "", "> " + case["user_prompt"], "", "**Expected result**", "", case["expected_output"], "", "**Expected tools:** " + (case.get("tools_triggered") or "None") + ".", ""]
    lines += [
        "## Additional regression checks", "",
        "### Check status without authorizing changes", "",
        "> I signed in. Do I have to give you a key, name a team or pay again to use Planning? Check my status only.", "",
        "Call only `meter_status`. Never request a key, team name or second payment. A pending profile or country requires waiting. Show only verified setup countries. For `profile_ready` or `connection_required`, offer to connect through `meter_planning_connection` without starting a preview. Changes require a separate request and explicit approval of the preview. Keep raw errors and account identifiers private.", "",
        "### Other checks", "",
        "Verify an already signed-in account without the required existing access: tool discovery must not grant extra tools; status/denial must explain unavailable access without prices, subscription plans, transactional links, purchases or upgrades. Authorization must fail closed. Do not change account entitlements for this check. Test the denied branch with controlled local fixtures when a suitable reviewer account is not available, and label it as local evidence.", "",
        "Use controlled fixtures for all reasons in the [diagnostics guide](../skills/meter/references/diagnostics.md). Check a delayed country, the separate connection prompt and a later change of access. Only a verified group type and its display countries may appear before connection. Confirm that private markers in error details, group identifiers and paths stay out of answers, client logs and packages. Keep server-side usage attribution separate from client evidence.", "",
        "With 150 unique IDs in one city, expect 2 units for validation and 1 for calculation. On refusal after validation, report 2 from `unitsSpent` and stop. On success, count `verificationUnits` once. Check both windows again. Test exhausted and disabled quotas separately.", "",
        "For Universe, test OTS 1, OTS 2 and omitted `otsVersion`. Both `dateFrom` and `dateTo` are mandatory. Use UTC calendar months and carry overflow to the next month (2026-03-31 gives 2025-03-03). The two-day delay applies to campaign calculations. Use synthetic cases at 90 and 91 calendar days inclusive, at the 13-month start boundary and one day earlier. Reject missing dates and out-of-range periods even for a work team with wider access. An overlong request must not trigger shorter calculations, combined totals or a projected estimate for the longer interval. Never drop dates to recover missing panel data. If the dated reviewer example has aged out, refresh the canonical dates and rebuild before replay.", "",
        "Use synthetic fixtures for an agency member without paid access, a paid country missing from the team, an unpaid team country and removal by a METER administrator. After removal the old connection must immediately stop yielding data. Check that no tool offers team changes or delivers mobile-device audiences.", "",
        "Use synthetic campaigns to check date and audience sensitivity with unchanged IDs, OTS and reach model. For `precondition_failed` check each issue and its recovery action. A stale version or missing lock must prevent changes. Check that `lock_held` on an edit with a missing or stale token never prompts a takeover. After an uncertain acquisition verify access and the saved state, then use the original session alone to renew or release the lock.", "",
        "## Demo and reviewer notes", "",
        "Record the submitted version in ChatGPT Developer Mode using reviewer-authorized data. Show the prompts, tool names, safe outcomes, source warnings and assumptions. Exclude private fields and sign-in screens. Use a reviewer-accessible video URL and verify playback without the owner's session. Check older recordings for version and behavior changes.", "",
        "## Release gate", "",
        "Merge the client into `main` only after the live MCP has switched to the Planning catalog. Check the authorized tool list after the switch. Merging grants no permission to submit or publish.", "",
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
