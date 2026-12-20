# Changelog

## 0.11.1

- Preserve source hourly timestamps and normalize them to UTC before importing.
- Deduplicate identical overlapping API periods and reject conflicting values.
- Stop cumulative imports at the first missing hour so later readings are not shifted.
- Validate every API period before a confirmed statistics reset can clear stored data.
- Convert aware API request times to Danish calendar dates, including daylight-saving transitions.
- Keep the external statistic IDs, sensor IDs, reset service, and multi-meter support unchanged.

## 0.11.0

- See the commit history for changes in the previous integration version.
