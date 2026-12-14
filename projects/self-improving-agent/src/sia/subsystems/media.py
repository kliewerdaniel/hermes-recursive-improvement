"""Subsystem D: Media production.

The baseline rebuilds every job and ignores existing outputs. The candidate
validates content hashes/durations, skips valid outputs, and retries transient
render failures. The evaluator supplies the render simulator and verifies the
produced hashes.
"""
from __future__ import annotations

import hashlib
import statistics
from typing import Dict, List

from ..models import Metric, SuiteResult


BASELINE_CODE = '''
import hashlib

class Target:
    def build(self, jobs, existing, render):
        outputs = {}
        failures = []
        total = 0.0
        redundant = 0
        for job in jobs:
            if job["id"] in existing:
                redundant += 1
            res = render(job)
            total += float(res.get("duration", 0.0))
            if res.get("ok"):
                outputs[job["id"]] = res["output"]
            else:
                failures.append(job["id"])
        return {"outputs": outputs, "render_seconds": total,
                "redundant_renders": redundant, "failures": failures}
'''


CANDIDATE_CODE = '''
import hashlib

class Target:
    def build(self, jobs, existing, render):
        outputs = {}
        failures = []
        total = 0.0
        redundant = 0
        for job in jobs:
            jid = job["id"]
            expected_hash = hashlib.sha256(job["content"].encode("utf-8")).hexdigest()
            ex = existing.get(jid)
            if (ex is not None
                    and ex.get("hash") == expected_hash
                    and abs(float(ex.get("duration", -1)) - float(job["duration"])) < 1e-9):
                outputs[jid] = ex
                continue
            attempts = 0
            while True:
                attempts += 1
                res = render(job)
                total += float(res.get("duration", 0.0))
                if res.get("ok"):
                    outputs[jid] = res["output"]
                    break
                if attempts >= 3:
                    failures.append(jid)
                    break
        return {"outputs": outputs, "render_seconds": total,
                "redundant_renders": redundant, "failures": failures}
'''


INSPECTION = {
    "subsystem": "media",
    "summary": "A media build re-renders every job and ignores existing outputs. Transient render failures are not retried, and valid outputs are rebuilt redundantly.",
    "capabilities": [
        "render a job through a supplied render function",
        "return outputs, render time, redundant count, failures",
        "deterministic job/existing fixtures",
    ],
    "limitations": [
        "re-renders valid existing outputs",
        "does not validate hashes/durations",
        "does not retry transient render failures",
        "no resumable build state",
    ],
    "metrics": [
        "success_rate",
        "render_seconds",
        "redundant_renders",
        "verified_outputs",
        "resource_mb",
    ],
    "resource_profile": {"memory_mb": 64, "cpu_cores": 1.0, "wall_seconds": 8.0},
}


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _make_jobs_and_existing(seed=0):
    # 12 jobs: 4 valid, 3 stale, 2 corrupt, 3 missing; 2 flaky among the
    # non-valid jobs.
    jobs = []
    existing = {}
    for i in range(12):
        content = f"scene-{seed}-{i}-" + ("x" * (10 + i))
        duration = 4.0 + (i % 5) * 1.5
        job = {"id": f"job{i:02d}", "content": content, "duration": duration,
               "flaky": i in {2, 7}}
        jobs.append(job)
        if i < 4:
            existing[job["id"]] = {"hash": _digest(content), "duration": duration}
        elif i < 7:
            existing[job["id"]] = {"hash": _digest(content + "-old"),
                                   "duration": duration * 0.8}
        elif i < 9:
            existing[job["id"]] = {"hash": "corrupt", "duration": duration}
        # i >= 9: missing
    return jobs, existing


def _make_render(jobs, existing, seed=0):
    attempts = {job["id"]: 0 for job in jobs}
    renders = []

    def render(job):
        jid = job["id"]
        attempts[jid] += 1
        if job.get("flaky") and attempts[jid] == 1:
            renders.append({"id": jid, "duration": 0.0, "ok": False,
                            "error": "transient encoder failure"})
            return {"ok": False, "error": "transient encoder failure", "duration": 0.0}
        output = {"id": jid, "hash": _digest(job["content"]),
                  "duration": float(job["duration"]), "bytes": 1000 + jid.__hash__() % 1000}
        renders.append({"id": jid, "duration": float(job["duration"]), "ok": True})
        return {"ok": True, "output": output, "duration": float(job["duration"])}

    return render, renders


def run_suite(target, jobs=None, existing=None, seed=0):
    if jobs is None:
        jobs, existing = _make_jobs_and_existing(seed)
    elif existing is None:
        existing = {}
    render, renders = _make_render(jobs, existing, seed)
    t = target()
    result = t.build(jobs, existing, render)
    verified = 0
    for jid, out in (result.get("outputs") or {}).items():
        job = next((j for j in jobs if j["id"] == jid), None)
        if job is None:
            continue
        if (out.get("hash") == _digest(job["content"])
                and abs(float(out.get("duration", -1)) - float(job["duration"])) < 1e-9):
            verified += 1
    failures = list(result.get("failures") or [])
    valid_existing = {jid for jid, ex in existing.items()
                      if ex.get("hash") == _digest(next(j["content"] for j in jobs if j["id"] == jid))
                      and abs(float(ex.get("duration", -1)) - float(next(j["duration"] for j in jobs if j["id"] == jid))) < 1e-9}
    redundant = sum(1 for r in renders if r["id"] in valid_existing)
    render_seconds = sum(float(r["duration"]) for r in renders)
    metrics = []
    def metric(name, value, unit="", lower=False, protected=False, primary=False):
        metrics.append(Metric(name, round(float(value), 4), unit,
                              lower_is_better=lower, protected=protected, primary=primary))
    metric("success_rate", 1.0 if not failures and verified == len(jobs) else 0.0,
           "ratio", primary=True)
    metric("render_seconds", render_seconds, "s")
    metric("redundant_renders", redundant, "count")
    metric("verified_outputs", verified, "count")
    metric("resource_mb", 64, "MB")
    return SuiteResult("media", metrics,
                      resource={"memory_mb": 64, "cpu_cores": 1.0},
                      samples=len(jobs))
