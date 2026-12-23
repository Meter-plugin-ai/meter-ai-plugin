# METER for Claude, ChatGPT and Codex

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/meter-logo-white.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/meter-logo.svg">
  <img src="assets/meter-logo.svg" alt="METER" width="340" height="64">
</picture>

Plan outdoor advertising with METER Planning in Claude Code, Cowork, ChatGPT and Codex. Find sellable OOH/DOOH inventory, calculate audience Universe and city OTS, LTS and Reach N+ for historical periods in saved planning campaigns, and prepare address-program spreadsheets from validated results.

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

## Install in Claude Code

```text
/plugin marketplace add Meter-plugin-ai/meter-ai-plugin
/plugin install meter@meter-plugins
```

Restart Claude Code or run `/reload-plugins`. Open `/mcp`, select the METER server and complete OAuth sign-in if requested. Invoke `/meter:meter` or describe the planning task naturally. If METER is already connected separately, use one connection for the task to avoid ambiguous duplicate tools.

This is METER's own marketplace. Listing in Anthropic's official directory is subject to review; this repository does not claim approval or Anthropic verification.

## Codex and ChatGPT

The OpenAI package is generated at `plugins/meter` from the same reviewed skills and assets. See [OpenAI installation and usage](docs/openai-package.md) and [OpenAI submission preparation](docs/openai-submission.md). Claude directory approval and OpenAI directory approval are separate; neither is claimed by this repository.

## Cowork

Use the plugin's released ZIP with Cowork's plugin upload flow, or install from a marketplace supported by your workspace. Complete MCP sign-in when prompted. Availability and installation controls depend on the client and organization settings.

## Try it

- “Find three sellable surfaces in Tashkent, Uzbekistan. Show their METER IDs, addresses, operator and digital flag.”
- “Calculate the audience Universe in Tashkent from 2026-09-01 through 2026-09-07 for ages 20–45, all genders and income groups A, B and C. Use the city's default OTS model.”
- “Create a test campaign for 1–7 September 2026 with those surfaces and calculate OTS, LTS and Reach 1+. I confirm creating it.”
- “Create an XLSX address program from that saved campaign, with city totals, the surface table and a numbered city map.”

Use a city and historical period covered by your connection. Spreadsheet creation depends on file-authoring tools available in your client; this package does not install a spreadsheet runtime.

Client-ready address programs include a city map whose point numbers match the inventory table, unless a table-only export was requested. Missing coordinates, a basemap or authoring capabilities must be disclosed as an incomplete export. See the [export contract](skills/meter/references/excel-export.md).

## Calculation behavior

Version 2.0.0 uses the METER Planning tools listed in the [routing guide](skills/meter/references/api-routing.md) with their API units, effects and requirements. The earlier METER v4 tools (legacy and New OTS calculations, broadcast, mock campaigns, spectrum combination) are retired; their results are not comparable with Planning results.

- **Settings per city.** OTS version and reach model come from the city catalog; the city default is used unless another listed setting is requested and the connection has the corresponding feature. See [methodology](skills/meter/references/methodology.md). An optional offline routing helper checks a requested setting against a retained city list.
- Universe requires both `dateFrom` and `dateTo` for OTS 1, OTS 2 and the city default. Use at most 90 calendar days inclusive, starting within the last 13 months (UTC). Paid access includes `long_period` by default. Campaign calculations end at least two UTC days before today. For future dates the skill calculates a comparable past period and labels the result as an estimate by historical analog. There is no forecast, broadcast or share-of-voice calculation.
- **Units of the results.** City OTS and LTS arrive in thousands and are reported as contacts after one conversion; Reach 1+ people come from the saved result; Reach N+ is a fraction of that result's Universe. Per-surface values have an undocumented scale and are shown as returned. Reach is never summed across surfaces or cities. See [metrics](skills/meter/references/metrics.md).
- **Changes need consent.** Create, edit and calculate only on request. Edits that replace settings or surfaces can clear results and require the latest version and edit lock. Deleting a campaign or city, changing country or taking over a lock requires a separate confirmation.

Campaign Reach optimization compares whole-program calculations under a persisted brief. The optional local ledger checker and the Planning read-back helper detect changed requests, check units and select the best recorded feasible result; they are not a hosted optimizer or proof of global optimality. See [campaign planning](skills/meter/references/campaign-planning.md).

Program preparation also checks inventory status and conflicting static/digital metadata before selection. An optional local helper calculates a sourced or explicitly assumed budget by component and range; missing prices remain unavailable, and placement availability remains unconfirmed. See [inventory and budget](skills/meter/references/inventory-budget.md).

The local [XLSX builder](skills/meter/references/export-builder.md) binds the final saved campaign to the table, editable budget and embedded numbered map. It uses available client authoring tools and cached attributed tiles and checks the saved workbook, including the thousands-to-contacts conversion. Missing map inputs or prices remain explicit partial results; it fetches no basemap and installs no renderer.

Lookups and changes complete within 60 seconds; calculations and suggestions can take up to 4 minutes. See [response times](skills/meter/references/performance.md).

## Troubleshooting

First identify the requested connection and the failing layer. A different METER integration's result does not validate this package, a website-root 404 does not test the MCP endpoint, and a successful status/docs probe does not validate campaign calculations. The [diagnostics guide](skills/meter/references/diagnostics.md) distinguishes these cases and provides an optional read-only local classifier. Its package version resource identifies those files; installed skills, MCP server and calculation service versions are separate observations.

- **Client authentication / MCP endpoint HTTP 401:** reconnect METER in the client’s connection settings (`/mcp` in Claude Code) and complete OAuth.
- **Existing access required:** explain that the capability is unavailable under the signed-in account’s current access. Check existing access with the account administrator; do not start a subscription, upgrade or payment flow. Reinstalling or repeated sign-in does not change access.
- **Planning setup or access changed.** Refresh the MCP tools and check status again after connecting in chat. Keep prior data hidden until access is confirmed. For an unavailable account, contact METER support with the public request ID.
- **Country, city or feature unavailable:** the connection does not include it. Do not switch country, identity or campaign to bypass it.
- **API units.** If a window is exhausted, wait until the reported local reset time. If calls are disabled, contact a METER administrator. Avoid automatic retries.
- **Calculation blocked.** Check all reasons in `error.issues[]`. Verify the period, available features and method, the roster of 1–200 surfaces per city and any required saved calculation. For conversion wait until `availableOn`. Agree on changes before spending units.
- **Campaign changed or locked.** Re-read the campaign and version. Even a write to your own locked campaign can return `lock_held` with a missing or stale `editToken`. Check the current edit session. If ownership is unclear, wait for release or expiry. Never take over your own lock.
- **Unknown outcome or timeout.** Check access and the saved state before acting. An uncertain lock acquisition may return `error.editToken`. Only the same session can use it to renew or release that campaign's lock. Keep it private. Never replay a takeover or an uncertain write.
- **Retired tool name:** an older client or instruction called a v4 tool; use the Planning tools from the current tool list.

## Data and security

The package contains instructions, branding, an HTTPS MCP configuration and local helpers for OTS settings, saved results, campaign validation, budgets, XLSX exports and diagnostics. Helpers need no network or credentials. Export helpers write only explicitly named new local outputs. The plugin installs no hooks, local MCP server or database connector. Planning inputs and results pass between your assistant and METER. METER attributes usage to the actual account, team and plugin key. The plugin provides aggregate audience metrics only. Keep account identifiers, raw errors, tokens and passwords out of prompts and issues. See [data handling](docs/data-handling.md) and [security reporting](SECURITY.md).

## Development and review

Merge the Planning client into `main` only after the live MCP has switched to the Planning catalog. Verify the switch against the tools available to an authorized account. Verify that only the revised Planning tools are exposed, including the dated Universe request. A merge does not authorize submission or publication.

```sh
claude plugin validate .claude-plugin/plugin.json
claude plugin validate .claude-plugin/marketplace.json
python3 scripts/build-openai-package.py --check
python3 scripts/validate-package.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

To regenerate the reviewer guide and OpenAI package from the shared source, run `python3 scripts/build-openai-package.py`. See [archive commands](docs/openai-submission.md), [reviewer scenarios](docs/reviewer-guide.md) and [verification evidence](docs/verification.md). This repository contains only the client plugin. Hosted services and datasets are separate.

## License

The client plugin in this repository is licensed under [GNU Affero General Public License version 3 only](LICENSE) (`AGPL-3.0-only`). Hosted METER services and datasets are separate from this repository; using them requires an existing account with the applicable access and service terms.
