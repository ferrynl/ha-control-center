# Beta 6 release gates

- Native web and SMART container acceptance on amd64 and aarch64.
- Native database, Docker and CVE worker builds and CLI smoke checks on both architectures.
- Database worker read-only fixture mount and output verification on both architectures.
- Verify vulnerability scans of every published image, including worker dependencies.
- Verify HAOS manifest permissions and separate worker deployment; never give the web process the Docker socket.
- Confirm real SMART, OpenWrt and Zyxel connectivity, including TLS and credentials.
- Validate migration, restart, rollback and restoration with a real backup; preserve original apps.
- Publish immutable tested images and update HA-apps only after release gates pass.

Worker build checks do not prove host permissions, scanner database availability or actual HAOS integration.

## Installation acceptance
The current non-root image requires a preprovisioned private directory owned by UID/GID 10001 (0700). A fresh root-owned HAOS-style bind mount is explicitly tested to fail closed, not treated as an install success. Native tests also exercise both legacy import formats, stopped-container backup/archive and restoration, and rollback visibility. These synthetic tests do not validate Supervisor's real backup/restore or device access. Automatic HAOS provisioning is still a release blocker; do not publish this image as a plug-and-play update until solved.

## Scoped bootstrap candidate
The default image remains non-root. A runtime explicitly started with UID 0 and CHOWN, SETUID, SETGID can provision only its private history directory using no-follow directory descriptors. It then drops groups and UID/GID, verifies identity and enables no-new-privileges before serving ingress. Native acceptance tests exercise fresh root-owned storage and reject symlinks. No Trivy exemption is added. Supervisor support for selecting this startup identity is not yet demonstrated; packaging and real HAOS installation remain blockers.

## HAOS release candidate 0.2.0-beta.6.1
Supervisor source apps/app.py creates the private data directory with mkdir, and docker/app.py does not override image user. A separate Dockerfile.haos wrapper therefore explicitly starts with UID 0 to perform the already-tested bounded bootstrap, then checks zero permitted/effective/ambient capabilities and UID/GID 10001 before serving ingress. The generic web and all workers stay non-root. Tests exercise the actual wrapper default, not a --user override. The wrapper has no Docker socket or extra host privileges. The static root-user finding DS-0002 is expected and intentionally not suppressed; security policy review is required before merge if it blocks CI. Both release images must pass the same native bootstrap, restart, backup and high/critical vulnerability scans. New immutable version 0.2.0-beta.6.1 prevents overwriting the existing beta.6 images. Real Supervisor/hardware acceptance remains outstanding; no catalog promotion before candidate images are verified.

Restart fix: inspect existing private directory metadata without DAC_OVERRIDE while root, then reopen and verify under the service UID. Native tests wait for and verify the restarted ingress service. DS-0002 still blocks the root-bootstrap wrapper; no suppression or bypass is introduced. A narrowly scoped accepted-risk decision or alternative Supervisor-supported provisioning is required before publication.

## Final release gate
Publication is explicitly dispatched on main only after all four push workflows (foundation, source security, CodeQL, quality) have succeeded on the exact revision. The source-security DS-0002 finding is still reported and blocks release. Native acceptance additionally launches the wrapper with Docker default capabilities, verifies the application process's UID/GID, effective/permitted/ambient/inheritable capabilities and no-new-privileges through procfs. This is a Docker approximation, not a real Supervisor integration test. Supervisor's root-owned private mount cannot be initialized by the generic nonroot image without external provisioning. Do not mask the static finding or publish an image that cannot initialize on a fresh install.

## Explicit owner approval (13 December 2026)
CC-SEC-001 is approved for the exact HAOS wrapper only; see SECURITY_EXCEPTIONS.md. This supersedes the earlier pending policy decision. Full raw findings remain visible in SARIF, all other high/critical findings block publication, and actual native privilege-drop tests remain required. Real HAOS acceptance and catalog update remain pending.

## Security and release quality

The latest published beta is [beta 33](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.33). Its [image publication](https://github.com/ferrynl/ha-control-center/actions/runs/50144421339) passed on AMD64 and ARM64. The app catalog tested worker startup on [both native architectures](https://github.com/ferrynl/ha-apps/actions/runs/50144821549).

The maintainer accepted closure of all seven tracking issues. The table preserves the evidence and the checks that were not independently observed.

| Ticket | Evidence available | Checks not independently observed |
| --- | --- | --- |
| [#5](https://github.com/ferrynl/ha-control-center/issues/5) | Independent runtime, CVE and imported observation views. Imported history chart and bounded aggregate JSON are covered by automated acceptance. | Import an existing Security Center report through physical HAOS ingress, inspect its history and download diagnostics. |
| [#54](https://github.com/ferrynl/ha-control-center/issues/54) | Physical HAOS showed 410 packages for the matched companion worker image. Beta 33 displays original scan dates and preserves matching evidence. | Scan Home Control Center Beta itself and record the coverage count, matching running image and evidence date. |
| [#69](https://github.com/ferrynl/ha-control-center/issues/69) | Supervisor-managed worker ran on physical HAOS. The catalog verifies native bootstrap and restart under Docker. | Verify UI-only installation, update and restart under Supervisor, then confirm that the web app reads the shared evidence. |
| [#74](https://github.com/ferrynl/ha-control-center/issues/74) | Physical HAOS ran selected targets. Automated tests cover cancellation and confirmed clearing. | Cancel an active selected scan and verify that prior evidence remains. With approval to clear the saved results, confirm clearing and verify an empty result. |
| [#77](https://github.com/ferrynl/ha-control-center/issues/77) | Beta 31 fixed the worker home directory. Beta 33 distinguishes Docker image access failures and preserves fresh same-image evidence after a failed retry. | Retest Music Assistant and AdGuard Home using the beta 33 worker and record both outcomes. |
| [#63](https://github.com/ferrynl/ha-control-center/issues/63) | NextDNS TLS hardening shipped in beta 26. The [root-bootstrap alert disposition](SECURITY_EXCEPTIONS.md#code-scanning-alert-3) documents accepted risk and retains raw scanner evidence. | Verify both alert states in GitHub Code Scanning. The available integration returns HTTP 403. |
| [#16](https://github.com/ferrynl/ha-control-center/issues/16) | Main has strict PR checks and CodeQL enforcement. Dependabot update runs and the Security First workflow have succeeded. Engineering Quality includes a coverage floor. | Verify dependency graph, Dependabot alert and security-update settings, secret scanning and push protection in repository settings, and confirm the Security and Quality views. Alert APIs return HTTP 403. |

## Version 1.0 acceptance

The maintainer requested stable publication of 1.0.1. The release uses the current app identifier for an in-place upgrade and requires native AMD64 and ARM64 image, bootstrap, migration and vulnerability checks. Physical follow-up in the table remains outstanding where noted. Keep both source apps installed during validation. Retain the original exports and a usable backup, and test rollback and restore in a separate HAOS instance or a planned maintenance window. Share screenshots and small summaries with IP addresses, device identifiers, names, credentials and other sensitive values removed where appropriate.

| Ticket | Current evidence and remaining work | Field evidence to provide |
| --- | --- | --- |
| [#1](https://github.com/ferrynl/ha-control-center/issues/1) | Separate app, layer and whole-backup accounting; growth compares only complete daily endpoints. | Compare one app row, its image/layer coverage and the Backups view on HAOS. |
| [#2](https://github.com/ferrynl/ha-control-center/issues/2) | The isolated SMART collector and diagnostic states are tested. Actual disk and permission coverage are pending. | Run Check collector status on the physical mini PC and record the reason, device count and measurement timestamp. |
| [#3](https://github.com/ferrynl/ha-control-center/issues/3) | Local history and database-only measurements distinguish missing evidence from zero. | Compare one app across two collection dates and confirm its history is still visible after restart. |
| [#4](https://github.com/ferrynl/ha-control-center/issues/4) | WAN totals, observed devices, app drill-down and DNS measurements are available. Topology and direct ICMP are outstanding. | Compare one dated live HA Bandwidth row and an imported day with the matching Control Center views. |
| [#6](https://github.com/ferrynl/ha-control-center/issues/6) | Read-only sources, bounded imports and fixture rollback exist. The supported settings and recovery workflow needs field acceptance. | Preview both sources, record supported row counts and exclusions, and confirm saved settings, rollback and restore. |
| [#8](https://github.com/ferrynl/ha-control-center/issues/8) | Four-width automated browser coverage. | Open Dashboard, Network, Storage and Settings through HAOS Ingress on desktop and mobile, and report layout or navigation problems. |
| [#23](https://github.com/ferrynl/ha-control-center/issues/23) | Persistent DNS and collector history exist. Direct ICMP remains an implementation item. | Record NextDNS results and check that Health history remains available after restart. |
| [#24](https://github.com/ferrynl/ha-control-center/issues/24) | Current and historical collector changes can be filtered. Sanitized app and router log history and cross-source incident correlation are outstanding. | If available, describe a specific incident and its time range. Share sanitized context only. |
| [#26](https://github.com/ferrynl/ha-control-center/issues/26) | A new synthetic benchmark verified 2,500,000 destination rows and totals from a 403,173,376-byte SQLite source. Server-side cancellation and support for the exact field schema remain pending. | Preview the real large backup and share table names, row counts, exclusions, duration and any error. Keep the backup under your control. |
| [#36](https://github.com/ferrynl/ha-control-center/issues/36) | Beta 14 field evidence confirms an earlier import. Latest continuity and safe cutover require a new check. | Compare the imported date range to new samples, restart, and verify rollback/restore before switching off either source collector. |
| [#56](https://github.com/ferrynl/ha-control-center/issues/56) | OpenWrt, direct Zyxel and Home Assistant WAN sensor settings are implemented. The browser test covers saving modem sensors. | Confirm settings persist after restart and record successful router and modem measurements. Keep credentials local. |
| [#82](https://github.com/ferrynl/ha-control-center/issues/82) | Operator workflow proposals. Their implementation is planned separately from the acceptance of existing 1.0 functionality. | No device acceptance required for the proposals. |
| [#92](https://github.com/ferrynl/ha-control-center/issues/92) | Release and stable promotion tracker. | Confirm an Ingress smoke test, preserved history on restart, storage and network results, and rollback on physical HAOS. |

Record known scope gaps and the maintainer's release decision explicitly before promoting a stable version. A synthetic benchmark and fixture tests establish regression coverage; field acceptance requires results from the actual integration.
