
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
            parts = path.replace("\\", "/").split("/")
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
