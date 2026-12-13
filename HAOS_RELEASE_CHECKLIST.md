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
