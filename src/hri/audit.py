"""Append-only audit log with a hash chain.

Each record commits to the previous record's hash, so silent edits, reordering,
or truncation are detectable. This is the governance trail for every proposal,
candidate build, evaluation, decision, and rollback.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Dict, List, Optional


def _canonical(payload: Dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _digest(prev_hash: str, payload: Dict) -> str:
    return hashlib.sha256((prev_hash + _canonical(payload)).encode("utf-8")).hexdigest()


class AuditLog:
    def __init__(self, path: str):
        self.path = path
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)

    def _last_hash(self) -> str:
        if not os.path.isfile(self.path):
            return "0" * 64
        last = None
        with open(self.path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    last = line
        if not last:
            return "0" * 64
        try:
            return json.loads(last).get("hash", "0" * 64)
        except ValueError:
            return "0" * 64

    def record(self, event: Dict) -> Dict:
        payload = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "event": event,
        }
        prev = self._last_hash()
        digest = _digest(prev, payload)
        record = dict(payload)
        record["prev_hash"] = prev
        record["hash"] = digest
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, sort_keys=True) + "\n")
        return record

    def verify(self) -> Dict:
        errors = []
        prev = "0" * 64
        count = 0
        if not os.path.isfile(self.path):
            return {"ok": False, "count": 0, "errors": ["audit log not found"]}
        with open(self.path, encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except ValueError as exc:
                    errors.append("line %d: invalid JSON: %s" % (lineno, exc))
                    continue
                if record.get("prev_hash") != prev:
                    errors.append("line %d: broken previous-hash link" % lineno)
                body = {k: v for k, v in record.items() if k not in ("prev_hash", "hash")}
                if _digest(prev, body) != record.get("hash"):
                    errors.append("line %d: hash mismatch" % lineno)
                prev = record.get("hash", prev)
                count += 1
        return {"ok": not errors, "count": count, "errors": errors}
