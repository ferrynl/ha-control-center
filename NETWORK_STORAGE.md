# Network and storage integration

The optional direct NextDNS monitor reuses the bounded probe implementation from HA Bandwidth (upstream baseline recorded in ROADMAP.md). Configure CC_NEXTDNS_PROFILE and optionally CC_NEXTDNS_IPV4_PRIMARY / CC_NEXTDNS_IPV4_SECONDARY in the local container environment; no probes run without a valid profile. Do not enable both apps' direct probes unnecessarily. The Network page provides local collector settings for NextDNS, OpenWrt and Zyxel.

Docker storage normalization separates image size, image unique size and writable layer from Supervisor app data/config. It is not yet attached to a live collector or dashboard; do not expose the Docker socket to the web service. Database-specific growth and verified per-app backup archive size remain open.


## LAN collector settings

Open **Network & devices** and expand the OpenWrt or modem settings as an administrator. Enter a private IPv4 address and credentials for the OpenWrt ubus endpoint. Enter the WAN interface if it differs from `wan`. Direct Zyxel polling requires an HTTPS certificate trusted by the app. Alternatively, select the two Home Assistant cumulative byte sensors for download and upload. Saved settings override collector environment variables and take effect on the next poll. Leave the password blank to reuse the existing password for the same address and username. The local settings file is readable only by the app user.
