# Architecture

## Goals

The framework implements a governed improvement loop with three separation
properties:

1. **Proposal is not authority.** A proposal is a data object. The governor
   inspects the actual patch, not only the declared change set.
2. **Evaluation is independent.** The evaluator executes a fixed test command
   and parses JUnit XML. The proposer cannot reconfigure the evaluator or the
   tests through the patch.
3. **Production is gated.** An accepted experiment is isolated by default.
   Applying a change to a production target requires an explicit human actor
   and the confirmation `APPLY-PROD`.

## Components

### Observer

The observer's job in this reference implementation is inventory and evidence:
the experiment snapshots the target, records file hashes, and runs the test
suite. A production observer would additionally inspect process state, logs,
and capability probes. The interface is deliberately narrow: the researcher
works from a target path and a proposal, not from ambient context.

### Researcher

`researcher.py` loads a JSON proposal and validates its shape. It does not
interpret the proposal as code. The proposal declares a change set, a patch
file, an expected outcome, tests, and risks. The patch is read separately.

### Architect

`architect.py` creates isolated `baseline/` and `candidate/` trees, applies the
patch to the candidate with `patch -p1`, and records the patch hash. The source
target is only read. `tree_manifest` computes SHA-256 for every regular file so
rollback can be checked byte-for-byte.

### Evaluator

`evaluator.py` runs the same command in baseline and candidate, parses JUnit
XML, and compares results by test name. Test names are deliberately taken from
the case name rather than the classname, because classnames can embed the target
directory and would make baseline/candidate look like different tests.

The evaluator returns fixes, regressions, new failures, still-failing tests,
and wall times. `verdict` applies the decision rules. A suite that emits no
JUnit cases is a failure, not a pass.

### Governor

`governor.py` enforces:

- **Scope:** the candidate must be inside an allowed root (the experiment
  workspace).
- **Protected paths:** `tests/`, `test/`, evaluation criteria, `conftest.py`,
  `pyproject.toml`, `.env`, credentials, system instructions, approval and
  governance files.
- **Declaration consistency:** every patched file must be declared, and every
  declared file must appear in the patch.
- **Human gate:** production apply requires an actor and the exact
  confirmation `APPLY-PROD`.

The governor raises `ProposalRejected` before any candidate is created when a
proposal violates policy. That is the zero-side-effect path.

### Experiment orchestrator

`experiment.py` implements the full loop:

1. load and validate the proposal;
2. check policy;
3. snapshot baseline and candidate;
4. apply the patch to the candidate only;
5. run baseline and candidate suites;
6. compare and decide;
7. build a restored tree and verify the manifest/suite match the baseline;
8. record the decision, audit log, and report.

If the proposal is unreadable, malformed, or policy-violating, the orchestrator
writes a `REJECT` record and returns before creating a candidate.

## Data flow

```
target/ ──copy──> baseline/ ──suite──> baseline results
   │
   └──copy──> candidate/ ──patch──> suite──> candidate results
                                                  │
                                           compare/verdict
                                                  │
target/ ──copy──> restored/ ──suite──> rollback check
                                                  │
                                          experiment.json + report.md
                                                  │
                                          audit.jsonl (hash chain)
```

## File map

| Path | Responsibility |
| --- | --- |
| `src/hri/models.py` | TestResult, SuiteResult, Proposal records and JSON serialization |
| `src/hri/audit.py` | Append-only hash-chained audit log and verification |
| `src/hri/governor.py` | Policy, protected paths, scope, human approval token |
| `src/hri/researcher.py` | Proposal loading and shape validation |
| `src/hri/architect.py` | Isolated copies, patch application, tree manifests |
| `src/hri/evaluator.py` | Suite execution, JUnit parsing, comparison, verdict |
| `src/hri/experiment.py` | Orchestration, rollback proof, report generation |
| `src/hri/cli.py` | `inspect`, `validate`, `run`, `rollback`, `audit verify` |
| `examples/target/` | Deterministic asset-cache component with the stale-cache bug |
| `examples/proposals/` | Accepted content-fingerprint proposal and rejected test-edit proposal |
| `tests/` | Unit, end-to-end, and rollback tests |

## Deliberate simplicity

There is no plugin system, no distributed queue, and no LLM client. The loop is
a set of explicit functions so the governance and measurement paths can be
read and tested directly. Complexity would obscure the property being tested:
the proposer cannot control the judge.
