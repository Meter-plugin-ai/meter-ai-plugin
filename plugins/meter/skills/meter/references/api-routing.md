# METER Planning tool routing

The full catalog has up to 28 tools, including `meter_status`, `meter_planning_connection` and 26 Planning operations. Without a paid subscription only `meter_status` is available. When enabled for a paid account, `meter_planning_connection` lets the user manage their own connection in chat. Refresh the tool list after connecting. With connection management enabled, read mode exposes up to 16 tools. Discover the tools available to the signed-in user. Never call a hidden tool from a cached list. The server rechecks permissions on every call. Only METER administrators manage teams.

Use `country` for the city list and campaign creation, and `countryCode` for Universe, points of sale, facets and surfaces. Use `campaignId` and the exact city ID for a saved city. The optional `country` on a campaign update changes the campaign country and removes all cities. Follow the discovered input schema. See the [operation catalog](planning-operations.json) for costs and effects.

`meter_status` takes no arguments and costs zero units. Check [connection status](diagnostics.md) before data access. For a pending or unconnected profile, explain the reason and stop data calls. Only root `data.countries` on a ready response grants a usable selection. The nested `data.planning.countries` is a setup hint. A country missing from the effective list remains unavailable even when colleagues can access it.

Each user needs an active paid Wallet subscription for the plugin, including agency members. Use only the user's paid countries, intersected with the team's countries for work access. Before saving or calculating, use `data.planning.group`. In a personal group (`personal`) the campaign and units are private to the recipient. In a work team (`work`) members see saved campaigns in Planning and share API units. The plugin separately checks ownership or explicit campaign access. A viewer may read or duplicate an authorized campaign. Edits, calculations, suggestions and conversion require editor rights. Deletion requires the owner. Additional feature and action permissions apply.

## Planning connection

Use `meter_planning_connection` only for the signed-in user's own access. Sign-in, a status check or a request for data never authorizes a connection change. For `profile_ready` or `connection_required` offer to connect in chat. If the tool is missing, refresh discovery once. Stop if the tool remains unavailable. Leave OAuth intact unless client authentication failed.

1. After a request to `connect`, `disconnect` or `rotate`, call with only the requested `action`, for example `{"action":"connect"}`. Never accept a credential or confirmation token from the user.
2. Expect `ok=false`, `error.code=confirmation_required` and `confirmation` with `preview`, `expiresAt` and a private `confirmationToken`. Check the preview action against the request. Explain the group type and verified countries when available. Connecting enables the user's plugin access, disconnecting revokes it and rotating replaces the existing credential. None changes team membership or pays for access.
3. Wait for explicit approval of this preview. On refusal stop. On expiry, mismatch or changed access discard the token and obtain a fresh preview and approval before proceeding. Otherwise send the same action and its `confirmationToken` once, only to this tool in this session. Never print the token or put it in logs, snapshots, files or exports.
4. Only `ok=true` with matching `data.state` confirms the change. Expect `connected` for connect or rotate and `disconnected` for disconnect. Treat `data.reason`, `data.group` and `data.countries` as connection information. Check `meter_status` again and refresh discovery. Only the ready profile authorizes data calls.
5. On a lost reply or `outcome_unknown`, check `meter_status`. Never retry automatically. A connected state alone cannot prove that rotation completed. Report any unresolved outcome.

## Tools

Read `meter_planning_limits` before a series. Compare both `api.windows` (5 hours and 7 days) with the intended spend. Keep `custom`, `api.enforced`, `kind`, `limit`, `used`, `remaining`, `startsAt`, `resetsAt` and `state`. The interface has separate limits. A general `shared` label cannot establish group type. Preserve `idle` and `active`. For `exhausted` wait for reset, for `disabled` contact a METER administrator, and for `unlimited` keep null limit and remaining. Distinguish zero, null, missing data and `enforced=false`. A local estimate grants no permission. Keep allowed free checks available.

A roster save costs zero units. Its required ID check costs one unit per started batch of 100 distinct IDs. Use `verificationUnits` on success or `error.unitsSpent` on a later refusal. Count each charge once and recheck the windows.

In the registry `effect` describes the operation, `destructive_hint` warns about possible loss and `explicit_intent` describes the server's second confirmation (`always`, `when:country`, `when:takeover` or `never`). A write may clear saved results. Consent for the requested action is still necessary.

| Tool | Planning method | Units | Effect | Requires | Feature | Use |
| --- | --- | --- | --- | --- | --- | --- |
| `meter_planning_me` | `GET /me` | 0 | read | — | — | Effective paid countries and features of the connected key |
| `meter_planning_limits` | `GET /limits` | 0 | read | — | — | Current group API usage, remaining units, enforcement and reset times |
| `meter_planning_countries` | `GET /countries` | 0 | read | — | — | Countries available to you |
| `meter_planning_cities` | `GET /countries/{country}/cities` | 0 | read | `country` | — | Canonical city IDs with available OTS versions and reach models |
| `meter_planning_universe` | `POST /cities/{city}/universe` | 0 | read | `countryCode`, `dateFrom`, `dateTo` | long_period (conditional) | Panel audience in people for one city and OTS model. Always supply both dates. |
| `meter_planning_pois` | `GET /cities/{city}/pois` | 0 | read | `countryCode` | conversion | Points of sale measurable for conversion |
| `meter_planning_facets` | `GET /cities/{city}/facets` | 0 | read | `countryCode` | — | Filter values and counts of sellable inventory in one city |
| `meter_planning_surfaces_geo` | `GET /cities/{city}/surfaces/geo` | 1 | read | `countryCode` | — | All sellable surfaces of one city in one response |
| `meter_planning_surfaces_query` | `POST /cities/{city}/surfaces/query` | 1 | read | `countryCode` | — | Filtered, sorted inventory page (page from 1, pageSize up to 500); 1 unit per page |
| `meter_planning_surfaces_resolve` | `POST /surfaces/resolve` | 1 per 100 distinct IDs, rounded up | read | `countryCode` | — | Up to 5,000 IDs by country. Unknown or foreign IDs count toward cost and appear as missing |
| `meter_planning_campaigns_list` | `GET /campaigns` | 0 | read | — | — | Campaigns visible to you in the plugin (page from 1, pageSize up to 200) |
| `meter_planning_campaign_create` | `POST /campaigns` | 0 | write | `country` | — | Creates an empty draft campaign in METER Planning |
| `meter_planning_campaign_get` | `GET /campaigns/{campaignId}` | 0 | read | — | — | Campaign settings, cities, version and saved results |
| `meter_planning_campaign_update` | `PATCH /campaigns/{campaignId}` | 0 | write | edit token, version, confirmation for a country change | long_period (conditional) | Changes name, dates, whole audience or spot duration. Warn about result resets. A country change removes all cities |
| `meter_planning_campaign_delete` | `DELETE /campaigns/{campaignId}` | 0 | destructive | edit token, confirmation | — | Deletes a campaign you created |
| `meter_planning_campaign_duplicate` | `POST /campaigns/{campaignId}/duplicate` | 0 | write | — | long_period (conditional) | Creates a copy with results; you become its owner |
| `meter_planning_leg_put` | `PUT /campaigns/{campaignId}/legs/{city}` | 0 + 1 per 100 unique IDs (verification) | write | edit token, version | — | Adds a city or replaces its surface IDs and resets its results |
| `meter_planning_leg_update` | `PATCH /campaigns/{campaignId}/legs/{city}` | 0 | write | edit token, version | ots_switch, ots_model_switch (conditional) | Changing OTS version or reach model resets city results |
| `meter_planning_leg_delete` | `DELETE /campaigns/{campaignId}/legs/{city}` | 0 | destructive | edit token, version, confirmation | — | Removes a city from the campaign |
| `meter_planning_lock_acquire` | `POST /campaigns/{campaignId}/lock` | 0 | write | own edit token to renew, confirmation for a takeover | — | Acquires the 10-minute edit lock and returns editToken. Use that token for protected writes, renewal and release |
| `meter_planning_lock_release` | `DELETE /campaigns/{campaignId}/lock` | 0 | write | own edit token | — | Releases your edit lock; requires the editToken from meter_planning_lock_acquire |
| `meter_planning_campaign_calculate` | `POST /campaigns/{campaignId}/calculate` | 1 per city | write | — | long_period (conditional) | Calculates and saves all cities atomically; 1 unit per city |
| `meter_planning_leg_calculate` | `POST /campaigns/{campaignId}/legs/{city}/calculate` | 1 | write | — | long_period (conditional) | Calculates and saves one city |
| `meter_planning_leg_generate` | `POST /campaigns/{campaignId}/legs/{city}/generate` | 1 | read | — | generate; long_period (conditional) | Suggests surfaces for the campaign's period and audience; saves nothing |
| `meter_planning_leg_boost` | `POST /campaigns/{campaignId}/legs/{city}/boost` | 1 | read | — | long_period (conditional) | Suggests and measures a stronger set of the same size; saves nothing |
| `meter_planning_leg_conversion` | `POST /campaigns/{campaignId}/legs/{city}/conversion` | 1 | write | — | conversion; long_period (conditional) | Measures conversion to chosen points of sale and saves it in the city; opens 14 days after dateTo |

A period over 32 days uses `long_period`, included by default with paid plugin access. Check the effective key features with `meter_planning_me`. No extra MCP grant is needed for `long_period`. The plugin always caps periods at 90 calendar days inclusive and history at 13 months, including on work teams. Check the dates before updating or copying campaigns, calculating, generating or boosting a roster, measuring conversion or previewing Universe. For non-default city settings check `ots_switch` and `ots_model_switch` as applicable.

## Typical sequences

- **Inventory:** `meter_planning_countries` → `meter_planning_cities` (canonical city IDs, OTS versions, reach models) → `meter_planning_facets` (free counts) → `meter_planning_surfaces_query` (one unit per page) or `meter_planning_surfaces_geo` (one unit for the whole city). Validate an imported ID list with `meter_planning_surfaces_resolve`.
- **Universe.** Call `meter_planning_universe` with `countryCode`, the city ID, audience and both `dateFrom` and `dateTo` (YYYY-MM-DD). Both dates are mandatory for OTS 1, OTS 2 and when `otsVersion` is omitted to use the city default. Ask for missing dates. Match a saved city's period and model for a campaign preview. Only OTS 2 supports `haveKids` and `urbanRural`. Report the returned `otsVersion`. A preview leaves the campaign unchanged.
- **New calculation:** `meter_planning_campaign_create` → `meter_planning_lock_acquire` (returns `editToken`) → `meter_planning_campaign_update` (period, audience, spot duration) → `meter_planning_leg_put` per city (1–200 surface IDs, saved in the given order; ID verification costs 1 unit per 100 unique IDs) → optional `meter_planning_leg_update` for a non-default OTS version or reach model → `meter_planning_campaign_calculate` (1 unit per city) or `meter_planning_leg_calculate` → `meter_planning_campaign_get` to read back the saved result → `meter_planning_lock_release`.
- **Suggestions:** `meter_planning_leg_generate` and `meter_planning_leg_boost` suggest surfaces and save nothing. To accept a suggestion, save its IDs with `meter_planning_leg_put` and calculate again.
- **Existing campaign:** `meter_planning_campaigns_list` → `meter_planning_campaign_get`. Reading costs no units and never recalculates.

## Consent, versions and locks

- Reads need no second confirmation. Create, duplicate, edit or calculate only on the user's request for that step. Explain scope, units and potential loss before any save.
- Campaign and city changes carry the campaign `version` from the latest response (campaign deletion needs only the lock and confirmation); a stale version fails without changing anything. Re-read the campaign, show the user what changed and ask again before retrying with the new version.
- Campaign settings, roster and city settings changes and deletions require the edit token from `meter_planning_lock_acquire`. The lock lasts 10 minutes. Renew every 2 minutes with your own `editToken` and release with `meter_planning_lock_release` using the same token. Calculation, suggestions and conversion do not require the lock.
- `lock_held` on a write, renewal or release can mean this session omitted its own token or used a stale one. Neither this error nor a campaign read identifies the holder. Check access, the current version and this session's token. If ownership is unclear, wait for release or expiry. Never take over your own lock. Consider takeover only for a known different editor, with separate permission and confirmation.
- `outcome_unknown` on `meter_planning_lock_acquire` can mean the lock succeeded. Pause changes and verify access and campaign state first. Keep any `error.editToken` only in the original session. For the same campaign, pass it as `editToken` to renew with `meter_planning_lock_acquire` without `takeover` or release with `meter_planning_lock_release`. If the token is unavailable or rejected, wait for release or expiry. Never replay a takeover or resume edits before the lock is confirmed.
- Deleting a campaign or city, changing country and taking over another editor's lock (`takeover=true`) require a second confirmation. The first call returns `confirmation_required` with a preview, expiry and single-use token. Describe the exact consequences without exposing tokens or private fields. After explicit confirmation repeat the same arguments with `confirmationToken`. On expiry, mismatch, a new lock holder or changed access, discard the preview. Verify access and state and obtain fresh confirmation.
- Edit tokens and confirmation tokens are short-lived tool arguments. Never put them in answers, logs, diagnostic snapshots, ledgers or exports.
- If access changes, withhold previous results, invalidate session tokens and check status again. After an uncertain write, verify access and reconcile the saved state with `meter_planning_campaign_get` or the list for an unknown creation. Never repeat the write automatically.

## Retired v4 tools

The earlier METER v4 tools are no longer offered. A call to one of their names fails with `tool_migrated` and lists replacements; use the replacement instead of retrying.

| Retired tool | Replacement |
| --- | --- |
| `meter_query_surfaces` | `meter_planning_cities`, then `meter_planning_surfaces_query`, `meter_planning_surfaces_geo` or `meter_planning_facets` |
| `meter_collect_surfaces` | `meter_planning_leg_generate` (feature `generate`) or `meter_planning_leg_boost` on a saved city |
| `meter_universe` | `meter_planning_universe` |
| `meter_ots_reach`, `meter_new_ots_reach`, `meter_new_ots`, `meter_ots_report` | a saved campaign calculated with `meter_planning_campaign_calculate` or `meter_planning_leg_calculate` |
| `meter_ots_reach_by_surface`, `meter_new_ots_reach_by_surface` | per-surface values in the saved city result (scale not documented) |
| `meter_ots_reach_with_broadcast`, `meter_new_ots_reach_with_broadcast` | none: METER Planning has no broadcast, share-of-voice or loop calculation |
| `meter_statistic_profile_rate`, `meter_new_ots_profile_rate` | gender, income and age profile of the saved city result |
| `meter_mock_campaign`, `meter_calc_2media` | none: there is no hypothetical or future campaign model and no spectrum combination |

Earlier answers, ledgers and exports made with these tools are not comparable with Planning results; start a new comparison.

## Capability boundaries

METER supports inventory research, audience planning and saved planning campaigns. It does not buy or book advertising, take payments, sell API units or track identifiable people. Explain these as unsupported METER capabilities. The plugin has no device-ID, phone-number, movement-history, footfall, dwell-time or visit exports.
