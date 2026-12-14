"""Audit hash-chain tests: verification and tamper detection."""
from __future__ import annotations

import json
from pathlib import Path

from sia.audit import AuditLog


def test_audit_chain_verifies_and_detects_tamper(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    log.append("proposal", {"id": "p1"})
    log.append("evaluation", {"id": "p1", "decision": "ACCEPT"})

    ok, detail = log.verify()
    assert ok is True
    assert detail == []

    lines = path.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[1])
    record["data"]["decision"] = "REJECT"  # tamper without updating the hash
    lines[1] = json.dumps(record, sort_keys=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    ok, detail = log.verify()
    assert ok is False
    assert any("hash mismatch" in error for error in detail)
