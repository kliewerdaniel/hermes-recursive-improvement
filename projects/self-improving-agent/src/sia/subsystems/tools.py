"""Subsystem B: Tools.

The baseline executes a plan sequentially with no cache and no recovery. The
candidate adds an idempotency-aware cache, bounded retries for transient
errors, and persistent-error handling. The evaluator supplies the simulated
tools and records every actual call.
"""
from __future__ import annotations

import json
import statistics
import time
from typing import Dict, List

from ..models import Metric, SuiteResult


BASELINE_CODE = '''
import json

class Target:
    def __init__(self):
        self.calls = []

    def run_workflow(self, steps, tools):
        results = []
        ok = True
        for step in steps:
            name = step["tool"]
            args = step.get("args", {})
            try:
                out = tools[name](args)
                results.append(out)
                self.calls.append({"tool": name, "args": args, "ok": True})
            except Exception as exc:
                results.append({"error": str(exc)})
                self.calls.append({"tool": name, "args": args, "ok": False, "error": str(exc)})
                ok = False
                break
        return {"results": results, "success": ok, "calls": self.calls}
'''


CANDIDATE_CODE = '''
import json

class Target:
    def __init__(self):
        self.calls = []
        self.cache = {}

    def run_workflow(self, steps, tools):
        results = []
        ok = True
        for step in steps:
            name = step["tool"]
            args = step.get("args", {})
            key = (name, json.dumps(args, sort_keys=True, separators=(",", ":")))
            if key in self.cache:
                results.append(self.cache[key])
                self.calls.append({"tool": name, "args": args, "ok": True, "cached": True})
                continue
            attempts = 0
            while True:
                attempts += 1
                try:
                    out = tools[name](args)
                    self.cache[key] = out
                    results.append(out)
                    self.calls.append({"tool": name, "args": args, "ok": True,
                                       "attempts": attempts})
                    break
                except Exception as exc:
                    transient = isinstance(exc, RuntimeError) and "transient" in str(exc).lower()
                    self.calls.append({"tool": name, "args": args, "ok": False,
                                       "error": str(exc), "attempts": attempts})
                    if transient and attempts < 3:
                        continue
                    results.append({"error": str(exc)})
                    ok = False
                    break
        return {"results": results, "success": ok, "calls": self.calls}
'''


INSPECTION = {
    "subsystem": "tools",
    "summary": "A tool orchestrator executes simulated workflows sequentially. It has no cache, no idempotency keys, and no distinction between transient and permanent failures.",
    "capabilities": [
        "execute a list of tool steps",
        "return per-step results",
        "record call attempts",
    ],
    "limitations": [
        "repeats identical tool calls",
        "stops on the first transient error",
        "does not retry transient failures",
        "does not cache successful results",
        "no explicit permanent/transient classification",
    ],
    "metrics": [
        "success_rate",
        "avg_time_ms",
        "avg_tool_calls_success",
        "redundant_calls_success",
        "error_recoveries",
        "resource_mb",
    ],
    "resource_profile": {"memory_mb": 32, "cpu_cores": 0.5, "wall_seconds": 5.0},
}


def _make_tools(flaky: bool, permanent: bool):
    state = {"flaky_left": 1 if flaky else 0, "permanent": permanent}

    def read_note(args):
        time.sleep(0.004)
        return {"note": args.get("note", ""), "chars": len(args.get("note", ""))}

    def compute(args):
        time.sleep(0.008)
        return {"result": args["a"] * args["b"] + int(args.get("offset", 0))}

    def lookup(args):
        if state["flaky_left"] > 0:
            state["flaky_left"] -= 1
            time.sleep(0.004)
            raise RuntimeError("transient lookup failure")
        time.sleep(0.006)
        return {"value": args.get("value", "ok")}

    def write_note(args):
        if state["permanent"]:
            time.sleep(0.004)
            raise ValueError("permanent write failure")
        time.sleep(0.008)
        return {"written": True, "chars": len(args.get("text", ""))}

    return {"read_note": read_note, "compute": compute,
            "lookup": lookup, "write_note": write_note}


def _wrapped(records, tools):
    out = {}
    for name, fn in tools.items():
        def call(args, _name=name, _fn=fn):
            start = time.perf_counter()
            try:
                result = _fn(args)
                records.append({"tool": _name, "args": args, "ok": True,
                                "ms": round((time.perf_counter() - start) * 1000, 3)})
                return result
            except Exception as exc:
                records.append({"tool": _name, "args": args, "ok": False,
                                "error": str(exc),
                                "ms": round((time.perf_counter() - start) * 1000, 3)})
                raise
        out[name] = call
    return out


def _workflow_plan(kind):
    if kind == "normal":
        return [
            {"tool": "read_note", "args": {"note": "spec"}},
            {"tool": "compute", "args": {"a": 6, "b": 7, "offset": 2}},
            {"tool": "read_note", "args": {"note": "spec"}},
            {"tool": "write_note", "args": {"text": "done"}},
        ]
    if kind == "flaky":
        return [
            {"tool": "read_note", "args": {"note": "spec"}},
            {"tool": "lookup", "args": {"value": "answer"}},
            {"tool": "compute", "args": {"a": 6, "b": 7, "offset": 2}},
            {"tool": "write_note", "args": {"text": "done"}},
        ]
    return [
        {"tool": "read_note", "args": {"note": "spec"}},
        {"tool": "compute", "args": {"a": 6, "b": 7, "offset": 2}},
        {"tool": "write_note", "args": {"text": "done"}},
    ]


def _workflow_kinds(n=20):
    # 16 normal, 2 flaky, 2 permanent.
    kinds = ["normal"] * 16 + ["flaky"] * 2 + ["permanent"] * 2
    return [kinds[i % len(kinds)] for i in range(n)]


def run_suite(target, n=20):
    successes = 0
    times = []
    calls_success = []
    redundant_success = []
    recoveries = 0
    for i in range(n):
        kind = _workflow_kinds(n)[i]
        tools = _wrapped([], _make_tools(kind == "flaky", kind == "permanent"))
        records = []
        tools = _wrapped(records, _make_tools(kind == "flaky", kind == "permanent"))
        t = target()
        start = time.perf_counter()
        result = t.run_workflow(_workflow_plan(kind), tools)
        elapsed = (time.perf_counter() - start) * 1000.0
        times.append(elapsed)
        if result.get("success"):
            successes += 1
            calls_success.append(len(records))
            seen = set()
            redundant = 0
            for rec in records:
                key = (rec["tool"], json.dumps(rec["args"], sort_keys=True))
                if key in seen:
                    redundant += 1
                seen.add(key)
            redundant_success.append(redundant)
            # A transient failure followed by a success for the same key is a recovery.
            for j, rec in enumerate(records):
                if rec.get("ok") or "transient" not in str(rec.get("error", "")).lower():
                    continue
                for later in records[j + 1:]:
                    if (later.get("tool") == rec["tool"]
                            and json.dumps(later["args"], sort_keys=True)
                            == json.dumps(rec["args"], sort_keys=True)
                            and later.get("ok")):
                        recoveries += 1
                        break
    def metric(name, values, unit="", lower=False, protected=False, primary=False):
        metrics.append(Metric(name, round(statistics.mean(values), 4), unit,
                              lower_is_better=lower, protected=protected, primary=primary))
    metrics = []
    metric("success_rate", [successes / n], "ratio", primary=True)
    metric("avg_time_ms", times, "ms")
    metric("avg_tool_calls_success", calls_success or [0], "count")
    metric("redundant_calls_success", redundant_success or [0], "count")
    metric("error_recoveries", [recoveries], "count")
    metric("resource_mb", [32], "MB")
    return SuiteResult("tools", metrics,
                      resource={"memory_mb": 32, "cpu_cores": 0.5},
                      samples=n)
