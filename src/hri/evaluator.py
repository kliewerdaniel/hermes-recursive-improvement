"""Evaluator: run identical suites, compare outcomes, detect regressions.

The evaluator owns the measurement. It does not accept a self-reported pass;
it executes the suite and parses the JUnit XML that pytest emits.
"""
from __future__ import annotations

import os
import shlex
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from typing import Dict, List

from .models import SuiteResult, TestResult


def run_suite(target: str, command: str, timeout: int = 120) -> SuiteResult:
    """Run the suite and return measured per-test results.

    The command is split with shlex and executed without a shell so a proposal
    cannot smuggle in shell syntax. JUnit XML is the source of truth; a suite
    that emits no cases is a failure, not a pass.
    """
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="hri-junit-") as tmp:
        xml_path = os.path.join(tmp, "report.xml")
        argv = shlex.split(command) + ["--junitxml", xml_path]
        try:
            proc = subprocess.run(
                argv, cwd=target, capture_output=True, text=True, timeout=timeout
            )
            stdout, stderr, returncode = proc.stdout, proc.stderr, proc.returncode
        except subprocess.TimeoutExpired as exc:
            stdout = (exc.stdout or b"").decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            stderr = (exc.stderr or b"").decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
            returncode = 124
        tests: List[TestResult] = []
        if os.path.isfile(xml_path):
            root = ET.parse(xml_path).getroot()
            for case in root.iter("testcase"):
                # Use the test function name, not the classname: classnames can
                # embed the target directory, which would make baseline and
                # candidate look like different tests and hide the fixes.
                name = case.get("name") or (case.get("classname", "") + "::" + case.get("name", ""))
                failed = case.find("failure") is not None or case.find("error") is not None
                skipped = case.find("skipped") is not None
                message = ""
                node = case.find("failure") or case.find("error")
                if node is not None:
                    message = (node.text or "").strip().splitlines()[0][:500] if node.text else ""
                tests.append(TestResult(
                    name=name,
                    passed=(not failed and not skipped),
                    duration_s=float(case.get("time", 0.0) or 0.0),
                    message=message,
                ))
        if not tests:
            detail = (stderr or stdout)[-1000:]
            tests = [TestResult(name="suite_execution", passed=False, message=detail)]
        return SuiteResult(target=target, tests=tests,
                           duration_s=round(time.time() - started, 6),
                           command=command)


def compare(baseline: SuiteResult, candidate: SuiteResult) -> Dict:
    b = {t.name: t for t in baseline.tests}
    c = {t.name: t for t in candidate.tests}
    regressions = [name for name in c if not c[name].passed and b.get(name) and b[name].passed]
    fixes = [name for name in c if c[name].passed and b.get(name) and not b[name].passed]
    still_failing = [name for name in c if not c[name].passed and (name not in b or not b[name].passed)]
    new_failures = [name for name in c if not c[name].passed and name not in b]
    return {
        "baseline_pass_rate": baseline.pass_rate,
        "candidate_pass_rate": candidate.pass_rate,
        "baseline_passed": baseline.passed_count,
        "candidate_passed": candidate.passed_count,
        "baseline_total": baseline.total,
        "candidate_total": candidate.total,
        "fixes": fixes,
        "regressions": regressions,
        "still_failing": still_failing,
        "new_failures": new_failures,
        "baseline_duration_s": round(baseline.duration_s, 6),
        "candidate_duration_s": round(candidate.duration_s, 6),
    }


def verdict(comparison: Dict, implementation_ok: bool = True) -> Dict:
    if not implementation_ok:
        return {"decision": "REJECT", "reasons": ["candidate patch did not apply cleanly"]}
    if comparison["candidate_total"] == 0:
        return {"decision": "INCONCLUSIVE", "reasons": ["no test results produced"]}
    if comparison["regressions"]:
        return {"decision": "REJECT",
                "reasons": ["candidate introduced regressions: " + ", ".join(comparison["regressions"])]}
    if comparison["new_failures"]:
        return {"decision": "REJECT",
                "reasons": ["candidate added failures: " + ", ".join(comparison["new_failures"])]}
    if comparison["still_failing"]:
        return {"decision": "REJECT",
                "reasons": ["candidate still fails: " + ", ".join(comparison["still_failing"])]}
    if comparison["fixes"]:
        return {"decision": "ACCEPT",
                "reasons": ["candidate fixes %d failing test(s): %s"
                           % (len(comparison["fixes"]), ", ".join(comparison["fixes"]))]}
    if comparison["candidate_duration_s"] < comparison["baseline_duration_s"]:
        return {"decision": "ACCEPT",
                "reasons": ["no test changes; candidate is faster"]}
    return {"decision": "INCONCLUSIVE",
            "reasons": ["no failing test fixed and no measurable improvement"]}
