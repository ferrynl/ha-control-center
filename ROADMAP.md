# Home Control Center roadmap

## Version 1.0

The first stable release is [1.0.1](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.1). Physical HAOS follow-up remains tracked for individual integrations. [#92](https://github.com/ferrynl/ha-control-center/issues/92) tracks stable promotion. See the [version 1 acceptance checklist](HAOS_RELEASE_CHECKLIST.md#version-10-acceptance) for field evidence, known implementation gaps and the next step for every open issue.

The operator confirmed the HA Bandwidth import and stopped the source app. Both imports and the imported performance history are visible on physical HAOS. Direct OpenWrt counters are available. RC3 stores measured OpenWrt traffic deltas independently of HA Bandwidth. Live accumulation was confirmed by the operator. Restart retention remains tracked in [#96](https://github.com/ferrynl/ha-control-center/issues/96). Modem readings, continuity across a restart and rollback/restore still need evidence. [#94](https://github.com/ferrynl/ha-control-center/issues/94)

[#100](https://github.com/ferrynl/ha-control-center/issues/100) tracks automatic source selection and live Dashboard refresh after the HA Bandwidth cutover. [#102](https://github.com/ferrynl/ha-control-center/issues/102) tracks restoring access to the import when switching views.

## Open work

- [x] Make NextDNS IPv6 probes optional for IPv4-only networks. [#115](https://github.com/ferrynl/ha-control-center/issues/115)

- [ ] Target early 2027 for retiring migration tools. Confirm that outstanding transfers are complete and that previously imported history stays accessible before removing the UI and endpoints. Migration is accessible under Settings in the meantime. [#112](https://github.com/ferrynl/ha-control-center/issues/112)

- [x] Focus the home dashboard on measurements, filtered views and collector diagnostics. [#109](https://github.com/ferrynl/ha-control-center/issues/109)

- [x] Add an offline check for bundled Python source to the Security page. [#106](https://github.com/ferrynl/ha-control-center/issues/106)

- [ ] Review the December 20 Semgrep findings against the exact scanned revision and verify the source-review workflow. [#104](https://github.com/ferrynl/ha-control-center/issues/104)


Validate the upgrade and retained history on physical Home Assistant OS first. Then complete hardware and collector acceptance before expanding the stable release scope.

### Physical HAOS and migration

- [ ] [#36 [Phase 5] Post-migration HAOS acceptance and history continuity](https://github.com/ferrynl/ha-control-center/issues/36)
- [ ] [#6 [Migration] Preserve both applications' history and settings](https://github.com/ferrynl/ha-control-center/issues/6)
- [ ] [#26 Large HA Bandwidth database migration without loss](https://github.com/ferrynl/ha-control-center/issues/26)
- [ ] [#4 [Integration] HA Bandwidth network module](https://github.com/ferrynl/ha-control-center/issues/4)
- [ ] [#56 Verify OpenWrt and modem settings on physical HAOS](https://github.com/ferrynl/ha-control-center/issues/56)

### Storage, backups and hardware

- [ ] [#1 [Storage] Separate app storage, Docker layers and backup sizes](https://github.com/ferrynl/ha-control-center/issues/1)
- [ ] [#2 [Hardware] SMART collector diagnostics and real disk access](https://github.com/ferrynl/ha-control-center/issues/2)
- [ ] [#3 [Storage] Per-app history and database growth](https://github.com/ferrynl/ha-control-center/issues/3)

### Dashboards and operational diagnostics

- [ ] [#8 [UI] Unified Home Control Center dashboard](https://github.com/ferrynl/ha-control-center/issues/8)
- [ ] [#23 [Health] Connect network health page](https://github.com/ferrynl/ha-control-center/issues/23)
- [ ] [#24 [Diagnostics] Connect logs and incidents page](https://github.com/ferrynl/ha-control-center/issues/24)

## Completed work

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
