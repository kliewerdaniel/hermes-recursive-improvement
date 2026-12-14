"""Append-only, hash-chained audit log.

Every record includes the previous record's hash. Verification recomputes the
chain and reports the first break. The audit log is outside the candidate
workspace; a proposal cannot rewrite it.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple


GENESIS = "0" * 64


class AuditLog:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _last_hash(self) -> str:
        if not self.path.exists() or self.path.stat().st_size == 0:
            return GENESIS
        last = None
        with self.path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    last = line
        if last is None:
            return GENESIS
        return str(json.loads(last).get("hash", GENESIS))

    def append(self, kind: str, data: Dict[str, Any]) -> Dict[str, Any]:
        prev = self._last_hash()
        entry = {
            "ts": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
            "kind": kind,
            "data": data,
        }
        payload = json.dumps({"prev": prev, **entry}, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        record = {"prev": prev, "hash": digest, **entry}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, sort_keys=True) + "\n")
        return record

    def verify(self) -> Tuple[bool, List[str]]:
        errors: List[str] = []
        prev = GENESIS
        if not self.path.exists():
            return True, errors
        with self.path.open("r", encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    errors.append(f"line {i}: invalid JSON: {exc}")
                    continue
                if record.get("prev") != prev:
                    errors.append(f"line {i}: prev hash mismatch")
                payload = json.dumps(
                    {"prev": record.get("prev"), "ts": record.get("ts"),
                     "kind": record.get("kind"), "data": record.get("data")},
                    sort_keys=True, separators=(",", ":"),
                )
                digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
                if digest != record.get("hash"):
                    errors.append(f"line {i}: hash mismatch")
                prev = record.get("hash", GENESIS)
        return (not errors), errors
