# HACS update and energy statistics rebuild

## Install or update through HACS

1. In Home Assistant, open **HACS → Integrations → ⋮ → Custom repositories**.
2. Add `https://github.com/GitrianDK/HAEloverblik` with category **Integration**. If it is already listed, keep the existing repository entry.
3. Find **Eloverblik** in HACS and install or update it. Do not install the upstream repository at the same time; both use the `eloverblik` domain.
4. Restart Home Assistant and confirm the integration loads before changing statistics.

## Rebuild one meter's external statistics

The reset is destructive after its preflight succeeds. Make a full Home Assistant backup first. Do not delete Recorder statistics manually or edit the database.

1. Confirm Eloverblik is returning historical hourly data and note the current Energy dashboard totals.
2. Open **Developer tools → Actions** and select `eloverblik.reset_statistics`.
3. Select the matching **Eloverblik Energy Statistic** entity. For a single meter the entity can be omitted; with multiple meters, select exactly the meter to rebuild.
4. Set `confirm` to `true` and run the action once.
5. If the action reports invalid, missing, or unavailable data, stop. The preflight preserves the existing statistics in those cases.
6. If it completes, check the entity's statistic ID and inspect the Energy dashboard over several days, including the dates around midnight and any daylight-saving change.

The reset verifies that each returned period contains all expected hourly positions and quantities, and rejects conflicting duplicates or gaps in the resulting series before clearing. It cannot prove that the API returned every expected day if it omits an entire period without reporting that omission. The operation also cannot roll back a Recorder or API failure after the clear has completed. Keep the backup until the rebuilt history has been reviewed.

Do not run the reset against production history unless the backup is available and the returned API history has been checked for the required date range.
