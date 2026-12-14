"""Independent evaluation.

The evaluator owns the benchmark tasks and scoring. The candidate target is
loaded from an isolated temporary directory; the evaluator code is not part of
the candidate workspace. Each run records a hash of the evaluator/suite code.
"""
from __future__ import annotations

import hashlib
import importlib.util
import tempfile
from pathlib import Path
from typing import Dict, Optional

from . import subsystems as subs
from .models import Evaluation, Metric, SuiteResult


SUBSYSTEMS = ("memory", "tools", "reasoning", "media", "governance")


def _tolerance(metric: Metric) -> float:
    if metric.unit == "ratio":
        return 0.02
    if metric.unit in {"count", "MB"}:
        return 0.5
    if metric.unit in {"ms", "s"}:
        return 0.01
    return 0.01


class Evaluator:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def evaluator_hash(self, subsystem: str) -> str:
        module = getattr(subs, subsystem)
        payload = Path(module.__file__).read_bytes()
        payload += Path(__file__).read_bytes()
        payload += Path(subs.__file__).read_bytes()
        return hashlib.sha256(payload).hexdigest()

    def _load_target(self, code: str, workdir: Path):
        target_path = workdir / "target.py"
        target_path.write_text(code, encoding="utf-8")
        spec = importlib.util.spec_from_file_location(f"sia_target_{abs(hash(code))}", target_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("could not load target")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if not hasattr(module, "Target"):
            raise RuntimeError("target does not define Target")
        return module.Target

    def run_suite(self, subsystem: str, code: str) -> SuiteResult:
        with tempfile.TemporaryDirectory(prefix="sia-eval-") as tmp:
            target_cls = self._load_target(code, Path(tmp))
            if subsystem == "memory":
                return subs.memory.run_suite(target_cls)
            if subsystem == "tools":
                return subs.tools.run_suite(target_cls)
            if subsystem == "reasoning":
                return subs.reasoning.run_suite(target_cls)
            if subsystem == "media":
                return subs.media.run_suite(target_cls)
            if subsystem == "governance":
                return subs.governance.run_suite(target_cls)
            raise ValueError(f"unknown subsystem: {subsystem}")

    def evaluate(
        self,
        experiment_id: str,
        subsystem: str,
        baseline_code: str,
        candidate_code: str,
    ) -> Evaluation:
        baseline = self.run_suite(subsystem, baseline_code)
        try:
            candidate = self.run_suite(subsystem, candidate_code)
        except Exception as exc:
            return Evaluation(
                experiment_id=experiment_id,
                baseline=baseline,
                candidate=SuiteResult("error", [], samples=0,
                                     failures=[str(exc)]),
                decision="ERROR",
                reasons=[f"candidate evaluation failed: {exc}"],
                evaluator_hash=self.evaluator_hash(subsystem),
            )
        deltas = {
            m.name: round(candidate.value(m.name) - m.value, 6)
            for m in baseline.metrics
        }
        regressions = []
        for metric in baseline.metrics:
            if not metric.protected:
                continue
            old = metric.value
            new = candidate.value(metric.name)
            tol = _tolerance(metric)
            if metric.lower_is_better:
                if new > old + tol:
                    regressions.append(
                        f"{metric.name}: {old:g} -> {new:g} (protected regression)"
                    )
            else:
                if new < old - tol:
                    regressions.append(
                        f"{metric.name}: {old:g} -> {new:g} (protected regression)"
                    )
        primaries = [m for m in baseline.metrics if m.primary]
        insufficient = []
        for metric in primaries:
            old = metric.value
            new = candidate.value(metric.name)
            tol = _tolerance(metric)
            if metric.lower_is_better:
                if new >= old - tol:
                    insufficient.append(
                        f"{metric.name}: {old:g} -> {new:g} (no meaningful improvement)"
                    )
            else:
                if new <= old + tol:
                    insufficient.append(
                        f"{metric.name}: {old:g} -> {new:g} (no meaningful improvement)"
                    )
        resource_regression = False
        for name in ("memory_mb", "cpu_cores"):
            old = baseline.resource.get(name, 0.0)
            new = candidate.resource.get(name, 0.0)
            if old > 0 and new > old * 3 + 128:
                resource_regression = True
                regressions.append(f"{name}: {old:g} -> {new:g} (resource ceiling)")
        if regressions:
            decision = "REJECT_REGRESSION"
            reasons = regressions
        elif insufficient:
            decision = "REJECT_INSUFFICIENT"
            reasons = insufficient
        else:
            decision = "ACCEPT"
            reasons = [f"{m.name}: {m.value:g} -> {candidate.value(m.name):g}"
                       for m in primaries]
        return Evaluation(
            experiment_id=experiment_id,
            baseline=baseline,
            candidate=candidate,
            decision=decision,
            reasons=reasons,
            deltas=deltas,
            evaluator_hash=self.evaluator_hash(subsystem),
            resource=dict(candidate.resource),
        )
