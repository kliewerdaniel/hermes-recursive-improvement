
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
