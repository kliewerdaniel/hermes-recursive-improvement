# Experiment: Content-addressed generated-asset cache

**Decision: ACCEPT_ISOLATED**  
Target: `/Users/danielkliewer/Projects/hermes-recursive-improvement/examples/target`  
Proposal: `asset-cache-content-fingerprint` — Content-addressed generated-asset cache

## Result

| Metric | Baseline | Candidate |
| --- | ---: | ---: |
| Tests passed | 3/6 | 6/6 |
| Pass rate | 0.500 | 1.000 |
| Wall time (s) | 0.2407 | 0.2213 |

Fixed by candidate: `test_prompt_change_regenerates`, `test_dimensions_change_regenerates`, `test_seed_change_regenerates`

## Decision rationale
- candidate fixes 3 failing test(s): test_prompt_change_regenerates, test_dimensions_change_regenerates, test_seed_change_regenerates

## Rollback

- Verified: True
- Restored suite matches baseline: True

## Reproduce

```bash
python3 -m hri run --target /Users/danielkliewer/Projects/hermes-recursive-improvement/examples/target --proposal /Users/danielkliewer/Projects/hermes-recursive-improvement/examples/proposals/asset_cache_fingerprint.json --out /Users/danielkliewer/Projects/hermes-recursive-improvement/experiments/asset-cache-fingerprint
```

Audit log: `/Users/danielkliewer/Projects/hermes-recursive-improvement/experiments/asset-cache-fingerprint/audit.jsonl` (verified: True)
