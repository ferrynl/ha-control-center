#!/usr/bin/env bash
set -euo pipefail
scanner='aquasec/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36'
docker pull "$scanner"
cache="$(mktemp -d)"
trap 'rm -rf "$cache"' EXIT
failed=0
scan_image() {
  local image="$1"
  docker save "$image" -o "$cache/image.tar"
  if ! docker run --rm --user "$(id -u):$(id -g)" --cap-drop ALL \
      --security-opt no-new-privileges --env HOME=/scan \
      --mount "type=bind,src=$cache,dst=/scan" "$scanner" image \
      --db-repository ghcr.io/aquasecurity/trivy-db:2 \
      --db-repository mirror.gcr.io/aquasec/trivy-db:2 \
      --cache-dir /scan/db --input /scan/image.tar --scanners vuln \
      --no-progress --severity HIGH,CRITICAL --exit-code 1 --timeout 5m \
      >"$cache/scan.log" 2>&1; then
    failed=1
    summary="$(grep -E 'FATAL|CVE-|GHSA-|Total:' "$cache/scan.log" | cut -c1-220 | tail -10 || true)"
    printf '::error::%s scan failed: %s\n' "$image" "$(printf '%s' "$summary" | tr '\n' ' ' | sed 's/%/%25/g')"
  fi
  cat "$cache/scan.log"
  rm -f "$cache/image.tar"
}
for target in web smart-worker smart-worker-haos database-worker database-worker-haos docker-worker cve-worker traffic-worker; do
  image="cc-scan:$target"
  docker build --pull --target "$target" -t "$image" .
  if [[ "$target" == web ]]; then
    docker tag "$image" control-center:web
    docker build --pull=false -f Dockerfile.haos -t cc-scan:haos .
  fi
  # Scan exported image, with no host Docker socket mounted into the scanner.
  scan_image "$image"
done
scan_image cc-scan:haos
exit "$failed"
