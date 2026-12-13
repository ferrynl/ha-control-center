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
