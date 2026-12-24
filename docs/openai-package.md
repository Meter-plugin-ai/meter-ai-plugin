# METER for ChatGPT and Codex

Find sellable OOH/DOOH inventory, calculate audience Universe and city OTS, LTS and Reach for historical periods, and prepare address programs from validated campaigns.

Use an existing METER account. Installation and OAuth sign-in grant no additional data access. The plugin provides analytical planning only. It cannot buy or book placements, serve ads, sell subscriptions or units, offer upgrades or take payments.

## Connect Planning

Every user, including each agency member, needs an active paid Wallet subscription for the plugin. After payment and activation, Planning creates or reuses your personal group with the subscription country. Renewing keeps your group and saved campaigns. Personal access covers your paid countries. If you already belong to a work team, you stay there and can use only your paid countries that the team also has. Contact METER support if a paid country is missing.

Only METER administrators manage teams. You can change your own connection in chat. Team membership, countries and limits stay unchanged. Removal from a team stops access through that connection immediately.

Ask “Check my Planning status and available countries.” Without paid access only `meter_status` is available. If your profile or country is pending, wait for verification. When setup is ready, ask “Connect my Planning access.” METER uses `meter_planning_connection` in chat. Review the group, countries and effect, then confirm or decline. Never paste a key, name a team or pay again to connect.

You can also ask “Rotate my Planning access” to replace the current credential or “Disconnect Planning” to revoke it. Each change requires its own preview and approval. If the reply is lost, check status before taking any further action. A connected status alone cannot confirm rotation. After connecting, refresh the tools and check status again. If a tool is still missing, check with your METER administrator. Use only countries listed as available on the ready profile.

## Who can see my campaigns?

| Your group | Saved campaigns in Planning | API units |
| --- | --- | --- |
| Personal group | Only you can see them. | Only you use the allowance. |
| Work team | Members of your work team can see them. | Members share the allowance. |

The plugin checks each campaign separately. You can open campaigns you own or have permission to use. Before saving, the assistant explains visibility and expected costs. Both 5-hour and 7-day windows apply. For example, verifying 150 distinct surfaces costs 2 units. Calculating one city costs 1 more. Inventory searches and suggestions count separately. A rejected save can still cost the units used for verification.

Only repeat OAuth sign-in after authentication failure. For missing access ask your METER administrator. If verification is temporarily unavailable, check status later. Withhold earlier data if access changes. An exhausted allowance requires waiting for the reported local reset time. Disabled API access requires the group administrator.

## Codex installation

Use a current Codex client (verified with CLI 0.153.4). Add the public marketplace and install its METER plugin:

```sh
codex plugin marketplace add Meter-plugin-ai/meter-ai-plugin
codex plugin add meter@meter-public
```

Open a new task after installation so the client loads the current plugin's skills and tools. Complete the normal METER OAuth flow when prompted. In Codex, select the METER plugin from the Plugins UI; do not use Claude-specific slash commands. If you already have an older METER integration, choose one connection for a task so obsolete or duplicate tools are not mistaken for this package.

The configured server is `https://mcp.meter.ad/meter/mcp`. The service handles the personal Planning connection. No local server, environment variables or port forwarding are needed.

## Connection diagnostics

For missing tools, multiple METER entries, failed calls or version questions, use the [diagnostics guide](../skills/meter/references/diagnostics.md). Identify this package's connection before using a prefixed tool. A separate QA connector or conversation result is not an installed duplicate. The embedded version resource identifies the containing files; the installed package, loaded skill and MCP server versions require their own observations. The optional local classifier reads one retained snapshot without network calls, retries or changes to the client.

When a calculation is blocked, check all `error.issues[]` for the period, missing features, city settings, roster, saved calculation or conversion date. Agree on any changes before spending units. A missing or stale `editToken` can cause `lock_held` on your own write. Re-read the campaign and check the current edit session. Never take over your own lock. After an uncertain acquisition, only that session may use `error.editToken` to renew or release the same lock after checking access. Keep it private. If unsure, wait for release or expiry.

## ChatGPT preparation

The bundled [reviewer runbook](../docs/reviewer-test-runbook.md) contains the prepared prompts and expected behavior. Without a paid subscription only `meter_status` is available. When enabled for a paid account, `meter_planning_connection` lets the user manage their own connection in chat. Refresh the tool list after connecting. With connection management enabled, expect up to 16 tools in read mode. With all tool permissions and campaign writes, expect 25 tools without optional features or 28 tools with `conversion` and `generate`. Keep production permissions unchanged. Use synthetic local cases for inaccessible tools.

Merge this client into `main` only after the live MCP has switched to the Planning catalog. Submission and publication each require separate authorization. The complete `meter-chatgpt-VERSION.zip` includes listing text, logo, the public MCP endpoint and the bundled skill. The standalone skill omits branding and the connection configuration.

For a development connection, use ChatGPT's supported custom MCP/plugin setup and complete OAuth. Then attach METER to the conversation and run the prompts below. Access to custom development connections depends on the workspace and account. Do not assume installing the Codex marketplace automatically creates a ChatGPT connection.

## Try it

- “Find three sellable surfaces in Tashkent, Uzbekistan and show their digital flag.”
- “Calculate the audience Universe in Tashkent from 2026-09-01 through 2026-09-07 for ages 20–45, all genders and income groups A, B and C. Use the city's default OTS model.”
- “Create a test campaign for 1–7 September 2026 with those surfaces and calculate OTS, LTS and Reach 1+. I confirm creating it.”
- “Create an XLSX address program from that saved campaign with city totals and a numbered city map.”

Use geography and a historical period covered by your connection. Universe requires both `dateFrom` and `dateTo` for OTS 1, OTS 2 and the city default. Use at most 90 calendar days inclusive, starting within the last 13 months (UTC). Paid access includes `long_period` by default. Campaign calculations end at least two UTC days before today.

The skill takes city IDs and OTS settings from the city catalog (see [methodology](../skills/meter/references/methodology.md)), reports city OTS/LTS as contacts after one conversion from thousands, takes Reach 1+ people from the saved result and treats a missing Reach frequency as unavailable. For future dates it reports an estimate by historical analog, never a forecast. Campaign changes run only on your request. Deletion, country changes and lock takeovers need explicit confirmation. Spreadsheet creation needs file-authoring tools in the client; otherwise the assistant must say it returned a table, not an XLSX.

Client-ready address programs include a map unless the user requests a table-only export. The map and address table use the same sourced coordinates and sequence-to-ID mapping. Missing map inputs or tools must be disclosed; the public package supplies no monitoring heatmap or operator prices. See [Excel export requirements](../skills/meter/references/excel-export.md).

For “maximize Reach 5+ with at most 80 surfaces,” the skill compares complete city programs in one saved campaign and retains the brief, tested variants and units spent. A surface ranking is only a starting point. The optional local Python helpers read back saved Planning results and validate recorded requests without calling METER; client file execution is required to use it. See [campaign planning](../skills/meter/references/campaign-planning.md). Results are the best among tested feasible programs, with search and price limitations disclosed.

Inventory and budget preparation preserves source warnings, holds unresolved static/digital conflicts for review and calculates explicit cost scenarios without inventing missing prices. The optional local helper has no tariff feed and does not confirm placement availability. See [inventory and budget](../skills/meter/references/inventory-budget.md).

The optional [local XLSX builder](../skills/meter/references/export-builder.md) joins the validated final roster, editable costs and embedded map. It uses the client's available authoring runtime and cached attributed tiles, preserves missing-data warnings and verifies the saved workbook. It fetches no tiles and installs no dependencies.

See [metric definitions](../skills/meter/references/metrics.md), [routing](../skills/meter/references/api-routing.md), [response-time expectations](../skills/meter/references/performance.md), [data handling](../docs/data-handling.md), and [OpenAI verification evidence](../docs/openai-verification.md).

## Source and support

[Source repository](https://github.com/Meter-plugin-ai/meter-ai-plugin). Product and account information: [METER](https://meter.ad). Report non-sensitive package defects through GitHub issues and security issues through private vulnerability reporting. Contact your METER account administrator for data permissions and applicable service privacy terms.

The client plugin is licensed under [GNU Affero General Public License version 3 only](../LICENSE) (`AGPL-3.0-only`). Hosted services and datasets are separate from the client package.
