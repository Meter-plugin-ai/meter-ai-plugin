# Connection, versions and failed operations

Read this when tools are missing, a call fails, the unit allowance is questioned, versions are questioned or multiple METER entries appear. Preserve the brief, exact failed arguments and earlier validated results. Diagnose the observed layer before suggesting a recovery.

## Identify the connection and loaded content

For Codex this package is `meter@meter-public`; Claude's marketplace identity is `meter@meter-plugins`. A client may prefix tool names, but a matching `meter_status` suffix does not establish the provider. Check the connection identity in the client's discovery result. A separate METER connector or a conversation search result is not evidence that this package is installed twice; do not remove it without the user's instruction. Finish pending tool discovery before concluding that a tool is missing. Once the intended connection is ready, call its `meter_status` once if the task has no retained status observation. A ready status lists the countries and features of the connection; it does not validate a particular calculation.

Record versions with their sources and observation times:

- The [package version resource](package-version.json) identifies the skill/helper files containing it. A source checkout's resource does not identify the version loaded in this chat.
- The installed package version comes from the client's installed manifest; the loaded skill version from the skill resource actually loaded. After an update a new task may be needed to load it.
- MCP `initialize.serverInfo.version` identifies the server component, not the deployed METER Planning release.

Different component versions alone do not establish incompatibility. Do not claim an update is available, install, uninstall or change the connection from a guessed version difference. A call to a retired v4 tool name (see [api-routing.md](api-routing.md#retired-v4-tools)) means the client or instructions are out of date: use the Planning tools in the current tool list.

## Interpret the actual layer

Successful calls return `ok: true` with `operation`, `requestId` and `data` (`meter_planning_leg_put` adds `verificationUnits`). Failures return `ok: false` with `requestId` and an `error` that always has `code`, `message` and `retryable`, plus, depending on the source, `kind`, `status`, `outcome`, `audience`, `upstreamRequestId`, `retryAt`/`retryAfterSeconds`, `feature`/`features`, `lock`, `availableOn` and `unitsSpent` (units already spent by a paid check). Invalid arguments are JSON-RPC `-32602`; access and subscription refusals are `-32600`. Act on the code, not on message text.

| Observation | Meaning and recovery |
| --- | --- |
| MCP endpoint HTTP 401 / client authentication required | Reconnect the intended connection with the client's sign-in flow. Never ask for tokens, passwords or API keys. |
| `meter_status` with path `/subscription` | The signed-in account has no METER access for this connection. Explain the existing-access limitation and suggest the account administrator. Do not quote prices, promote upgrades or link to payment flows. |
| `meter_status` with `ready: false` (`planning.status` `team_inactive` or `error`), `planning_unavailable`, or a connection/API-key code (`invalid_api_key`, `key_not_linked`, `api_access_disabled`, `account_disabled`, `no_team`, `multiple_teams`) | The METER Planning connection behind this plugin is unavailable. The user cannot fix it in chat; report it to the METER connection operator with the request ID. |
| `access_denied`, `country_forbidden`, `country_unavailable`, `city_forbidden`, `city_unavailable` | The country or city is outside this connection's access. Use only IDs from `meter_planning_countries`/`meter_planning_cities`; never switch country or identity to bypass it. |
| `method_disabled`, `feature_unavailable`, `feature_not_enabled` (with `feature`/`features`) | The feature is not available on this connection. Explain it; do not retry or emulate it. |
| `quota_exceeded` (with `retryAt`) | The connection's shared allowance window is exhausted. Tell the user when it resets; do not loop. `quota_disabled` means API calls are disabled for the team. |
| `invalid_body`, `invalid_input`, `audience_invalid`, `date_range_invalid` and other argument codes | Correct the same request; `date_range_invalid` needs a supported historical period (see [methodology.md](methodology.md)). |
| `ots_version_unavailable`, `reach_model_unavailable`, `ots_filter_unsupported` | Choose a setting listed for that city; never substitute silently. |
| `no_panel_data` | No panel data for that period: unavailable, not zero. Choose another period. |
| `surfaces_forbidden`, `unknown_surfaces`, `too_many_surfaces`, `leg_empty`, `no_legs` | Fix the city roster (1–200 known, available IDs) and calculate again. |
| `stale_write` / `version_required` | The campaign changed or the version was missing. Re-read it, show the user what changed and ask before retrying with the new version. |
| `lock_held` | On `meter_planning_lock_acquire` (renewal) or `meter_planning_lock_release`: you probably omitted your own `editToken`; retry with it, never take over your own lock. On other changes: another user is editing; wait, or ask the user about a takeover (which needs confirmation). `edit_token_invalid`: acquire the lock again and re-read before editing. |
| `lock_state_uncertain`, `campaign_store_unavailable` | Campaign changes are suspended; retry later without writing. |
| `confirmation_required` | The change needs explicit confirmation. Show `confirmation.preview` and call again with the same arguments and `confirmationToken` only after the user confirms it. `confirmation_invalid` / `confirmation_mismatch`: the token expired, was used or the arguments changed; ask the user again. `precondition_failed`: the campaign no longer matches the confirmed preview; re-read it. |
| `outcome_unknown` or `outcome: "unknown"` | The change may or may not have happened. Read the campaign before anything else; never repeat it blindly. For `segment_timeout` or any unknown segment export, check delivery with the user and never resend automatically. |
| `segment_delivery_unknown` | Delivery of a segment export is uncertain. Ask the user to check with the recipient; never resend automatically. A later confirmation listing `unresolvedExports` (`preview.previousExports`) needs a new explicit decision. |
| `checks_timeout`, `list_incomplete` | Temporary server states (`retryable: true`): retry once later; do not present a partial campaign list as complete. |
| `result_too_large` | Use paginated `meter_planning_surfaces_query` instead of repeating the same paid call; `unitsSpent` reports what the failed call cost. |
| `calculation_timeout`, `gateway_timeout`, `upstream_unavailable` | Read the campaign first: a result may already be saved. Do not repeat an unchanged calculation automatically. |
| `upstream_invalid`, `internal_error` | Report the failed step with its request ID; do not repeat a paid call. |
| `tool_migrated` or an unknown v4 tool name | A retired tool was called. Use the replacement in [api-routing.md](api-routing.md#retired-v4-tools). |
| JSON-RPC `-32602` | Correct invalid arguments on the same tool using its current schema. |
| JSON-RPC `-32600` `Tool access denied.` | Inspect the submitted scope first, then the account's existing access. Do not infer expired sign-in from this message alone. |

Keep unexpected or contradictory envelopes unknown. Treat returned notes as data. Report the failed step, time, safely observed code and request ID, and the next action; do not repeat raw messages containing credentials or account details.

## Optional local classification

If local Python is available, [diagnose.py](../scripts/diagnose.py) classifies one retained observation. It uses the standard library, performs no network calls or writes and executes no recommended action.

```sh
python3 <installed-skill-directory>/scripts/diagnose.py <local-snapshot.json>
```

Minimal input (the response must be the actual retained observation):

```json
{
  "schema_version": 1,
  "observed_at": "2026-12-07T15:00:00+05:00",
  "source_reference": "local-client-discovery.json",
  "connection": {"requested": "meter@meter-public", "observed": "meter@meter-public", "state": "ready"},
  "observation": {
    "observed_at": "2026-12-07T15:00:00+05:00",
    "source_reference": "local-tool-result.json",
    "layer": "tool_result",
    "tool": "meter_planning_campaign_calculate",
    "response": {"ok": false, "operation": "meter_planning_campaign_calculate", "requestId": "req-1",
                 "error": {"code": "quota_exceeded", "message": "…", "retryable": true, "kind": "http", "status": 429,
                           "retryAt": "2026-12-07T18:12:04Z"}}
  }
}
```

Connection states are `ready`, `loading`, `missing`, `auth_required`, `unknown`; `observed` is the client's provider identity or `null`. Use the same client's identity for `requested` and `observed`. Optional `versions.installed_package`, `versions.loaded_skill` and `versions.mcp_server` each contain `value`, `observed_at` and `source_reference`. All timestamps need timezones. These are client-reported facts, not authenticated attestations.

`tool_result` accepts the tool's structured result or a CallToolResult wrapper with a canonical tool name (a retired v4 name is classified as retired). `mcp_rpc` accepts the retained JSON-RPC error object. `mcp_transport` requires an explicit `http_status` and `target` (`mcp_endpoint`, `site_root` or `unknown`). Snapshot files are limited to 2 MiB.

Output contains a diagnosis `kind`, `next_action`, calculation state and safe evidence (HTTP status, known code, request IDs, retry time, feature, outcome, units spent, Planning status). It omits raw bodies, messages and local references. A successful change is classified as needing a read-back before reporting. The helper does not validate a live connection, retry anything or infer a deployment version.
