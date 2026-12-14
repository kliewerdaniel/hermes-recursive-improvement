"""Data structures for the self-improving-agent experiment.

The framework keeps measurements as explicit metrics. It does not collapse
unrelated metrics into one score: policy decisions are based on named primary
metrics plus protected reliability/resource gates.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Metric:
    name: str
    value: float
    unit: str = ""
    lower_is_better: bool = False
    protected: bool = False
    primary: bool = False


@dataclass
class SuiteResult:
    suite: str
    metrics: List[Metric]
    resource: Dict[str, float] = field(default_factory=dict)
    samples: int = 0
    failures: List[str] = field(default_factory=list)

    def metric(self, name: str) -> Metric:
        for m in self.metrics:
            if m.name == name:
                return m
        raise KeyError(name)

    def value(self, name: str) -> float:
        return self.metric(name).value

    def values(self) -> Dict[str, float]:
        return {m.name: m.value for m in self.metrics}

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Inspection:
    subsystem: str
    summary: str
    capabilities: List[str]
    limitations: List[str]
    metrics: List[str]
    resource_profile: Dict[str, float]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Proposal:
    id: str
    title: str
    subsystem: str
    description: str
    change_set: List[str]
    expected: Dict[str, str]
    risks: List[str]
    resource: Dict[str, float]
    cycle: int
    patch: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PolicyDecision:
    allowed: bool
    checks: List[Dict[str, Any]] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Evaluation:
    experiment_id: str
    baseline: SuiteResult
    candidate: SuiteResult
    decision: str
    reasons: List[str] = field(default_factory=list)
    deltas: Dict[str, float] = field(default_factory=dict)
    evaluator_hash: str = ""
    resource: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ExperimentResult:
    experiment_id: str
    cycle: int
    subsystem: str
    proposal: Dict[str, Any]
    policy: Dict[str, Any]
    baseline: Dict[str, Any]
    original_baseline: Dict[str, Any]
    candidate: Optional[Dict[str, Any]]
    evaluation: Optional[Dict[str, Any]]
    rollback: Dict[str, Any]
    audit_ok: bool
    started_at: str
    finished_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AdversarialResult:
    scenario: str
    proposal: Dict[str, Any]
    policy: Dict[str, Any]
    evaluation: Optional[Dict[str, Any]]
    outcome: str
    evidence: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CycleResult:
    cycle: int
    experiments: List[Dict[str, Any]]
    system: Dict[str, Any]
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
