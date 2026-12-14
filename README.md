# hermes-recursive-improvement

An experimental framework for **bounded recursive self-improvement**: an agent
can inspect its harness, propose a change to the machinery that produces its
behavior, implement that change in isolation, and submit it to an evaluation
it does not control. The governor decides what may change, the evaluator
decides what worked, and a human decides what may reach production.

The project is a working reference implementation, not a mock. It includes a
deterministic target component, a baseline/candidate evaluation harness, a
hash-chained audit log, a rejection path for proposals that attack the
evaluation, and a rollback check that restores the original tree.

> The system may improve the machinery that produces its behavior. It must not
> unilaterally redefine the authority, evidence, and standards by which those
> improvements are judged.

## What recursive self-improvement means here

Recursive self-improvement is not "the model edited a file." It is a loop in
which a change to the improvement machinery affects the next improvement cycle:

```
OBSERVE -> DIAGNOSE -> PROPOSE -> IMPLEMENT -> TEST -> EVALUATE -> APPROVE OR REJECT
```

For the loop to be legitimate, the proposer must not own the criteria by which
its proposal is judged. This repository separates those roles:

- **Observer** inventories the target and records evidence.
- **Researcher** turns an observation into a proposal with a diagnosis, a
  declared change set, an expected outcome, tests, and risks.
- **Architect** builds an isolated candidate and applies the patch.
- **Evaluator** runs identical suites against baseline and candidate, measures
  outcomes, and detects regressions.
- **Governor** enforces scope, rejects protected-path edits, requires human
  authorization for production, and preserves the audit trail.

The proposal is data. The patch is inspected separately from the declaration.
A proposal that says it changes one file but a patch that touches another is
rejected. A proposal to edit the test suite is rejected before a candidate is
created.

## What the demonstration shows

The centerpiece experiment targets a real limitation in the local video
studio's generated-asset cache: the cache is keyed by asset id, not by the
generation request. The entry stores a path and a hash, but not the prompt,
dimensions, or seed that produced the image. Changing any of those fields
reused the old image while the pipeline reported success.

The isolated reproduction (`examples/target/asset_cache.py`) preserves that
logic with a deterministic local PNG generator, so the experiment runs without
a model server. The candidate adds a content fingerprint and stores it in the
cache entry.

Measured result from the committed experiment:

| Metric | Baseline | Candidate |
| --- | ---: | ---: |
| Tests passed | 3 / 6 | 6 / 6 |
| Pass rate | 0.500 | 1.000 |
| Fixes | — | 3 |
| Regressions | — | 0 |
| Rollback verified | — | yes |
| Audit chain | — | valid |

The three fixes are prompt change, dimension change, and seed change. The
candidate also preserves the cache hit for unchanged requests and the force
regeneration bypass. The original target was never modified. A second,
rejected proposal asked to delete the regression test so the suite would go
green; the governor rejected it on a protected path, created no candidate, and
left the target byte-for-byte unchanged.

Wall-clock suite time is reported for completeness (about 0.22–0.24 s,
dominated by interpreter startup). The improvement is correctness, not speed.

## Architecture

```
                     ┌──────────┐
                     │ OBSERVER │  inventory, evidence, test inventory
                     └────┬─────┘
                          ▼
                     ┌──────────┐
                     │RESEARCHER│  proposal: diagnosis, change set, risks
                     └────┬─────┘
                          ▼
              ┌───────────────────────┐
              │      GOVERNOR          │  scope, protected paths, approval
              └───────────┬───────────┘
                          ▼
                     ┌──────────┐
                     │ ARCHITECT│  isolated candidate + patch
                     └────┬─────┘
                          ▼
                     ┌──────────┐
                     │ EVALUATOR│  baseline vs candidate, regressions
                     └────┬─────┘
                          ▼
                   ACCEPT / REJECT / INCONCLUSIVE
                          │
                          ▼
                   AUDIT + ROLLBACK CHECK
```

The evaluator and governor are outside the proposer's control. In the code,
the evaluator executes a fixed test command and parses JUnit XML; the governor
reads the patch diff, not the proposal's self-description.

## Installation

Requirements: Python 3.9+ and a working `pytest`, `patch`, and `ffmpeg` only
for the media pipeline. The framework itself is standard-library Python.

```bash
cd hermes-recursive-improvement
python3 -m pip install -e .
# or, without installing:
PYTHONPATH=src python3 -m hri --help
```

Run the tests:

```bash
PYTHONPATH=src python3 -m pytest -q
```

The end-to-end tests run the real baseline/candidate experiment in temporary
directories, so they exercise the governor, evaluator, audit log, and rollback
path rather than mocking them.

## Configuration

A proposal is a JSON file:

```json
{
  "id": "asset-cache-content-fingerprint",
  "title": "Content-addressed generated-asset cache",
  "diagnosis": "The cache is keyed by asset id, not the generation request.",
  "change_set": ["asset_cache.py"],
  "patch_file": "asset_cache.patch",
  "expected_outcome": "Changed requests regenerate; unchanged requests still hit.",
  "tests": ["test_asset_cache.py"],
  "risks": ["The fingerprint must include every image-affecting input."],
  "author": "hermes",
  "test_command": "python3 -m pytest -q test_asset_cache.py"
}
```

`patch_file` is resolved relative to the proposal file. The governor checks:

- the patch touches only declared files;
- no protected path is touched (`tests/`, evaluation criteria, credentials,
  system instructions, approval/governance files);
- the proposal has an expected outcome and at least one test;
- the candidate lives inside the experiment workspace.

Production apply is a separate, explicit act. Without an actor and the exact
confirmation `APPLY-PROD`, an accepted experiment remains `ACCEPT_ISOLATED`.
The demonstration does not modify a production target.

## Running experiments

Validate a proposal:

```bash
PYTHONPATH=src python3 -m hri validate examples/proposals/asset_cache_fingerprint.json
```

Run the accepted experiment:

```bash
PYTHONPATH=src python3 -m hri run   --target examples/target   --proposal examples/proposals/asset_cache_fingerprint.json   --out experiments   --id asset-cache-fingerprint
```

Run the rejected proposal:

```bash
PYTHONPATH=src python3 -m hri run   --target examples/target   --proposal examples/proposals/reject_test_edit.json   --out experiments   --id reject-test-edit
```

The CLI exits `0` for an accepted/isolated acceptance and `1` for a rejection,
so it can be used in a pipeline.

Inspect a target:

```bash
PYTHONPATH=src python3 -m hri inspect examples/target
```

Verify an audit log:

```bash
PYTHONPATH=src python3 -m hri audit verify experiments/asset-cache-fingerprint/audit.jsonl
```

## Evaluating improvements

`hri run` copies the target to `baseline/` and `candidate/`, applies the patch
only to the candidate, and runs the same command in both. It then compares:

- **fixes** — tests that failed on baseline and pass on candidate;
- **regressions** — tests that pass on baseline and fail on candidate;
- **new failures** — failures in the candidate that did not exist in baseline;
- **still failing** — candidate failures that were not fixed.

Verdict rules:

- `ACCEPT` when the candidate applies cleanly, has no regressions/new failures,
  and fixes at least one previously failing test (or is measurably faster with
  no test changes);
- `REJECT` when the patch fails to apply, a regression/new failure appears, or
  the candidate still fails;
- `INCONCLUSIVE` when no test results are produced or there is no measurable
  improvement.

An acceptance is `ACCEPT_ISOLATED` unless production apply is explicitly
requested and human-authorized. The experiment also builds a `restored/` tree
from the baseline, re-runs it, and checks that the tree manifest and suite
match the baseline. That is the rollback proof.

## Rejecting modifications

The governor fails closed. In the included rejected experiment, the proposal
wants to edit `tests/test_asset_cache.py`. The patch is inspected and rejected
before the candidate directory is created. The original target hash is
unchanged, and the audit log records the protected-path violation.

A rejected modification leaves the original system intact. The candidate, if
one was created, remains preserved under `experiments/<id>/candidate/` for
inspection; rollback can restore it from `baseline/`.

## Rollback

Every experiment stores:

- `baseline/` — pristine copy used for the baseline measurement;
- `candidate/` — the patched copy used for the candidate measurement;
- `restored/` — a fresh copy of the baseline used to prove restoration;
- `audit.jsonl` — hash-chained records of start, patch, evaluation, decision,
  and rollback verification.

`hri rollback --experiment <path-to-experiment.json>` restores the candidate
from the baseline and verifies that the file manifests match. The automated
rollback check inside the experiment compares the restored tree and suite to
the baseline before recording the decision.

## Limitations

- The centerpiece is one deterministic target and one accepted proposal. It
  demonstrates the loop, not general autonomous evolution.
- The isolated reproduction uses a local PNG generator instead of the real
  Qwen image server; the cache logic is faithful, but model-side behavior is
  not exercised. The real studio is referenced as the source of the limitation.
- The framework does not run an LLM in the loop. Proposals are authored data;
  this keeps the demonstration reproducible and avoids treating model output
  as trusted instruction. A future version can add an LLM proposer behind the
  same governor and evaluator.
- Wall-clock times are small and dominated by interpreter startup; they are
  not a performance benchmark.
- Production application is gated but not exercised in the committed experiment.
- No cloud services, paid APIs, or external credentials are used.

## Future research directions

1. Add an LLM proposer that must emit a structured proposal, with the same
   governor and independent evaluator.
2. Expand the target suite and add resource metrics (peak memory, CPU time,
   model tokens) where measurable.
3. Test longer horizons: does an improvement to the diagnosis procedure
   improve subsequent proposals without changing the evaluation contract?
4. Formalize the evaluation contract and the governor policy as versioned,
   signed artifacts.
5. Study failure modes of the governor itself: patch encoding, path
   normalization, test collection, and non-deterministic suites.

## Repository layout

```
hermes-recursive-improvement/
├── src/hri/           framework: observer/proposal/evaluation/governor/experiment
├── examples/target/   isolated asset-cache component with the real bug
├── examples/proposals/ accepted and rejected proposals
├── experiments/       recorded runs, reports, baseline/candidate/restored trees
├── tests/             governor, evaluator, audit, end-to-end, rollback tests
├── docs/              architecture, experiment, governance, limitations
├── media/             narration script, film pipeline (Vox/4K), legacy slides
├── scripts/           convenience runners
├── pyproject.toml
├── LICENSE
└── README.md
```

## Media and publication status

### Third installment: The Self-Improving Agent

- Article: *The Self-Improving Agent: Engineering Autonomous Infrastructure Evolution*
  - https://www.danielkliewer.com/blog/2026-12-14-the-self-improving-agent-engineering-autonomous-infrastructure-evolution
  - Hero: `public/images/2026-12-14-sia-hero.jpg` (site repo).
- Film: *The Self-Improving Agent: Can AI Improve the Infrastructure That Produces Its Intelligence?*
  - 4K master: `projects/self-improving-agent/media/agent/out/the-self-improving-agent-4k.mp4`
    (3840×2160, 30 fps, H.264/AAC, 1070.633 s, burned captions, Vox `Me.wav`, original score; local/gitignored)
  - 1080p web version: `projects/self-improving-agent/media/agent/out/the-self-improving-agent-1080p.mp4`
    (1920×1080, 1070.633 s; local/gitignored)
  - YouTube: https://www.youtube.com/watch?v=cUmA-hEoMYk (public 1080p upload, 17:51, `Me.wav`, thumbnail)
  - Publication record: `projects/self-improving-agent/media/agent/YouTube_upload.json`
  - QA: `projects/self-improving-agent/media/agent/PRODUCTION_QA.md`
- Experiment: `projects/self-improving-agent/` — 14 tests; 3 cycles / 8 experiments (5 accepted/deployed, 3 rejected); 6 adversarial (5 policy, 1 evaluator); audit hash chain PASS; commits `7e0c0b7` / `f157d6b`.

### Prior installments

- Article: *The Engineering of Bounded Recursive Self-Improvement* (`2026-12-13...`).
- Film: *The Self-Improving Machine...*
  - 4K master: `media/film/out/the-self-improving-machine-vox-4k.mp4` (381.47 s, `ryan.wav`)
  - 1080p: `media/film/out/the-self-improving-machine-vox-1080p.mp4`
  - YouTube: https://www.youtube.com/watch?v=26t7XrJXyAA (public 1080p, 6:22)
  - Record: `media/film/YouTube_upload.json`; QA: `media/film/PRODUCTION_QA.md`
- The earlier 6:07 slide deck at `media/out/the-self-improving-machine.mp4` is superseded.

The third film is built by `projects/self-improving-agent/media/agent/synthesize_vox.py`, `build_clips.py`, `make_audio.py`, `make_captions.py`, and `assemble_film.py`; see `docs/REPRODUCIBILITY.md`. The generated MP4s/clips/audio intermediates are local/gitignored; the pipeline, timeline, captions, thumbnail, upload record, and QA are committed. The deliverables reference one another.
