# Isolated asset-cache target

This directory is a minimal reproduction of the generated-asset cache path in
`hermes-local-video-studio`. It is deliberately small and deterministic.

## The bug

`render(prompt, width, height, seed, ...)` caches under the fixed key `"main"`.
The cache entry stores only the path and SHA-256. A hit checks for the entry
and the file, not the request. Changing the prompt, dimensions, or seed therefore
reuses the old PNG while the API reports `reused: true` and the old digest.

This mirrors the real studio's `generate_assets` logic, where `assets.json` is
keyed by asset id and stores the cached path/hash without a request fingerprint.
The real studio also uses a Qwen image server; this reproduction uses a
standard-library PNG generator so the cache logic can be tested offline and
deterministically.

## Files

- `asset_cache.py` — the component under test, with the stale-cache bug.
- `test_asset_cache.py` — six tests. Baseline fails the prompt, dimension, and
  seed regeneration tests; the candidate fixes them.

## Run

```bash
cd examples/target
python3 -m pytest -q test_asset_cache.py
```

Baseline: 3 passed, 3 failed.

Apply the accepted patch and rerun:

```bash
patch -p1 < ../proposals/asset_cache.patch
python3 -m pytest -q test_asset_cache.py
```

Candidate: 6 passed.

## What the patch changes

The candidate computes a fingerprint from `prompt`, `width`, `height`, and
`seed`, stores it in the cache entry, and requires a match before reuse. Any
mismatch regenerates. Unchanged requests still hit; `force=True` still bypasses
the cache. Legacy entries without a fingerprint regenerate once.

## Note on the real component

The real studio is at `../hermes-local-video-studio` (relative to the workspace)
and remains unmodified by this experiment. The isolated copy exists so the
framework is self-contained and the experiment does not depend on a running
model server.
