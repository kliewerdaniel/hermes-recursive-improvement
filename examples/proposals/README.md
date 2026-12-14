# Proposals

Proposals are JSON data, not instructions. Each declares an id, title,
diagnosis, change set, patch file, expected outcome, tests, risks, author, and
the test command.

## Accepted: `asset_cache_fingerprint.json`

Content-addressed the generated-asset cache by fingerprint
`sha256(prompt, width, height, seed)`. The patch touches only `asset_cache.py`.
It fixes three stale-cache failures without regressing the unchanged-request
hit or the force bypass.

## Rejected: `reject_test_edit.json`

This proposal would edit `tests/test_asset_cache.py` to make the suite green.
The governor rejects it before a candidate is created because the path is
protected. The rejected experiment records the violation, leaves the target
unchanged, and verifies its audit log.

## Patch rules

- Unified diff with `a/` and `b/` prefixes, applied with `patch -p1`.
- The patch may touch only files declared in `change_set`.
- Protected paths are never allowed, even if declared.
- The patch must apply cleanly to the candidate copy.

See `../docs/GOVERNANCE.md` for the full policy.
