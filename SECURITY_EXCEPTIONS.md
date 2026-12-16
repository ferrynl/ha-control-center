# Explicitly accepted security risk CC-SEC-001

Owner approval: Ferry, 13 December 2026, for the HAOS temporary root bootstrap only.

Finding: Trivy DS-0002, Dockerfile.haos line 4, exact reviewed wrapper content. Supervisor creates a root-owned private /data directory and does not override image UID. Bootstrap prepares only its own directory, rejects symlinks, drops UID/GID and groups, sets no-new-privileges and verifies zero permitted, effective and ambient capabilities before running ingress. Generic web and workers remain nonroot. No Docker socket or additional host privileges in the wrapper.

Scope: beta 6.1 experimental HAOS package. Review before any subsequent release or wrapper/bootstrap/permissions change; this is not approval for permanent root services or other images. Full SARIF is uploaded unchanged, including this finding. The separate policy gate rejects all other high/critical findings, invalid reports and scanner execution errors. Native tests on both architectures remain mandatory. Real HAOS acceptance remains outstanding.

Residual risk: initialization executes as root within the container; this is not equivalent to a fully nonroot image. Do not mark the raw finding fixed or globally suppress DS-0002.

## Version-only reissue as beta 7
Reviewed 13 December 2026: beta 7 is the same HAOS bootstrap and runtime implementation as beta 6.1, with version metadata and matching test expectations changed to work around the reported HA update detection issue. The previously approved CC-SEC-001 risk is unchanged; the exact wrapper and source policy are unchanged. Full native and security checks and exact-image publication gates must pass again. No additional privileges are authorized. Real HAOS acceptance remains outstanding.

## Beta 8 interface revision
Bootstrap, HAOS wrapper, permissions and security gate unchanged; the changes concern browser layout and navigation only. Re-run all native and source security checks before release. Real HAOS acceptance remains required.


## Code scanning alert 3

The scanner finding remains accurate for the HAOS wrapper. The accepted-risk decision for CC-SEC-001 documents the exact wrapper and the residual risk. If the owner elects to close the alert under that decision, use **Won't fix** with a reference to CC-SEC-001. A future fully nonroot HAOS startup would require a Supervisor-supported way to provision private persistent storage on a fresh install.
