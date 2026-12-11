# METER Planning tool routing

The connection exposes `meter_status` and the METER Planning tools below. Their argument and result schemas come from the connected server; this table records what each step costs and changes. Directory tools take the country explicitly: `country` for the city list and campaign creation, `countryCode` (one of the connection's countries) for Universe, points of sale, facets and surface tools. Campaign tools take only `campaignId` and the city ID. The same data is kept machine-readable in [planning-operations.json](planning-operations.json).

`meter_status` (read, 0 units) reports whether the connection is ready, with its countries and features. A ready status does not prove that a particular calculation will succeed.

## Tools

Units come from the API-key owner team's allowance, shared by all users of this connection: every call spends the same 5-hour and 7-day windows. A rejected or failed call spends nothing, except an export that has already started and a paid check that already ran: saving a city roster with `meter_planning_leg_put` first resolves the submitted IDs (1 unit per 100 unique IDs), reported as `verificationUnits` on success or `unitsSpent` on a refusal. Count those units in the ledger. Effects: **read** saves nothing; **write** creates or saves campaign state or results; **destructive** replaces, resets or deletes saved state; **external** starts an irreversible delivery outside METER.

| Tool | Planning method | Units | Effect | Requires | Feature | Use |
| --- | --- | --- | --- | --- | --- | --- |
| `meter_planning_me` | `GET /me` | 0 | read | — | — | Effective countries and features of the connection after the plugin's own access filter |
| `meter_planning_limits` | `GET /limits` | 0 | read | — | — | Shared team API windows (5 hours and 7 days): limit, used, remaining, reset |
| `meter_planning_countries` | `GET /countries` | 0 | read | — | — | Countries available to you |
| `meter_planning_cities` | `GET /countries/{country}/cities` | 0 | read | `country` | — | Canonical city IDs with available OTS versions and reach models |
| `meter_planning_universe` | `POST /cities/{city}/universe` | 0 | read | `countryCode` | — | Audience size of one city for gender, income and age |
| `meter_planning_pois` | `GET /cities/{city}/pois` | 0 | read | `countryCode` | conversion | Points of sale measurable for conversion |
| `meter_planning_facets` | `GET /cities/{city}/facets` | 0 | read | `countryCode` | — | Filter values and counts of sellable inventory in one city |
| `meter_planning_surfaces_geo` | `GET /cities/{city}/surfaces/geo` | 1 | read | `countryCode` | — | All sellable surfaces of one city in one response |
| `meter_planning_surfaces_query` | `POST /cities/{city}/surfaces/query` | 1 | read | `countryCode` | — | Filtered, sorted inventory page (page from 1, pageSize up to 500); 1 unit per page |
| `meter_planning_surfaces_resolve` | `POST /surfaces/resolve` | 1 per 100 IDs | read | `countryCode` | — | Surface rows for up to 5000 METER IDs, plus missing IDs |
| `meter_planning_campaigns_list` | `GET /campaigns` | 0 | read | — | — | Campaigns visible to you in the plugin (page from 1, pageSize up to 200) |
| `meter_planning_campaign_create` | `POST /campaigns` | 0 | write | `country` | — | Creates an empty draft campaign in METER Planning |
| `meter_planning_campaign_get` | `GET /campaigns/{campaignId}` | 0 | read | — | — | Campaign settings, cities, version and saved results |
| `meter_planning_campaign_update` | `PATCH /campaigns/{campaignId}` | 0 | destructive | edit token, version, confirmation for a country change | — | Changes name, dates, whole audience, spot duration or country; resets affected results; a country change removes all cities |
| `meter_planning_campaign_delete` | `DELETE /campaigns/{campaignId}` | 0 | destructive | edit token, confirmation | — | Deletes a campaign you created |
| `meter_planning_campaign_duplicate` | `POST /campaigns/{campaignId}/duplicate` | 0 | write | — | — | Creates a copy with results; you become its owner |
| `meter_planning_leg_put` | `PUT /campaigns/{campaignId}/legs/{city}` | 0 + 1 per 100 unique IDs (verification) | destructive | edit token, version | — | Adds a city or replaces its surface IDs; resets that city's results. Saving is free, but the IDs are first resolved: 1 unit per 100 unique IDs, reported as verificationUnits (or unitsSpent on a later refusal) |
| `meter_planning_leg_update` | `PATCH /campaigns/{campaignId}/legs/{city}` | 0 | destructive | edit token, version | ots_switch, ots_model_switch (conditional) | Changes the city's OTS version and/or reach model; resets that city's results when the value changes |
| `meter_planning_leg_delete` | `DELETE /campaigns/{campaignId}/legs/{city}` | 0 | destructive | edit token, version, confirmation | — | Removes a city from the campaign |
| `meter_planning_lock_acquire` | `POST /campaigns/{campaignId}/lock` | 0 | write | own edit token to renew, confirmation for a takeover | — | Acquires the 10-minute edit lock and returns editToken; renew your own lock with that editToken (without it the server treats you as another holder) |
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
- **Universe:** `meter_planning_universe` for one city and audience; it has no period and is not campaign Reach.
- **New calculation:** `meter_planning_campaign_create` → `meter_planning_lock_acquire` (returns `editToken`) → `meter_planning_campaign_update` (period, audience, spot duration) → `meter_planning_leg_put` per city (1–200 surface IDs, saved in the given order; ID verification costs 1 unit per 100 unique IDs) → optional `meter_planning_leg_update` for a non-default OTS version or reach model → `meter_planning_campaign_calculate` (1 unit per city) or `meter_planning_leg_calculate` → `meter_planning_campaign_get` to read back the saved result → `meter_planning_lock_release`.
- **Suggestions:** `meter_planning_leg_generate` and `meter_planning_leg_boost` suggest surfaces and save nothing. To accept a suggestion, save its IDs with `meter_planning_leg_put` and calculate again.
- **Existing campaign:** `meter_planning_campaigns_list` → `meter_planning_campaign_get`. Reading costs no units and never recalculates.

## Consent, versions and locks

- Read tools need no confirmation. Create, duplicate and calculate only when the user asked for that step in this conversation. Replacing or deleting state (destructive tools) needs the user's explicit request for that change.
- Campaign and city changes carry the campaign `version` from the latest response (campaign deletion needs only the lock and confirmation); a stale version fails without changing anything. Re-read the campaign, show the user what changed and ask again before retrying with the new version.
- Destructive campaign and city changes need the edit token returned by `meter_planning_lock_acquire`. The lock lasts 10 minutes; renew it during long edits by calling `meter_planning_lock_acquire` again with your `editToken`, and release it with `meter_planning_lock_release` and the same `editToken`. The server recognises the holder only by that token: without it, renewing or releasing your own lock fails with `lock_held`. Retry with your token; never propose a takeover of your own lock. Calculation, suggestions and conversion do not need the lock.
- Deleting a campaign or a city, changing a campaign's country (which removes all its cities), taking over another user's lock and exporting a segment need a second, explicit confirmation: the first call fails with `confirmation_required` and returns `confirmation` (`confirmationToken`, `expiresAt`, single use, a `preview` of the effect). Show the preview, and only after the user confirms that exact effect call again with the same arguments plus `confirmationToken`. An expired or changed confirmation fails with `confirmation_invalid` or `confirmation_mismatch`: ask again.
- `meter_planning_leg_segments` exports the reached audience as mobile-device IDs to an advertising account or email. It always needs the user's confirmation of the city, segment type, recipient and expected size, and it is never retried. When delivery is uncertain the call fails with `segment_delivery_unknown`: ask the user to check delivery with the recipient and do not send again automatically. A later confirmation for the same campaign city then lists them in `confirmation.unresolvedExports` and `confirmation.preview.previousExports`; present them and require a new explicit decision before any new export.
- Edit tokens and confirmation tokens are short-lived tool arguments. Never store them in ledgers, exports or answers.
- When a change returns an unknown outcome, read the campaign with `meter_planning_campaign_get` before doing anything else.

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
