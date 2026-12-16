# Testing legacy history migration

Use an exported HA Bandwidth database backup and a Security Center Pro schema 3 diagnostics export as inputs. Either file can be omitted. Run the command from this repository with Python or from its developer container with the source files mounted read-only.

```sh
python -m control_center.migrate_history \
  --bandwidth bandwidth-backup.sqlite3 \
  --security security-center-diagnostics.json \
  --output imported-history.sqlite3
```

The command creates a new SQLite database with schema version 1 and prints its row counts. It imports the HA Bandwidth hourly traffic table with the original local hour labels and the Security Center CPU, RAM and swap history with original timestamps. Review the counts and samples against the two source exports before using this database for further migration work.

The migrator checks free space, validates the supported schemas and measurement fields, and checks SQLite integrity. A validation or write failure leaves the destination uncreated. The destination directory must already exist. On Linux it must support hard links for atomic publication. To retry after a successful import, use a new destination filename.

To review the import in Control Center, set `CONTROL_CENTER_IMPORTED_HISTORY_PATH` to the new database and start the server. The Bandwidth and Performance modules show up to 48 of the most recent records each. Remove the environment setting to hide the imported history again. Settings, additional history, and live HAOS migration remain separate integration work.

## Preflight without publishing an import

Add `--dry-run` to the command above. This executes the same schema, free-space and integrity checks in a disposable database, reports the supported row counts, then removes the temporary database. The source files and existing destination are untouched. This is a developer CLI, not yet an HAOS migration wizard.

## Migration completeness and cutover (issue #6)

Keep both source apps installed and create verified HA backups before cutover. Inventory source versions, tables, history ranges and settings. Explicitly account for traffic, device/group metadata, Wi-Fi/router/DNS health, alerts, storage and SMART history, security reports and non-secret settings. Credentials must be transferred only through an explicit local secure configuration flow, never a diagnostics export. Unsupported fields must be listed rather than silently discarded. Compare counts and time ranges, validate destination restart and rollback, and only then stop duplicate collectors or publishers. Never delete source backups or apps automatically.

## Dashboard preview

Settings · Migration accepts one offline HA Bandwidth SQLite backup (up to 1 GiB) or Security Center schema 3 JSON export (up to 16 MiB). The administrator selects a source and file and presses Run migration preview. The server validates a temporary copy and reports supported row counts; temporary files are removed. No live history is replaced. Final import, backup verification and full settings transfer remain separate work.

## Import, rollback and restore

After a successful dashboard preview, explicitly confirm import. Each source is stored in its own validated SQLite database under the private app data directory. Imports coexist and survive restart; an existing active or archived import is never overwritten. Rollback archives a selected import without deleting its bytes; restore makes it visible again. This affects imported history only, not the live measurements or the original apps. Settings, additional historical tables and HAOS validation remain open.

## Settings preview

The migration panel accepts a legacy JSON settings object up to 64 KiB. Only explicitly allowlisted typed preferences are returned. Network endpoints and credentials are never echoed or persisted by this preview; they must be configured locally. Unknown fields are counted, not copied. The preview does not apply preferences or start duplicate collectors. Actual settings integration remains open.

Reviewed non-secret settings can now be saved atomically to the private data directory. They survive restarts and are merged with previously saved preferences. They are staged preferences only: no collector is activated and no network endpoint or credential is copied. Runtime settings integration and secure local reconfiguration remain required.

## Beta 15 HAOS acceptance

Beta 14 imported both source snapshots on HAOS. Before switching over, use the
local handoff for large databases and compare the preview's imported table counts,
traffic totals and excluded tables with the source inventory. An excluded table
is outside the current import coverage. Keep the original snapshots available.

1. Prepare and preview both sources. Confirm each local snapshot becomes
   available without reloading and each import is listed after confirmation.
2. Review settings for each source independently. Verify saved preferences after
   restart, and configure credentials or endpoints locally where needed.
3. Compare the imported graphs and security observations with source records.
   Confirm live measurements resume and verify the time range across the
   transition after restarting Control Center.
4. Roll back each import, confirm its history is hidden, then restore and verify
   the same records return. Verify the source apps and backups are still usable.
5. Check OpenWrt, Zyxel and NextDNS timestamps and coverage. Before enabling a
   replacement collector, stop the equivalent legacy collector or publisher.

## Beta 16 upload preview

The browser reports upload progress, then waits for validation. Cancelling the
preview closes the browser request. If the upload already reached Control
Center, validation can finish in the background without publishing history.
An upload import requires the same file digest as the successful preview.
Local imports retain the existing snapshot-digest check and atomic publication.

On HAOS, check that the imported history and the saved live performance chart
remain visible after restart. An old imported sample and a current live sample
can have different measurement scopes. Compare both against their source
before switching collectors over.
