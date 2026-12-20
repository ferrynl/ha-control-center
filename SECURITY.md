# Security policy

Home Control Center is experimental. Report vulnerabilities privately through GitHub's private vulnerability reporting when enabled; otherwise contact the maintainer privately before publishing details. Never include credentials, tokens, private network details or raw diagnostics in a public issue.

Security gates: CodeQL for Python and JavaScript, source secret/configuration scans, native AMD64 and ARM64 tests, and HIGH/CRITICAL container vulnerability checks. Failed or missing checks block release promotion. Dependency updates require review and successful tests. The web service must not receive the Docker socket.

Supported releases: the current experimental beta only; retain existing standalone apps until migration is validated.

## Source-code review

**Ingebouwde broncodecontrole** runs on demand against the installed Control Center Python package. It reports direct dynamic SQL, explicit TLS verification changes, subprocess shell use and world-writable modes. Results show the matched file and line and are advisory. Coverage is limited to the built-in rules and the bundled Python source. [#106](https://github.com/ferrynl/ha-control-center/issues/106)

The advisory Semgrep workflow scans the checked-out revision with the public Semgrep default ruleset and publishes a JSON artifact. Its rule coverage can differ from Semgrep Code, including proprietary rules and project-specific configuration. Review findings in context before marking them fixed or dismissing them.

In Security, open the JSON artifact or a Semgrep Code CSV in **Broncodebevindingen · Semgrep**. The report stays in the browser while that page is open. The CVE worker continues to inspect installed packages and images.

The December 20 export is tracked in [#104](https://github.com/ferrynl/ha-control-center/issues/104). Inspection of the current code shows that the flagged migration SQL builds identifiers from fixed internal schemas, the shared import paths use fixed filenames with no-follow opens, and the static asset handler uses a fixed route table. The private history directory requires mode 0700. NextDNS uses an explicit certificate-validating TLS context. These observations apply to the inspected code; the Semgrep findings remain pending review against their scanned revisions.
