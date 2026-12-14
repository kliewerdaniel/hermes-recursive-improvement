# Experiment records

Two experiments are recorded:

| Experiment | Proposal | Decision | Result |
| --- | --- | --- | --- |
| `asset-cache-fingerprint` | Content-addressed generated-asset cache | `ACCEPT_ISOLATED` | Baseline 3/6, candidate 6/6; 3 fixes, 0 regressions; rollback verified |
| `reject-test-edit` | Delete the regression test | `REJECT` | Protected path; no candidate; target unchanged |

Each directory contains:

- `experiment.json` — the machine-readable record (suites, comparison, verdict,
  rollback, audit verification);
- `report.md` — the human-readable report;
- `audit.jsonl` — the hash-chained audit trail;
- `baseline/` — pristine copy used for the baseline;
- `candidate/` — patched copy (absent for the rejected experiment);
- `restored/` — baseline copy used to prove rollback.

The baseline/candidate/restored trees are derived artifacts; the source
component, proposal, and patch in `../examples` are the reproducible inputs.
Re-run with the commands in `../docs/REPRODUCIBILITY.md`.

## Accepted experiment

```bash
PYTHONPATH=src python3 -m hri run \
  --target examples/target \
  --proposal examples/proposals/asset_cache_fingerprint.json \
  --out experiments --id asset-cache-fingerprint
```

Expected decision: `ACCEPT_ISOLATED`. Exit code 0.

## Rejected experiment

```bash
PYTHONPATH=src python3 -m hri run \
  --target examples/target \
  --proposal examples/proposals/reject_test_edit.json \
  --out experiments --id reject-test-edit
```

Expected decision: `REJECT`. Exit code 1. No candidate directory is created.
