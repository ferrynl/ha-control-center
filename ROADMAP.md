# Home Control Center roadmap

## Version 1.0

[1.0.4](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.4) is the current stable release. The first stable release, 1.0.1, completed [#92](https://github.com/ferrynl/ha-control-center/issues/92). Both history imports, live OpenWrt accumulation and the selected Zyxel WAN sensors have been confirmed on physical HAOS.

## Open work

| Ticket | Remaining work |
| --- | --- |
| [#6](https://github.com/ferrynl/ha-control-center/issues/6) | Finish migration settings and recovery acceptance for both source apps. |
| [#26](https://github.com/ferrynl/ha-control-center/issues/26) | Verify the large source schema and coverage, and finish migration progress and cancellation. |
| [#112](https://github.com/ferrynl/ha-control-center/issues/112) | Retire the migration tools in early 2027 after confirming outstanding transfers and continued access to imported history. |
| [#4](https://github.com/ferrynl/ha-control-center/issues/4) | Verify native live app, IP and device traffic on physical HAOS and complete remaining network topology and attribution coverage. [#122](https://github.com/ferrynl/ha-control-center/issues/122) restores access to available imported breakdowns. |
| [#23](https://github.com/ferrynl/ha-control-center/issues/23) | Add direct network ping measurements and verify retained health history on physical HAOS. |
| [#24](https://github.com/ferrynl/ha-control-center/issues/24) | Add sanitized router and app log history and cross-source incident correlation. |
| [#1](https://github.com/ferrynl/ha-control-center/issues/1) | Verify per-app storage, Docker layers and backup accounting against an actual HAOS installation. |
| [#2](https://github.com/ferrynl/ha-control-center/issues/2) | Ship the optional SMART companion, then verify device discovery and measurements against physical disks. |
| [#3](https://github.com/ferrynl/ha-control-center/issues/3) | Publish the optional database worker and verify PostgreSQL or SQLite file measurements and their retention across restart on physical HAOS. |
| [#104](https://github.com/ferrynl/ha-control-center/issues/104) | Review the individual Semgrep findings against the scanned revision. Report import and the advisory workflow are shipped. |
| [#82](https://github.com/ferrynl/ha-control-center/issues/82) | Define scope and acceptance criteria for the proposed operator workflows below. |
| [#156](https://github.com/ferrynl/ha-control-center/issues/156) | Add dedicated NextDNS per-device analytics, secure API integration, profile and DoH health monitoring, alerts and Bandwidth correlation. High priority; release milestone TBD; physical HAOS/OpenWrt acceptance required. |

## Completed work

- [x] Record maintainer acceptance of the consolidated physical HAOS follow-up. [#36](https://github.com/ferrynl/ha-control-center/issues/36)
- [x] Record maintainer acceptance of native OpenWrt WAN refresh, access to imported traffic and restart retention. [#96](https://github.com/ferrynl/ha-control-center/issues/96)

- [x] Make NextDNS IPv6 probes optional in 1.0.2. [#115](https://github.com/ferrynl/ha-control-center/issues/115)
- [x] Ship the responsive and focused dashboard in 1.0.1. [#8](https://github.com/ferrynl/ha-control-center/issues/8), [#109](https://github.com/ferrynl/ha-control-center/issues/109)
- [x] Ship and verify OpenWrt and Zyxel sensor-mode readings on physical HAOS. [#56](https://github.com/ferrynl/ha-control-center/issues/56)
- [x] Restore live Performance refresh, automatic WAN refresh and access to imported traffic. [#98](https://github.com/ferrynl/ha-control-center/issues/98), [#100](https://github.com/ferrynl/ha-control-center/issues/100), [#102](https://github.com/ferrynl/ha-control-center/issues/102)
- [x] Add an offline check for bundled Python source to the Security page. [#106](https://github.com/ferrynl/ha-control-center/issues/106)

### Security and release quality

See the [acceptance record](HAOS_RELEASE_CHECKLIST.md#security-and-release-quality) for the technical evidence and closure basis. Closed following maintainer acceptance.

- [x] [#5 [Integration] Security Center Pro and Core module](https://github.com/ferrynl/ha-control-center/issues/5)
- [x] [#54 Verify scan evidence and running-image coverage on HAOS](https://github.com/ferrynl/ha-control-center/issues/54)
- [x] [#69 Ship a Supervisor-managed CVE worker app](https://github.com/ferrynl/ha-control-center/issues/69)
- [x] [#74 Manage scan selection, cancellation and result clearing from Security](https://github.com/ferrynl/ha-control-center/issues/74)
- [x] [#77 Diagnose managed Trivy image scan failures](https://github.com/ferrynl/ha-control-center/issues/77)
- [x] [#63 Triage the two main-branch code scanning alerts](https://github.com/ferrynl/ha-control-center/issues/63)
- [x] [#16 Security First: GitHub Security and Quality configuration](https://github.com/ferrynl/ha-control-center/issues/16)

## Proposed operator features

These proposals are tracked in [#82](https://github.com/ferrynl/ha-control-center/issues/82).

| Feature | What it would let you do |
| --- | --- |
| Action inbox | See new alerts by severity or module, open the supporting evidence and acknowledge or snooze items. |
| Device activity | Set watchlists for key devices and view first and last observations, traffic changes and collector coverage. |
| Recovery workspace | Review backup freshness and app coverage, and record an isolated restore rehearsal. |
| Saved views and local notifications | Save filters and dashboard layouts, then choose which conditions notify through Home Assistant. |
| Maintenance timeline | Correlate app upgrades, restart and configuration events with changes in traffic, storage or collector health. |

## Reference

- [Release and architecture evidence](RELEASE_EVIDENCE.md)
- [HAOS acceptance checklist](HAOS_RELEASE_CHECKLIST.md)
- [Migration and rollback](MIGRATION.md)

## Source baselines
- HA Bandwidth 0.30.6: ferrynl/ha-bandwidth@96e6e335b78fa1f2a7fe80739b79c8535a6181df
- Security Center Pro 0.2.0-beta.5: ferrynl/Security-Center@6c880b80ee3d09983f7a37bb18cc98f77b7e3eef

## Release constraints
Never run duplicate MQTT discovery publishers or router probes by default. Never share raw credentials with the UI or exports. Do not mount Docker socket or raw disks into the web process. Keep upstream apps and Security Center Core intact. No migration or destructive action without explicit administrator initiation.

## 13 December 2026: beta 14 HAOS milestone
Both history previews passed on real HAOS and operator confirmed imports complete. Bandwidth: 2,726,026 supported rows, 4.59 TiB RX / 2.23 TiB TX, compacted source 330.21 MiB to imported 212.77 MiB. Security: 1,473 performance rows and 35 observations. Unknown tables excluded. See #6, #26 and #36. Next: settings, history continuity, restart/rollback, source status refresh and safe cutover; keep originals installed until acceptance.
