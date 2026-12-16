# Home Control Center

**Current experimental release: [0.2.0-beta.21](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.21)**

A local Home Assistant management workspace combining HA Bandwidth and Security Center Pro. Existing installations remain supported and untouched during development.

## Architecture
- One administrator ingress UI and a versioned module contract.
- Network, security, storage and health modules with independent availability.
- Separate privileged collectors; do not combine raw disk, Docker and network privileges in the web process.
- Central backup strategy with explicit migration and rollback; no automatic removal of source data.

See [ROADMAP.md](ROADMAP.md) for milestones and pinned upstream versions.

## Run tests
`python -m unittest discover -s tests -v`

Use [the history migration guide](MIGRATION.md) to preview measurements from HA Bandwidth and Security Center Pro exports. Live integrations and hardware access are under development.
