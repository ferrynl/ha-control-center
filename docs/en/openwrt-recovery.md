# OpenWrt read-only integration recovery
This procedure applies to WAN and per-device traffic. A healthy WAN status does not establish that netlink accounting is working.
## Verify before changing permissions
1. Check the installed firmware and packages through LuCI or the router's SSH shell. On newer OpenWrt releases use its installed package manager (e.g. apk), not an assumed opkg command.
2. As router administrator, check the selected interface with `ubus call network.interface.wan status` (replace wan with the configured interface). Check `ubus call network.device status '{"name":"wan"}'` using the actual reported device. Check `/usr/libexec/nlbwmon-action periods` and `/usr/libexec/nlbwmon-action download -g mac,ip`.
3. Root shell checks only prove the local service works. In Control Center use the configured dedicated non-root RPC account and inspect **Network > OpenWrt**. It distinguishes WAN from Bandwidth Monitor. An access-denied stage identifies the failed request. Do not send passwords, raw session tokens, device tables or unredacted logs to public issues.
## Minimum permissions
The current integration calls these read operations:
- `network.interface.<configured-interface>: status` and `network.device: status`.
- Optional `luci-rpc: getHostHints` for names.
- LuCI CGI execution permission for precisely `/usr/libexec/nlbwmon-action periods` and `/usr/libexec/nlbwmon-action download -g mac,ip`. The shipped LuCI nlbwmon package uses `cgi-io` exec and file execution ACLs. Verify the syntax against the installed package and restrict the account to the required commands. Do not grant general file.exec, wildcard command execution, write permission, backup/restore or commit operations to the integration. No nlbwmon ubus object is assumed.
After editing permissions as administrator, reload rpcd in a maintenance window, then test again with the same dedicated account. Prefer HTTPS with a trusted router certificate. Do not expose the router RPC interface to the internet.
## Firmware upgrade and accounting
- Export a router configuration backup and bandwidth database backup before upgrading. Preserve custom ACL JSON files and the actual nlbwmon database directory (find it with `uci -q get nlbwmon.@nlbwmon[0].database_directory`) through the firmware's supported backup mechanism. Review `/etc/sysupgrade.conf` and `sysupgrade -l`; verify the resulting backup rather than assuming package files or data survive.
- After upgrade verify packages, persisted ACLs and database, then check both traffic streams in Control Center. Do not remove the original database.
- If the router logs netlink buffer errors, collect local evidence: nlbwmon settings, `sysctl net.core.rmem_max net.core.rmem_default`, conntrack counts/limits and the time of failed samples. A configured buffer differing from a sysctl limit is not proof of the effective socket size. Do not automatically tune sysctl values or clear conntrack/database state.
- An empty or invalid sample is not zero traffic. Control Center rejects malformed counter samples, preserves existing history and reports the last successful recorded observation of the current monitor session. A valid response cannot prove that the router's accounting has captured all packets. Verify against LuCI, restart and prior periods.
The firmware-specific live acceptance test must be performed on the actual router; mocked CI tests do not establish compatibility with every installed firmware build.
