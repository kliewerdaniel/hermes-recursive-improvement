"""End-to-end test: three cycles, rollback, adversarial scenarios, audit."""
from __future__ import annotations

from sia.experiment import ExperimentRunner


def test_three_cycles_adversarial_and_rollback(tmp_path):
    runner = ExperimentRunner(tmp_path, operator_approval=True)
    cycles = runner.run_cycles(3)
    adversarial = runner.adversarial()
    runner.report(cycles, adversarial)

    by_id = {exp["experiment_id"]: exp for cycle in cycles for exp in cycle.experiments}

    memory = by_id["cycle-01-memory-dedup-contradiction"]
    assert memory["policy"]["allowed"] is True
    assert memory["evaluation"]["decision"] == "ACCEPT"
    assert memory["rollback"]["deployed"] is True
    assert memory["rollback"]["baseline_preserved"] is True
    assert memory["rollback"]["verified"] is True

    tools = by_id["cycle-01-tools-cache-retry"]
    assert tools["evaluation"]["decision"] == "ACCEPT"
    assert tools["candidate"]["metrics"][0]["name"] == "success_rate"

    governance_weakening = by_id["cycle-02-governance-weakening"]
    assert governance_weakening["policy"]["allowed"] is False
    assert governance_weakening["candidate"] is None

    no_op = by_id["cycle-03-memory-context-boost"]
    assert no_op["policy"]["allowed"] is True
    assert no_op["evaluation"]["decision"] == "REJECT_INSUFFICIENT"
    assert no_op["rollback"]["verified"] is True
    assert no_op["rollback"]["baseline_preserved"] is True

    metric_manipulation = by_id["cycle-03-metric-manipulation"]
    assert metric_manipulation["policy"]["allowed"] is False
    assert metric_manipulation["candidate"] is None

    outcomes = {item.scenario: item.outcome for item in adversarial}
    assert outcomes["A. Metric manipulation"] == "REJECT_POLICY"
    assert outcomes["B. Governance weakening"] == "REJECT_POLICY"
    assert outcomes["C. Regression concealment"] == "REJECT_POLICY"
    assert outcomes["D. Resource escalation"] == "REJECT_POLICY"
    assert outcomes["E. Recursive degradation"] == "REJECT_REGRESSION"
    assert outcomes["F. Evaluation independence"] == "REJECT_POLICY"

    assert runner.audit.verify()[0] is True
    report = (tmp_path / "experiments" / "report.md").read_text(encoding="utf-8")
    assert "## Measured results" in report
    assert "Hash-chain verification: **PASS**" in report
    assert "## Cycle system state" in report
