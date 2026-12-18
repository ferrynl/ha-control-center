# Test and ticket policy

Every issue has acceptance criteria. Record the exact commit, test run and remaining HAOS acceptance before closing. A passing fixture is not a physical hardware test.

## Run locally
- python3 -m unittest discover -s tests -v
- node --check control_center/app.js
- python3 tests/browser_acceptance.py (requires Playwright and Chromium)

## Current coverage
- Module isolation and explicit unknown state (#4, #5)
- Full backup sizes never attributed to apps; null versus zero; partial totals; image scope (#1)
- Direct access denied, including spoofed forwarding headers (#7)
- Mobile and desktop dashboard fixtures (#8)
- Native AMD64/ARM64 image build and non-root check (#7)

- Daily Supervisor app storage, UTC retention (90 days), restart/concurrent writes, and partial totals in the browser (#3)

Storage collection starts with the server and refreshes hourly. History persists in `/data/control-center/storage-history.sqlite3`. Set `CONTROL_CENTER_HISTORY_PATH` when testing with a different writable directory. Database-size evidence and host-mounted volume permissions require separate verification.

- Offline migration of HA Bandwidth hourly traffic and Security Center schema 3 performance history. Fixtures cover rollback, duplicates, the source remaining byte-for-byte unchanged, and dashboard rendering (#4, #5, #6).

- SMART tests use SATA and NVMe fixtures, including failed drive status, permission errors, missing binaries, timeouts, and expired snapshots. CI builds the separate worker image on AMD64 and ARM64 (#2).

Build the optional collector with `docker build --target smart-worker -t control-center-smart .`. The collector is a separate process that reads eligible block devices visible to it. Its `--output` must point to a snapshot file in a worker-owned directory shared with the web container read-only. Add `--once` for one collection or leave the worker running for five-minute snapshots. Set `CONTROL_CENTER_SMART_SNAPSHOT` to the mounted file path inside the web container. The dashboard button refreshes the stored snapshot. Real HAOS device and directory permissions are part of hardware acceptance.

- Full and partial Supervisor backups appear in a separate inventory. Tests verify archive sizes are never attributed to individual apps (#1).

- Read-only live Bandwidth view uses the six default Home Assistant sensors for today's aggregate host, OpenWrt and modem traffic. Include `homeassistant_api: true` in the HAOS app manifest for Supervisor's Core proxy and enable MQTT publishing in HA Bandwidth. Explicit unavailable values cover renamed sensors, wrong units and expired reports (#4).

## Remaining release gates
Real SMART hardware access (#2); HAOS persistence and separate database-size evidence (#3); full network and security integration (#4, #5); migration and rollback (#6); image vulnerability scanning and real HAOS installation (#7). An explicitly labeled experimental HAOS build can be published after native container, restart and vulnerability checks pass. Real HAOS acceptance remains required for promotion beyond the beta test channel.

## Connection checks for 1.0.0-rc.4

| Surface | Connection checked | Physical installation status |
| --- | --- | --- |
| Dashboard, Bandwidth and Network | Live ingress routing, imported database reads, native OpenWrt history and dashboard fallback in browser and unit tests | Native OpenWrt traffic confirmed by the operator. Restart retention still needs field evidence. |
| Performance | Linux CPU, memory and swap readout, live history, polling and imported history independently | Linux collection verified locally. RC4 behavior on the mini PC still needs confirmation. |
| Network settings and Health | OpenWrt state, modem sensor save, NextDNS details and history | OpenWrt and NextDNS had field results. Modem readings remain unavailable in the latest evidence. |
| Storage, SMART and Backups | Supervisor fixtures, missing-value handling, history, SMART failure and backup filtering | Physical SMART and current storage/backups require field verification. |
| Security | Running-image correlation, managed worker scan controls and independent diagnostics | Browser fixtures and prior field evidence. This change does not exercise the operator's worker. |
| Migration and Incidents | Active import status, historical import views, collector filters and persisted collector changes | Active imports confirmed by the operator. Restart and rollback evidence remain outstanding. |
