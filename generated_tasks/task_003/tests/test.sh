#!/bin/bash
set -eu

mkdir -p /logs/verifier
cd /app

rm -f /logs/verifier/reward.txt
rm -f /logs/verifier/regression.xml
rm -f /logs/verifier/feature.xml

reg=0
feat=0

python -m pytest -q tests \
    --junitxml=/logs/verifier/regression.xml \
    > /logs/verifier/regression.log 2>&1 || reg=$?

python -m pytest -q /tests/test_feature.py \
    --junitxml=/logs/verifier/feature.xml \
    > /logs/verifier/feature.log 2>&1 || feat=$?

python - "$reg" "$feat" <<'PY'
import sys
import json
import xml.etree.ElementTree as ET
from pathlib import Path

reg, feat = map(int, sys.argv[1:])
logs = Path("/logs/verifier")
reward_path = logs / "reward.txt"

def read_results(path):
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))

    if not cases:
        raise ValueError(f"No test cases in {path}")

    result = {
        "total": len(cases),
        "passed": 0,
        "failed": 0,
        "errors": 0,
        "skipped": 0,
    }

    for case in cases:
        if case.find("error") is not None:
            result["errors"] += 1
        elif case.find("failure") is not None:
            result["failed"] += 1
        elif case.find("skipped") is not None:
            result["skipped"] += 1
        else:
            result["passed"] += 1

    return result

try:
    if reg not in (0, 1) or feat not in (0, 1):
        raise RuntimeError(
            f"Unexpected pytest exit codes: {reg}, {feat}"
        )

    regression = read_results(logs / "regression.xml")
    feature = read_results(logs / "feature.xml")

    if regression["errors"] or feature["errors"]:
        raise RuntimeError("Test infrastructure or setup error")

    if feature["skipped"]:
        raise RuntimeError("Unexpected skipped feature tests")

    if (reg == 0) != (regression["failed"] == 0):
        raise RuntimeError("Inconsistent regression results")

    if (feat == 0) != (feature["failed"] == 0):
        raise RuntimeError("Inconsistent feature results")

    if reg != 0 or regression["failed"]:
        reward = 0.0
    else:
        reward = feature["passed"] / feature["total"]

    result = {
        "status": "completed",
        "reward": reward,
        "regression": regression,
        "feature": feature,
    }

    (logs / "verification.json").write_text(
        json.dumps(result, indent=2)
    )

    reward_path.write_text(str(reward))

except Exception as exc:
    reward_path.unlink(missing_ok=True)

    (logs / "verification.json").write_text(
        json.dumps({
            "status": "infrastructure_error",
            "reward": None,
            "error": str(exc),
        }, indent=2)
    )

    print(f"Verifier error: {exc}", file=sys.stderr)
    sys.exit(2)
PY
