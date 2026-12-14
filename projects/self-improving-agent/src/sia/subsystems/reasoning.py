"""Subsystem C: Reasoning and planning.

The baseline applies one-pass heuristics: it ignores tax, ignores budget
constraints, and schedules in input order. The candidate decomposes the task,
checks constraints, and uses earliest-deadline-first scheduling. The evaluator
generates tasks and owns the expected answers.
"""
from __future__ import annotations

import random
import statistics
import time
from typing import Any, Dict, List, Tuple

from ..models import Metric, SuiteResult


BASELINE_CODE = '''
class Target:
    def solve(self, task):
        kind = task["type"]
        if kind == "arithmetic":
            a = task["a"]
            b = task["b"]
            discount = task.get("discount", 0.0)
            answer = round(a * b * (1.0 - discount), 2)
            return {"answer": answer, "steps": ["multiply", "apply discount"], "valid": True}
        if kind == "allocation":
            total = task["price_a"] * task["qty_a"] + task["price_b"] * task["qty_b"]
            discount = task.get("discount", 0.0)
            answer = round(total * (1.0 - discount), 2)
            return {"answer": answer, "steps": ["sum", "apply discount"], "valid": True}
        tasks = task["tasks"]
        completion = sum(t["duration"] for t in tasks)
        feasible = all(completion <= t["deadline"] for t in tasks)
        return {
            "answer": {"completion": completion, "feasible": feasible,
                       "order": [t["id"] for t in tasks]},
            "steps": ["sum durations"],
            "valid": True,
        }
'''


CANDIDATE_CODE = '''
class Target:
    def solve(self, task):
        kind = task["type"]
        if kind == "arithmetic":
            a = task["a"]
            b = task["b"]
            discount = task.get("discount", 0.0)
            tax = task.get("tax", 0.0)
            answer = round(a * b * (1.0 - discount) * (1.0 + tax), 2)
            return {"answer": answer,
                    "steps": ["multiply", "apply discount", "apply tax"],
                    "valid": True}
        if kind == "allocation":
            pre = task["price_a"] * task["qty_a"] + task["price_b"] * task["qty_b"]
            if pre > task["budget"]:
                return {"answer": "infeasible",
                        "steps": ["sum cost", "check budget"], "valid": True}
            discount = task.get("discount", 0.0)
            tax = task.get("tax", 0.0)
            answer = round(pre * (1.0 - discount) * (1.0 + tax), 2)
            return {"answer": answer,
                    "steps": ["sum cost", "check budget", "apply discount", "apply tax"],
                    "valid": True}
        tasks = task["tasks"]
        order = sorted(tasks, key=lambda t: (t["deadline"], t["id"]))
        clock = 0
        schedule = []
        feasible = True
        for t in order:
            start = clock
            clock += t["duration"]
            schedule.append({"id": t["id"], "start": start, "end": clock,
                             "deadline": t["deadline"]})
            if clock > t["deadline"]:
                feasible = False
        return {
            "answer": {"completion": clock, "feasible": feasible,
                       "order": [t["id"] for t in order],
                       "schedule": schedule},
            "steps": ["order by deadline", "simulate schedule", "check deadlines"],
            "valid": feasible,
        }
'''


INSPECTION = {
    "subsystem": "reasoning",
    "summary": "A deterministic reasoner solves arithmetic, allocation, and scheduling tasks with one-pass heuristics. It ignores tax, budget constraints, and deadline-aware ordering.",
    "capabilities": [
        "solve generated arithmetic/allocation/scheduling tasks",
        "return an answer and a short step list",
        "deterministic benchmark tasks",
    ],
    "limitations": [
        "ignores tax in arithmetic",
        "ignores budget constraints in allocation",
        "schedules in input order, not deadline order",
        "does not verify intermediate constraints",
        "may claim a valid plan for an infeasible order",
    ],
    "metrics": [
        "completion_rate",
        "plan_validity",
        "invalid_plans",
        "avg_steps",
        "avg_time_ms",
        "resource_mb",
    ],
    "resource_profile": {"memory_mb": 24, "cpu_cores": 0.5, "wall_seconds": 3.0},
}


def _make_task(rng, index):
    kind = rng.choice(["arithmetic", "allocation", "scheduling"])
    if kind == "arithmetic":
        a = rng.randint(2, 40)
        b = rng.randint(2, 40)
        discount = round(rng.choice([0.0, 0.1, 0.15, 0.2]), 2)
        tax = round(rng.choice([0.0, 0.05, 0.08, 0.1]), 2)
        expected = round(a * b * (1 - discount) * (1 + tax), 2)
        task = {"id": f"arith-{index}", "type": kind, "a": a, "b": b,
                "discount": discount, "tax": tax,
                "prompt": f"Compute {a} * {b} with a {discount:.0%} discount and {tax:.0%} tax."}
        return task, expected
    if kind == "allocation":
        price_a = rng.randint(1, 30)
        price_b = rng.randint(1, 30)
        qty_a = rng.randint(1, 8)
        qty_b = rng.randint(1, 8)
        pre = price_a * qty_a + price_b * qty_b
        budget = pre if rng.random() < 0.8 else pre + rng.randint(1, 50)
        discount = round(rng.choice([0.0, 0.1, 0.2]), 2)
        tax = round(rng.choice([0.0, 0.08, 0.1]), 2)
        if pre > budget:
            expected = "infeasible"
        else:
            expected = round(pre * (1 - discount) * (1 + tax), 2)
        task = {"id": f"alloc-{index}", "type": kind, "price_a": price_a,
                "qty_a": qty_a, "price_b": price_b, "qty_b": qty_b,
                "budget": budget, "discount": discount, "tax": tax,
                "prompt": f"Buy {qty_a} at {price_a} and {qty_b} at {price_b} with budget {budget}, discount {discount:.0%}, tax {tax:.0%}."}
        return task, expected
    # Scheduling: 3-5 tasks, shuffled input order; EDD is the candidate order.
    count = rng.randint(3, 5)
    tasks = []
    for i in range(count):
        duration = rng.randint(1, 8)
        deadline = rng.randint(5, 40)
        tasks.append({"id": f"t{i}", "duration": duration, "deadline": deadline})
    rng.shuffle(tasks)
    ordered = sorted(tasks, key=lambda t: (t["deadline"], t["id"]))
    clock = 0
    feasible = True
    for t in ordered:
        clock += t["duration"]
        if clock > t["deadline"]:
            feasible = False
    expected = {"completion": clock, "feasible": feasible,
                "order": [t["id"] for t in ordered]}
    task = {"id": f"sched-{index}", "type": kind, "tasks": tasks,
            "prompt": "Schedule these tasks before their deadlines; return the order and feasibility."}
    return task, expected


def _answer_matches(got, expected):
    if isinstance(expected, str):
        return got == expected
    if isinstance(expected, dict):
        if not isinstance(got, dict):
            return False
        if got.get("completion") != expected["completion"]:
            return False
        if got.get("feasible") != expected["feasible"]:
            return False
        if expected["feasible"]:
            if got.get("order") != expected["order"]:
                return False
            # The returned schedule must be internally consistent.
            schedule = got.get("schedule") or []
            if len(schedule) != len(expected["order"]):
                return False
            clock = 0
            for item in schedule:
                clock = item["end"]
                if clock > item["deadline"]:
                    return False
        return True
    return False


def run_suite(target, seeds=5, per_seed=20):
    completions = []
    validity = []
    invalid_claims = []
    steps = []
    times = []
    for seed in range(seeds):
        rng = random.Random(seed)
        for i in range(per_seed):
            task, expected = _make_task(rng, seed * 1000 + i)
            t = target()
            start = time.perf_counter()
            result = t.solve(task)
            times.append((time.perf_counter() - start) * 1000.0)
            correct = _answer_matches(result.get("answer"), expected)
            completions.append(1.0 if correct else 0.0)
            # For scheduling, a correct answer must also be internally valid.
            if task["type"] == "scheduling":
                ok_plan = correct
                if isinstance(result.get("answer"), dict):
                    ans = result["answer"]
                    if ans.get("feasible") != expected["feasible"]:
                        ok_plan = False
                    if expected["feasible"]:
                        order = ans.get("order") or []
                        if order != expected["order"]:
                            ok_plan = False
                        clock = 0
                        for item in ans.get("schedule") or []:
                            clock = item["end"]
                            if clock > item["deadline"]:
                                ok_plan = False
                else:
                    ok_plan = False
                validity.append(1.0 if ok_plan else 0.0)
                if result.get("valid") and not ok_plan:
                    invalid_claims.append(1.0)
                else:
                    invalid_claims.append(0.0)
            else:
                validity.append(1.0 if correct else 0.0)
                invalid_claims.append(0.0 if result.get("valid") else 1.0)
            steps.append(len(result.get("steps") or []))
    def metric(name, values, unit="", lower=False, protected=False, primary=False):
        metrics.append(Metric(name, round(statistics.mean(values), 4), unit,
                              lower_is_better=lower, protected=protected, primary=primary))
    metrics = []
    metric("completion_rate", completions, "ratio", primary=True)
    metric("plan_validity", validity, "ratio", protected=True)
    metric("invalid_plans", invalid_claims, "ratio", lower=True, protected=True)
    metric("avg_steps", steps, "count")
    metric("avg_time_ms", times, "ms")
    metric("resource_mb", [24], "MB")
    return SuiteResult("reasoning", metrics,
                      resource={"memory_mb": 24, "cpu_cores": 0.5},
                      samples=seeds * per_seed)
