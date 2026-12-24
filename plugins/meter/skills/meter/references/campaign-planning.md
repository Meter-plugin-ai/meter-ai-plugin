# Campaign Reach planning

Use this workflow when selecting an effective address program, maximizing Reach N+, or reporting a saved METER Planning campaign. METER Planning calculates whole city programs and can suggest surfaces (`generate`, `boost`); it does not prove a global optimum. Never describe the highest individual-surface value as the optimal campaign.

## Persist the brief before searching

Keep a local JSON brief and scenario ledger in the client's artifact directory, outside a source checkout. Carry them across turns and reuse valid calculations within this task. Record the country, the city ID from `meter_planning_cities`, inclusive calculation dates, complete audience, spot duration, OTS version and reach model, the Reach frequency and contact basis of the objective, maximum surface count (1–200 per city), required/excluded IDs, budget policy and, for an analog, the planned period. Use neutral source references. Never store account, group or subscription identifiers, request paths, raw errors, credentials, edit tokens or confirmation tokens.

Interpret "Reach 5+" as the projected unique audience with at least five contacts across the **complete city program**. "At most 80 surfaces" is an upper bound, not a requirement to fill 80 rows. "Estimate the budget yourself" authorizes a disclosed cost estimate; it does not supply a spending cap or change a maximum-Reach objective into lowest cost. Keep missing availability and estimated prices visible.

## Before the first save

Use a current `meter_status` from the requested connection. Every user, including an agency member, needs an active paid Wallet subscription for the plugin. Personal access covers paid countries. Work access covers only paid countries also enabled for the team. Stop on pending setup, inconsistent status or a missing country. Follow [diagnostics](diagnostics.md). Tell the user where the campaign will be visible and who spends the units, using the verified `data.planning.group`.

- **Personal group** (`personal`). “Only you will see this campaign in your personal group and use its API allowance.”
- **Work team** (`work`). “Team members can see this campaign in Planning and share the API allowance. In the plugin you also need ownership or explicit permission for the campaign.”

A request for advice, a cost estimate or a preview alone does not authorize a save. Use one draft when the user requests a saved calculation. Obtain intent for changes, further drafts and additional calculations. Reuse one draft for an authorized search. Explain that replacing the roster clears the city's results. Use the latest version and your own edit lock per [routing](api-routing.md). Preserve separate confirmation for country change, deletion and takeover.

### Budget API units

Check `meter_planning_limits` before a series. Bound the search and final validation by both API windows (5 hours and 7 days). Explain the expected spend before proceeding. Each inventory page, suggestion and city calculation costs one unit. Each roster save checks its distinct IDs again. Divide the count by 100 and round up. Checking 150 IDs costs 2 units. Calculating that city adds 1 for a total of 3, excluding prior searches and other operations.

Record successful `verificationUnits` or a refusal's `error.unitsSpent` exactly once in the scenario's `units`. A refusal after that check for 150 IDs costs 2, with no calculation. Count each successful calculation and any other charges once. Keep a separate tally of work outside the scenarios. Unknown spend stays unknown. Compare the result with both windows again. Other members can spend work team units concurrently. Avoid attributing the entire difference to this task.

## Search complete programs

1. Build the eligible pool from inventory (see [inventory-requests.md](inventory-requests.md) and [inventory-budget.md](inventory-budget.md)). Deduplicate IDs, preserve warnings, exclude known inactive records and record each exclusion. Label the pool partial or screened unless it is the whole city.
2. Calculate several feasible starting programs from different rules (e.g. a `generate` suggestion, contact ranking, geographic spread), including smaller programs when only a maximum is set. Evaluate the requested Reach N+ for each **whole ID list**; never sum or average per-surface values or optimize Reach 1+ as a proxy for Reach 5+.
3. Improve promising programs with additions, removals and replacements; `boost` can propose a stronger set of the same size. Test some group replacements as well as single swaps. Do not invent an overlap matrix or treat map distance as audience overlap.
4. Before a new calculation, check its request identity against the ledger and reuse a successful identical result. After each calculation read the saved city back with `meter_planning_campaign_get` and record the attempt, its campaign ID and version, units, timestamp and result reference. Keep unavailable values and errors distinct from zero. Record why the search stopped: evaluation budget, exhausted neighborhood, unit window, failure or user interruption.
5. A changed audience, period, spot duration, OTS version, reach model, objective or eligibility pool creates a new comparison; never relabel old results. Results from the retired v4 tools are not comparable.
6. Once selection is settled, save the exact final IDs, calculate once more and read it back as the final validation. If it fails or changes the winner, keep the previous checkpoint and explain the limitation before claiming a verified recommendation. Export that same saved result using [excel-export.md](excel-export.md).

Report "best among the tested feasible programs", the requested Reach N+, count, budget status, OTS version and reach model, pool coverage, unique programs, calculation attempts, units spent and the stopping reason.

## Follow-up requests

Verify the current connection and access before reusing a brief, campaign or result. If access changes, withhold old data and discard edit and confirmation tokens. Recheck status and the authorized campaign before continuing. Reconcile uncertain writes without replay. Never equate another session's group type with the same membership.

An XLSX or presentation follow-up can reuse the authorized latest final result and exact IDs. Read back the campaign ID, version, roster and settings before export. Do not automatically restart selection or calculation. Price changes only require rebinding the cost model. Changes to audience, period, spot duration, OTS version, reach model or surfaces require new calculations. For a different N+, use that frequency from the verified result or request a new calculation. Never relabel Reach 1+ as Reach 5+.

## Local helpers

When local Python is available, use the bundled helpers with absolute artifact paths. They call nothing and do not verify backend accuracy, availability or optimality.

- [planning-result.py](../scripts/planning-result.py) reads a retained `meter_planning_campaign_get` (or calculate) result, checks it against the brief (country, dates, audience, spot duration, OTS version, reach model, saved IDs) and emits the ledger scenario and per-surface metrics:

  ```sh
  python3 /path/to/meter/scripts/planning-result.py campaign-get.json ledger.json --source-reference campaign-get.json --expected-ids submitted-ids.json
  ```

  Add `"name"`, `"purpose"` and `"units"` to its `scenario`, attach its `surface_metrics` to the same scenario, and append it to the ledger. It rejects a result whose unit labels contradict the documented units, a server-converted contact count that disagrees with thousands × 1000, and a missing Reach frequency.
- [campaign-ledger.py](../scripts/campaign-ledger.py) validates the ledger and selects the best recorded feasible program:

  ```sh
  python3 /path/to/meter/scripts/campaign-ledger.py /absolute/artifacts/campaign.json
  ```

The ledger structure (values illustrate the shape; copy the user's actual brief):

```json
{
  "schema_version": 2,
  "brief": {
    "parameters": {
      "country": "UZ", "city": "tashkent", "dateFrom": "2026-09-01", "dateTo": "2026-09-30",
      "audience": {"gender": "all", "income": ["B", "C"], "ageFrom": 18, "ageTo": 55},
      "spotDuration": 10, "otsVersion": 2, "reachModel": null
    },
    "planned_period": {"dateFrom": "2027-03-01", "dateTo": "2027-03-30", "basis": "same length and weekdays, one season earlier"},
    "objective": {"metric": "city_reach_n_plus", "frequency": 5, "contact_basis": "ots"},
    "constraints": {"max_surfaces": 80, "budget_limit": null, "currency": "UZS", "required_ids": [], "excluded_ids": []},
    "budget_mode": "estimate"
  },
  "inventory": {"eligible_ids": [101, 102], "coverage": "screened", "source_reference": "/absolute/artifacts/inventory.json"},
  "search": {"evaluation_limit": 20, "stop_reason": null},
  "scenarios": [],
  "final_scenario": null
}
```

`parameters` contains exactly these eight fields; `audience` uses the Planning fields (income as a sorted subset of A, B, C; optional `haveKids` and `urbanRural` only with OTS 2). `planned_period` is `null` unless the result is a historical analog for future dates. A scenario's `request` is `parameters` plus the ordered `surfaceIds` that were saved. Keep the historical dates there. For an analog, copy `brief.planned_period` to the budget model's `campaign.planned_period` before pricing any roster. Each scenario cost must carry the same `planned_period`. Reprice all scenarios before comparing them if the planned dates change.

For each scenario store `name`, `request`, `status` (`planned`, `ok`, `no_data`, `error`), `purpose` (`search` or `final_validation`) and optional `units`. An `ok` scenario has `campaign` (`id`, `version`) and `result` with `scope: "city"`, `frequency` and `contact_basis` matching the objective, `reach_fraction` in [0,1], positive `universe`, optional `reach_people` (Reach 1+ OTS only), optional `ots`/`lts` with `contact_units: "thousands"`, optional `measured_surfaces`, a timezone-aware `calculated_at` and `source_reference`. A failed attempt keeps a `failure` with `recorded_at` and `source_reference` and no media result. An optional `cost` follows the bound `ledger_cost` from the inventory/budget helper.

The ledger checks [calculation dates](methodology.md#periods) against UTC today for a new or planned calculation and against the recorded UTC calculation date for a saved result. The limit is 90 calendar days inclusive, with the start within 13 months and the end at least two days before calculation. Always recheck current access and dates before reusing a period for a new call.

The helper reports the methodology, period length and required period features, the best scenario with its people count (Planning Reach 1+ people when available, otherwise fraction × that result's Universe), unit totals when every attempt recorded them, and limitations such as a historical analog, a partial measurement or a partial pool. Object-key order is irrelevant; the order of surface IDs is significant. After a repeated attempt, the latest outcome for that request governs.
