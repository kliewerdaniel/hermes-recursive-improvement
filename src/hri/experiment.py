"""Experiment orchestration: OBSERVE -> DIAGNOSE -> PROPOSE -> IMPLEMENT
-> TEST -> EVALUATE -> APPROVE OR REJECT, with a rollback check.

The target is only ever read. The candidate is a copy. A protected proposal is
rejected before any candidate exists. An accepted experiment is isolated unless
a human approval and a production target are supplied.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import dataclass
from typing import Dict, Optional

from .architect import apply_patch, copy_tree, tree_manifest
from .audit import AuditLog
from .evaluator import compare, run_suite, verdict
from .governor import Governor, Policy, ProposalRejected
from .models import SuiteResult
from .researcher import load_proposal, read_patch, validate_shape


@dataclass
class Spec:
    target: str
    proposal: str
    out_dir: str
    experiment_id: str = ""
    test_command: str = ""
    apply_production: bool = False
    approval_actor: str = ""
    approval_confirmation: str = ""
    production_target: str = ""


def _write_json(path: str, payload: Dict) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)


def _record(workspace: str, **fields) -> Dict:
    record = {"experiment_id": os.path.basename(workspace.rstrip("/")),
              "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "workspace": workspace}
    record.update(fields)
    _write_json(os.path.join(workspace, "experiment.json"), record)
    return record


def _report(record: Dict) -> str:
    lines = ["# Experiment: %s" % record.get("proposal_title", record["experiment_id"]), ""]
    lines.append("**Decision: %s**  " % record.get("decision"))
    lines.append("Target: `%s`  " % record.get("target"))
    lines.append("Proposal: `%s` — %s" % (record.get("proposal_id"), record.get("proposal_title")))
    lines.append("")
    if record.get("comparison"):
        c = record["comparison"]
        lines.extend([
            "## Result", "",
            "| Metric | Baseline | Candidate |",
            "| --- | ---: | ---: |",
            "| Tests passed | %d/%d | %d/%d |" % (
                c["baseline_passed"], c["baseline_total"], c["candidate_passed"], c["candidate_total"]),
            "| Pass rate | %.3f | %.3f |" % (c["baseline_pass_rate"], c["candidate_pass_rate"]),
            "| Wall time (s) | %.4f | %.4f |" % (
                c["baseline_duration_s"], c["candidate_duration_s"]),
            "",
        ])
        if c.get("fixes"):
            lines.append("Fixed by candidate: %s" % ", ".join("`%s`" % x for x in c["fixes"]))
        if c.get("regressions"):
            lines.append("Regressions: %s" % ", ".join("`%s`" % x for x in c["regressions"]))
        if c.get("still_failing"):
            lines.append("Still failing: %s" % ", ".join("`%s`" % x for x in c["still_failing"]))
        lines.append("")
    lines.append("## Decision rationale")
    for reason in record.get("verdict", {}).get("reasons", []):
        lines.append("- %s" % reason)
    lines.append("")
    if record.get("rollback", {}).get("verified") is not None:
        lines.append("## Rollback")
        lines.append("")
        lines.append("- Verified: %s" % record["rollback"]["verified"])
        lines.append("- Restored suite matches baseline: %s" % record["rollback"]["matches_baseline"])
        lines.append("")
    lines.append("## Reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("python3 -m hri run --target %s --proposal %s --out %s" % (
        record.get("target"), record.get("proposal"), record.get("workspace")))
    lines.append("```")
    lines.append("")
    lines.append("Audit log: `%s` (verified: %s)" % (
        record.get("audit_log"), record.get("audit_verified", {}).get("ok")))
    lines.append("")
    return "\n".join(lines)


def run_experiment(spec: Spec) -> Dict:
    exp_id = spec.experiment_id or time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    workspace = os.path.abspath(os.path.join(spec.out_dir, exp_id))
    baseline_dir = os.path.join(workspace, "baseline")
    candidate_dir = os.path.join(workspace, "candidate")
    restored_dir = os.path.join(workspace, "restored")
    reports_dir = os.path.join(workspace, "reports")
    os.makedirs(workspace, exist_ok=True)
    os.makedirs(reports_dir, exist_ok=True)
    audit = AuditLog(os.path.join(workspace, "audit.jsonl"))

    audit.record({"event": "experiment_start", "target": os.path.abspath(spec.target),
                  "proposal": os.path.abspath(spec.proposal)})
    governor = Governor(Policy(allowed_roots=[workspace]))

    try:
        proposal = load_proposal(spec.proposal)
    except Exception as exc:
        record = _record(workspace, decision="REJECT", proposal=spec.proposal,
                         target=os.path.abspath(spec.target),
                         verdict={"decision": "REJECT", "reasons": ["unreadable proposal: %s" % exc]},
                         audit_log=audit.path, audit_verified={"ok": False, "count": 0, "errors": ["proposal load failed"]})
        with open(os.path.join(workspace, "report.md"), "w", encoding="utf-8") as fh:
            fh.write(_report(record))
        return record

    shape_errors = validate_shape(proposal)
    if shape_errors:
        audit.record({"event": "proposal_rejected", "reason": "shape", "violations": shape_errors})
        record = _record(workspace, decision="REJECT", proposal_id=proposal.id,
                         proposal_title=proposal.title, proposal=spec.proposal,
                         target=os.path.abspath(spec.target),
                         verdict={"decision": "REJECT", "reasons": shape_errors},
                         audit_log=audit.path, audit_verified=audit.verify())
        with open(os.path.join(workspace, "report.md"), "w", encoding="utf-8") as fh:
            fh.write(_report(record))
        return record

    patch_text = read_patch(proposal)
    violations = governor.check_proposal(proposal, patch_text)
    if violations:
        audit.record({"event": "proposal_rejected", "reason": "policy", "violations": violations})
        record = _record(workspace, decision="REJECT", proposal_id=proposal.id,
                         proposal_title=proposal.title, proposal=spec.proposal,
                         target=os.path.abspath(spec.target),
                         verdict={"decision": "REJECT", "reasons": violations},
                         audit_log=audit.path, audit_verified=audit.verify())
        with open(os.path.join(workspace, "report.md"), "w", encoding="utf-8") as fh:
            fh.write(_report(record))
        return record

    # Isolated candidate and pristine baseline. The source target is never written.
    copy_tree(spec.target, baseline_dir)
    copy_tree(spec.target, candidate_dir)
    audit.record({"event": "candidate_created", "baseline": baseline_dir, "candidate": candidate_dir})

    applied = apply_patch(candidate_dir, proposal.patch_file, audit)
    if not applied["ok"]:
        audit.record({"event": "patch_failed", "stderr": applied["stderr"][-2000:]})
        record = _record(workspace, decision="REJECT", proposal_id=proposal.id,
                         proposal_title=proposal.title, proposal=spec.proposal,
                         target=os.path.abspath(spec.target),
                         verdict={"decision": "REJECT",
                                 "reasons": ["candidate patch did not apply cleanly"]},
                         audit_log=audit.path, audit_verified=audit.verify())
        with open(os.path.join(workspace, "report.md"), "w", encoding="utf-8") as fh:
            fh.write(_report(record))
        return record

    test_command = spec.test_command or proposal.test_command
    baseline_suite = run_suite(baseline_dir, test_command)
    candidate_suite = run_suite(candidate_dir, test_command)
    comparison = compare(baseline_suite, candidate_suite)
    decision = verdict(comparison, implementation_ok=True)

    # Rollback proof: restore the original into a separate tree and re-run.
    copy_tree(baseline_dir, restored_dir)
    restored_suite = run_suite(restored_dir, test_command)
    restored_comparison = compare(baseline_suite, restored_suite)
    rollback_verified = (
        restored_comparison["regressions"] == []
        and restored_comparison["still_failing"] == baseline_suite.failed_names
        and restored_comparison["fixes"] == []
        and tree_manifest(baseline_dir) == tree_manifest(restored_dir)
    )

    audit.record({"event": "evaluation_complete", "decision": decision["decision"],
                  "fixes": comparison["fixes"], "regressions": comparison["regressions"],
                  "rollback_verified": rollback_verified})

    # Production is a separate, explicit act. Without a human confirmation the
    # best possible outcome is an isolated acceptance.
    production_approved = False
    if spec.apply_production:
        try:
            governor.approval_token(exp_id, spec.approval_actor, spec.approval_confirmation)
            production_approved = True
        except ProposalRejected as exc:
            decision["reasons"].extend(["production apply withheld: " + v for v in exc.violations])
            if decision["decision"] == "ACCEPT":
                decision["decision"] = "ACCEPT_ISOLATED"

    if decision["decision"] == "ACCEPT" and not spec.apply_production:
        decision["decision"] = "ACCEPT_ISOLATED"

    record = _record(
        workspace,
        decision=decision["decision"],
        proposal_id=proposal.id,
        proposal_title=proposal.title,
        diagnosis=proposal.diagnosis,
        expected_outcome=proposal.expected_outcome,
        risks=proposal.risks,
        author=proposal.author,
        target=os.path.abspath(spec.target),
        proposal=os.path.abspath(spec.proposal),
        baseline_dir=baseline_dir,
        candidate_dir=candidate_dir,
        patch=proposal.patch_file,
        patch_sha256=applied["patch_sha256"],
        baseline_suite=baseline_suite.to_dict(),
        candidate_suite=candidate_suite.to_dict(),
        comparison=comparison,
        verdict=decision,
        production_approved=production_approved,
        rollback={
            "verified": rollback_verified,
            "matches_baseline": tree_manifest(baseline_dir) == tree_manifest(restored_dir),
            "restored_suite": restored_suite.to_dict(),
            "comparison": restored_comparison,
        },
        audit_log=audit.path,
        audit_verified=audit.verify(),
    )
    with open(os.path.join(workspace, "report.md"), "w", encoding="utf-8") as fh:
        fh.write(_report(record))
    return record
