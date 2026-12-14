# HAEloverblik – Home Assistant integration

Maintained fork of [CruentusRosa/HAEloverblik](https://github.com/CruentusRosa/HAEloverblik), with Home Assistant compatibility fixes and additional maintenance tools.

## Features

- Eloverblik consumption and tariff sensors, including hourly consumption when the Eloverblik API publishes it.
- External hourly energy statistics for the Home Assistant Energy dashboard.
- Automatic statistics refresh throttled to a six-hour interval.
- Manual statistics reset and historical re-import, with a data-availability preflight.

## Installation

In HACS, add `GitrianDK/HAEloverblik` as a custom integration repository and install it. Restart Home Assistant, then add **Eloverblik** under **Settings → Devices & services** and configure the refresh token and metering point(s) as prompted.

**Important:** Do not install the upstream repository and this fork simultaneously. HACS uses the same `eloverblik` integration domain for both. If switching sources, back up Home Assistant and uninstall the previous source before installing this fork.

## Energy dashboard

Select **Eloverblik Energy Statistic** as the grid consumption source. This sensor is backed by an external Recorder statistic ID of the form `eloverblik:<metering_point>_energy`. The external statistic is distinct from the ordinary sensor's own historic statistic ID.

Eloverblik consumption data can be delayed. No hourly data in an API response does not necessarily mean the integration is broken.

## Reset external statistics

Under **Developer tools → Actions**, select **Reset external energy statistics** (`eloverblik.reset_statistics`). Select the Eloverblik Energy Statistic sensor (preselected for the default single-meter entity) and enable **Confirm destructive reset**.

The action:
1. Fetches and checks that at least some historical hourly data exist **before** deleting the old external statistic.
2. Clears only the selected meter's external statistic.
3. Reimports the fetched hourly data and checks Recorder for a resulting statistic.

When exactly one statistics sensor is configured, the action can also infer the meter if the entity field is omitted. For multiple meters, select the appropriate sensor. YAML callers can alternatively specify `metering_point` (not together with `entity_id`).

**Warning:** This is a destructive maintenance operation. A successful preflight only confirms that *some* hourly points exist; it does not yet verify completeness across the full historical range. Back up Home Assistant before running it. If the rebuild fails after deletion, reload the Eloverblik integration to retry normal historical import. Do not repeatedly reset to troubleshoot API delays.

The ordinary six-hour throttling is preserved; only the explicitly confirmed reset bypasses the hourly API throttle.

## Maintenance and verification

- The feature was manually tested on Home Assistant 2026.12.2 on 2026-12-14.
- The Energy dashboard showed 23.06 kWh for 2026-12-08 after reset without an additional Home Assistant restart.
- The obsolete `sensor.eloverblik_energy_statistic` long-term statistic was removed using Home Assistant's repair flow to resolve a missing state-class warning.
- Automatic ingestion of *newly published* hourly data remains to be verified over time.

The GitHub Actions workflow checks Python syntax and service YAML shape; it does not provide an end-to-end Home Assistant test.

## Credits and license

Original integration by CruentusRosa and contributors. See [LICENSE](LICENSE) for licensing.
