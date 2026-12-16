# Optional evidence workers
Run the database worker in an isolated container with only the required app data directories mounted read-only and a separate output directory. Directory names must match actual Supervisor slugs. Example: python -m control_center.app_database_worker --root /app-data --output /evidence/database.json. The web service reads the resulting file through CC_DATABASE_SNAPSHOT. File extension based coverage is partial, not SQL server storage.

Run the CVE worker separately with an installed, maintained Trivy binary, its vulnerability database and Docker socket access (host-equivalent privilege): python -m control_center.cve_worker --output /evidence/cve.json. Scans are sequential, reused for identical image IDs and repeated six hours after completion. CC_CVE_SNAPSHOT points the web app to the read-only snapshot. Neither worker is installed automatically in HAOS yet. Do not mount the Docker socket in the web service. Running image correlation and live acceptance remain outstanding.

## Container targets
The Dockerfile now has database-worker, docker-worker and cve-worker targets, separate from the web target. Build and test them independently before deployment. The Trivy target copies the scanner from the pinned upstream image. HAOS manifest mapping, worker image publication and real host permissions are not yet verified.

## Zyxel
The direct WAN adapter is ported from HA Bandwidth modem.py. Configure CC_ZYXEL_URL (private IPv4 HTTPS), CC_ZYXEL_USERNAME and CC_ZYXEL_PASSWORD locally. TLS verification remains mandatory. The optional nr7101 dependency is not installed in the default web image yet, pending dependency review and native architecture build tests; the dashboard reports dependency_missing instead of false success.

## Runtime identity
All images default to UID/GID 10001. Provision the web history directory /data/control-center owned by 10001:10001 with mode 0700 before starting with a bind mount. HAOS mount initialization remains a release blocker until validated; do not make /data world-writable. For workers, provision dedicated writable evidence directories and grant only necessary read access. SMART device access and Docker socket access require explicit host-specific configuration; socket access is host-equivalent regardless of UID. No automatic root fallback.

## Running image evidence

The Docker worker includes the image ID for running containers. Set both
`CC_DOCKER_SNAPSHOT` and `CC_CVE_SNAPSHOT` to fresh read-only worker snapshots
to see scan counts. A missing, ambiguous or different running image identity
leaves counts unavailable. Restart the Docker worker on beta 16 to produce the
new field. Actual HAOS worker deployment and permissions still require validation.
