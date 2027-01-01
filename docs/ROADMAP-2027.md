# Home Control Center · 2027 Roadmap

> Proposed product direction, not a release commitment. All screens are illustrative concepts, not implemented features.

**Security First · Local First · Privacy First**

## Q1 · Security & Reliability

Supervisor security rating (#178); persistent SMART history and alerts (#177); live HAOS validation (#2); NextDNS integration; database optimization; Backup Guardian and restore verification.

## Q2 · Connected Infrastructure

Windows/Linux read-only collectors; VPS monitoring where hardware is exposed; Docker health; Coolify integration; network topology; OpenWrt and Zyxel metrics.

## Q3 · Intelligent Monitoring

Optional local Ollama advisor; anomaly detection; storage forecasts; energy monitoring; security reports; evidence-based troubleshooting.

## Q4 · Control Center 2.0

Redesigned dashboard; multi-site inventory; scoped roles; customizable views; localization; annual infrastructure reports.

## Visual concepts

### Infrastructure overview

![Infrastructure overview concept](roadmap/2027/overview-dashboard.svg)

### Storage Health Center

![Storage Health Center concept](roadmap/2027/storage-health-center.svg)

### Security Center

![Security Center concept](roadmap/2027/security-center.svg)

### Network Topology

![Network Topology concept](roadmap/2027/network-topology.svg)

### AI Health Advisor

![AI Health Advisor concept](roadmap/2027/ai-health-advisor.svg)

### Infrastructure Map

![Infrastructure Map concept](roadmap/2027/infrastructure-map.svg)

## Delivery and acceptance

- Track implementation through existing issues and linked PRs; avoid duplicate tickets.
- Keep #177 and #178 open until verified acceptance; #2 requires live HAOS evidence.
- Preserve least privilege, local data ownership, backup/restore and rollback. SYS_RAWIO belongs only to the isolated SMART worker.
- Require regression tests, native AMD64/ARM64 builds, security scans and release gates before publication.
- Unsupported metrics remain unknown; AI suggestions never execute privileged actions automatically.
- Review quarterly scope and dependencies; dates are indicative.
