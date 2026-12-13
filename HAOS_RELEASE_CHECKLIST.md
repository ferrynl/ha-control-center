# Beta 6 release gates

- Native web and SMART container acceptance on amd64 and aarch64.
- Native database, Docker and CVE worker builds and CLI smoke checks on both architectures.
- Database worker read-only fixture mount and output verification on both architectures.
- Verify vulnerability scans of every published image, including worker dependencies.
- Verify HAOS manifest permissions and separate worker deployment; never give the web process the Docker socket.
- Confirm real SMART, OpenWrt and Zyxel connectivity, including TLS and credentials.
- Validate migration, restart, rollback and restoration with a real backup; preserve original apps.
- Publish immutable tested images and update HA-apps only after release gates pass.

Worker build checks do not prove host permissions, scanner database availability or actual HAOS integration.

## Installation acceptance
The current non-root image requires a preprovisioned private directory owned by UID/GID 10001 (0700). A fresh root-owned HAOS-style bind mount is explicitly tested to fail closed, not treated as an install success. Native tests also exercise both legacy import formats, stopped-container backup/archive and restoration, and rollback visibility. These synthetic tests do not validate Supervisor's real backup/restore or device access. Automatic HAOS provisioning is still a release blocker; do not publish this image as a plug-and-play update until solved.

## Scoped bootstrap candidate
The default image remains non-root. A runtime explicitly started with UID 0 and CHOWN, SETUID, SETGID can provision only its private history directory using no-follow directory descriptors. It then drops groups and UID/GID, verifies identity and enables no-new-privileges before serving ingress. Native acceptance tests exercise fresh root-owned storage and reject symlinks. No Trivy exemption is added. Supervisor support for selecting this startup identity is not yet demonstrated; packaging and real HAOS installation remain blockers.

## HAOS release candidate 0.2.0-beta.6.1
Supervisor source apps/app.py creates the private data directory with mkdir, and docker/app.py does not override image user. A separate Dockerfile.haos wrapper therefore explicitly starts with UID 0 to perform the already-tested bounded bootstrap, then checks zero permitted/effective/ambient capabilities and UID/GID 10001 before serving ingress. The generic web and all workers stay non-root. Tests exercise the actual wrapper default, not a --user override. The wrapper has no Docker socket or extra host privileges. The static root-user finding DS-0002 is expected and intentionally not suppressed; security policy review is required before merge if it blocks CI. Both release images must pass the same native bootstrap, restart, backup and high/critical vulnerability scans. New immutable version 0.2.0-beta.6.1 prevents overwriting the existing beta.6 images. Real Supervisor/hardware acceptance remains outstanding; no catalog promotion before candidate images are verified.

Restart fix: inspect existing private directory metadata without DAC_OVERRIDE while root, then reopen and verify under the service UID. Native tests wait for and verify the restarted ingress service. DS-0002 still blocks the root-bootstrap wrapper; no suppression or bypass is introduced. A narrowly scoped accepted-risk decision or alternative Supervisor-supported provisioning is required before publication.

## Final release gate
Publication is explicitly dispatched on main only after all four push workflows (foundation, source security, CodeQL, quality) have succeeded on the exact revision. The source-security DS-0002 finding is still reported and blocks release. Native acceptance additionally launches the wrapper with Docker default capabilities, verifies the application process's UID/GID, effective/permitted/ambient/inheritable capabilities and no-new-privileges through procfs. This is a Docker approximation, not a real Supervisor integration test. Supervisor's root-owned private mount cannot be initialized by the generic nonroot image without external provisioning. Do not mask the static finding or publish an image that cannot initialize on a fresh install.

## Explicit owner approval (13 December 2026)
CC-SEC-001 is approved for the exact HAOS wrapper only; see SECURITY_EXCEPTIONS.md. This supersedes the earlier pending policy decision. Full raw findings remain visible in SARIF, all other high/critical findings block publication, and actual native privilege-drop tests remain required. Real HAOS acceptance and catalog update remain pending.
