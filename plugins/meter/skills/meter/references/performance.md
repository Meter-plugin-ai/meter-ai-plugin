# Response times

METER Planning requests are synchronous; there are no background jobs to poll. The documented limits are:

- Lookups and campaign changes complete within 60 seconds.
- Calculation, suggestions (`generate`, `boost`) and conversion can take up to 4 minutes per request. A campaign calculation calculates all its cities in one request.

The connected tools wait accordingly; a client or proxy may still stop earlier. Several calculations plus file creation take longer than one request; estimate from the number of calls, not from lookup timings. Earlier v4 measurements do not apply to METER Planning.

If a calculation times out, do not repeat it unchanged automatically. Read the campaign with `meter_planning_campaign_get`: the result may already be saved. Report which step failed and keep earlier valid results. A timed-out segment export is never repeated; check delivery with the user. Fast errors, unavailable values or empty results are not successful calculation timings.
