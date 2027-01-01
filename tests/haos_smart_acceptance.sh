#!/usr/bin/env bash
set -euo pipefail

image=${1:?pass the HAOS SMART worker image}
work=$(mktemp -d)
mkdir "$work/share" "$work/block"
chmod 0777 "$work/share"
chmod 0755 "$work/block"

cleanup() {
  if [[ -d "$work/share/control-center-smart" ]]; then
    docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
      --mount "type=bind,src=$work/share,dst=/share" --entrypoint /bin/rm \
      "$image" -f /share/control-center-smart/smart.json
  fi
  rm -rf "$work"
}
trap cleanup EXIT

# Exercise the image's configured entrypoint and output path without passing host disks.
test "$(docker image inspect --format '{{json .Config.Cmd}}' "$image")" = '["--output","/share/control-center-smart/smart.json"]'
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,src=$work/share,dst=/share" \
  --mount "type=bind,src=$work/block,dst=/sys/block,readonly" \
  "$image" --once --output /share/control-center-smart/smart.json
docker run --rm -i --network none --user 10001:10001 --cap-drop ALL \
  --security-opt no-new-privileges --mount "type=bind,src=$work/share,dst=/share,readonly" \
  --entrypoint python "$image" - <<'PYCODE'
from control_center.smart_snapshot import HAOS_SMART_DIRECTORY, read_snapshot

result = read_snapshot(None, managed_directory=HAOS_SMART_DIRECTORY)
assert result["reason"] == "no_devices", result
assert result["binary_available"] is True, result
assert result["devices"] == [], result
assert result["sys_rawio"] is False, result
PYCODE

# Verify the isolated image can observe the single documented capability.
# No host block devices, Docker socket or network are passed to this test.
docker run --rm --network none --cap-drop ALL --cap-add SYS_RAWIO \
  --security-opt no-new-privileges --entrypoint python "$image" \
  -c 'from control_center.smart_worker import rawio_available; assert rawio_available() is True'
