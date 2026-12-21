#!/usr/bin/env bash
set -euo pipefail
image="${1:?image required}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/input/app_test" "$work/output"
printf 'abc' > "$work/input/app_test/test.db"
printf 'de' > "$work/input/app_test/test.db-wal"
docker run --rm --user "$(id -u):$(id -g)" --network none --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,src=$work/input,dst=/app-data,readonly" \
  --mount "type=bind,src=$work/output,dst=/evidence" \
  "$image" --root /app-data --output /evidence/database.json --once
python3 - "$work/output/database.json" <<'PY'
import json, sys
with open(sys.argv[1]) as stream:
    data = json.load(stream)
assert data["apps"] == [{"slug": "app_test", "database_bytes": 5, "database_scope": "sqlite_candidates"}], data
PY
test "$(cat "$work/input/app_test/test.db")" = abc
