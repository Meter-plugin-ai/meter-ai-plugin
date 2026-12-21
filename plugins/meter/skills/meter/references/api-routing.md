# METER Planning tool routing

The full catalog has `meter_status` and 27 Planning operations. Discover the tools available to the signed-in user. Some sessions expose only status, and some allow reads without writes or external delivery. Never call a hidden tool from a cached list. The server rechecks permissions on every call. Account setup, keys, team administration, invitations and membership changes have no chat tools.

Use `country` for the city list and campaign creation, and `countryCode` for Universe, points of sale, facets and surfaces. Use `campaignId` and the exact city ID for a saved city. The optional `country` on a campaign update changes the campaign country and removes all cities. Follow the discovered input schema. See the [operation catalog](planning-operations.json) for costs and effects.

`meter_status` takes no arguments and costs zero units. Check [connection status](diagnostics.md) before data access. For a pending or unconnected profile, explain the reason and stop. Only root `data.countries` on a ready response grants a usable selection. The nested `data.planning.countries` is a setup hint. A country missing from the effective list remains unavailable even when colleagues can access it.

Before saving or calculating, use `data.planning.group`. In a personal group (`personal`) the campaign and units are private to the recipient. In a work team (`work`) members see saved campaigns in Planning and share API units. The plugin separately checks ownership or explicit campaign access. A viewer may read or duplicate an authorized campaign. Edits, calculations, suggestions, conversion and export require editor rights. Deletion requires the owner. Additional feature and action permissions apply.

## Tools

Read `meter_planning_limits` before a series. Compare both `api.windows` (5 hours and 7 days) with the intended spend. Keep `custom`, `api.enforced`, `kind`, `limit`, `used`, `remaining`, `startsAt`, `resetsAt` and `state`. The interface has separate limits. A general `shared` label cannot establish group type. Preserve `idle` and `active`. For `exhausted` wait for reset, for `disabled` contact the group administrator, and for `unlimited` keep null limit and remaining. Distinguish zero, null, missing data and `enforced=false`. A local estimate grants no permission. Keep allowed free checks available.

A roster save costs zero units. Its required ID check costs one unit per started batch of 100 distinct IDs. Use `verificationUnits` on success or `error.unitsSpent` on a later refusal. Count each charge once and recheck the windows. A started segment delivery may consume a unit even if the result is unknown.

In the registry `effect` describes the operation, `destructive_hint` warns about possible loss and `explicit_intent` describes the server's second confirmation (`always`, `when:country`, `when:takeover` or `never`). A write may clear saved results. Consent for the requested action is still necessary.

| Tool | Planning method | Units | Effect | Requires | Feature | Use |
| --- | --- | --- | --- | --- | --- | --- |
| `meter_planning_me` | `GET /me` | 0 | read | — | — | Effective countries and features of the connection after the plugin's own access filter |
| `meter_planning_limits` | `GET /limits` | 0 | read | — | — | Current group API usage, remaining units, enforcement and reset times |
| `meter_planning_countries` | `GET /countries` | 0 | read | — | — | Countries available to you |
| `meter_planning_cities` | `GET /countries/{country}/cities` | 0 | read | `country` | — | Canonical city IDs with available OTS versions and reach models |
| `meter_planning_universe` | `POST /cities/{city}/universe` | 0 | read | `countryCode` | — | Panel audience in people for one city and OTS model. OTS 2.0 requires a period. |
| `meter_planning_pois` | `GET /cities/{city}/pois` | 0 | read | `countryCode` | conversion | Points of sale measurable for conversion |
| `meter_planning_facets` | `GET /cities/{city}/facets` | 0 | read | `countryCode` | — | Filter values and counts of sellable inventory in one city |
| `meter_planning_surfaces_geo` | `GET /cities/{city}/surfaces/geo` | 1 | read | `countryCode` | — | All sellable surfaces of one city in one response |
| `meter_planning_surfaces_query` | `POST /cities/{city}/surfaces/query` | 1 | read | `countryCode` | — | Filtered, sorted inventory page (page from 1, pageSize up to 500); 1 unit per page |
| `meter_planning_surfaces_resolve` | `POST /surfaces/resolve` | 1 per 100 distinct IDs, rounded up | read | `countryCode` | — | Up to 5,000 IDs by country. Unknown or foreign IDs count toward cost and appear as missing |
| `meter_planning_campaigns_list` | `GET /campaigns` | 0 | read | — | — | Campaigns visible to you in the plugin (page from 1, pageSize up to 200) |
| `meter_planning_campaign_create` | `POST /campaigns` | 0 | write | `country` | — | Creates an empty draft campaign in METER Planning |
| `meter_planning_campaign_get` | `GET /campaigns/{campaignId}` | 0 | read | — | — | Campaign settings, cities, version and saved results |
| `meter_planning_campaign_update` | `PATCH /campaigns/{campaignId}` | 0 | write | edit token, version, confirmation for a country change | — | Changes name, dates, whole audience or spot duration. Warn about result resets. A country change removes all cities |
| `meter_planning_campaign_delete` | `DELETE /campaigns/{campaignId}` | 0 | destructive | edit token, confirmation | — | Deletes a campaign you created |
| `meter_planning_campaign_duplicate` | `POST /campaigns/{campaignId}/duplicate` | 0 | write | — | — | Creates a copy with results; you become its owner |
| `meter_planning_leg_put` | `PUT /campaigns/{campaignId}/legs/{city}` | 0 + 1 per 100 unique IDs (verification) | write | edit token, version | — | Adds a city or replaces its surface IDs and resets its results |
| `meter_planning_leg_update` | `PATCH /campaigns/{campaignId}/legs/{city}` | 0 | write | edit token, version | ots_switch, ots_model_switch (conditional) | Changing OTS version or reach model resets city results |
| `meter_planning_leg_delete` | `DELETE /campaigns/{campaignId}/legs/{city}` | 0 | destructive | edit token, version, confirmation | — | Removes a city from the campaign |
| `meter_planning_lock_acquire` | `POST /campaigns/{campaignId}/lock` | 0 | write | own edit token to renew, confirmation for a takeover | — | Acquires the 10-minute edit lock and returns editToken. Use that token for protected writes, renewal and release |
| `meter_planning_lock_release` | `DELETE /campaigns/{campaignId}/lock` | 0 | write | own edit token | — | Releases your edit lock; requires the editToken from meter_planning_lock_acquire |
| `meter_planning_campaign_calculate` | `POST /campaigns/{campaignId}/calculate` | 1 per city | write | — | long_period, year_period, full_history (conditional) | Calculates and saves all cities atomically; 1 unit per city |
| `meter_planning_leg_calculate` | `POST /campaigns/{campaignId}/legs/{city}/calculate` | 1 | write | — | long_period, year_period, full_history (conditional) | Calculates and saves one city |
| `meter_planning_leg_generate` | `POST /campaigns/{campaignId}/legs/{city}/generate` | 1 | read | — | generate; long_period, year_period, full_history (conditional) | Suggests surfaces for the campaign's period and audience; saves nothing |
| `meter_planning_leg_boost` | `POST /campaigns/{campaignId}/legs/{city}/boost` | 1 | read | — | long_period, year_period, full_history (conditional) | Suggests and measures a stronger set of the same size; saves nothing |
| `meter_planning_leg_conversion` | `POST /campaigns/{campaignId}/legs/{city}/conversion` | 1 | write | — | conversion | Measures conversion to chosen points of sale and saves it in the city; opens 14 days after dateTo |
| `meter_planning_leg_segments` | `POST /campaigns/{campaignId}/legs/{city}/segments` | 1 | external | confirmation | segments; segments_email (conditional) | Starts an external export of the reached audience as a mobile-device-ID segment to the confirmed ad account or email; an unknown delivery (segment_delivery_unknown) is checked with the recipient, never resent automatically |

A "conditional" feature is needed only for some inputs: a period over 32 days needs `long_period` (up to 90 days) or `year_period` (up to 366 days), a start date older than 13 months needs `full_history`, a non-default OTS version or reach model needs `ots_switch` or `ots_model_switch`, and an email recipient needs `segments_email`. `meter_planning_me` lists the features of this connection.

## Typical sequences

- **Inventory:** `meter_planning_countries` → `meter_planning_cities` (canonical city IDs, OTS versions, reach models) → `meter_planning_facets` (free counts) → `meter_planning_surfaces_query` (one unit per page) or `meter_planning_surfaces_geo` (one unit for the whole city). Validate an imported ID list with `meter_planning_surfaces_resolve`.
- **Universe.** Call `meter_planning_universe` for one city and audience. For a campaign preview, use the city's saved `otsVersion` and both campaign dates (`dateFrom`, `dateTo`, YYYY-MM-DD). Omit the version to use the team's default for that city. OTS 2.0 requires both dates and supports `haveKids` and `urbanRural`. With OTS 1.0 both dates are optional and these two filters are unavailable. Report the returned `otsVersion`. A preview leaves the campaign unchanged.
- **New calculation:** `meter_planning_campaign_create` → `meter_planning_lock_acquire` (returns `editToken`) → `meter_planning_campaign_update` (period, audience, spot duration) → `meter_planning_leg_put` per city (1–200 surface IDs, saved in the given order; ID verification costs 1 unit per 100 unique IDs) → optional `meter_planning_leg_update` for a non-default OTS version or reach model → `meter_planning_campaign_calculate` (1 unit per city) or `meter_planning_leg_calculate` → `meter_planning_campaign_get` to read back the saved result → `meter_planning_lock_release`.
- **Suggestions:** `meter_planning_leg_generate` and `meter_planning_leg_boost` suggest surfaces and save nothing. To accept a suggestion, save its IDs with `meter_planning_leg_put` and calculate again.
- **Existing campaign:** `meter_planning_campaigns_list` → `meter_planning_campaign_get`. Reading costs no units and never recalculates.

## Consent, versions and locks

- Reads need no second confirmation. Create, duplicate, edit, calculate or send only on the user's request for that step. Explain scope, units and potential loss before any save.
- Campaign and city changes carry the campaign `version` from the latest response (campaign deletion needs only the lock and confirmation); a stale version fails without changing anything. Re-read the campaign, show the user what changed and ask again before retrying with the new version.
- Campaign settings, roster and city settings changes and deletions require the edit token from `meter_planning_lock_acquire`. The lock lasts 10 minutes. Renew every 2 minutes with your own `editToken` and release with `meter_planning_lock_release` using the same token. Calculation, suggestions and conversion do not require the lock.
- `lock_held` on a write, renewal or release can mean this session omitted its own token or used a stale one. Neither this error nor a campaign read identifies the holder. Check access, the current version and this session's token. If ownership is unclear, wait for release or expiry. Never take over your own lock. Consider takeover only for a known different editor, with separate permission and confirmation.
- `outcome_unknown` on `meter_planning_lock_acquire` can mean the lock succeeded. Pause changes and verify access and campaign state first. Keep any `error.editToken` only in the original session. For the same campaign, pass it as `editToken` to renew with `meter_planning_lock_acquire` without `takeover` or release with `meter_planning_lock_release`. If the token is unavailable or rejected, wait for release or expiry. Never replay a takeover or resume edits before the lock is confirmed.
- Deleting a campaign or city, changing country, taking over another editor's lock (`takeover=true`) and exporting a segment require a second confirmation. The first call returns `confirmation_required` with a preview, expiry and single-use token. Describe the exact consequences without exposing tokens or private fields. After explicit confirmation repeat the same arguments with `confirmationToken`. On expiry, mismatch, a new lock holder or changed access, discard the preview. Verify access and state and obtain fresh confirmation.
- Edit tokens and confirmation tokens are short-lived tool arguments. Never put them in answers, logs, diagnostic snapshots, ledgers or exports.
- If access changes, withhold previous results, invalidate session tokens and check status again. After an uncertain write, verify access and reconcile the saved state with `meter_planning_campaign_get` or the list for an unknown creation. Never repeat the write automatically. Verify external delivery with the recipient.

### Audience segment confirmation

1. Only prepare `meter_planning_leg_segments` for an explicit export request. Use the calculated city and the requested distinct `types` (`regular`, `fb`, `tiktok`). Use the specified Meta ad account, email or both. `metaAdAccountId` is a string of 5–20 digits with optional `act_` (`^(act_)?[0-9]{5,20}$`). Preserve leading zeros. Email requires `segments_email`. Never guess a destination.
2. Before sending, obtain confirmation of the city, types, every recipient and `confirmation.preview.segment.size` in people. Planning rounds the saved city's `reach1` to the nearest whole person, with a half rounded up. For example, 120.5 gives 121 people. Keep the original estimate in reports. A missing or nonpositive rounded size cannot support an export. Do not derive it from a percentage or change any confirmed argument.
3. The confirmed export sends mobile-device IDs outside METER and cannot be recalled. Check `data.delivery.matchesConfirmation`. A match confirms that Planning used the approved destination, types and size. It does not prove delivery to the recipient. The receipt omits the address and account number. Report a mismatch even on success. For any mismatch or `segment_delivery_unknown`, check with the recipient and never repeat the call to test delivery. A later preview may list previous attempts in `confirmation.unresolvedExports` and `confirmation.preview.previousExports`. Explain them and require a new explicit decision.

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

METER supports inventory research, audience planning and saved planning campaigns. It does not buy or book advertising, take payments, sell API units or track identifiable people. Explain these as unsupported METER capabilities. The plugin has no phone-number, movement-history, footfall, dwell-time or visit exports; an audience segment export is a separate, explicitly confirmed delivery, never an alternative for those requests.
