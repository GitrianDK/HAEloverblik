# Reset external energy statistics

## Current implementation (Home Assistant 2026.12.2)

The integration exposes the manual action `eloverblik.reset_statistics`. The service is registered during config-entry setup, and the active statistic sensor is looked up from the in-memory meter registry.

### Inputs

- `entity_id` (optional): a currently registered Eloverblik Energy Statistic sensor. The UI defaults to `sensor.eloverblik_energy_statistic` for the common single-meter installation; this is a **static** UI default.
- `metering_point` (optional, YAML): configured meter ID, alternative to `entity_id`.
- `confirm: true` (required).
- Exactly one of `entity_id` or `metering_point` must be supplied when multiple meters exist. With exactly one active statistic sensor, both can be omitted.

The entity selector filters by integration and sensor domain; other Eloverblik sensors can still appear in the dropdown, but server-side validation rejects them.

### Reset sequence

1. Acquire the per-sensor asynchronous lock and await Recorder's queue.
2. Fetch historical hourly data via the **unthrottled** API method, only for this explicitly confirmed reset.
3. Require valid hourly data, complete positions and quantities in every returned period, no conflicting duplicates, and no gaps in the resulting series. If validation fails, abort **without clearing existing statistics**.
4. Clear `eloverblik:<metering_point>_energy` through Recorder and await queue completion.
5. Import the fetched series as external statistics, await Recorder, then query the latest statistic.
6. Report failure if no statistic is found; otherwise update the sensor value and log completion.

Scheduled statistics updates retain the six-hour throttle. Removing or reloading a sensor does not delete its external statistics.

### Verified behavior (2026-12-14)

- Initial manual resets cleared the statistic but did not repopulate it because the hourly API method was separately throttled.
- Bypassing the hourly throttle for resets enabled historical API requests.
- The final preflight-first implementation was invoked without an error, and the Energy dashboard showed **23.06 kWh** on **2026-12-08**, with no midnight doubling, without a post-reset restart.
- The old ordinary sensor statistic was deleted using the Home Assistant repair flow; no repairs remained.
- The latest reset completion log was not captured in the provided excerpt; the successful action and dashboard are the functional evidence.

### Remaining limitations

- Preflight validates returned periods and the continuity of returned points. It cannot detect a whole omitted day or period when the API does not report it.
- Recorder and API failures *after* clearing may leave a partially restored statistic.
- Automatic import of future hourly data has not yet been observed across a new data publication cycle.
- Python compilation and YAML parsing CI checks are not full integration tests.

Do not remove these caveats until independently verified.
