# Beta 6 integration roadmap

## Source baselines
- HA Bandwidth 0.30.6: ferrynl/ha-bandwidth@96e6e335b78fa1f2a7fe80739b79c8535a6181df
- Security Center Pro 0.2.0-beta.5: ferrynl/Security-Center@6c880b80ee3d09983f7a37bb18cc98f77b7e3eef

## Integration milestones
1. Module contract, local dashboard shell, explicit unknown/disabled states and CI.
2. Port network traffic, OpenWrt/Zyxel, NextDNS and device topology as isolated collectors.
3. Port runtime security, CVE evidence, logs, performance, backup and SMART modules; preserve unprivileged ingress.
4. Versioned migration from copies of existing SQLite and JSON histories; validate schema, integrity, counts, disk space and rollback before enabling writers.
5. Native AMD64/ARM64 builds, dependency and image scans, browser/mobile tests, real HAOS validation, then opt-in test channel in ha-apps.

## Release constraints
Never run duplicate MQTT discovery publishers or router probes by default. Never share raw credentials with the UI or exports. Do not mount Docker socket or raw disks into the web process. Keep upstream apps and Security Center Core intact. No migration or destructive action without explicit administrator initiation.

## 13 December 2026: beta 14 HAOS milestone
Both history previews passed on real HAOS and operator confirmed imports complete. Bandwidth: 2,726,026 supported rows, 4.59 TiB RX / 2.23 TiB TX, compacted source 330.21 MiB to imported 212.77 MiB. Security: 1,473 performance rows and 35 observations. Unknown tables excluded. See #6, #26 and #36. Next: settings, history continuity, restart/rollback, source status refresh and safe cutover; keep originals installed until acceptance.
