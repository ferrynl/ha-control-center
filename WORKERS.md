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

## Searchable security findings from beta 19

Run the CVE and Docker workers separately on the Home Assistant Docker host.
The native worker images use the tags
`ghcr.io/ferrynl/ha-control-center-cve-worker-{arch}:0.2.0-beta.28` and
`ghcr.io/ferrynl/ha-control-center-docker-worker-{arch}:0.2.0-beta.28`.
Use `amd64` or `aarch64` for `{arch}`, or build the corresponding Dockerfile
targets from the release commit.

On HAOS, mount the host directory that appears in Control Center as
`/share/control-center-evidence` into both workers at `/evidence`. Provision
that directory for UID/GID 10001 with mode 0750 or 0755. Set the Docker worker's
output to `/evidence/docker.json` and the CVE worker's output to
`/evidence/cve.json`. Both file owners must match Control Center's service UID,
and group/world write access is rejected. Control Center uses its existing
read-only share mapping. Explicit `CC_DOCKER_SNAPSHOT` and `CC_CVE_SNAPSHOT`
paths take precedence in standalone deployments.

The workers still need permission to access the host Docker socket. That
permission is host-equivalent and belongs on the isolated workers only.
Trivy needs vulnerability database access. A writable mount at
`/tmp/trivy-cache` can preserve its cache across worker recreation.

Run a new scan with the current CVE worker to populate searchable details.
Older reports with totals remain visible in scan coverage. Scan execution,
worker permissions and the resulting app coverage need verification on actual HAOS.

## Install from the Home Assistant app store

The [Control Center CVE Worker](https://github.com/ferrynl/ha-apps/tree/main/control_center_cve_worker)
is a separate Supervisor-managed app. Install it from the same app store
repository as Home Control Center Beta. Turn off Protection mode for the worker
to grant Docker API access, then start it. Use Supervisor's Auto update option
to receive and restart on new worker releases. The worker provisions the shared
evidence directory and connects to Control Center automatically.

Before migrating an existing manual installation, stop the old worker and leave
its evidence directory in place. Supervisor can only stop containers it manages.

## Start scans from Security checks

For a manual installation, use the CVE worker with `--control --output /evidence/cve.json`.
Keep it running with the same Docker socket and evidence mount described above.
For example, after provisioning the host evidence directory:

```bash
docker run -d --restart unless-stopped --name control-center-cve \
  --group-add "$(stat -c '%g' /var/run/docker.sock)" \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$EVIDENCE_DIR:/evidence" \
  "ghcr.io/ferrynl/ha-control-center-cve-worker-$ARCH:0.2.0-beta.28" \
  --control --output /evidence/cve.json
```

Use the same architecture and host evidence path as in the worker setup above.
Use one CVE worker per evidence directory. In control mode it scans on startup
and every six hours, accepts manual scan requests, and maintains `docker.json`
on the same mount. A separate Docker inventory worker is optional in this mode.

On HAOS, Control Center connects to `/share/control-center-evidence/scan.sock`
through its existing read-only mount. For standalone installations set
`CC_SCAN_SOCKET` to the equivalent path in the web container. Both processes
must use the same service UID. The evidence directory and scanner socket must
be owned by that UID. The web container relies on the control socket and its
read-only snapshots. The Docker socket remains mounted only in the worker.

After installation, **Security checks → Scan starten** requests a scan and
shows its status. **Resultaten vernieuwen** rereads the existing results.
`--once` still produces a manual snapshot and exits without a control listener.

Beta 22 reports discovery, database preparation, image scans, running-image
verification and result processing. Upgrade both the dashboard and CVE worker
to see phase and per-app progress. The status socket and evidence mount are unchanged.


### Interpreting a zero result

A digest match confirms that the results apply to the currently running image. Trivy matches known advisories against the packages it detected. Check the detected-package count in Security after a new scan with the beta 25 worker. Older snapshots may lack package coverage. File and line evidence comes from the scanner's package path or exact package ID and lockfile location. System package advisories commonly have no source line.


### Rerunning a scan on HAOS

Keep the existing evidence files and worker cache. The worker atomically replaces the published snapshot after scanning. The socket, evidence directory and database cache are part of the working setup. Emptying them cannot generate an advisory source line.

With beta 27 or later, the scan panel verifies that the view uses the snapshot published by the connected worker for that run. If it reports a mismatch, compare the worker's output mount with the app's evidence directory. An explicit `CC_CVE_SNAPSHOT` overrides the app's default shared snapshot path. The app and worker should reference the same file. Compare the active worker image with `docker inspect control-center-cve --format '{{.Config.Image}}'` if the installation uses that container name.


### Managed scan actions

Use the beta 30 or later managed CVE Worker to control scans in Security. Choose
the apps to scan and start the job. The managed worker does not start an
all-app scan on startup. A cancelled job keeps the previous snapshot. Clear
findings to reset the CVE snapshot while retaining the app inventory and scanner
cache. Older or manually launched workers cannot use the Security scan controls.


## Home Assistant OS SMART companion

Install **Control Center SMART Worker** alongside a matching Control Center release. The worker starts manually by default. Supervisor protection must be disabled for the worker if hardware access is otherwise blocked. This grants broad host access to that companion; the web app remains unprivileged and reads a bounded snapshot from its existing read-only share.

The worker uses fixed SMART read commands for up to eight SATA or NVMe block devices and reports sanitized metrics every five minutes via `/share/control-center-smart/smart.json`. The app shows fresh measurements, permission failures, unsupported devices or a stale snapshot. A container fixture verifies the snapshot contract. Physical SATA/NVMe capability and any USB bridge restrictions must be validated on the user's Home Assistant OS host. [#2](https://github.com/ferrynl/ha-control-center/issues/2)


## Home Assistant OS database companion

Install and start **Control Center Database Worker** alongside a matching Control Center release. Supervisor mounts app configuration directories read-only at `/addon_configs`. The worker writes only normalized per-app measurements to `/share/control-center-database/database.json` every hour. Control Center imports the snapshot on its storage refresh.

PostgreSQL coverage is limited to regular files under local cluster `base` and `global` directories. External tablespaces, WAL and private app data paths are outside scope. SQLite measurements based on filenames are labeled as candidates. Growth compares daily endpoints with the same measurement scope. No database contents or credentials are opened. [#3](https://github.com/ferrynl/ha-control-center/issues/3)


## Live traffic sources

Control Center records Supervisor app network bytes for running apps with attributable counters. App traffic includes local traffic. Shared-network apps have no independent Supervisor counter, and Supervisor does not report destinations per app.

The optional **Control Center Traffic Worker** observes the host default-route interface, or one interface specified in its Home Assistant options. It stores only traffic totals per remote IP and hour. It has host networking and NET_RAW to read headers, with no Docker socket or network control capability. Control Center reads the resulting history on its existing read-only share.

For device traffic, configure OpenWrt as usual and make its Bandwidth Monitor available to the configured router account. Control Center reads the two fixed LuCI Bandwidth Monitor queries and records counter deltas. It does not derive breakdowns from WAN totals. [#4](https://github.com/ferrynl/ha-control-center/issues/4)
