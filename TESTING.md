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
