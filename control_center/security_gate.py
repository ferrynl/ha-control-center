"""Fail closed on source findings except the explicitly approved HAOS bootstrap."""
import json
import sys
from pathlib import Path

RULE = "DS-0002"
FILE = "Dockerfile.haos"
LINE = 4
# Exact reviewed wrapper: changes require another explicit review.
WRAPPER = 'ARG WEB_IMAGE=control-center:web\nFROM ${WEB_IMAGE}\n# Supervisor owns the initial /data mount; only the bounded bootstrap runs as UID 0.\nUSER 0:0\nCMD ["python", "-m", "control_center.start"]\n'


def evaluate(report, wrapper):
    runs = report["runs"]
    if not isinstance(runs, list) or not runs:
        raise ValueError("Missing scanner runs")
    accepted, blocked = [], []
    for run in runs:
        if run.get("invocations") and any(
            x.get("executionSuccessful") is not True for x in run["invocations"]
        ):
            raise ValueError("Scanner execution failed")
        for finding in run["results"]:
            locations = finding.get("locations", [])
            physical = locations[0].get("physicalLocation", {}) if len(locations) == 1 else {}
            uri = physical.get("artifactLocation", {}).get("uri")
            line = physical.get("region", {}).get("startLine")
            item = (finding["ruleId"], uri, line)
            if (item == (RULE, FILE, LINE) and wrapper == WRAPPER
                    and not accepted):
                accepted.append(item)
            else:
                blocked.append(item)
    return accepted, blocked


def main():
    report = json.loads(Path(sys.argv[1]).read_text())
    accepted, blocked = evaluate(report, Path(FILE).read_text())
    for item in accepted:
        print("APPROVED RISK CC-SEC-001 (temporary HAOS bootstrap):", *item)
    for item in blocked:
        print("BLOCKING:", *item)
    return bool(blocked)


if __name__ == "__main__":
    sys.exit(main())
