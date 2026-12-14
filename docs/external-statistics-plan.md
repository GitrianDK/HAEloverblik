# External energy statistics – implementation plan

Status: design only; not yet deployed or validated against Home Assistant Core 2026.12.2.

## Problem
The existing `sensor.eloverblik_energy_statistic` has no `state_class`, by design since 0.10.2. The integration imports statistics under `source=recorder` and `statistic_id=self.entity_id`. Home Assistant's Energy dashboard flags this as an unexpected state class.

## Proposed change
- Use `async_add_external_statistics` with `source=eloverblik` and a unique `eloverblik:<metering_point>_energy` statistic ID.
- Update the latest-statistic lookup to use the same external ID.
- Keep the regular sensor entity separate from the external statistic ID.
- Avoid deleting historical statistics on ordinary entity removal/reload.
- Preserve the existing data-fetch window, chronological sorting and cumulative sum calculation.
- Verify API signatures and statistic metadata against HA Core 2026.12.2 **before changing executable code**.

## Migration and validation
1. Keep a full HA backup. Do not edit SQLite directly.
2. Remove the old grid-consumption source from the Energy dashboard.
3. Remove only obsolete `sensor.eloverblik_energy_statistic` long-term statistics using the HA UI (user has indicated historical data can be discarded).
4. Deploy the feature branch only after code review and syntax checks.
5. Verify the new `eloverblik:` statistic ID is available in the Energy dashboard; select it instead of the legacy sensor.
6. Confirm 2026-12-08 totals ~23.061 kWh, no 231.05 kWh spike, and no new repairs.
7. Verify later incremental imports when Eloverblik publishes data after 2026-12-08.

## Risks
- HACS may overwrite local modifications unless the fork is selected as the repository.
- The API response can omit recent days; an API response is not proof of imported statistics.
- Changing statistic IDs leaves the old ID behind unless cleaned up separately.
- Multiple metering points must never share the same statistic ID.

No changes to the running Home Assistant installation are made by this document.
