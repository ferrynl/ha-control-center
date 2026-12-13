# Security policy

Home Control Center is experimental. Report vulnerabilities privately through GitHub's private vulnerability reporting when enabled; otherwise contact the maintainer privately before publishing details. Never include credentials, tokens, private network details or raw diagnostics in a public issue.

Security gates: CodeQL for Python and JavaScript, source secret/configuration scans, native AMD64 and ARM64 tests, and HIGH/CRITICAL container vulnerability checks. Failed or missing checks block release promotion. Dependency updates require review and successful tests. The web service must not receive the Docker socket.

Supported releases: the current experimental beta only; retain existing standalone apps until migration is validated.
