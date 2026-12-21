# Home Control Center user guide

[Nederlands](../nl/README.md) | [Contents](../README.md)

## Installation
Create a Home Assistant backup and retain an external copy. Add https://github.com/ferrynl/ha-apps to the app store repositories. Install Home Control Center, start it and open its web interface through Home Assistant. Review permissions and logs.

## Dashboard and network
Review measurement timestamps and warnings. Under Network & devices configure OpenWrt with a dedicated read-only RPC account and the WAN interface (usually wan). For Zyxel select both cumulative download and upload sensors or configure supported direct HTTPS polling. Check numeric sensor states and units. Configure NextDNS probes where available.

## Traffic & bandwidth
Select Server, Apps, IP addresses, Devices, OpenWrt comparison or OpenWrt WAN. Choose day, week, month or year and a date. Inspect the selected source and last measurement. Missing samples are not zero traffic. Do not add overlapping router, modem and server totals.

## Security and performance
Review scan coverage, dates and findings in Security checks. Missing evidence is not a clean scan. In Performance inspect CPU, memory, swap and history. Storage & SMART distinguishes app storage, Docker layers and backup sizes; optional workers may be required for disk evidence.

## Health and logs
Inspect DNS and network measurements in Health Center. Use Logs & incidents and the Home Assistant app log to investigate warnings. HTTP 200 alone does not establish collector success.

## Backup and migration
Keep original backups. Preview supported HA Bandwidth SQLite and Security Center JSON imports before confirmation. Verify historical reports, new measurements and restart behavior before retiring legacy collectors. See [migration instructions](../../MIGRATION.md).

## Troubleshooting
- WAN access denied: verify the exact RPC ACL for the dedicated account; root CLI access is not proof of app access.
- Modem unavailable: verify both sensors and units.
- Empty traffic reports: check source selection and latest persisted sample. Known 1.0.7 collection gaps are tracked in issues #129–#135.
- OpenWrt upgrades: verify custom ACL files and NLBWmon service after upgrade. Preserve reviewed custom files in the sysupgrade backup.
- Never delete history or grant unrestricted permissions to clear warnings.

Report issues with version, expected and actual behavior, reproduction steps and sanitized logs. Never publish credentials or ingress session URLs.

[Release history](../../CHANGELOG.md) | [Security policy](../../SECURITY.md)
