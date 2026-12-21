# Home Control Center 1.5 · Intelligent Infrastructure

**Monitor · Protect · Optimize** | [English](#english) | [Nederlands](#nederlands)

![Proposed release timeline](docs/roadmap/timeline.svg)

![Illustrative future dashboard with network, security and infrastructure cards](docs/roadmap/dashboard.svg)

> Concept design with synthetic data. Features and dates are proposals, not release commitments.

## Product vision / Productvisie

> From monitoring to actionable insight. Van losse metingen naar één centraal beheercentrum.

### 01 · Network Intelligence

![Network Intelligence concept dashboard](docs/roadmap/network.svg)

**Nederlands**

- Interactieve netwerkkaart met live datastromen, verplaatsbare apparaten en groepen.
- Automatische apparaatherkenning, verbindingshistorie en WiFi-kwaliteit per apparaat.
- Congestieanalyse tijdens streaming, meerdere routers, IPv4 en IPv6.
- OpenWrt, Zyxel en NextDNS in één overzicht.

<details>
<summary>English feature overview</summary>

- Interactive topology with live traffic, movable devices and groups.
- Device discovery, connection history and per-device Wi-Fi quality.
- Streaming congestion analysis, multiple routers, IPv4 and IPv6.
- Unified OpenWrt, Zyxel and NextDNS overview.

</details>

### 02 · Security Command Center

![Security Command Center concept dashboard](docs/roadmap/security.svg)

**Nederlands**

- Uitlegbare securityscore van 0 tot 100, inclusief scandekking.
- Kwetsbaarheden per apparaat, firmwarecontrole voor OpenWrt en certificaatverval.
- Verdachte verbindingen signaleren, incidenttijdlijn en geprioriteerde aanbevelingen.
- Dagelijkse en wekelijkse rapporten; ontbrekend bewijs blijft zichtbaar.

<details>
<summary>English feature overview</summary>

- Explainable 0–100 security score with scan coverage.
- Per-device vulnerabilities, OpenWrt firmware and certificate expiry checks.
- Suspicious connection signals, incident timeline and prioritized recommendations.
- Daily and weekly reports; missing evidence remains visible.

</details>

### 03 · Infrastructure Center

![Infrastructure Center concept dashboard](docs/roadmap/infrastructure.svg)

**Nederlands**

- Meerdere VPS'en en lokale servers toevoegen; optionele Coolify- en Docker-integraties.
- CPU, RAM, swap, opslag en container-restarts met historie.
- Databasegroei, opslagvisualisatie per map en afwijkende resourcebelasting.
- Centrale back-upstatus en herstelcontrole; alleen uitleesrechten voor monitoring.

<details>
<summary>English feature overview</summary>

- Multiple VPS and local hosts; optional Coolify and Docker integrations.
- CPU, RAM, swap, storage and container restart history.
- Database growth, directory storage visualization and resource anomalies.
- Central backup status and restore verification; read-only monitoring.

</details>

### 04 · Smart Health Center

![Smart Health Center concept dashboard](docs/roadmap/health.svg)

**Nederlands**

- Historie van DNS, ping, jitter, packet loss en beschikbaarheid.
- Correlatie van incidenten met WiFi-belasting, collectorstatus en systeemdruk.
- Capaciteitstrends en waarschuwingen met concrete mogelijke oorzaken.
- Interactieve grafieken, tijdlijn en dagelijkse gezondheidssamenvatting.

<details>
<summary>English feature overview</summary>

- DNS, ping, jitter, packet loss and availability history.
- Correlate incidents with Wi-Fi utilization, collector status and system pressure.
- Capacity trends and alerts with possible causes.
- Interactive charts, timeline and daily health summary.

</details>

### 05 · Control Center AI

![Control Center AI concept dashboard](docs/roadmap/ai.svg)

**Nederlands**

- Optionele lokale Ollama-integratie, standaard uitgeschakeld.
- Automatische incidentsamenvattingen en analyse van foutmeldingen.
- Afwijkend netwerkgedrag en mogelijke opslagproblemen voorspellen.
- Optimalisatievoorstellen met bewijs en onzekerheid; nooit zelfstandig instellingen wijzigen.

<details>
<summary>English feature overview</summary>

- Optional local Ollama integration, disabled by default.
- Automatic incident summaries and log analysis.
- Detect abnormal network behavior and forecast potential storage issues.
- Optimization suggestions with evidence and uncertainty; no autonomous configuration changes.

</details>

## Engineering & Quality / Technische kwaliteit

| Area | Target for 1.5 |
|---|---|
| Security | Least privilege, dependency scanning, protected releases |
| Database | Retention, bounded growth, safe migrations |
| Testing | Unit, integration, migration and smoke tests |
| Backup | Restore verification and rollback |
| UX | Responsive layouts, accessible charts, clear data freshness |
| Privacy | Local First, optional AI, no mandatory external AI |
| Documentation | Bilingual Wiki and release notes |
| Governance | English issues, owners, labels, milestones and evidence |

## English

| Release | Target | Focus |
|---|---|---|
| 1.1 | January 2027 | Stability first |
| 1.2 | February | Network intelligence |
| 1.3 | March | Security intelligence |
| 1.4 | April | Infrastructure management |
| 1.5 | May | Intelligent Control Center |

### 1.1 — Stability first
Reliable collectors, explicit stale-data warnings, bounded database retention, migration and restart tests. Gate: no silent collection failures; backup and restore verified.

### 1.2 — Network intelligence
Interactive topology, live traffic, device profiles, Wi-Fi quality, congestion analysis, multiple routers and IPv6. Gate: distinguish unavailable data from zero; validate counters and avoid double counting.

### 1.3 — Security intelligence
Explainable security score, firmware and certificate checks, vulnerability evidence, incident timeline and scheduled reports. Gate: no false clean status when evidence is missing; least privilege.

### 1.4 — Infrastructure management
Optional read-only Docker, VPS and Coolify monitoring, restart alerts, storage growth and database trends. Gate: isolated credentials, no unrestricted remote shell, bounded polling and tested failure handling.

### 1.5 — Intelligent Control Center
Optional local Ollama integration, anomaly detection, incident summaries, capacity forecasts and suggested optimizations. Gate: AI disabled by default, redact sensitive data, no autonomous changes, show evidence and uncertainty.

## Nederlands

| Versie | Streefmaand | Thema |
|---|---|---|
| 1.1 | Januari 2027 | Stabiliteit |
| 1.2 | Februari | Slim netwerkbeheer |
| 1.3 | Maart | Slimme beveiliging |
| 1.4 | April | Infrastructuurbeheer |
| 1.5 | Mei | Intelligent Control Center |

### 1.1 — Stabiliteit
Betrouwbare collectors, waarschuwingen bij verouderde metingen, begrensde databasegroei en migratie- en herstarttests. Release-eis: geen stille meetfouten; back-up en herstel getest.

### 1.2 — Slim netwerkbeheer
Interactieve netwerkkaart, live verkeer, apparaatprofielen, WiFi-kwaliteit, congestieanalyse, meerdere routers en IPv6. Release-eis: ontbrekende data onderscheiden van nul; tellers valideren zonder dubbeltelling.

### 1.3 — Slimme beveiliging
Uitlegbare securityscore, firmware- en certificaatcontrole, kwetsbaarheidsbewijs, incidenttijdlijn en periodieke rapporten. Release-eis: geen onterechte groene status; minimale rechten.

### 1.4 — Infrastructuurbeheer
Optionele uitleesintegraties voor Docker, VPS en Coolify, herstartmeldingen, opslaggroei en databasetrends. Release-eis: afgeschermde inloggegevens, geen onbeperkte remote shell, begrensde polling en geteste foutafhandeling.

### 1.5 — Intelligent Control Center
Optionele lokale Ollama-integratie, afwijkingsdetectie, incidentsamenvattingen, capaciteitsvoorspellingen en optimalisatievoorstellen. Release-eis: AI standaard uit, gevoelige gegevens afschermen, geen autonome wijzigingen, bewijs en onzekerheid tonen.

## Quality gates / Kwaliteitseisen

- Security First & Local First.
- Unit, integration, migration and smoke tests.
- Responsive desktop, tablet and mobile UI.
- Backup restoration evidence and rollback instructions.
- Bilingual documentation and changelog.
- Protected main, reviewed pull requests and traceable issues.

Tracking: #139. Wiki automation: #137. Implementation milestones and detailed tickets are pending scope approval.
