#!/usr/bin/env bash
set -euo pipefail
scanner='aquasec/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36'
docker pull "$scanner"
cache="$(mktemp -d)"
trap 'rm -rf "$cache"' EXIT
failed=0
for target in web smart-worker database-worker docker-worker cve-worker; do
  image="cc-scan:$target"
  docker build --pull --target "$target" -t "$image" .
  if [[ "$target" == web ]]; then
    docker tag "$image" control-center:web
    docker build --pull=false -f Dockerfile.haos -t cc-scan:haos .
  fi
  # Scan exported image, not a mounted host Docker socket.
  docker save "$image" -o "$cache/image.tar"
  if ! docker run --rm --user "$(id -u):$(id -g)" --cap-drop ALL --security-opt no-new-privileges --env HOME=/scan --mount "type=bind,src=$cache,dst=/scan" "$scanner" image \
      --cache-dir /scan/db --input /scan/image.tar --scanners vuln \
      --severity HIGH,CRITICAL --exit-code 1 --timeout 5m; then
    failed=1
  fi
  rm -f "$cache/image.tar"
done
docker save cc-scan:haos -o "$cache/image.tar"
if ! docker run --rm --user "$(id -u):$(id -g)" --cap-drop ALL --security-opt no-new-privileges --env HOME=/scan --mount "type=bind,src=$cache,dst=/scan" "$scanner" image \
  --cache-dir /scan/db --input /scan/image.tar --scanners vuln --severity HIGH,CRITICAL --exit-code 1 --timeout 5m; then
  failed=1
fi
exit "$failed"
