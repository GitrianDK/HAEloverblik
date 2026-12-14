# Reset external energy statistics – implementation specification

Status: design verified against Home Assistant Core 2026.12.2 Recorder source; executable reset service NOT yet deployed.

## Verified API
`homeassistant.components.recorder.statistics.clear_statistics(instance, statistic_ids)` deletes metadata and associated statistics for the supplied IDs. It is a synchronous function using Recorder's database session and must run through the Recorder executor, **not** on the event loop.

The only permitted ID is `eloverblik:<configured_metering_point>_energy`, derived from an existing config entry, never arbitrary user input.

## Service contract (planned)
`eloverblik.reset_statistics` with `metering_point` (required) and `confirm: true` (required).

- Validate the requested meter belongs to a configured Eloverblik entry.
- Serialize reset and scheduled statistics updates with a per-meter lock.
- Pause updates and clear the external statistics with the Recorder executor.
- Ensure all queued Recorder imports have completed before deleting (otherwise a pending import can recreate stale data).
- Clear the in-memory cumulative total, and trigger a full historical import from 2025-01-01.
- Report failure if no usable TimeSeries are returned; do not claim success merely because the API returned an HTTP response.
- Do not delete any other Recorder statistics or any ordinary sensor entity.
- Never clear statistics on entity reload/unload.
- Log meter ID, start/end and count of imported hours, without logging credentials.

## Important diagnosis before reset
On 2026-12-14, the Energy dashboard showed 46.12 kWh on 2026-12-08 instead of 23.06 kWh; an anomalous 23.3 kWh appeared in the first hour. This happened after a HACS repository switch, but its root cause is not yet proven. A reset is a controlled recovery, not proof that the underlying incremental-import logic is correct.

## Acceptance criteria
1. Only the selected external statistic is removed.
2. The service refuses an invalid meter or missing confirmation.
3. No concurrent import occurs during reset.
4. Fresh import produces 23.06 kWh on 2026-12-08 and no large midnight spike.
5. Subsequent unattended updates are idempotent and do not duplicate data.
6. No unexpected-state-class repair appears.

Do not deploy or invoke the reset service until the concurrency and Recorder queue behavior have been verified against the installed HA version.
