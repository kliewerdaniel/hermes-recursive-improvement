# ADR-001: Content-addressed generated-asset cache

## Status

Accepted — implemented in `examples/proposals/asset_cache.patch`.

## Context

The local video studio caches generated assets by asset id. The cache entry
stores the path and a hash but not the generation request. Changing the prompt,
dimensions, or seed therefore reuses a stale image while the pipeline reports
success. The bug is an invalidation-key problem, not a model problem.

## Decision

Key the cache entry to a content fingerprint of every input that affects the
image: `sha256(prompt, width, height, seed)`. Store the fingerprint with the
entry. Require both file existence and fingerprint equality for a hit. Any
mismatch regenerates. `force=True` continues to bypass the cache.

## Alternatives considered

- **Timestamp invalidation.** Rejected: clocks and file mtimes are not reliable
  content identity, and equal requests would needlessly regenerate.
- **Invalidate all assets on any change.** Rejected: loses the cache benefit
  and makes unrelated edits expensive.
- **Put the fingerprint in the filename.** Rejected: leaves a mutable index
  and complicates cleanup; an explicit entry is easier to verify and migrate.
- **Let the proposer choose the cache policy.** Rejected: the proposer must not
  control the evaluation or the cache semantics used to judge it.

## Consequences

- Unchanged requests still hit; the fix does not defeat caching.
- Legacy entries without a fingerprint regenerate once, then hit normally.
- Adding an image-affecting input requires adding it to the fingerprint; this
  is recorded as a risk in the proposal.
- The isolated reproduction uses a deterministic local PNG generator, so the
  logic is testable without the Qwen server. The real studio remains the
  source of the limitation.
