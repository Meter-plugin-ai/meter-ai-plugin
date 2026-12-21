# METER metric semantics

Use these meanings and units when interpreting METER Planning results. A city result belongs to one city, period, audience, spot duration, OTS version and reach model.

- **OTS (Opportunity to See):** projected advertising contacts in the surfaces' visibility zones, repeated contacts included. City `ots` is returned in **thousands**: report contacts as the value × 1000, converting once. It is not unique people or verified views.
- **LTS (Likelihood to See):** projected contacts weighted by the likelihood of visual contact, also in **thousands** for the city.
- **Universe** is the panel population matching the city's audience, in people. For a comparable `meter_planning_universe` preview, match the city, audience, OTS version and period. OTS 2.0 measures the requested period. OTS 1.0 uses the largest daily count within the period, or across all available days when dates are omitted. Use each saved result's own Universe for Reach calculations.
- **Reach 1+** uses `reach1` for people and `reach1Pct` for the fraction of Universe. Preserve the saved estimate, including any fractional part. Only the [segment confirmation](api-routing.md#audience-segment-confirmation) uses the rounded number of people. Never substitute that count for the calculation result.
- **Reach N+:** `frequency.ots["N"]` and `frequency.lts["N"]` are fractions of Universe reached at least N times on the OTS or LTS basis. Only the keys present in the response are available; a missing key means unavailable, never zero. Multiply a fraction by 100 for percent; for people, multiply the fraction by that result's own Universe and label the count as calculated.
- **Distribution and profile.** Contact distribution, gender, income, age and optional `results.haveKids` and `results.urbanRural` shares are fractions. Preserve any `unknown` category. Optional `results.incomeBounds` supplies Planning's labels for A, B and C. Use those labels as returned, never as shares or input filters. A missing breakdown is unavailable.
- **Per-surface values:** `results.surfaces` lists `ots`, `lts` and `rating` for each saved surface. Their scale is not documented: show them as Planning values with that limitation, never convert them to contacts or derive per-surface Reach from them, even when they appear to add up to the city value.
- **Rating:** returned per surface; its scale is not documented. Do not label it GRP or percent.
- **Measured surfaces:** `total` is the number of surfaces that had data. Fewer than the saved count means a partial measurement; say so.

Never sum Reach across surfaces or across cities: the same person can see several surfaces, and a campaign summary that reports `reachAdditiveAcrossCities: false` must not be added up. Compare only results with the same audience, period, spot duration, OTS version, reach model and surface roster.

METER metrics are extrapolated from panel devices to the population. Describe them as projected or modeled. Planning calculates past periods; a result for a historical period used for future dates is an estimate by historical analog, not a forecast. There are no broadcast, share-of-voice or loop metrics.

Income groups are A, B and C (all three for all incomes); gender is all, male or female; ages 6–100. These aggregate planning dimensions provide no personal tracking, footfall, movement or visit data.

## Arithmetic verification

Check every derived number (contacts = thousands × 1000; people = fraction × Universe; percent = fraction × 100) with a calculator or code. If it cannot be checked, report the returned value and its unit instead.
