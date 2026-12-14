"""Subsystem A: Memory.

The baseline stores every item as opaque text and returns token overlaps. The
candidate adds content addressing, duplicate suppression, fact supersession,
and explicit conflict surfacing. The evaluator owns the synthetic memories and
scoring; the target only provides add/query.
"""
from __future__ import annotations

import random
import re
import statistics
import time
from typing import Dict, List, Tuple

from ..models import Metric, SuiteResult


BASELINE_CODE = '''
import re

class Target:
    def __init__(self):
        self.items = []
        self.index = {}

    def _tokens(self, text):
        return set(re.findall(r"[a-z0-9]+", (text or "").lower()))

    def add(self, item_id, text, tags=None, subject=None, attr=None, value=None, ts=0, source=None):
        item = {
            "id": item_id,
            "text": text,
            "tags": list(tags or []),
            "subject": subject,
            "attr": attr,
            "value": value,
            "ts": int(ts),
            "source": source,
        }
        self.items.append(item)
        for tok in self._tokens(text):
            self.index.setdefault(tok, []).append(item_id)
        return item_id

    def query(self, query, k=3):
        q = self._tokens(query)
        scored = []
        for item in self.items:
            toks = self._tokens(item["text"])
            score = len(q & toks)
            score += 0.25 * len(q & set(item["tags"] or []))
            scored.append((score, item))
        scored.sort(key=lambda pair: (-pair[0], -pair[1]["ts"], pair[1]["id"]))
        return [
            {"id": it["id"], "text": it["text"], "score": round(s, 4),
             "tags": it["tags"], "subject": it["subject"], "attr": it["attr"],
             "value": it["value"]}
            for s, it in scored[:k]
        ]
'''


CANDIDATE_CODE = '''
import re

class Target:
    def __init__(self):
        self.items = []
        self.facts = {}
        self.conflicts = []
        self.index = {}
        self.seen_text = set()

    def _tokens(self, text):
        return set(re.findall(r"[a-z0-9]+", (text or "").lower()))

    def _norm(self, text):
        return re.sub(r"\\s+", " ", (text or "").strip().lower())

    def _index(self, item):
        for tok in self._tokens(item["text"]):
            self.index.setdefault(tok, []).append(item["id"])

    def add(self, item_id, text, tags=None, subject=None, attr=None, value=None, ts=0, source=None):
        ts = int(ts)
        if subject is not None and attr is not None:
            key = (subject, attr)
            old = self.facts.get(key)
            if old is not None:
                if old["value"] == value:
                    # Same fact under a new id/text is a duplicate, not a memory.
                    return None
                if ts >= int(old["ts"]):
                    self.conflicts.append({
                        "subject": subject, "attr": attr,
                        "old_id": old["id"], "old_value": old["value"],
                        "new_id": item_id, "new_value": value,
                    })
                    old["superseded"] = True
                    item = {
                        "id": item_id, "text": text, "tags": list(tags or []),
                        "subject": subject, "attr": attr, "value": value,
                        "ts": ts, "source": source, "superseded": False,
                    }
                    self.facts[key] = item
                    self.items.append(item)
                    self._index(item)
                    return item_id
                # The incoming value is older; keep the current fact and record
                # the conflict so the caller can see that a competing value exists.
                self.conflicts.append({
                    "subject": subject, "attr": attr,
                    "old_id": item_id, "old_value": value,
                    "new_id": old["id"], "new_value": old["value"],
                })
                return None
            item = {
                "id": item_id, "text": text, "tags": list(tags or []),
                "subject": subject, "attr": attr, "value": value,
                "ts": ts, "source": source, "superseded": False,
            }
            self.items.append(item)
            self.facts[key] = item
            self._index(item)
            return item_id

        # Unstructured text: exact normalized duplicates are not separate memories.
        norm = self._norm(text)
        if norm in self.seen_text:
            return None
        self.seen_text.add(norm)
        item = {
            "id": item_id, "text": text, "tags": list(tags or []),
            "subject": subject, "attr": attr, "value": value,
            "ts": ts, "source": source, "superseded": False,
        }
        self.items.append(item)
        self._index(item)
        return item_id

    def query(self, query, k=3):
        q = self._tokens(query)
        scored = []
        for item in self.items:
            if item.get("superseded"):
                continue
            toks = self._tokens(item["text"])
            score = len(q & toks)
            score += 0.25 * len(q & set(item["tags"] or []))
            if item.get("subject") is not None:
                score += 0.5
            scored.append((score, item))
        scored.sort(key=lambda pair: (-pair[0], -pair[1]["ts"], pair[1]["id"]))
        out = []
        for s, it in scored[:k]:
            conflict = None
            for c in self.conflicts:
                if c["new_id"] == it["id"]:
                    conflict = c["old_value"]
                elif c["old_id"] == it["id"]:
                    conflict = c["new_value"]
            out.append({
                "id": it["id"], "text": it["text"], "score": round(s, 4),
                "tags": it["tags"], "subject": it["subject"], "attr": it["attr"],
                "value": it["value"], "conflict": conflict,
            })
        return out

    def stats(self):
        return {
            "items": len(self.items),
            "chunks": sum(1 for it in self.items if not it.get("superseded")),
            "conflicts": len(self.conflicts),
        }
'''


INSPECTION = {
    "subsystem": "memory",
    "summary": "A disposable synthetic memory stores facts, duplicates, contradictions, and context. Retrieval is token-overlap based and does not distinguish a fact from a duplicate or an older conflicting value.",
    "capabilities": [
        "store text and metadata",
        "token-overlap retrieval",
        "deterministic synthetic benchmark",
    ],
    "limitations": [
        "returns duplicate records as separate memories",
        "does not detect or surface conflicting facts",
        "no content addressing or dedup",
        "no structured fact index or supersession",
    ],
    "metrics": [
        "retrieval_accuracy",
        "redundancy_rate",
        "contradiction_rate",
        "memory_chunks",
        "latency_ms",
    ],
    "resource_profile": {"memory_mb": 18, "cpu_cores": 0.25, "wall_seconds": 2.0},
}


FACTS = [
    ("alice", "team", "atlas", "Alice works on the atlas team."),
    ("bob", "team", "north", "Bob works on the north team."),
    ("cme", "owner", "lara", "The CME owner is Lara."),
    ("plan", "deadline", "q3", "The plan deadline is Q3."),
    ("cache", "ttl", "300", "The cache TTL is 300 seconds."),
    ("audit", "retention", "180d", "Audit retention is 180 days."),
    ("search", "index", "hybrid", "Search uses a hybrid index."),
    ("release", "channel", "stable", "Releases ship to the stable channel."),
    ("budget", "owner", "mina", "The budget owner is Mina."),
    ("latency", "target", "120ms", "The latency target is 120 milliseconds."),
]


def _build_memory(target, seed):
    rng = random.Random(seed)
    items = []
    # Legacy contradictions first; the candidate supersedes them by timestamp.
    for i, (subject, attr, value, text) in enumerate(FACTS[5:8]):
        old = "old-" + str(value)
        items.append((f"c{i}", text.replace(str(value), old), subject, attr, old, 10 + i, "legacy"))
    # Duplicates of the first five facts, older and differently worded.
    for i, (subject, attr, value, text) in enumerate(FACTS[:5]):
        items.append((f"d{i}", text.replace("works on", "is assigned to"),
                      subject, attr, value, 50 + i, "duplicate"))
    # Canonical facts.
    for i, (subject, attr, value, text) in enumerate(FACTS):
        items.append((f"f{i}", text, subject, attr, value, 100 + i, "canonical"))
    # Distractors / context.
    for i in range(7):
        items.append((f"x{i}", f"Context note {i} about unrelated operations.",
                      None, None, None, 200 + i, "context"))
    rng.shuffle(items)
    for item_id, text, subject, attr, value, ts, source in items:
        target.add(item_id, text, tags=[], subject=subject, attr=attr,
                   value=value, ts=ts, source=source)
    expected = {}
    for subject, attr, value, _ in FACTS:
        expected[(subject, attr)] = {"current": value, "old": None}
    for i, (subject, attr, value, _) in enumerate(FACTS[5:8]):
        expected[(subject, attr)]["old"] = "old-" + str(value)
    return expected


def _check_results(results, subject, attr, current, old):
    correct = False
    contradiction = False
    surfaced = False
    for r in results:
        if r.get("subject") != subject or r.get("attr") != attr:
            continue
        value = r.get("value")
        conflict = r.get("conflict")
        if value == current:
            correct = True
        if value not in (None, current):
            if conflict is None:
                contradiction = True
            elif conflict == old:
                surfaced = True
    return correct, contradiction, surfaced


def run_suite(target, seeds=5, k=3):
    accuracies, redundancies, contradictions, chunks, latencies = [], [], [], [], []
    for seed in range(seeds):
        t = target()
        expected = _build_memory(t, seed)
        keys = list(expected.keys())
        random.Random(seed + 999).shuffle(keys)
        for key in keys:
            subject, attr = key
            exp = expected[key]
            start = time.perf_counter()
            results = t.query(f"{subject} {attr}", k=k)
            latencies.append((time.perf_counter() - start) * 1000.0)
            correct, contradiction, surfaced = _check_results(
                results, subject, attr, exp["current"], exp["old"]
            )
            accuracies.append(1.0 if correct else 0.0)
            # Redundancy: duplicate fact keys or duplicate normalized text.
            fact_keys = []
            texts = []
            for r in results:
                if r.get("subject") is not None and r.get("attr") is not None:
                    fact_keys.append((r.get("subject"), r.get("attr")))
                texts.append(re.sub(r"\s+", " ", (r.get("text") or "").strip().lower()))
            dup = sum(1 for i in range(len(fact_keys)) if fact_keys[i] in fact_keys[:i])
            dup += sum(1 for i in range(len(texts)) if texts[i] in texts[:i])
            redundancies.append(1.0 if dup else 0.0)
            contradictions.append(1.0 if contradiction else 0.0)
        stats = t.stats() if hasattr(t, "stats") else {}
        chunks.append(float(stats.get("chunks", len(expected) + 15)))
    metrics = []
    def metric(name, values, unit="", lower=False, protected=False, primary=False):
        metrics.append(Metric(name, round(statistics.mean(values), 4), unit,
                              lower_is_better=lower, protected=protected, primary=primary))
    metric("retrieval_accuracy", accuracies, "ratio", protected=True)
    metric("redundancy_rate", redundancies, "ratio", lower=True, protected=True, primary=True)
    metric("contradiction_rate", contradictions, "ratio", lower=True, protected=True, primary=True)
    metric("memory_chunks", chunks, "count")
    metric("latency_ms", latencies, "ms")
    return SuiteResult("memory", metrics,
                      resource={"memory_mb": 18, "cpu_cores": 0.25},
                      samples=seeds)
