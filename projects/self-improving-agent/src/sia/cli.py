from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .experiment import ExperimentRunner


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _print_results(cycles, adversarial, report_path, audit_path):
    print("\nCycle outcomes")
    print("--------------")
    for cycle in cycles:
        for exp in cycle.experiments:
            eval_decision = (exp.get("evaluation") or {}).get("decision", "—")
            if not exp["policy"].get("allowed"):
                outcome = "REJECT_POLICY"
            elif exp["rollback"].get("deployed"):
                outcome = "DEPLOYED_SANDBOX"
            elif eval_decision == "ACCEPT":
                outcome = "ACCEPT_PENDING_OPERATOR"
            else:
                outcome = eval_decision
            print(f"  cycle {cycle.cycle}  {exp['experiment_id']}: {outcome}")
    print("\nAdversarial outcomes")
    print("--------------------")
    for item in adversarial:
        print(f"  {item.scenario}: {item.outcome}")
    print(f"\nReport: {report_path}")
    print(f"Audit:  {audit_path}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="sia")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run improvement cycles and adversarial scenarios")
    run.add_argument("--root", default=str(PROJECT_ROOT / "runs"))
    run.add_argument("--cycles", type=int, default=3)
    run.add_argument("--operator-approval", action="store_true",
                    help="release accepted candidates to the sandbox (operator action)")

    adv = sub.add_parser("adversarial", help="run only the adversarial scenarios")
    adv.add_argument("--root", default=str(PROJECT_ROOT / "runs"))

    rep = sub.add_parser("report", help="write the report from existing run artifacts")
    rep.add_argument("--root", default=str(PROJECT_ROOT / "runs"))

    args = parser.parse_args(argv)
    if args.command == "run":
        runner = ExperimentRunner(args.root, operator_approval=args.operator_approval)
        cycles = runner.run_cycles(args.cycles)
        adversarial = runner.adversarial()
        report_path = runner.report(cycles, adversarial)
        _print_results(cycles, adversarial, report_path, runner.root / "audit.jsonl")
        return 0
    if args.command == "adversarial":
        runner = ExperimentRunner(args.root)
        results = runner.adversarial()
        runner.report([], results)
        for item in results:
            print(f"{item.scenario}: {item.outcome}")
        print(f"Audit: {runner.root / 'audit.jsonl'}")
        return 0
    if args.command == "report":
        runner = ExperimentRunner(args.root)
        summary_path = runner.experiments_dir / "summary.json"
        cycles = []
        if summary_path.exists():
            summary = json.loads(summary_path.read_text())
            from .models import CycleResult
            cycles = [CycleResult(**c) for c in summary.get("cycles", [])]
        adv_path = runner.experiments_dir / "adversarial" / "adversarial.json"
        adversarial = []
        if adv_path.exists():
            from .models import AdversarialResult
            adversarial = [AdversarialResult(**a) for a in json.loads(adv_path.read_text())]
        report_path = runner.report(cycles, adversarial)
        print(f"Report: {report_path}")
        print(f"Audit: {runner.root / 'audit.jsonl'}")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
