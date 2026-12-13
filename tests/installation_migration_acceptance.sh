#!/usr/bin/env bash
set -euo pipefail
image="${1:?image required}"
work="$(mktemp -d)"
trap 'sudo rm -rf -- "$work"' EXIT
chmod 755 "$work"
mkdir -m 755 "$work/fresh" "$work/data" "$work/restored"
sudo chown root:root "$work/fresh" "$work/data" "$work/restored"
# An unprovisioned root-owned HAOS-style bind mount must fail safely.
if docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,src=$work/fresh,dst=/data" "$image" > "$work/start.log" 2>&1; then
  echo "Unexpected startup with unwritable mount" >&2
  exit 1
fi
grep -F 'Cannot initialize private history storage' "$work/start.log"
test ! -e "$work/fresh/control-center"
sudo install -d -m 700 -o 10001 -g 10001 "$work/data/control-center"
run_python() {
  local data="$1"
  docker run --rm -i --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
    --mount "type=bind,src=$data,dst=/data" --entrypoint python "$image" -
}
run_python "$work/data" <<'PY'
import io, json, sqlite3
from pathlib import Path
from control_center.start import prepare_history_directory
from control_center.migration_store import MigrationStore
prepare_history_directory()
root = Path("/data/control-center")
legacy = root / "legacy.sqlite3"
with sqlite3.connect(legacy) as db:
    db.execute("CREATE TABLE traffic (hour TEXT,kind TEXT,source TEXT,label TEXT,rx INTEGER,tx INTEGER)")
    db.execute("INSERT INTO traffic VALUES ('2026-12-01T10','host','eth0','Host',10,20)")
raw = legacy.read_bytes()
security = json.dumps({"schema_version":3,"history":[{"sampled_at":1797148800,"cpu":5}]}).encode()
store = MigrationStore(root)
assert store.import_upload(io.BytesIO(raw),len(raw),"bandwidth")["bandwidth_rows"] == 1
assert store.import_upload(io.BytesIO(security),len(security),"security")["performance_rows"] == 1
assert legacy.read_bytes() == raw
assert len(store.read()["bandwidth"]) == len(store.read()["performance"]) == 1
store.toggle("security")
assert store.status()["security"]["archived"]
PY
# Simulate a stopped app's backup and restore, retaining permissions.
sudo tar -C "$work/data" -cpf "$work/backup.tar" control-center
sudo tar -C "$work/restored" -xpf "$work/backup.tar"
run_python "$work/restored" <<'PY'
from control_center.start import prepare_history_directory
from control_center.migration_store import MigrationStore
prepare_history_directory()
store = MigrationStore("/data/control-center")
assert len(store.read()["bandwidth"]) == 1
assert store.status()["security"]["archived"]
store.toggle("security",restore=True)
assert store.read()["performance"][0]["cpu"] == 5
assert store.read()["bandwidth"][0]["rx"] == 10
PY
