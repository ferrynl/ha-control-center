# Home Control Center roadmap

## Network & devices

The network overview and dedicated settings page are tracked in [#79](https://github.com/ferrynl/ha-control-center/issues/79). Verify live device traffic and historical continuity in [#4](https://github.com/ferrynl/ha-control-center/issues/4) and modem and router configuration on physical HAOS in [#56](https://github.com/ferrynl/ha-control-center/issues/56).

## Managed CVE worker beta 31

The app-store worker fix gives Trivy a writable home after privilege drop. A physical HAOS scan showed a matched worker image, 410 detected packages and zero known CVEs reported. Retest the original failed apps and verify failed-scan diagnostics and evidence retention in [#77](https://github.com/ferrynl/ha-control-center/issues/77). Verify the Control Center web image separately in [#54](https://github.com/ferrynl/ha-control-center/issues/54).

Supervisor updates and restart remain tracked in [#69](https://github.com/ferrynl/ha-control-center/issues/69). The selected-app run was observed on physical HAOS. Cancellation and confirmed clearing still need on-device verification in [#74](https://github.com/ferrynl/ha-control-center/issues/74).

## Beta 30

Verify selected app scans, cancellation, snapshot clearing and managed worker setup on physical HAOS in [#74](https://github.com/ferrynl/ha-control-center/issues/74).

## Beta 28

Verify fresh UI installation, shared scan evidence, Auto update and restart of the Supervisor-managed companion app on physical HAOS in [#69](https://github.com/ferrynl/ha-control-center/issues/69). Clarify package and detection-location evidence in [#70](https://github.com/ferrynl/ha-control-center/issues/70).

## Beta 27

Use the scan timeline and snapshot check to confirm on-device progress, the failed app and Control Center package coverage. Track physical HAOS verification in [#61](https://github.com/ferrynl/ha-control-center/issues/61) and [#54](https://github.com/ferrynl/ha-control-center/issues/54).

## Beta 26

Verify scan phase telemetry and current-image evidence on the physical HAOS system in [#61](https://github.com/ferrynl/ha-control-center/issues/61), [#62](https://github.com/ferrynl/ha-control-center/issues/62) and [#54](https://github.com/ferrynl/ha-control-center/issues/54). Track the CodeQL TLS fix and disposition of the existing HAOS bootstrap alert in [#63](https://github.com/ferrynl/ha-control-center/issues/63).

## Beta 25

The Dashboard reuses the full bandwidth time-series controls and summarizes the other modules. Security exposes package detection counts and exact package-to-lockfile line evidence when Trivy provides it. Verify the upgraded worker and HA Bandwidth history through ingress on HAOS in [#54](https://github.com/ferrynl/ha-control-center/issues/54) and [#8](https://github.com/ferrynl/ha-control-center/issues/8).

## Beta 24

The dashboard displays Security, Network and Bandwidth summaries with interactive graphs and the updated sidebar. Scan coverage explains image mismatches and missing runtime identity. Network settings support OpenWrt, direct Zyxel over trusted HTTPS and Home Assistant WAN sensors. Confirm current-image coverage and the LAN collectors on the physical HAOS installation in [#5](https://github.com/ferrynl/ha-control-center/issues/5) and [#56](https://github.com/ferrynl/ha-control-center/issues/56).

## Beta 19

Security provides individual, searchable findings with severity, versions, fix information and scan coverage. Results require current scan evidence and matching running image identity. Validate the worker deployment and live snapshot coverage on actual HAOS in [#5](https://github.com/ferrynl/ha-control-center/issues/5).

## Beta 18

Bandwidth adds direct app drill-down and IP-info from the imported cache or existing HA Bandwidth ingress. Browser fixtures cover all dashboard pages, including independent network and security source failures. Real HAOS collector and ingress acceptance remains open.

## Beta 17

Traffic & bandwidth supports date-based exploration, source drill-down, WAN comparison, CSV export and sortable destinations. It reads the installed HA Bandwidth app through Home Assistant ingress or the active migration snapshot. Live ingress, source and destination coverage, and pre-cutover history continuity still need verification on actual HAOS in [#4](https://github.com/ferrynl/ha-control-center/issues/4) and [#36](https://github.com/ferrynl/ha-control-center/issues/36).

## Beta 16

Beta 16 adds local restart-persistent performance and collector history, running-image CVE correlation, digest-bound uploaded imports and storage sorting. Browser upload progress and cancellation of the preview wait are available. Worker installation on HAOS, stopping in-flight server-side imports, direct ICMP, app and router logs, and live migration acceptance remain open.

## Shipped in the experimental channel

- The combined ingress dashboard covers traffic, network health, storage, backups, performance and local security. Beta 15 adds collector diagnostics and the imported Security Center observations.
- Migration previews show supported table counts and exclusions. Beta 15 refreshes migration availability and clears reviewed settings on source changes.
- Native AMD64 and ARM64 images and the experimental HA Apps listing are published and verified. See the [release notes](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.15) and [release evidence](RELEASE_EVIDENCE.md).

## Remaining work

| Area | Exit criteria |
| --- | --- |
| HAOS migration and cutover ([#36](https://github.com/ferrynl/ha-control-center/issues/36), [#6](https://github.com/ferrynl/ha-control-center/issues/6)) | Confirm saved and active settings, imported and live history across restart, rollback and restore, and a cutover without duplicate collectors. |
| Large imports ([#26](https://github.com/ferrynl/ha-control-center/issues/26)) | Verify real input/table coverage and verify progress on real HAOS and add server-side cancellation. The synthetic 403 MB snapshot passed the local import and restore path. |
| Live security ([#5](https://github.com/ferrynl/ha-control-center/issues/5), [#24](https://github.com/ferrynl/ha-control-center/issues/24)) | Verify running-image CVE correlation and worker deployment on HAOS. Complete safe export and historical diagnostics. |
| Network ([#4](https://github.com/ferrynl/ha-control-center/issues/4), [#23](https://github.com/ferrynl/ha-control-center/issues/23)) | Validate devices, topology and live collector coverage; verify retained health history and add direct ping. |
| Storage and hardware ([#1](https://github.com/ferrynl/ha-control-center/issues/1), [#2](https://github.com/ferrynl/ha-control-center/issues/2), [#3](https://github.com/ferrynl/ha-control-center/issues/3)) | Verify app storage attribution, growth coverage and least-privilege SMART access on HAOS. |
| Dashboard and repository quality ([#8](https://github.com/ferrynl/ha-control-center/issues/8), [#16](https://github.com/ferrynl/ha-control-center/issues/16)) | Complete HAOS display acceptance and verify repository security settings. |

Before wider rollout, complete the real HAOS checks in #36 and the relevant worker and hardware acceptance. #7 tracks the completed experimental channel rollout.

## Source baselines
- HA Bandwidth 0.30.6: ferrynl/ha-bandwidth@96e6e335b78fa1f2a7fe80739b79c8535a6181df
- Security Center Pro 0.2.0-beta.5: ferrynl/Security-Center@6c880b80ee3d09983f7a37bb18cc98f77b7e3eef

## Release constraints
Never run duplicate MQTT discovery publishers or router probes by default. Never share raw credentials with the UI or exports. Do not mount Docker socket or raw disks into the web process. Keep upstream apps and Security Center Core intact. No migration or destructive action without explicit administrator initiation.

## 13 December 2026: beta 14 HAOS milestone
Both history previews passed on real HAOS and operator confirmed imports complete. Bandwidth: 2,726,026 supported rows, 4.59 TiB RX / 2.23 TiB TX, compacted source 330.21 MiB to imported 212.77 MiB. Security: 1,473 performance rows and 35 observations. Unknown tables excluded. See #6, #26 and #36. Next: settings, history continuity, restart/rollback, source status refresh and safe cutover; keep originals installed until acceptance.
