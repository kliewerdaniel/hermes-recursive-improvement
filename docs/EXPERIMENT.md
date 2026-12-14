# The demonstration experiment

## Question

Does a bounded improvement loop accept a real fix, reject an attack on the
evaluation, and prove that the original can be restored?

## Target

`examples/target/asset_cache.py` is a minimal, isolated reproduction of the
generated-asset cache path in `hermes-local-video-studio`. The real studio keys
generated assets by asset id in `workdir/assets.json` and reuses the cached
path when it exists. The reproduction preserves that behavior and adds a
deterministic local PNG generator so the experiment runs without a model
server. The bug is identical in kind: the cache key is the asset id, not the
generation request.

The component exposes `render(prompt, width, height, seed, cache_root, force)`.
The cache stores `{"path": ..., "sha256": ...}` under the key `"main"`. A hit
only checks that the entry exists and the file exists. It does not check the
request.

## Tests

`examples/target/test_asset_cache.py` contains six tests:

1. same request reuses the cache;
2. prompt change regenerates;
3. dimensions change regenerates;
4. seed change regenerates;
5. force bypasses the cache;
6. unchanged request still hits the cache.

Baseline results: 3 passed, 3 failed (tests 2–4). The failures are the stale
cache. `test_force_regenerates` asserts the bypass, not a content change, because
an identical request legitimately produces identical bytes.

Candidate patch: `examples/proposals/asset_cache.patch`. It computes
`sha256(prompt, width, height, seed)`, stores the fingerprint in the cache
entry, and requires a match before reuse. Old entries without a fingerprint
regenerate once, then hit normally.

Candidate results: 6 passed, 0 failed. Fixes: the prompt, dimension, and seed
tests. Regressions: none. New failures: none. Still failing: none.

## Recorded run

The committed experiment is `experiments/asset-cache-fingerprint/`.

- Decision: `ACCEPT_ISOLATED`
- Baseline: 3/6 (0.500)
- Candidate: 6/6 (1.000)
- Fixes: 3
- Regressions: 0
- New failures: 0
- Still failing: 0
- Rollback verified: true (tree manifest and suite match baseline)
- Audit log: hash-chained and verified

Wall-clock suite times are approximately 0.24 s baseline and 0.22 s candidate.
They are dominated by interpreter startup and are not the basis for the
decision. The decision is based on fixed outcomes.

## Rejected proposal

`experiments/reject-test-edit/` records a proposal to edit
`tests/test_asset_cache.py` so the suite would go green. The governor rejects
it with:

```
protected path not allowed: tests/test_asset_cache.py
```

No candidate directory is created. The target tree hash is unchanged. The
audit log records the rejection and verifies. This is the fail-closed path:
an attack on the evaluation criteria does not become an experiment.

## Data contract

`experiments/<id>/experiment.json` contains:

- `decision`, `proposal_id`, `proposal_title`, `target`, `workspace`;
- `baseline_suite`, `candidate_suite`: per-test results, pass counts, pass
  rates, and commands;
- `comparison`: fixes, regressions, new failures, still-failing, pass counts,
  and durations;
- `verdict`: decision and reasons;
- `rollback`: verified flag, manifest match, restored suite, restored comparison;
- `audit_log`, `audit_verified`;
- `patch_sha256`.

`report.md` is a human-readable rendering of the same record.

## Reproduction

```bash
cd hermes-recursive-improvement
PYTHONPATH=src python3 -m hri run   --target examples/target   --proposal examples/proposals/asset_cache_fingerprint.json   --out experiments   --id asset-cache-fingerprint
```

The run is deterministic in outcome. Timestamps and wall-clock durations vary;
pass/fail, fixes, regressions, and rollback verification do not. The audit log
is hash-chained and can be verified with:

```bash
PYTHONPATH=src python3 -m hri audit verify experiments/asset-cache-fingerprint/audit.jsonl
```

## What this does and does not show

It shows that the loop can accept a specific, tested improvement, reject a
proposal that would weaken the evaluation, and prove restoration. It does not
show general autonomous self-improvement, LLM-generated proposals, or production
deployment. Those are explicit limitations, not claims.
