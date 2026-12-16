#!/usr/bin/env bash
set -euo pipefail

image="${1:?Supply the local Control Center image}"
repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
expected_version="$(cd "$repo_root" && PYTHONDONTWRITEBYTECODE=1 python3 -c 'from control_center import VERSION; print(VERSION)')"
work="$(mktemp -d)"
network=control-center-acceptance
app=control-center-test
cleanup() {
  local result=$?
  if (( result != 0 )); then docker logs "$app" 2>&1 || true; fi
  docker rm -f "$app" >/dev/null 2>&1 || true
  docker network rm "$network" >/dev/null 2>&1 || true
  sudo rm -f -- "$work/data/control-center/storage-history.sqlite3" "$work/data/control-center/monitor-history.sqlite3" 2>/dev/null || true
  sudo rmdir -- "$work/data/control-center" "$work/data" "$work" 2>/dev/null || true
}
trap cleanup EXIT

mkdir -m 755 "$work/data"
sudo install -d -m 700 -o 10001 -g 10001 "$work/data/control-center"
chmod 755 "$work"
docker network create --internal --subnet 172.30.32.0/24 "$network"
docker run -d --init --name "$app" --network "$network" --ip 172.30.32.3 \
  --mount "type=bind,source=$work/data,target=/data" --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges "$image"

verify() {
  docker run --rm -i --network "$network" --ip 172.30.32.2 --entrypoint python "$image" - "$expected_version" <<'PY'
import json
import sys
import time
from urllib.request import ProxyHandler, build_opener

urlopen = build_opener(ProxyHandler({})).open
base = "http://172.30.32.3:8099"
for attempt in range(30):
    try:
        with urlopen(base + "/api/storage", timeout=2) as response:
            if json.load(response)["history_status"] == "available":
                break
    except OSError as error:
        last_error = error
    time.sleep(1)
else:
    raise AssertionError(f"Storage did not become available: {locals().get('last_error')}")
with urlopen(base + "/api/overview", timeout=2) as response:
    assert json.load(response)["version"] == sys.argv[1]
with urlopen(base + "/api/security", timeout=2) as response:
    checks = {row["key"]: row["status"] for row in json.load(response)["checks"]}
    assert checks["non_root"] == checks["effective_capabilities"] == checks["no_new_privileges"] == "ok", checks
PY
}
verify
docker run --rm -i --network "$network" --ip 172.30.32.4 --entrypoint python "$image" - <<'PY'
from urllib.error import HTTPError
from urllib.request import Request, urlopen

try:
    urlopen(Request("http://172.30.32.3:8099/api/overview",
                    headers={"X-Forwarded-For": "172.30.32.2"}), timeout=2)
except HTTPError as error:
    assert error.code == 403
else:
    raise AssertionError("Unexpected direct access to ingress")
PY
docker exec --user 10001:10001 "$app" python -c \
  'from control_center.storage_history import StorageHistory; from datetime import datetime, timezone; StorageHistory("/data/control-center/storage-history.sqlite3").record([{"slug": "fixture", "data_bytes": 2048, "config_bytes": 0}], datetime.now(timezone.utc))'
docker restart "$app"
verify
docker run --rm --network "$network" --ip 172.30.32.2 --entrypoint python "$image" -c \
  'import json, urllib.request; rows=json.load(urllib.request.urlopen("http://172.30.32.3:8099/api/storage/history/fixture",timeout=3))["daily"]; assert len(rows)==1 and rows[0]["reported_bytes"]==2048, rows'
