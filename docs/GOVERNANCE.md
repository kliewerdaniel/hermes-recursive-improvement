# Governance

## Principles

- **Fail closed.** Missing evidence, a malformed proposal, or an ambiguous
  patch is a rejection, not a pass.
- **Proposal is data.** The patch is inspected independently of the proposal's
  declarations.
- **Protected paths are absolute.** Tests, evaluation criteria, credentials,
  system instructions, and governance files cannot be changed by a candidate.
- **Human gate for production.** Isolated acceptance is not production apply.
- **Audit everything.** Every start, patch, evaluation, decision, and rollback
  is appended to a hash-chained log.
- **Preserve the original.** The source target is read-only during the
  experiment; baseline and candidate are copies.

## Policy

`Policy(allowed_roots=[...])` defines where a candidate may live. The default
experiment policy allows the experiment workspace only. The governor rejects a
candidate outside those roots.

Protected prefixes include `tests/`, `test/`, `eval/`, `evaluation/`,
`conftest.py`, `pyproject.toml`, `.env`, `credentials`, system prompt and
instruction paths, approval/governance/evaluator/policy files. Protected names
include `.env`, `id_rsa`, `id_ed25519`, and `credentials`.

`check_proposal` parses the diff headers, dedupes paths, and compares them with
the proposal's `change_set`. It rejects:

- a patch with no file changes;
- any protected path;
- any undeclared file;
- any declared file missing from the patch;
- an empty expected outcome or an empty test list.

## Human authorization

`approval_token` requires a non-empty actor and the exact confirmation string
`APPLY-PROD` when `require_human_for_production` is true. The experiment
records `production_approved` and otherwise reports `ACCEPT_ISOLATED`. There
is no default bypass and no model-supplied approval path.

## Audit log

`AuditLog` appends JSONL records. Each record includes the previous record's
hash and a hash over the canonical payload plus the previous hash. `verify`
recomputes every hash and checks the chain. Tampering with an earlier line,
reordering records, or truncating the log produces `ok: false` with an error.

The audit log is not a complete operating system audit; it is the experiment's
governance trail. It should be shipped to append-only storage in any real use.

## Rollback

The experiment keeps a pristine baseline, a patched candidate, and a restored
tree. Restoration is verified by comparing the full file manifest and re-running
the suite. `hri rollback --experiment ...` restores the candidate from the
baseline and exits nonzero if the manifests differ.
