# Changelog

## Unreleased

## [1.0.16](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.16)

- Surface SMART worker effective SYS_RAWIO capability and classify permission errors from bounded JSON, original diagnostic text and stderr without exposing raw output. (#2)
- Keep ATA/SAT retries bounded and stop on explicit permission failures; never infer health from exit status alone. (#2)
- Prepare the isolated HAOS companion for the documented SYS_RAWIO capability; actual SATA health measurement on the affected host remains to be verified. (#2)

## [1.0.15](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.15)

- Reject OpenWrt device samples if the NLBWmon accounting period disappears or changes while reading counters. Retry without inventing traffic or erasing history. (#173)
- Recover unexpected collector failures independently; keep Docker socket errors explicit and do not expand permissions. (#173)
- Test TCP watchdog reachability without opening ingress APIs, missing Docker socket behavior, and preservation of real device history across container stop/start. The HA app catalogue will configure the documented TCP watchdog after the image is verified. (#173)
- Cover year/month rollover, leap-day, DST and worker recovery with automated regressions. The reported HAOS shutdown cause remains unverified. (#173)

- Attempt a single fixed read-only SAT translation for independently identified ATA disks reported as SCSI when native ATA open/IDENTIFY fails; retain explicit access errors and distinguish the device-open exit code from actual SMART health. (#2)

## [1.0.14](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.14)

- Retain the independent ATA/NVMe hardware hint when smartctl reports SCSI without health metrics so the bounded read-only protocol fallback still runs. (#2)

## [1.0.13](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.13)

- Show bounded disk model, firmware, protocol and SMART capability independently from health measurements; preserve usable readings when optional SMART logs are unsupported and retry a known ATA/NVMe protocol once using a fixed read-only command. Never expose disk serials or raw output. (#2)

## [1.0.12](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.12)

- Show dates with and without stored traffic observations in period reports without interpreting absent measurements as zero or claiming full hourly coverage. (#130)

- Distinguish OpenWrt RPC and Bandwidth Monitor access/method errors, refresh the device session once, reject malformed samples without overwriting history, and show independent device collection diagnostics. (#132, #133, #135)
- Preserve sanitized diagnostic reason changes for independent WAN/device and app collectors, including persistence errors; isolate malformed collector snapshots. (#24, #135)
- Discover likely Home Assistant modem WAN counter sensors on demand, validate the suggested direction without automatically changing configuration, and record valid paired sensor deltas without bridging missing observations or mode changes. (#134)
- Allow an ingress-only, rate-limited request for an extra router/modem collection cycle. (#135)

## [1.0.11](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.11)

- Read WAN traffic directly from supported Zyxel modems, with a connection test and optional SHA-256 certificate pinning.
- Record direct modem traffic per interface for period comparisons and ignore counter resets.
- Improve independent Home Assistant modem sensor diagnostics.
- Require Semgrep on the exact publication revision and flag incomplete imported source reports.

## 1.0.11-beta.3

- Require the Semgrep source review to complete successfully on the exact revision selected for publication.
- Validate imported Semgrep JSON report structure and distinguish scan errors from findings.

## 1.0.11-beta.2

- Store direct Zyxel WAN counter deltas per interface and include the modem's measured traffic in period comparisons. Ignore counter resets and gaps rather than reporting inflated usage.

## 1.0.11-beta.1

- Test a direct Zyxel LAN connection before saving and display separate WAN download and upload counters. An optional SHA-256 certificate fingerprint lets the app authenticate a modem with a self-signed certificate. (#134)

- Show individual modem sensor IDs, read errors and the last successful observation during the current monitor session, including partial failures and recovery. (#134)

- Preserve available native traffic if imported history is unreadable or has an invalid format; show an explicit partial-history warning without modifying the original backup. (#130, #131, #148)

- Add read-only aggregate traffic history diagnostics, stale-hour and storage error visibility, and a downloadable ingress-only JSON report. Return explicit legacy ingress availability instead of null. (#131, #135)

## [1.0.10](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.10)

- Recover missing host hours using locally observed IP traffic, labelled as an estimate; avoid overlap with imported or direct interface measurements and keep WAN separate. (#148)
- Use one automatic report on Home and Bandwidth; remove the manual data-origin selector. Preserve existing source stores and IP lookup. (#148)
- Show total server context separately from incomplete per-app data; expose safe Docker error categories and retry standard non-streaming stats when one-shot stats are unsupported. No historical app attribution is invented. (#148)
- Add upgrade regression coverage for overnight backup traffic, the cutover hour, period totals and unchanged stored databases. (#148)

## [1.0.9](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.9)

- Include pre-upgrade app measurements in the automatic report alongside imported and current Docker history. Prefer imported data, then saved app hours, and use current Docker measurements for remaining app hours without double counting. Keep earlier estimates labeled and all original stores unchanged. (#146)
- Keep OpenWrt WAN directly accessible from the Server view without mixing router and server traffic. Improve missing app-collector status and test upgrade continuity across all periods. (#146)

## [1.0.8](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.8)

- Restore the HA Bandwidth public-IP lookup/cache implementation and the on-demand button for imported and native reports. Keep token configuration private; recover LAN names from OpenWrt host hints. (#143)
- Read validated imported and native traffic together across day/week/month/year reports, including the correct server interface versus router WAN scope. Prefer imported buckets for overlapping samples; leave the validated backup untouched. (#130, #131)
- Restore independent Docker-interface deltas rather than using Supervisor network counters. Preserve previous unverified app data in its original file and expose it separately; report unavailable Docker collection without inventing traffic. (#129)
- Add regression tests for cutover continuity, source identity, IPinfo persistence and source isolation. (#135)

## [1.0.7](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.7)

- Log OpenWrt WAN and Bandwidth Monitor failures with the request stage and protocol error code, and report recovery without logging credentials or repeating the same error every minute. [#4](https://github.com/ferrynl/ha-control-center/issues/4)
- Distinguish OpenWrt login and WAN read-access failures, and mark saved WAN data when the router is unavailable. [#4](https://github.com/ferrynl/ha-control-center/issues/4)

## [1.0.6](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.6)

- Run app and IP traffic collection within Home Control Center. Continue existing traffic history and keep the dashboard focused on measurements. Show a short OpenWrt connection status and retry with a fresh session. [#4](https://github.com/ferrynl/ha-control-center/issues/4)

## [1.0.5](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.5)

- Measure live app traffic directly from Docker through the Traffic Worker, keep existing hourly app history, and link to imported measurements when a period is empty. [#4](https://github.com/ferrynl/ha-control-center/issues/4)
- Retry app traffic collection through the regular Supervisor statistics endpoint when a one-shot sample is unusable, and show collection status in the Apps tab. [#4](https://github.com/ferrynl/ha-control-center/issues/4)

## [1.0.4](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.4)

- Record live app traffic from Supervisor, server IP traffic from the optional Traffic Worker and device traffic from OpenWrt Bandwidth Monitor. Keep imported traffic available by explicit source selection. [#4](https://github.com/ferrynl/ha-control-center/issues/4)

- Open the latest available imported Apps, IP addresses and Devices measurements when switching to an empty breakdown. [#122](https://github.com/ferrynl/ha-control-center/issues/122)

- Add an optional HAOS database worker for SQLite file candidates and local PostgreSQL data files, and preserve measurement scope in daily history. [#3](https://github.com/ferrynl/ha-control-center/issues/3)

- Add a dedicated optional HAOS SMART companion that publishes bounded, sanitized disk health snapshots. [#2](https://github.com/ferrynl/ha-control-center/issues/2)

## [1.0.2](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.2)

- Make direct NextDNS IPv6 probes optional and exclude disabled probes from network health status. [#115](https://github.com/ferrynl/ha-control-center/issues/115)

## [1.0.1](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.1)

- Promote Home Control Center to its first stable release, retaining the existing app identifier for in-place upgrades. [#92](https://github.com/ferrynl/ha-control-center/issues/92)

- Keep Migration under Settings and preserve existing bookmarks. [#112](https://github.com/ferrynl/ha-control-center/issues/112)
- Show available Zyxel modem sensor counters and report read failures per direction. Accept data-size counters with Home Assistant's measurement state class and request a new sample after saving. [#111](https://github.com/ferrynl/ha-control-center/issues/111)

- Rework the home dashboard with key measurements, view filters, interactive system history and a collector attention filter. Remove migration and duplicate navigation cards. [#109](https://github.com/ferrynl/ha-control-center/issues/109)

## 1.0.0-rc.7

- Add on-demand offline static checks for bundled Python source on the Security page. [#106](https://github.com/ferrynl/ha-control-center/issues/106)

- Run an advisory Semgrep source review in GitHub Actions and make its JSON report available as a workflow artifact.
- Open Semgrep Code CSV and CLI JSON reports locally in Security, with rule, severity, file, line and review status.
- Add a seven-day Dependabot cooldown. [#104](https://github.com/ferrynl/ha-control-center/issues/104)

## [1.0.0-rc.6](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.0-rc.6)

- Keep automatic WAN fallback transient so changing the period can show imported server history.
- Add a direct switch from OpenWrt WAN to imported history. Keep WAN and server totals separate. [#102](https://github.com/ferrynl/ha-control-center/issues/102)

## [1.0.0-rc.5](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.0-rc.5)

- Prefer current native OpenWrt WAN traffic in automatic mode, even when an older server import includes the same day.
- Refresh the current-day traffic view every minute while it is open. Keep the last displayed WAN data if refreshing fails. [#100](https://github.com/ferrynl/ha-control-center/issues/100)

## [1.0.0-rc.4](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.0-rc.4)

- Refresh current Linux performance and its live history automatically. Keep imported history visible independently.
- Show the first available graph samples, use actual collection timestamps and retain the latest sample when persisted history lags.
- Report collection startup and disabled swap explicitly. [#98](https://github.com/ferrynl/ha-control-center/issues/98)

## [1.0.0-rc.3](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.0-rc.3)

- Save new OpenWrt WAN traffic deltas through the existing direct collector and display them on Dashboard, Bandwidth and Network without requiring HA Bandwidth.
- Keep measured WAN totals separate from imported history and server traffic. Ignore resets, router changes and long measurement gaps. [#96](https://github.com/ferrynl/ha-control-center/issues/96)

## [1.0.0-rc.2](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.0-rc.2)

- View imported WAN totals by date and source, with a shortcut to the last imported date.
- Show active import status separately from source app discovery and format collector timestamps locally.
- Record the physical HAOS cutover evidence, including active imports and OpenWrt measurements. [#94](https://github.com/ferrynl/ha-control-center/issues/94)

## [1.0.0-rc.1](https://github.com/ferrynl/ha-control-center/releases/tag/v1.0.0-rc.1)

- Require fixed BusyBox packages on both architectures and build the checksum-pinned Alpine security backport for ARM64.
- Show daily, weekly and monthly app storage growth when both endpoints have complete measurements. [#1](https://github.com/ferrynl/ha-control-center/issues/1) [#3](https://github.com/ferrynl/ha-control-center/issues/3)
- Filter current collector status and the saved changes by collector or attention status. [#24](https://github.com/ferrynl/ha-control-center/issues/24)
- Document the stable release acceptance steps for each remaining ticket. [#92](https://github.com/ferrynl/ha-control-center/issues/92)

## [0.2.0-beta.35](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.35)

- Remove the imported security observations table and graph from Security.
- Summarize the three web process checks in a compact section and expand it when a check reports a warning.
- Remove the generic Security page status badge and use specific wording for limited coverage elsewhere.

## [0.2.0-beta.34](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.34)

- Plot imported Security Center observations with matched build evidence and provide an aggregate security diagnostics JSON export. [#5](https://github.com/ferrynl/ha-control-center/issues/5)
- Enforce a 64% Python coverage floor in Engineering Quality CI. [#16](https://github.com/ferrynl/ha-control-center/issues/16)

## [0.2.0-beta.33](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.33)

- Replace raw incomplete-coverage labels in dashboard cards, collector tables and other module views with readable text.
- Show the original evidence timestamp per app alongside running-image coverage. [#54](https://github.com/ferrynl/ha-control-center/issues/54)
- Select all eligible apps or clear the scan selection directly from the managed scan picker. [#74](https://github.com/ferrynl/ha-control-center/issues/74)
- Diagnose local Docker image access failures separately and retain fresh evidence for the same image when a rescan fails. [#77](https://github.com/ferrynl/ha-control-center/issues/77)

## [0.2.0-beta.32](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.32)

- Rework Network & devices with collector status, WAN period totals, interactive DNS charts and a searchable daily device traffic table backed by HA Bandwidth.
- Move OpenWrt, modem and NextDNS controls to the dedicated Network settings page. [#79](https://github.com/ferrynl/ha-control-center/issues/79)
- Add related-page shortcuts and measurement summaries across Security, Performance, Storage, Backups, Health, Incidents and Migration.
- Filter backup types and storage apps, and explore measurement values interactively in the updated charts. [#81](https://github.com/ferrynl/ha-control-center/issues/81)

## Supervisor-managed CVE worker 0.2.0-beta.31

- The app-store worker provides a private writable home for Trivy after privilege drop, fixing the startup failure when Trivy accessed modules under `/root`. The Home Control Center web app remains at beta 30. [Catalog change](https://github.com/ferrynl/ha-apps/pull/143) [#77](https://github.com/ferrynl/ha-control-center/issues/77)

## [0.2.0-beta.30](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.30)

- Require a current Supervisor-managed CVE worker for scan actions and explain setup and Docker API permissions in Security.
- Scan only the selected apps, cancel an active scan, or clear CVE findings after confirmation. Selected scans retain fresh evidence for other apps. [#74](https://github.com/ferrynl/ha-control-center/issues/74)

## [0.2.0-beta.28](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.28)

- Document app-store installation and Supervisor updates for the companion CVE worker. [#69](https://github.com/ferrynl/ha-control-center/issues/69)
- Show the detected package and installed version in every finding's evidence. Label file and line as scanner-reported detection evidence and link supported GitHub advisories. [#70](https://github.com/ferrynl/ha-control-center/issues/70)

## [0.2.0-beta.27](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.27)

- Keep a timestamped log of scan phases, app starts and outcomes, even when a scan finishes between browser updates. Report the failed app and failure category. [#61](https://github.com/ferrynl/ha-control-center/issues/61)
- Verify that the displayed snapshot came from the completed scan and distinguish missing or empty package inventory from a verified zero-CVE result. [#54](https://github.com/ferrynl/ha-control-center/issues/54)

## [0.2.0-beta.26](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.26)

- Show the current scan phase, elapsed time and worker version, and explain when the connected worker supplies no phase telemetry. [#61](https://github.com/ferrynl/ha-control-center/issues/61)
- Show image and package evidence alongside source files and lines. Replace the dense per-app chart with a severity-ranked list using Home Assistant app names. [#62](https://github.com/ferrynl/ha-control-center/issues/62)
- Require certificate verification and TLS 1.2 or newer for NextDNS HTTPS and TLS probes. Track the existing bounded HAOS startup exception separately. [#63](https://github.com/ferrynl/ha-control-center/issues/63)

## [0.2.0-beta.25](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.25)

- Het dashboard toont interactieve dag-, week-, maand- en jaarhistorie voor dataverkeer, plus metingen voor beveiliging, netwerk, prestaties, opslag, back-ups, collectoren en migratie.
- Security maakt de pakketdekking zichtbaar en legt uit wat een nulscore betekent. De tabel en CSV tonen bestand en regel afzonderlijk; de worker gebruikt ook door Trivy gerapporteerde lockfile-regels.

## [0.2.0-beta.24](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.24)

- Security toont leesbare appnamen, gerapporteerde vindlocaties in de tabel en CSV-export, en concrete redenen voor ontbrekende scandekking. Een scan blijft gekoppeld aan de daadwerkelijk draaiende image. [#54](https://github.com/ferrynl/ha-control-center/issues/54)
- Het dashboard toont interactieve grafieken voor kwetsbaarheden, DNS-latentie en dataverkeer. [#55](https://github.com/ferrynl/ha-control-center/issues/55)
- De inklapbare zijbalk en mobiele navigatie gebruiken één appnaam. De versie staat rechts in de bovenbalk. [#53](https://github.com/ferrynl/ha-control-center/issues/53)
- Configureer OpenWrt en het Zyxel-modem of de Home Assistant WAN-sensoren op de netwerkpagina. [#56](https://github.com/ferrynl/ha-control-center/issues/56)

## [0.2.0-beta.23](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.23)

- Select multiple apps in Security checks and combine app selection with the existing search and filters.
- Export all filtered findings as a spreadsheet-safe CSV, including rows beyond the current page.

## [0.2.0-beta.22](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.22)

- Show live security scan phases, active app, elapsed time and progress by unique image and app.
- List per-app scan results and mark results reused for shared images.
- Prepare the vulnerability database once per scan and report that phase separately.

## [0.2.0-beta.21](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.21)

- Discover modern Supervisor `app_*` containers in CVE scans and running-image correlation. Legacy `addon_*` names remain supported.
- Report when no scannable apps were discovered and preserve existing CVE evidence after an empty scan.

## [0.2.0-beta.20](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.20)

- Start a vulnerability scan from Security checks and follow its status without leaving the dashboard.
- Refresh the security findings and CVE inventory when the scan completes or on demand.
- Send only fixed commands over a service-owned local socket to the optional scanner worker. A worker handles one scan at a time and refreshes the running image inventory.
- Pin the upstream Trivy snapshot with patched Go networking dependencies.


## [0.2.0-beta.19](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.19)

- Search individual scan findings by advisory ID, app, package, version and title. Filter by severity and fix availability, sort and page through results.
- Show coverage for running-image matches, unscanned apps and count-only snapshots. Stale and mismatched scans remain outside the results.
- Publish separately verified native Docker and CVE worker images. Read service-owned worker snapshots from the existing HAOS read-only share or explicit mounts.

## [0.2.0-beta.18](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.18)

- Show ASN, organization and domain for traffic IPs and destinations from the imported IP-info cache or live HA Bandwidth.
- Open a selected app directly from the traffic table. Show its totals, chronological traffic, CSV and available destinations for the selected period.
- Page through imported destinations. Live destinations retain the upstream HA Bandwidth report limit.
- Keep network panels and CVE evidence readable when a separate source fails. Exercise every dashboard page in browser acceptance.

## [0.2.0-beta.17](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.17)

- Rebuild Traffic & bandwidth as a period dashboard with day, week, month and year views, a date picker, totals, separate download/upload chart areas and CSV export.
- Add server, app, IP address, device and WAN comparison data from HA Bandwidth ingress and active imports.
- Show a filterable, sortable destination table whenever destination evidence is available.
- Show the active data source explicitly. Fall back to the imported snapshot when live ingress history cannot be read, with today's HA sensor totals available separately.

## [0.2.0-beta.16](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.16)

- Persist the last hour of live performance, seven days of collector status changes and bounded network health observations.
- Show CVE counts only when the scan matches the latest fresh Docker running-image observation.
- Show upload preview progress, allow the browser to stop waiting for a preview and bind uploaded imports to the previewed digest.
- Sort storage measurements by their underlying values, with unknown sizes last. Show the SMART collector's enabled state and retain other Bandwidth measurements when an individual sensor read fails.
- Check committed whitespace changes in CI.

## [0.2.0-beta.15](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.15)

- Refresh snapshot and import status after migration actions and clear reviewed settings on source changes, and ignore stale preview responses.
- Report the imported HA Bandwidth table counts and excluded table coverage.
- Show imported Security Center observations alongside runtime security and current CVE evidence.
- Connect the network health and collector diagnostics pages with status, timestamps and NextDNS measurements.

Published in the experimental HA Apps channel for AMD64 and ARM64. Both images passed native checks and vulnerability scans. Real HAOS post-migration acceptance remains in [#36](https://github.com/ferrynl/ha-control-center/issues/36).

## 0.2.0-beta.14

- Preserve HA-Bandwidth's legitimate unknown-port sentinel (-1) for destinations without a decoded transport port, including fragmented packets.
- Keep strict protocol, port and nonnegative byte-counter validation; add regression tests.

## 0.2.0-beta.13

- Report the exact allowlisted migration validation failure in JSON and logs; redact unexpected exception text.
- Preserve source snapshots and existing validation limits.
- Add diagnostic regression tests.
- Reuse the private validated preview database for local import after checking the current source hash; avoid a second full staging copy and validation pass.

## 0.2.0-beta.12

- Accept strictly empty chunked requests through Home Assistant Ingress for local preview, import, rollback and restore.
- Reject nonempty or ambiguous request framing; retain ingress authorization and snapshot digest verification.
- Show migration HTTP failures and log scoped failure categories without exposing source data.
- Add regression tests for empty and invalid request framing.
- Real HAOS migration acceptance remains required; no source data is deleted.
