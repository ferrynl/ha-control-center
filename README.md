# Home Control Center

**0.2.0-beta.6 — development foundation**

A local Home Assistant management workspace combining HA Bandwidth and Security Center Pro. Existing installations remain supported and untouched during development.

## Architecture
- One administrator ingress UI and a versioned module contract.
- Network, security, storage and health modules with independent availability.
- Separate privileged collectors; do not combine raw disk, Docker and network privileges in the web process.
- Central backup strategy with explicit migration and rollback; no automatic removal of source data.

See [ROADMAP.md](ROADMAP.md) for milestones and pinned upstream versions.

## Run tests
`python -m unittest discover -s tests -v`

The initial dashboard is a development shell, not yet a replacement for either existing app. It has no hardware access and does not report fabricated measurements.
