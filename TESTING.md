# Test and ticket policy

Every issue has acceptance criteria. Record the exact commit, test run and remaining HAOS acceptance before closing. A passing fixture is not a physical hardware test.

## Run locally
- python3 -m unittest discover -s tests -v
- node --check control_center/app.js
- python3 tests/browser_acceptance.py (requires Playwright and Chromium)

## Current coverage
- Module isolation and explicit unknown state (#4, #5)
- Full backup sizes never attributed to apps; null versus zero; partial totals; image scope (#1)
- Direct access denied, including spoofed forwarding headers (#7)
- Mobile and desktop dashboard fixtures (#8)
- Native AMD64/ARM64 image build and non-root check (#7)

## Remaining release gates
SMART collector failure modes and real hardware access (#2); history persistence (#3); full network and security integration (#4, #5); migration and rollback (#6); image vulnerability scanning and real HAOS installation (#7). No release until required gates pass.
