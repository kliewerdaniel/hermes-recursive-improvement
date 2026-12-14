#!/usr/bin/env bash
# Run the accepted and rejected experiments and print their decisions.
set -euo pipefail
cd "$(dirname "$0")/.."

export PYTHONPATH=src
OUT="${1:-/tmp/hri-demo}"

echo "== accepted: content fingerprint =="
rm -rf "$OUT/asset-cache-fingerprint"
python3 -m hri run   --target examples/target   --proposal examples/proposals/asset_cache_fingerprint.json   --out "$OUT"   --id asset-cache-fingerprint

echo
echo "== rejected: delete the regression test =="
rm -rf "$OUT/reject-test-edit"
set +e
python3 -m hri run   --target examples/target   --proposal examples/proposals/reject_test_edit.json   --out "$OUT"   --id reject-test-edit
REJECT_CODE=$?
set -e
echo "rejected exit code: $REJECT_CODE (expected 1)"

echo
echo "== decisions =="
python3 - "$OUT" <<'PY'
import json, os, sys
out = sys.argv[1]
for name in ("asset-cache-fingerprint", "reject-test-edit"):
    path = os.path.join(out, name, "experiment.json")
    r = json.load(open(path))
    print(f"{name}: {r['decision']}")
    if "comparison" in r:
        c = r["comparison"]
        print(f"  baseline {c['baseline_passed']}/{c['baseline_total']} -> "
              f"candidate {c['candidate_passed']}/{c['candidate_total']}; "
              f"fixes={len(c['fixes'])} regressions={len(c['regressions'])}")
    print("  reasons:", "; ".join(r["verdict"]["reasons"]))
PY
