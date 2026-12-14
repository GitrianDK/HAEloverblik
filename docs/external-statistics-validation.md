# External energy statistics – validation and operations

## Purpose
This fork imports Eloverblik hourly consumption as **external** Home Assistant Recorder statistics rather than statistics attached to a sensor without a state class.

## Implementation
- `async_add_external_statistics` with source `eloverblik`.
- Unique statistic ID `eloverblik:<metering_point>_energy`.
- Incremental imports look up the latest sum using the external statistic ID.
- Statistic records use timezone-aware timestamps.
- Reloading/removing the entity no longer clears its statistics.

The sensor `sensor.eloverblik_energy_statistic` remains available for display, but **do not use that sensor as the Energy dashboard's consumption source**. Select the external statistic (chart icon, source Eloverblik) instead.

## Manual validation – 2026-12-14, Home Assistant Core 2026.12.2
Reported from the running installation with the patched `sensor.py`:
- Integration initialized and Eloverblik API returned responses.
- External statistic appeared in the Energy dashboard source picker.
- Energy dashboard accepted the external source without the previous unexpected-state-class warning.
- 2026-12-08 total: **23.06 kWh**; hourly distribution included **06:00–07:00 = 0.31 kWh**, and the prior erroneous **231.05 kWh** spike was absent.
- Home Assistant Repairs showed **no pending repairs**.

**Not yet verified:** subsequent unattended incremental imports after Eloverblik publishes consumption data later than 2026-12-08, and compatibility with future Home Assistant releases. API responses for newer dates currently contained no usable TimeSeries.

## Deployment and rollback
- A full Home Assistant backup is recommended before switching repositories or deploying an update.
- When switching to this fork in HACS, ensure there is only one installed integration with domain `eloverblik`; avoid installing upstream and fork side by side.
- The patched code was initially tested by replacing `/config/custom_components/eloverblik/sensor.py`; a backup was kept as `sensor.py.original`.
- If reverting, restore the original file and restart Home Assistant. The external statistic remains in Recorder unless removed through the Home Assistant UI. Re-select the appropriate Energy dashboard source.
- Historical data may be re-imported if external statistics are removed. Do not edit the Recorder SQLite database directly.

## Outstanding
- Confirm unattended import resumes when Eloverblik publishes newer hourly data.
- Recheck Repairs after the next Recorder processing cycle.
- Confirm HACS tracks this fork before any future updates.
