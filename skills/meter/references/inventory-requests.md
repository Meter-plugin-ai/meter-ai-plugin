# Inventory scope and requests

METER Planning returns sellable surfaces per city. A country-wide request such as «Сколько цифровых экранов в Узбекистане?» is a valid business request; translate it into city requests while retaining its national scope.

## Geography

- Every directory call names the country: `country` for `meter_planning_cities`, `countryCode` for Universe, points of sale, facets and the surface tools. A city ID alone is not enough.
- `meter_planning_countries` lists the countries available to the connection. `meter_planning_cities` lists a country's canonical city IDs (lowercase, e.g. `tashkent`) with their OTS settings. Use these IDs exactly; never guess, translate or use a country name as a city.
- For a country-wide question, list the country's cities and answer city by city. `meter_planning_facets` is free and returns the filter values and counts of sellable inventory for one city; sum them across all listed cities for a national count and say which cities were included. Do not silently replace the country with its capital or with "major cities".

## Retrieving surfaces

- `meter_planning_surfaces_query` returns one filtered, sorted page (page from 1, `pageSize` up to 500) and costs one unit per page. Prefer facets for counts and narrow filters for lists. Continue to the next page only while needed and say how many pages (units) a complete list needs.
- `meter_planning_surfaces_geo` returns all sellable surfaces of a city in one response for one unit. Use it for maps or a local selection over the whole city.
- `meter_planning_surfaces_resolve` validates up to 5000 known METER IDs (one unit per 100 IDs) and lists missing IDs. Use it for imported lists before saving them to a campaign. Saving a roster with `meter_planning_leg_put` runs the same check itself and spends the same units (reported as `verificationUnits`).
- Check the shared allowance with `meter_planning_limits` before many paid pages.

Use returned IDs and metadata (city, address, type, size, side, operator, digital flag, coordinates). Keep different sides with distinct IDs. Do not equate surfaces, screens and physical constructions without an authoritative grouping key. Retain source warnings in every later table. A sellable record still does not confirm that a placement can be booked for given dates. When a request shows a few records, label it a sample of one page.

## Errors

- An unavailable country or city is a scope limitation of the connection: say which one, do not switch to another country or city.
- A response that is too large requires narrower filters or a smaller page; repeat completed pages only once.
- An exhausted unit window returns the reset time; wait until then or ask the user how to proceed. Do not loop.
- A successful `meter_status` proves the connection is ready; it does not validate every city or tool.

Describe an argument correction as a corrected request, not as repaired sign-in, changed permissions or a server change. For other failures see [diagnostics.md](diagnostics.md).
