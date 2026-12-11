# METER for ChatGPT and Codex

Use an existing METER account to research sellable OOH/DOOH inventory, calculate audience Universe and city OTS, LTS and Reach for historical periods in saved METER Planning campaigns, and prepare analytical address programs from validated results. Access depends on the signed-in account's existing access and on the countries and features of its Planning connection. Campaigns are saved in METER Planning under the team that owns the connection's API key: that operator team sees them in the Meter.Planning app, while each plugin user sees only their own or shared campaigns. Calculations spend that team's API units, shared by all users of the connection. Installing this package does not grant service or data access.

This plugin does not sell subscriptions or API units, promote upgrades, provide checkout or payments, buy or book placements, or serve advertisements. If a capability is unavailable, explain the existing-access limitation and contact the account administrator. For temporary entitlement-verification failure, retry later; repeat OAuth sign-in only for an authentication failure.

## Codex installation

Use a current Codex client (verified with CLI 0.153.4). Add the public marketplace and install its METER plugin:

```sh
codex plugin marketplace add Meter-plugin-ai/meter-ai-plugin
codex plugin add meter@meter-public
```

Open a new task after installation so the client loads the current plugin's skills and tools. Complete the normal METER OAuth flow when prompted. In Codex, select the METER plugin from the Plugins UI; do not use Claude-specific slash commands. If you already have an older METER integration, choose one connection for a task so obsolete or duplicate tools are not mistaken for this package.

The configured server is `https://mcp.meter.ad/meter/mcp`. No API key, server process, database access, port forwarding or environment variables are needed for this public package.

## Connection diagnostics

For missing tools, multiple METER entries, failed calls or version questions, use the [diagnostics guide](../skills/meter/references/diagnostics.md). Identify this package's connection before using a prefixed tool. A separate QA connector or conversation result is not an installed duplicate. The embedded version resource identifies the containing files; the installed package, loaded skill and MCP server versions require their own observations. The optional local classifier reads one retained snapshot without network calls, retries or changes to the client.

## ChatGPT preparation

The bundled [reviewer runbook](../docs/reviewer-test-runbook.md) contains the exact submitted prompts and expected behavior.

METER's complete OpenAI package includes listing text, logo, the public MCP endpoint and the bundled skill. The publisher uploads the complete `meter-chatgpt-VERSION.zip` to the existing OpenAI plugin, verifies the imported metadata and MCP connection, completes review, and publishes the approved version. Uploading the standalone skills archive alone does not deliver branding or connect the service. This repository is not evidence of directory approval.

For a development connection, use ChatGPT's supported custom MCP/plugin setup and complete OAuth. Then attach METER to the conversation and run the prompts below. Access to custom development connections depends on the workspace and account. Do not assume installing the Codex marketplace automatically creates a ChatGPT connection.

## Try it

- “Find three sellable surfaces in Tashkent, Uzbekistan and show their digital flag.”
- “Calculate Universe for ages 20–45, all genders and income groups A, B and C in that city.”
- “Create a test campaign for 1–7 September 2026 with those surfaces and calculate OTS, LTS and Reach 1+. I confirm creating it.”
- “Create an XLSX address program from that saved campaign with city totals and a numbered city map.”

Use geography and a historical period covered by your connection. The skill takes city IDs and OTS settings from the city catalog (see [methodology](../skills/meter/references/methodology.md)), reports city OTS/LTS as contacts after one conversion from thousands, takes Reach 1+ people from the saved result and treats a missing Reach frequency as unavailable. For future dates it reports an estimate by historical analog, never a forecast. Campaign changes run only on your request; deletion, country changes, lock takeovers and audience segment exports need explicit confirmation, and segment exports are never retried automatically. Spreadsheet creation needs file-authoring tools in the client; otherwise the assistant must say it returned a table, not an XLSX.

Client-ready address programs include a map unless the user requests a table-only export. The map and address table use the same sourced coordinates and sequence-to-ID mapping. Missing map inputs or tools must be disclosed; the public package supplies no monitoring heatmap or operator prices. See [Excel export requirements](../skills/meter/references/excel-export.md).

For “maximize Reach 5+ with at most 80 surfaces,” the skill compares complete city programs in one saved campaign and retains the brief, tested variants and units spent. A surface ranking is only a starting point. The optional local Python helpers read back saved Planning results and validate recorded requests without calling METER; client file execution is required to use it. See [campaign planning](../skills/meter/references/campaign-planning.md). Results are the best among tested feasible programs, with search and price limitations disclosed.

Inventory and budget preparation preserves source warnings, holds unresolved static/digital conflicts for review and calculates explicit cost scenarios without inventing missing prices. The optional local helper has no tariff feed and does not confirm placement availability. See [inventory and budget](../skills/meter/references/inventory-budget.md).

The optional [local XLSX builder](../skills/meter/references/export-builder.md) joins the validated final roster, editable costs and embedded map. It uses the client's available authoring runtime and cached attributed tiles, preserves missing-data warnings and verifies the saved workbook. It fetches no tiles and installs no dependencies.

See [metric definitions](../skills/meter/references/metrics.md), [routing](../skills/meter/references/api-routing.md), [response-time expectations](../skills/meter/references/performance.md), [data handling](../docs/data-handling.md), and [OpenAI verification evidence](../docs/openai-verification.md).

## Source and support

[Source repository](https://github.com/Meter-plugin-ai/meter-ai-plugin). Product and account information: [METER](https://meter.ad). Report non-sensitive package defects through GitHub issues and security issues through private vulnerability reporting. Contact your METER account administrator for data permissions and applicable service privacy terms.

The client plugin is licensed under [GNU Affero General Public License version 3 only](../LICENSE) (`AGPL-3.0-only`). Hosted services and datasets are separate from the client package.
