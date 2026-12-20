# GitrianDK fork maintenance

## Ownership and attribution

- Current maintainer and Home Assistant manifest codeowner: [GitrianDK](https://github.com/GitrianDK).
- Direct upstream fork: [CruentusRosa/HAEloverblik](https://github.com/CruentusRosa/HAEloverblik).
- Earlier original project: [JonasPed/homeassistant-eloverblik](https://github.com/JonasPed/homeassistant-eloverblik).
- The existing [Apache 2.0 LICENSE](../LICENSE) and original contributor attribution in [NOTICE](../NOTICE) are retained. Maintaining this fork does not transfer the original copyright.

## Repository metadata

- Home Assistant domain: `eloverblik` (unchanged for compatibility).
- Manifest documentation and issue tracker: `GitrianDK/HAEloverblik`.
- Manifest codeowner: `@GitrianDK`.
- HACS custom repository: `GitrianDK/HAEloverblik` (integration).
- Never install the upstream and this fork simultaneously; both provide the same integration domain.

## Version and release workflow

1. Make changes on a feature branch; keep `main` releasable.
2. Run GitHub Actions Python syntax and service YAML checks; add integration-level tests as feasible.
3. Review a pull request before merging into `main`.
4. Update `custom_components/eloverblik/manifest.json` when releasing a new version.
5. Create a GitHub release/tag from `main` (e.g. `v0.11.0`) with a changelog and known limitations.
6. Verify HACS resolves the fork's release and Home Assistant still loads it after installation.

## Current functionality and limitations

See [reset-external-statistics.md](reset-external-statistics.md) for reset service details and [hacs-statistics-rebuild.md](hacs-statistics-rebuild.md) for HACS update and rebuild steps. Reset preflight rejects incomplete returned periods and timeline gaps, but cannot prove completeness if the API omits a whole period. The automatic ingestion of newly published data still requires observation.

## Maintenance backlog

- Add automated integration tests for Recorder statistics, reset lifecycle, multiple metering points, and failure paths.
- Verify unattended hourly ingestion and six-hour throttling over time.
- Review historical `TASKS.md` and upstream documentation separately rather than rewriting the original project history.
- Review any stale-action settings and issue workflows for the fork.
- Keep upstream credits and legal notices intact.
