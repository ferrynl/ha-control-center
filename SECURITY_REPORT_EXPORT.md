# Local security evidence export

From Security, select **Lokale CVE-gegevens downloaden (JSON)** (Download local CVE data). The read-only `api/security/report.json` endpoint uses the same restricted HA ingress and fresh Docker/CVE worker correlation as the existing Security view. It records per-app image ID, observed counts, fix availability when detailed findings reconcile, and coverage. Host architecture is separate from image architecture; unverified image architecture and version remain null.

Only matched evidence with detected packages may report numeric totals. Unmatched, missing, stale or package-inventory-unavailable evidence has null counts. Previous evidence after a failed scan is explicitly marked. Findings omit titles, file paths and package locations.

This is evidence from the local installed images, not the published catalogue. It can be shared manually with authorized maintainers; the application does not send anything to GitHub, request credentials, or change scanner permissions. Never publish local inventory publicly. Independently scan published images through private engineering workflows.
