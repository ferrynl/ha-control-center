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
