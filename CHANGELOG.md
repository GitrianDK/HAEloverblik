# Changelog

## 0.11.3

- Log successful integration initialization at INFO.
- Log API responses without available time series at DEBUG because delayed meter data is expected.

## 0.11.2

- Use Python's non-blocking zoneinfo implementation for Danish date boundaries.
- Reuse valid annual data cache entries and isolate them by metering point and calendar year.
- Reduce normal API request, response, and date-adjustment messages to DEBUG.
- Keep existing statistics when delayed hourly data is not yet available.

## 0.11.1

- Preserve source hourly timestamps and normalize them to UTC before importing.
- Deduplicate identical overlapping API periods and reject conflicting values.
- Stop cumulative imports at the first missing hour so later readings are not shifted.
- Validate every API period before a confirmed statistics reset can clear stored data.
- Convert aware API request times to Danish calendar dates, including daylight-saving transitions.
- Keep the external statistic IDs, sensor IDs, reset service, and multi-meter support unchanged.
