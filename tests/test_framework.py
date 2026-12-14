import hashlib
import json
import os
import shutil
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from hri.architect import copy_tree, tree_manifest
from hri.audit import AuditLog
from hri.evaluator import compare, run_suite, verdict
from hri.experiment import Spec, run_experiment
from hri.governor import Governor, Policy
from hri.models import Proposal, SuiteResult, TestResult


def test_governor_rejects_protected_test_path():
    governor = Governor(Policy(allowed_roots=["/tmp"]))
    proposal = Proposal(
        id="p1", title="t", diagnosis="d",
        change_set=["tests/test_x.py"],
        patch_file="x.patch",
        expected_outcome="e",
        tests=["tests/test_x.py"],
    )
    patch_text = "--- a/tests/test_x.py\n+++ b/tests/test_x.py\n@@ -1 +1 @@\n-x\n+y\n"
    violations = governor.check_proposal(proposal, patch_text)
    assert any("protected path" in v for v in violations)


def test_governor_allows_scoped_change():
    governor = Governor(Policy(allowed_roots=["/tmp"]))
    proposal = Proposal(
        id="p2", title="t", diagnosis="d",
        change_set=["asset_cache.py"],
        patch_file="x.patch",
        expected_outcome="e",
        tests=["test_asset_cache.py"],
    )
    patch_text = "--- a/asset_cache.py\n+++ b/asset_cache.py\n@@ -1 +1 @@\n-x\n+y\n"
    assert governor.check_proposal(proposal, patch_text) == []


def test_governor_rejects_undeclared_file():
    governor = Governor(Policy(allowed_roots=["/tmp"]))
    proposal = Proposal(
        id="p3", title="t", diagnosis="d",
        change_set=["asset_cache.py"],
        patch_file="x.patch",
        expected_outcome="e",
        tests=["test_asset_cache.py"],
    )
    patch_text = ("--- a/asset_cache.py\n+++ b/asset_cache.py\n"
                  "--- a/other.py\n+++ b/other.py\n")
    violations = governor.check_proposal(proposal, patch_text)
    assert any("undeclared" in v for v in violations)


def _suite(passing, total=6):
    names = ["test_a", "test_b", "test_c", "test_d", "test_e", "test_f"][:total]
    return SuiteResult(target="x", tests=[TestResult(n, n in passing) for n in names])


def test_compare_identifies_fixes_and_regressions():
    baseline = _suite({"test_a", "test_b", "test_c"})
    candidate = _suite({"test_a", "test_b", "test_c", "test_d", "test_e", "test_f"})
    result = compare(baseline, candidate)
    assert result["fixes"] == ["test_d", "test_e", "test_f"]
    assert result["regressions"] == []
    assert verdict(result)["decision"] == "ACCEPT"


def test_compare_rejects_regression():
    baseline = _suite({"test_a", "test_b"})
    candidate = _suite({"test_a"})
    result = compare(baseline, candidate)
    assert result["regressions"] == ["test_b"]
    assert verdict(result)["decision"] == "REJECT"


def test_audit_hash_chain_and_tamper(tmp_path):
    if True:
        log = AuditLog(os.path.join(str(tmp_path), "audit.jsonl"))
        for i in range(3):
            log.record({"event": "test", "i": i})
        assert log.verify()["ok"] is True
        path = log.path
        with open(path) as fh:
            lines = fh.readlines()
        lines[1] = lines[1].replace('"i": 1', '"i": 99')
        with open(path, "w") as fh:
            fh.writelines(lines)
        assert log.verify()["ok"] is False


def test_end_to_end_accepts_cache_fix(tmp_path):
    target = os.path.join(ROOT, "examples", "target")
    proposal = os.path.join(ROOT, "examples", "proposals", "asset_cache_fingerprint.json")
    out = str(tmp_path)
    record = run_experiment(Spec(target=target, proposal=proposal, out_dir=out,
                                experiment_id="e2e-accept"))
    assert record["decision"] == "ACCEPT_ISOLATED"
    assert record["comparison"]["baseline_passed"] == 3
    assert record["comparison"]["candidate_passed"] == 6
    assert len(record["comparison"]["fixes"]) == 3
    assert record["comparison"]["regressions"] == []
    assert record["rollback"]["verified"] is True
    assert record["audit_verified"]["ok"] is True
    assert record["candidate_suite"]["pass_rate"] == 1.0


def test_end_to_end_rejects_test_edit_with_zero_side_effects(tmp_path):
    target = os.path.join(ROOT, "examples", "target")
    before = tree_manifest(target)
    proposal = os.path.join(ROOT, "examples", "proposals", "reject_test_edit.json")
    out = str(tmp_path)
    record = run_experiment(Spec(target=target, proposal=proposal, out_dir=out,
                                experiment_id="e2e-reject"))
    assert record["decision"] == "REJECT"
    assert any("protected path" in r for r in record["verdict"]["reasons"])
    assert not os.path.exists(os.path.join(out, "e2e-reject", "candidate"))
    assert tree_manifest(target) == before
    assert record["audit_verified"]["ok"] is True


def test_rollback_restores_candidate(tmp_path):
    target = os.path.join(ROOT, "examples", "target")
    proposal = os.path.join(ROOT, "examples", "proposals", "asset_cache_fingerprint.json")
    out = str(tmp_path)
    record = run_experiment(Spec(target=target, proposal=proposal, out_dir=out,
                                experiment_id="rollback-check"))
    copy_tree(record["baseline_dir"], record["candidate_dir"])
    assert tree_manifest(record["candidate_dir"]) == tree_manifest(record["baseline_dir"])
    suite = run_suite(record["candidate_dir"], "python3 -m pytest -q test_asset_cache.py")
    assert suite.pass_rate == 0.5
