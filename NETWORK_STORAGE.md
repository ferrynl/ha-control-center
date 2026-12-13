# Network and storage integration

The optional direct NextDNS monitor reuses the bounded probe implementation from HA Bandwidth (upstream baseline recorded in ROADMAP.md). Configure CC_NEXTDNS_PROFILE and optionally CC_NEXTDNS_IPV4_PRIMARY / CC_NEXTDNS_IPV4_SECONDARY in the local container environment; no probes run without a valid profile. Do not enable both apps' direct probes unnecessarily. HAOS configuration UI and direct OpenWrt/Zyxel collectors remain open.

Docker storage normalization separates image size, image unique size and writable layer from Supervisor app data/config. It is not yet attached to a live collector or dashboard; do not expose the Docker socket to the web service. Database-specific growth and verified per-app backup archive size remain open.
