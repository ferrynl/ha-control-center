#!/usr/bin/env bash
set -euo pipefail

image=${1:?pass the HAOS SMART worker image}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/share" "$work/block"
chmod 0777 "$work/share"

# Exercise the image's configured entrypoint and output path without passing host disks.
test "$(docker image inspect --format '{{json .Config.Cmd}}' "$image")" = '["--output","/share/control-center-smart/smart.json"]'
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,src=$work/share,dst=/share" \
  --mount "type=bind,src=$work/block,dst=/sys/block,readonly" \
  "$image" --once --output /share/control-center-smart/smart.json
python3 - "$work/share" <<'PYCODE'
import sys
from pathlib import Path

from control_center.smart_snapshot import read_snapshot

directory = Path(sys.argv[1]) / "control-center-smart"
result = read_snapshot(None, managed_directory=directory)
assert result["reason"] == "no_devices", result
assert result["binary_available"] is True, result
assert result["devices"] == [], result
PYCODE
