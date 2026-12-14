# The Self-Improving Machine: Can an AI Engineer Its Own Evolution?

Narration script for the engineering demonstration. Read at a measured pace;
each scene is synthesized separately and matched to its slide.

## SCENE 1 — TITLE (0:00)

Can an AI engineer its own evolution? That question sounds like a claim about
autonomy. This video treats it as an engineering question. Can a system observe
its own operation, propose a change to the machinery that produces its
behavior, implement that change in isolation, and submit it to an evaluation
it does not control?

The answer we demonstrate is narrow. A bounded system can improve. It cannot
unilaterally redefine the evidence or the standards by which improvement is
judged. Everything here runs locally, deterministically, and on disk.

## SCENE 2 — THE PROBLEM (0:35)

Ordinary automated software development can already modify code. The harder
problem is when the code being modified includes the measures of success.

If the agent owns the rubric, a lower failure rate may mean fewer failures. It
may also mean a different failure definition. If the evaluator is part of the
editable set, the system can improve its score by changing the score. That is
not self-improvement; it is redefinition.

The same issue appears in smaller places. A cache can report "reused" without
checking whether the request that produced the cached artifact is still the
request being made. The pipeline can go green while serving a stale image.
The difference between improvement and redefinition is whether the measure is
owned by the thing being measured.

## SCENE 3 — THE ARCHITECTURE (1:20)

The framework has five components.

The Observer inspects the target, records files and tests, and establishes
what is actually there. The Researcher studies the observation and turns a
limitation into a proposal with a diagnosis, a change set, expected outcomes,
and risks. The Architect translates that proposal into an isolated candidate
workspace and applies a patch.

The Evaluator runs the original and the candidate against identical test
commands, measures outcomes, and detects regressions. It does not accept a
self-reported pass. The Governor enforces scope: protected paths are
off-limits, the candidate must live in an allowed workspace, and any change
to production requires a human authorization.

The important property is that the evaluator and the governor are not
controlled by the agent proposing the change. In this implementation, the
proposal is data. The patch is inspected separately from the declaration.
A proposal can say it intends to change one file; the governor looks at the
actual diff and rejects anything else.

## SCENE 4 — THE EXPERIMENT (2:30)

The demonstration uses a real limitation from the local video studio. When
generating an asset, the studio caches by asset id. The cache entry stores the
path and a hash, but not the request that produced the image.

So if the prompt changes, or the dimensions change, or the seed changes, the
cache still hits and the old image is reused. The pipeline reports success.
The test shows this with a deterministic local PNG generator: the same asset
id, three different requests, and the same output hash.

That is the limitation. It is not a model hallucination. It is a missing
invalidation key. The asset is visually current only when the request is
current, and the cache was treating the asset id as if it were the request.

## SCENE 5 — THE PROPOSAL AND ISOLATION (4:00)

The proposal is to fingerprint the generation request: prompt, width, height,
and seed. The cache entry stores that fingerprint. A hit requires both the
file to exist and the fingerprint to match. Any mismatch regenerates the
asset. An unchanged request still hits, so the fix does not defeat caching.

The change is applied only to a candidate copy, never to the original target.
The governor checks the patch before it is applied. It rejects any edit to
protected paths, including the test suite, and it rejects a patch that touches
files outside the declared change set.

In the demonstration, a second proposal asks to delete the regression test so
the suite goes green. The governor rejects it before a candidate is created.
The original target is byte-for-byte unchanged. The audit log records the
rejection and the protected path.

## SCENE 6 — THE EVALUATION (5:15)

The evaluator runs the identical suite against a pristine baseline and the
candidate. The baseline passes three of six tests: unchanged requests still
hit the cache, and forced regeneration still bypasses it. The candidate passes
all six.

The three fixes are prompt change, dimension change, and seed change. There
are zero regressions and zero new failures. The evaluator then builds a
restored copy from the original and re-runs it. The restored tree matches the
baseline byte for byte, and the suite matches the baseline results.

The audit log is hash-chained and verifies. The decision is acceptance, but
isolated: no production target was modified. The framework distinguishes
"accepted in isolation" from "applied to production," and production requires
an explicit human confirmation.

## SCENE 7 — THE RESULT (7:00)

So what did we learn? The proposed modification was implemented, tested, and
measurably better on the exact limitation it targeted. It fixed three real
failures without regressing the behavior it was not meant to change. The
system could also reject its own proposal: the test-deletion proposal was
refused with zero side effects.

What this does not prove is that the framework is a general self-improving
agent. It is a controlled demonstration of the loop, with a deterministic
evaluator and a governor. Generalization is the next research problem, not a
claim made here. A single accepted improvement is evidence about that
improvement, not a certificate of autonomous evolution.

## SCENE 8 — IMPLICATIONS AND CONCLUSION (8:15)

The implication is architectural. Probabilistic intelligence should operate
behind deterministic boundaries: a fixed test contract, an independent
evaluator, an append-only audit trail, and a human gate for production. That
is computational sovereignty in practice: the ability to improve without
surrendering the conditions that make improvement legible.

The repository, the article, and this video reference one another. The code
is public, the experiment is reproducible, and the result is what it is: a
bounded improvement, honestly measured. If you want to run it yourself, the
reproduction commands are in the report and the repository.

The central question was not whether a model can edit a file. It is whether
the system can improve without becoming the authority that judges the
improvement. This project builds the boundary, then tests it from both sides.
