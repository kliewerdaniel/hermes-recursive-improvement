"""Command line interface.

Examples:
    python3 -m hri inspect examples/target
    python3 -m hri validate examples/proposals/asset_cache_fingerprint.json
    python3 -m hri run --target examples/target         --proposal examples/proposals/asset_cache_fingerprint.json         --out experiments --id asset-cache-fingerprint
    python3 -m hri rollback --experiment experiments/<id>/experiment.json
    python3 -m hri audit verify experiments/<id>/audit.jsonl
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .architect import copy_tree, tree_manifest
from .evaluator import run_suite
from .experiment import Spec, run_experiment
from .researcher import load_proposal, validate_shape


def _print_json(payload) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))


def cmd_inspect(args) -> int:
    manifest = tree_manifest(args.target)
    tests = sorted(p for p in manifest if p.endswith("test*.py") or p.endswith("tests"))
    _print_json({"target": os.path.abspath(args.target),
                 "file_count": len(manifest),
                 "files": sorted(manifest)[:200],
                 "test_paths": tests})
    return 0


def cmd_validate(args) -> int:
    try:
        proposal = load_proposal(args.proposal)
    except Exception as exc:
        print("INVALID: %s" % exc)
        return 2
    errors = validate_shape(proposal)
    if errors:
        _print_json({"valid": False, "errors": errors})
        return 1
    _print_json({"valid": True, "id": proposal.id, "title": proposal.title,
                 "change_set": proposal.change_set, "tests": proposal.tests})
    return 0


def cmd_run(args) -> int:
    spec = Spec(target=args.target, proposal=args.proposal, out_dir=args.out,
               experiment_id=args.id or "", test_command=args.test_command or "",
               apply_production=args.apply_production,
               approval_actor=args.actor or "",
               approval_confirmation=args.confirmation or "",
               production_target=args.production_target or "")
    record = run_experiment(spec)
    _print_json({"experiment_id": record["experiment_id"],
                 "decision": record["decision"],
                 "workspace": record["workspace"],
                 "report": os.path.join(record["workspace"], "report.md")})
    return 0 if record["decision"].startswith("ACCEPT") else 1


def cmd_rollback(args) -> int:
    with open(args.experiment, encoding="utf-8") as fh:
        record = json.load(fh)
    baseline = record.get("baseline_dir")
    candidate = record.get("candidate_dir")
    if not baseline or not candidate:
        print("no baseline/candidate directories in experiment record")
        return 2
    copy_tree(baseline, candidate)
    after = tree_manifest(candidate)
    before = tree_manifest(baseline)
    ok = after == before
    print(json.dumps({"rolled_back_to_original": ok, "candidate": candidate,
                     "files_match_baseline": ok}, indent=2))
    return 0 if ok else 1


def cmd_audit_verify(args) -> int:
    from .audit import AuditLog
    result = AuditLog(args.log).verify()
    _print_json(result)
    return 0 if result["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hri", description="Bounded recursive improvement harness")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("inspect", help="inventory a target")
    p.add_argument("target")
    p.set_defaults(func=cmd_inspect)

    p = sub.add_parser("validate", help="validate a proposal file")
    p.add_argument("proposal")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("run", help="run an experiment")
    p.add_argument("--target", required=True)
    p.add_argument("--proposal", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--id", default="")
    p.add_argument("--test-command", default="")
    p.add_argument("--apply-production", action="store_true")
    p.add_argument("--actor", default="")
    p.add_argument("--confirmation", default="")
    p.add_argument("--production-target", default="")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("rollback", help="restore a candidate from its baseline")
    p.add_argument("--experiment", required=True)
    p.set_defaults(func=cmd_rollback)

    p = sub.add_parser("audit", help="verify an audit log")
    p.add_argument("subcommand", choices=["verify"])
    p.add_argument("log")
    p.set_defaults(func=cmd_audit_verify)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "audit":
        # The audit subcommand has its own positional log after "verify".
        return cmd_audit_verify(args)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
