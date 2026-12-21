# Home Control Center 1.5 · Intelligent Infrastructure

**Monitor · Protect · Optimize** | [English](#english) | [Nederlands](#nederlands)

![Proposed release timeline](docs/roadmap/timeline.svg)

![Illustrative future dashboard with network, security and infrastructure cards](docs/roadmap/dashboard.svg)

> Concept design with synthetic data. Features and dates are proposals, not release commitments.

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
