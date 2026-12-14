"""Core records for the recursive improvement loop.

The data model is deliberately small: an observation, a proposal, a test
suite result, and a comparison. Everything downstream is JSON so experiment
records can be archived, diffed, and replayed without importing the framework.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional


@dataclass
class TestResult:
    name: str
    passed: bool
    duration_s: float = 0.0
    message: str = ""

    __test__ = False  # not a pytest test class

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class SuiteResult:
    target: str
    tests: List[TestResult]
    duration_s: float = 0.0
    command: str = ""

    def to_dict(self) -> Dict:
        return {
            "target": self.target,
            "duration_s": self.duration_s,
            "command": self.command,
            "total": self.total,
            "passed_count": self.passed_count,
            "pass_rate": self.pass_rate,
            "tests": [t.to_dict() for t in self.tests],
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "SuiteResult":
        return cls(
            target=data.get("target", ""),
            tests=[TestResult(**t) for t in data.get("tests", [])],
            duration_s=float(data.get("duration_s", 0.0)),
            command=data.get("command", ""),
        )

    @property
    def total(self) -> int:
        return len(self.tests)

    @property
    def passed_count(self) -> int:
        return sum(1 for t in self.tests if t.passed)

    @property
    def failed_names(self) -> List[str]:
        return [t.name for t in self.tests if not t.passed]

    @property
    def pass_rate(self) -> float:
        return self.passed_count / self.total if self.total else 0.0


@dataclass
class Proposal:
    id: str
    title: str
    diagnosis: str
    change_set: List[str]
    patch_file: str
    expected_outcome: str
    tests: List[str]
    risks: List[str] = field(default_factory=list)
    author: str = "hermes"
    test_command: str = "python3 -m pytest -q test_asset_cache.py"

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> "Proposal":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in known})
