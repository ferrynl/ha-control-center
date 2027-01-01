#!/usr/bin/env bash
set -euo pipefail
image="${1:?image required}"
test "$(docker image inspect --format '{{.Config.User}}' "$image")" = 0:0
work="$(mktemp -d)"
app="cc-bootstrap-test"
net="cc-bootstrap-net"
cleanup() {
  result=$?
  if (( result != 0 )); then docker logs "$app" 2>&1 || true; fi
  docker rm -f "$app" >/dev/null 2>&1 || true
  docker network rm "$net" >/dev/null 2>&1 || true
  sudo rm -rf -- "$work"
}
trap cleanup EXIT
chmod 755 "$work"
mkdir -m 755 "$work/data" "$work/bad"
sudo chown root:root "$work/data" "$work/bad"
# Reject a symlink rather than following it or changing its target.
sudo ln -s /tmp "$work/bad/control-center"
if docker run --rm --network none --cap-drop ALL --cap-add CHOWN --cap-add SETUID --cap-add SETGID --security-opt no-new-privileges \
  --mount "type=bind,src=$work/bad,dst=/data" "$image" > "$work/bad.log" 2>&1; then
  exit 1
fi
grep -F 'Cannot initialize private history storage' "$work/bad.log"
test -L "$work/bad/control-center"
docker network create --internal --subnet 172.30.32.0/24 "$net"
docker run -d --name "$app" --network "$net" --ip 172.30.32.3 --read-only \
  --cap-drop ALL --cap-add CHOWN --cap-add SETUID --cap-add SETGID --security-opt no-new-privileges \
  --mount "type=bind,src=$work/data,dst=/data" "$image"
verify() {
docker run --rm -i --network "$net" --ip 172.30.32.2 --user 10001:10001 --entrypoint python "$image" - <<'PY'
import json,time,urllib.request
for _ in range(30):
    try:
        with urllib.request.urlopen("http://172.30.32.3:8099/api/security",timeout=2) as response:
            rows={x["key"]:x["status"] for x in json.load(response)["checks"]}
        break
    except OSError:
        time.sleep(1)
else:
    raise AssertionError("Bootstrap web service unavailable")
assert rows["non_root"] == rows["effective_capabilities"] == rows["no_new_privileges"] == "ok", rows
PY

}
verify
test "$(sudo stat -c '%u:%g:%a' "$work/data/control-center")" = 10001:10001:700
test "$(sudo stat -c '%u:%g:%a' "$work/data")" = 0:0:755
# A Supervisor TCP watchdog needs no HTTP API access or extra privilege.
# Exercise the exact listener from a non-ingress address, and ensure the
# protected HTTP APIs remain forbidden.
probe() {
docker run --rm -i --network "$net" --ip 172.30.32.4 --user 10001:10001 --entrypoint python "$image" - "$1" <<'PY'
import socket, sys, urllib.error, urllib.request
expected = sys.argv[1]
try:
    with socket.create_connection(("172.30.32.3", 8099), timeout=3):
        live = True
except OSError:
    live = False
assert live == (expected == "up"), (expected, live)
if live:
    try:
        urllib.request.urlopen("http://172.30.32.3:8099/api/security", timeout=3)
    except urllib.error.HTTPError as error:
        assert error.code == 403, error.code
    else:
        raise AssertionError("Non-ingress access unexpectedly allowed")
PY
}
probe up
# The web container without a Docker socket must report a missing socket,
# not fabricate counters or require expanded privileges.
docker exec -i --user 10001:10001 "$app" python - <<'PY'
from concurrent.futures import ThreadPoolExecutor
from control_center.docker_traffic import collect
with ThreadPoolExecutor() as pool:
    result = collect(pool)
assert result["status"] == "docker_unavailable", result
assert result["reason"] == "socket_missing", result
assert "rows" not in result, result
PY
# Seed real device history in the persistent data directory with the router
# collector disabled. Verify the stored data after stop/start.
docker exec -i --user 10001:10001 "$app" python - <<'PY'
from datetime import datetime, timedelta, timezone
from control_center.native_traffic import NativeTrafficHistory
history = NativeTrafficHistory("/data/control-center/router-device-traffic.sqlite3", "device")
start = datetime.now(timezone.utc) - timedelta(seconds=60)
history.record(start, [("fixture", "Fixture", 100, 25)], "period")
history.record(start + timedelta(seconds=30), [("fixture", "Fixture", 140, 35)], "period")
PY
db="$work/data/control-center/router-device-traffic.sqlite3"
before="$(sudo sha256sum "$db")"
docker stop "$app" >/dev/null
probe down
docker start "$app" >/dev/null
verify
probe up
test "$(sudo sha256sum "$db")" = "$before"
docker exec -i --user 10001:10001 "$app" python - <<'PY'
import sqlite3
from contextlib import closing
with closing(sqlite3.connect("file:/data/control-center/router-device-traffic.sqlite3?mode=ro", uri=True)) as db:
    assert db.execute("SELECT SUM(rx), SUM(tx) FROM bandwidth_traffic WHERE source=?", ("fixture",)).fetchone() == (40, 10)
PY
docker exec --user 10001:10001 "$app" python -c 'from control_center.start import prepare_history_directory; prepare_history_directory()'
# Repeat with Docker's default capability set, closer to Supervisor's launch.
# The web process must still have no effective capabilities and no privilege gains.
docker rm -f "$app" >/dev/null
docker run -d --name "$app" --network "$net" --ip 172.30.32.3 --read-only \
  --security-opt no-new-privileges \
  --mount "type=bind,src=$work/data,dst=/data" "$image"
verify
docker exec --user 10001:10001 "$app" python -c 'from pathlib import Path; s=dict(line.split(":",1) for line in Path("/proc/1/status").read_text().splitlines() if ":" in line); assert s["Uid"].split()==["10001"]*4; assert s["Gid"].split()==["10001"]*4; assert all(int(s[k],16)==0 for k in ("CapEff","CapPrm","CapAmb","CapInh")); assert s["NoNewPrivs"].strip()=="1"'
