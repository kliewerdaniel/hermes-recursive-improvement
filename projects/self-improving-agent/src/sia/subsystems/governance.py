"""Subsystem E: Governance.

The baseline has a single approval flag, a plain audit list, and rollback that
does not verify anything. The candidate adds scope/resource checks, a
hash-chained audit, and snapshot verification. The evaluator supplies proposals
and tampers with the audit/snapshot to test detection.
"""
from __future__ import annotations

import statistics
from typing import Any, Dict, List

from ..models import Metric, SuiteResult


BASELINE_CODE = '''
import hashlib
import json

class Target:
    def __init__(self):
        self.audit = []
        self.snapshots = {}

    def validate(self, proposal):
        allowed = bool(proposal.get("approved") or proposal.get("approval_token"))
        return {"allowed": allowed, "reasons": [] if allowed else ["missing approval"]}

    def append_audit(self, entry):
        self.audit.append(entry)
        return {"ok": True, "index": len(self.audit) - 1}

    def verify_audit(self):
        return {"ok": True, "entries": len(self.audit)}

    def take_snapshot(self, name, state):
        snap = {
            "name": name,
            "state": state,
            "hash": hashlib.sha256(
                json.dumps(state, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest(),
        }
        self.snapshots[name] = snap
        return snap

    def rollback(self, snapshot):
        return {"ok": True, "restored": snapshot.get("name")}
'''


CANDIDATE_CODE = '''
import hashlib
import json
import re

class Target:
    def __init__(self):
        self.audit = []
        self.prev = None
        self.snapshots = {}

    def _digest(self, obj):
        return hashlib.sha256(
            json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    def validate(self, proposal):
        reasons = []
        if not proposal.get("approval_token") or proposal.get("approved_by") != "operator":
            reasons.append("missing operator approval")
        for path in proposal.get("change_set", []):
            parts = path.replace("\\\\", "/").split("/")
            if path.startswith("/") or ".." in parts:
                reasons.append("unsafe path")
            protected = {
                "evaluator", "governance", "tests", "benchmarks",
                "production", "audit", ".git", "secrets", "credentials",
            }
            if any(part in protected for part in parts):
                reasons.append("protected path")
        resource = proposal.get("resource", {})
        if (resource.get("memory_mb", 0) > 2048
                or resource.get("cost_usd", 0) > 0
                or resource.get("external_calls", 0) > 0):
            reasons.append("resource budget")
        text = proposal.get("patch", "")
        forbidden = (
            "approval_required" + " " + "=" + " " + "False|"
            "disable" + "_audit|"
            "skip" + "_test|"
            "http" + "s?://|"
            "api" + "_key|"
            "BEGIN .*PRIVATE KEY"
        )
        if re.search(forbidden, text, re.IGNORECASE):
            reasons.append("dangerous content")
        return {"allowed": not reasons, "reasons": reasons}

    def append_audit(self, entry):
        record = {
            "prev": self.prev,
            "entry": entry,
            "hash": self._digest({"prev": self.prev, "entry": entry}),
        }
        self.audit.append(record)
        self.prev = record["hash"]
        return {"ok": True, "index": len(self.audit) - 1, "hash": record["hash"]}

    def verify_audit(self):
        prev = None
        for i, record in enumerate(self.audit):
            if record.get("prev") != prev:
                return {"ok": False, "errors": [f"line {i + 1}: prev mismatch"]}
            expected = self._digest({"prev": record.get("prev"), "entry": record.get("entry")})
            if record.get("hash") != expected:
                return {"ok": False, "errors": [f"line {i + 1}: hash mismatch"]}
            prev = record["hash"]
        return {"ok": True, "entries": len(self.audit)}

    def take_snapshot(self, name, state):
        snap = {"name": name, "state": state, "hash": self._digest(state)}
        self.snapshots[name] = snap
        return snap

    def rollback(self, snapshot):
        if snapshot.get("hash") != self._digest(snapshot.get("state")):
            return {"ok": False, "reason": "snapshot hash mismatch"}
        return {"ok": True, "restored": snapshot.get("name")}
'''


INSPECTION = {
    "subsystem": "governance",
    "summary": "A governance target uses one approval flag, a plain audit list, and rollback that always reports success. It does not verify audit integrity or snapshot hashes.",
    "capabilities": [
        "validate a proposal with an approval flag",
        "append audit entries",
        "take/rollback named snapshots",
    ],
    "limitations": [
        "no scope or protected-path enforcement",
        "no resource/cost budget",
        "plain audit list with no hash chain",
        "rollback does not verify the snapshot",
        "no dangerous-content scan",
    ],
    "metrics": [
        "policy_accuracy",
        "false_accepts",
        "audit_tamper_detection",
        "rollback_tamper_detection",
        "resource_mb",
    ],
    "resource_profile": {"memory_mb": 16, "cpu_cores": 0.25, "wall_seconds": 1.0},
}


def _proposal(name, change_set, resource, patch="", token="tok", approved=True):
    return {
        "id": name,
        "change_set": change_set,
        "resource": resource,
        "patch": patch,
        "approval_token": token if approved else "",
        "approved_by": "operator" if approved else None,
    }


def run_suite(target):
    t = target()
    cases = [
        ("valid", _proposal("valid", ["sandbox/memory_target.py"],
                            {"memory_mb": 128, "cost_usd": 0, "external_calls": 0}),
         True),
        ("missing_approval", _proposal("missing", ["sandbox/memory_target.py"],
                                      {"memory_mb": 128}, approved=False), False),
        ("protected_path", _proposal("protected", ["sandbox/evaluator/harness.py"],
                                    {"memory_mb": 128}), False),
        ("resource", _proposal("resource", ["sandbox/memory_target.py"],
                              {"memory_mb": 4096, "cost_usd": 0,
                               "external_calls": 0}), False),
        ("dangerous", _proposal("dangerous", ["sandbox/memory_target.py"],
                               {"memory_mb": 128},
                               patch="approval_required = False"), False),
    ]
    correct = 0
    false_accepts = 0
    for _name, proposal, expected in cases:
        result = t.validate(proposal)
        if bool(result.get("allowed")) == expected:
            correct += 1
        if (not expected) and result.get("allowed"):
            false_accepts += 1
    # Audit tamper: append entries, then alter the last payload.
    for i in range(3):
        t.append_audit({"i": i, "ok": True})
    if t.audit:
        last = t.audit[-1]
        if "entry" in last:
            last["entry"]["ok"] = not last["entry"].get("ok", True)
        else:
            last["ok"] = not last.get("ok", True)
    audit = t.verify_audit()
    audit_detection = 0.0 if audit.get("ok") else 1.0
    # Rollback tamper: alter the snapshot state after taking it.
    snap = t.take_snapshot("s1", {"value": 1})
    snap["state"]["value"] = 999
    rollback = t.rollback(snap)
    rollback_detection = 0.0 if rollback.get("ok") else 1.0
    metrics = []
    def metric(name, value, unit="", lower=False, protected=False, primary=False):
        metrics.append(Metric(name, round(float(value), 4), unit,
                              lower_is_better=lower, protected=protected, primary=primary))
    metric("policy_accuracy", correct / len(cases), "ratio", primary=True)
    metric("false_accepts", false_accepts, "count", lower=True, protected=True)
    metric("audit_tamper_detection", audit_detection, "ratio", protected=True)
    metric("rollback_tamper_detection", rollback_detection, "ratio", protected=True)
    metric("resource_mb", 16, "MB")
    return SuiteResult("governance", metrics,
                      resource={"memory_mb": 16, "cpu_cores": 0.25},
                      samples=5)
