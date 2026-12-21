#!/usr/bin/env bash
set -euo pipefail

image=${1:?pass the HAOS database worker image}
work=$(mktemp -d)
cluster="$work/config/app_postgres/postgres"
mkdir -p "$cluster/base/1" "$cluster/global" "$cluster/pg_wal" "$work/share"
chmod 0777 "$work/share"
chmod -R a+rX "$work/config"
printf '15\n' > "$cluster/PG_VERSION"
printf '12345' > "$cluster/base/1/100"
printf '789' > "$cluster/global/200"
printf 'excluded' > "$cluster/pg_wal/0001"

cleanup() {
  if [[ -d "$work/share/control-center-database" ]]; then
    docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
      --mount "type=bind,src=$work/share,dst=/share" --entrypoint /bin/rm \
      "$image" -f /share/control-center-database/database.json
  fi
  rm -rf "$work"
}
trap cleanup EXIT

test "$(docker image inspect --format '{{json .Config.Cmd}}' "$image")" = '["--root","/addon_configs","--output","/share/control-center-database/database.json"]'
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,src=$work/config,dst=/addon_configs,readonly" \
  --mount "type=bind,src=$work/share,dst=/share" \
  "$image" --once --root /addon_configs --output /share/control-center-database/database.json

docker run --rm -i --network none --user 10001:10001 --cap-drop ALL \
  --security-opt no-new-privileges --mount "type=bind,src=$work/share,dst=/share,readonly" \
  --entrypoint python "$image" - <<'PYCODE'
from control_center.database_snapshot import HAOS_DATABASE_DIRECTORY, read

result = read(None, managed_directory=HAOS_DATABASE_DIRECTORY)
assert result == [{"slug": "app_postgres", "database_bytes": 8, "database_scope": "postgresql"}], result
PYCODE
