# Limitations

1. **One target, one accepted fix.** The demonstration is a controlled loop,
   not evidence of general recursive self-improvement. Generalizing the
   proposal, diagnosis, and test-selection process is open research.
2. **No LLM in the loop.** Proposals are authored JSON. This makes the run
   reproducible and avoids treating model output as trusted instruction. An
   LLM proposer can be added behind the same governor and evaluator, but it
   must remain untrusted input.
3. **Stand-in generator.** The isolated target uses a deterministic local PNG
   generator instead of the real Qwen image server. The cache bug and fix are
   faithful; model-side generation is not exercised.
4. **Small suite.** Six tests cover the cache behavior. A larger suite would
   improve confidence but also increase the chance of incidental,
   environment-specific failures.
5. **Timing is not a benchmark.** Suite wall time is dominated by interpreter
   startup. The decision is based on pass/fail outcomes and fixes, not speed.
6. **Production is not exercised.** The committed experiment is isolated.
   Production apply requires a separate target, an explicit approval, and a
   deployment review; the framework provides the gate, not a deployment.
7. **Audit scope.** The audit log covers the experiment process. It is not a
   full system audit and should be shipped to append-only, tamper-resistant
   storage in production.
8. **Resource metrics.** The framework measures wall time and test outcomes. It
   does not yet measure peak memory, CPU time, or model token consumption.
   Those should be added where the target supports them.
9. **Patch format.** The implementation uses unified diffs applied with
   `patch -p1`. Binary patches, renames, and submodule changes are outside the
   current workflow.
10. **Determinism.** Outcomes are deterministic for this target; timestamps and
    wall-clock times vary. The experiment records the actual values so runs can
    be compared without claiming bit-for-bit timestamp equality.

## Future work

- Versioned evaluation contracts signed before the proposal.
- An LLM proposer with structured output, validated by the governor.
- Resource metrics and cost accounting.
- Multi-target and multi-component experiments.
- A governor test suite for path normalization, patch encoding, and test
  collection edge cases.
- A reproduction kit that runs the article's commands from a clean checkout.
