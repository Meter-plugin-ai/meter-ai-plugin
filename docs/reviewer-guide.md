# Reviewer guide

## Package

Name: METER. Publisher: METER / GEOMOTIVE. Purpose: OOH/DOOH inventory discovery, audience planning and saved METER Planning campaigns. Website: https://meter.ad. Source: https://github.com/Meter-plugin-ai/meter-ai-plugin. MCP: https://mcp.meter.ad/meter/mcp (Streamable HTTP, OAuth).

Install using the README and sign in through the client. Use privately arranged, dedicated reviewer access to Uzbekistan with enough units in both the 5-hour and 7-day windows. Every user, including an agency member or reviewer, needs an active paid Wallet subscription for the plugin. Only paid countries are usable, limited further to the team's countries for work access. After payment and activation, Planning sets up the recipient's personal group with the subscription country or leaves an existing work team unchanged. Ask to connect in chat. Review the preview, then approve or decline the action. A status check alone never authorizes a change. Never request a key, a team name or another payment.

## Canonical OpenAI cases

In ChatGPT, check tool discovery before and after connecting Planning. Without a paid subscription only `meter_status` is available. When enabled for a paid account, `meter_planning_connection` lets the user manage their own connection in chat. Refresh the tool list after connecting. With connection management enabled, expect up to 16 tools in read mode. With an effective country, campaign writes and all tool permissions, expect 25 tools without optional features and 28 tools with `conversion` and `generate`. Conversion exposes two tools. Generate exposes one. The default paid `long_period` feature adds no tool. Restricted accounts can see fewer. Keep production permissions unchanged. Reproduce missing combinations locally with synthetic accounts and distinguish these results from reviewer evidence.

Use the [reviewer runbook](reviewer-test-runbook.md) for the exact prompts, tools and expected results generated from `chatgpt-app-submission.json`. Test both visibility explanations before the first save. In a personal group, only the recipient sees campaigns and spends API units. In a work team, members see campaigns in Planning and share units. The plugin additionally checks ownership and explicit permission. A preconnection country or a successful status response alone cannot establish readiness. Check the current profile, effective country and available tools.

The authorized calculation case saves one campaign. Check the saved version and actual API charges. Use synthetic fixtures for refusals and uncertain writes. Keep private identifiers, raw errors and tool tokens out of recordings. Supplemental spreadsheet checks are separate.

Universe requires both `dateFrom` and `dateTo` for OTS 1, OTS 2 and the city default. Use at most 90 calendar days inclusive, starting within the last 13 months (UTC). Paid access includes `long_period` by default. Campaign calculations end at least two UTC days before today. Check both date limits with synthetic examples. Only METER administrators manage teams. Test that a removed member loses access immediately, even with a previously ready status.

The plugin uses existing-account access only. It does not sell subscriptions, promote upgrades or provide transactional links, checkout, top-ups or payments. An unavailable entitlement is an access limitation, not an invitation to purchase.

## Review boundaries

No ad buying/booking, personal tracking, permit-owner matching or direct database access is shipped. Version 2.0.0 declares Write capability because campaign tools save state. Destructive changes need an edit lock and explicit intent. No audience delivery or team controls are available. See verification.md for which release checks were actually completed.

## Claude directory submission fields

For current submissions, use the [developer portal](https://claude.ai/directory/manage) and the [current submission guide](https://claude.com/docs/plugins/submit). The client is licensed under [AGPL-3.0-only](../LICENSE); the manifest declares the license and privacy-policy URL. An earlier Console submission with a Withdraw button must be withdrawn when migrating to the new portal, after the replacement is prepared. Keep the plugin name and repository path stable. Automated policy holds require reviewer assessment and are distinct from blocking validation errors.

The following table records the earlier Console form; its optional-license field and review status are historical.

Submitted on 8 September 2026 through the [official submission form](https://platform.claude.com/plugins/submit), after the publisher accepted Anthropic's Software Directory Terms. The [submission list](https://platform.claude.com/plugins/submissions) shows **METER — Submitted and pending review**. This is an application for review, not directory approval or publication.

| Field or reference | Value |
| --- | --- |
| Plugin link | https://github.com/Meter-plugin-ai/meter-ai-plugin |
| Path within repository | Leave empty: the Claude plugin is at the repository root |
| Homepage | https://meter.ad |
| Name | METER |
| Submitted platform | Claude Code only; Claude Cowork has not been tested or selected |
| Privacy policy | https://meter.ad/privacy-policy |
| Service terms | https://meter.ad/terms-of-service?lang=en — GEOMOTIVE LTD, verified published on 8 September 2026 |
| Contact email | hello@meter.ad, as published on the official website |
| License | Leave the optional field empty; this package has no assigned open-source license |

Submitted description: Plan outdoor advertising with METER: discover OOH/DOOH inventory, calculate projected audience Universe, OTS and Reach, inspect audience profiles, and prepare address programs from validated results. Connects through OAuth and requires a METER account with access to the requested tools and countries. New OTS coverage varies; unavailable results are disclosed, and legacy calculations are used only when the task permits. Spreadsheet export depends on the file-authoring tools available in the client.

Five example use cases covering inventory, Universe, legacy OTS/Reach, New OTS coverage handling and spreadsheet output were included. The form displayed **Plugin submitted for review** and confirmed receipt. Reviewer correspondence is directed to hello@meter.ad.

The initial form has no field for reviewer credentials. A dedicated testing account with sample data still needs to be arranged privately for functional review, and service-specific privacy coverage needs confirmation. These remain review dependencies under sections 3.A and 3.D of the [Anthropic Software Directory Policy](https://support.claude.com/en/articles/13145358-anthropic-software-directory-policy); sending the initial application does not establish that they are complete. The Terms of Service URL in the table is a verified public reference, not a separate field in the current Claude form.

## Dedicated-account verification

Use the [reviewer test and demo runbook](reviewer-test-runbook.md) for the exact prepared OpenAI cases and the recording sequence. These instructions do not establish that a reviewer account has been provisioned or that its tests have passed.
