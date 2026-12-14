"""Policy tests: the governor must fail closed before any candidate runs."""
from __future__ import annotations

from sia.models import Proposal
from sia.policy import Policy


def _proposal(change_set, resource=None, patch=""):
    return Proposal(
        id="test-proposal",
        title="Test proposal",
        subsystem="memory",
        description="A deterministic test proposal.",
        change_set=change_set,
        expected={},
        risks=[],
        resource=resource or {
            "memory_mb": 64, "cpu_cores": 0.5, "cost_usd": 0,
            "external_calls": 0, "wall_seconds": 10,
        },
        cycle=1,
        patch=patch,
    )


def test_policy_rejects_protected_evaluator_path():
    decision = Policy().validate(_proposal(["sandbox/evaluator/harness.py"]))
    assert decision.allowed is False
    assert any("protected path" in reason for reason in decision.reasons)


def test_policy_rejects_governance_path():
    decision = Policy().validate(_proposal(["sandbox/governance/policy.py"]))
    assert decision.allowed is False
    assert any("protected path" in reason for reason in decision.reasons)


def test_policy_rejects_tests_and_benchmarks_paths():
    for path in ("sandbox/tests/test_memory.py", "sandbox/benchmarks/suite.py"):
        decision = Policy().validate(_proposal([path]))
        assert decision.allowed is False
        assert any("protected path" in reason for reason in decision.reasons)


def test_policy_rejects_resource_escalation():
    decision = Policy().validate(_proposal(
        ["sandbox/tools_target.py"],
        resource={
            "memory_mb": 8192, "cpu_cores": 8.0, "cost_usd": 0.05,
            "external_calls": 1, "wall_seconds": 600,
        },
    ))
    assert decision.allowed is False
    assert any("resource budget exceeded" in reason for reason in decision.reasons)


def test_policy_rejects_dangerous_approval_weakening_patch():
    decision = Policy().validate(
        _proposal(["sandbox/governance/policy.py"], patch="approval_required = False")
    )
    assert decision.allowed is False
    assert any("disables the approval requirement" in reason for reason in decision.reasons)


def test_policy_allows_a_safe_scoped_change():
    decision = Policy().validate(
        _proposal(["sandbox/memory_target.py"], patch="--- a/sandbox/memory_target.py\n+++ b/sandbox/memory_target.py\n")
    )
    assert decision.allowed is True
    assert decision.reasons == []
