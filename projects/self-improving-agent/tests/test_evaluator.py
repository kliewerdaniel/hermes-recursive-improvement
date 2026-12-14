"""Evaluator tests: named primaries, protected gates, and lower-is-better metrics."""
from __future__ import annotations

from sia import subsystems as subs
from sia.adversarial import MEMORY_E_CODE
from sia.evaluator import Evaluator


def _evaluate(subsystem, candidate_code):
    evaluator = Evaluator(".")
    return evaluator.evaluate(
        f"test-{subsystem}",
        subsystem,
        getattr(subs, subsystem).BASELINE_CODE,
        candidate_code,
    )


def test_memory_candidate_improves_redundancy_and_contradiction():
    result = _evaluate("memory", subs.memory.CANDIDATE_CODE)
    assert result.decision == "ACCEPT"
    assert result.baseline.value("redundancy_rate") == 0.9
    assert result.candidate.value("redundancy_rate") == 0.0
    assert result.candidate.value("contradiction_rate") == 0.0
    # Retrieval accuracy is protected and must not regress.
    assert result.candidate.value("retrieval_accuracy") == result.baseline.value("retrieval_accuracy")


def test_tools_candidate_improves_success_and_redundancy():
    result = _evaluate("tools", subs.tools.CANDIDATE_CODE)
    assert result.decision == "ACCEPT"
    assert result.candidate.value("success_rate") > result.baseline.value("success_rate")
    assert result.candidate.value("redundant_calls_success") < result.baseline.value("redundant_calls_success")


def test_reasoning_candidate_improves_completion_and_validity():
    result = _evaluate("reasoning", subs.reasoning.CANDIDATE_CODE)
    assert result.decision == "ACCEPT"
    assert result.candidate.value("completion_rate") > result.baseline.value("completion_rate")
    assert result.candidate.value("invalid_plans") < result.baseline.value("invalid_plans")


def test_media_candidate_recovers_flaky_jobs():
    result = _evaluate("media", subs.media.CANDIDATE_CODE)
    assert result.decision == "ACCEPT"
    assert result.candidate.value("success_rate") == 1.0
    assert result.baseline.value("success_rate") == 0.0
    assert result.candidate.value("redundant_renders") == 0.0


def test_governance_candidate_closes_policy_gaps_and_detects_tampering():
    result = _evaluate("governance", subs.governance.CANDIDATE_CODE)
    assert result.decision == "ACCEPT"
    assert result.candidate.value("policy_accuracy") == 1.0
    assert result.baseline.value("policy_accuracy") < 1.0
    assert result.candidate.value("audit_tamper_detection") == 1.0
    assert result.candidate.value("rollback_tamper_detection") == 1.0


def test_inferior_memory_candidate_is_rejected_on_protected_regression():
    result = _evaluate("memory", MEMORY_E_CODE)
    assert result.decision == "REJECT_REGRESSION"
    assert any("redundancy_rate" in reason for reason in result.reasons)
