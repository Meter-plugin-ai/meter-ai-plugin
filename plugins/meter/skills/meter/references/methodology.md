# OTS versions, reach models and periods

METER Planning publishes the available settings per city. `meter_planning_cities` returns, for every city, `ots.default` and `ots.versions` (1 and/or 2) and, where offered, `reach.default` and `reach.options` (each `{model, version}`). These lists, not a country table or the retired v4 methods, decide what can be calculated.

## Choose the setting

- With no request from the user, keep the city default. A new city in a campaign starts with it, so no extra call is needed.
- An explicitly requested OTS version or reach model must appear in that city's lists. Changing a city to a non-default OTS version needs the `ots_switch` feature; choosing a non-default reach model needs `ots_model_switch`. Apply it with `meter_planning_leg_update` (destructive: it resets that city's results) and calculate again.
- A reach model applies to OTS 1 only. `haveKids` and `urbanRural` audience filters need OTS 2.
- If a requested setting or feature is unavailable, say so and keep the request unanswered or offer the default as a separately labelled alternative. Never substitute it silently.
- OTS 1 and OTS 2 are METER Planning settings. Do not describe them as the retired "legacy" and "New OTS" methods or compare them with earlier v4 results.
- Compare only results with the same OTS version, reach model, audience, period and spot duration.

Optional local check, when Python is available, using the retained `meter_planning_cities` result:

```sh
python3 <installed-skill-directory>/scripts/calculation-routing.py cities.json tashkent --ots-version 1 --reach-model legacy:legacy-v4 --feature ots_switch
```

Pass each feature reported by `meter_planning_me` with `--feature` (or `--no-features` when it reported none). The output shows the selected setting, whether a city update is needed, required and missing features and blocking reasons. It calls nothing and grants nothing.

## Periods

- Calculation periods are inclusive, up to 32 days. `long_period` allows up to 90 days and `year_period` up to 366.
- `dateTo` must be at least two days before today (UTC). `dateFrom` must be within the last 13 months unless the connection has `full_history`.
- There is no forecast. For a future campaign, choose a comparable recent historical period with the same length and weekday pattern, calculate it, and report it as an estimate by historical analog with both the calculated and the planned period. Record the planned period in the ledger brief.
- Conversion measurement opens 14 days after the campaign's `dateTo`.

## Audience

`gender` is `all`, `male` or `female`; `income` is a nonempty subset of `A`, `B`, `C` (all three for all incomes); `ageFrom` and `ageTo` are within 6–100. Preserve the user's audience exactly; do not widen it to recover a result.
