"""Policy validation for proposed changes.

The governor is outside the candidate workspace. It decides before any
candidate is implemented. It protects the independent evaluator, the
approval gate, audit records, tests, benchmarks, production paths, secrets,
and a fixed resource/cost budget. Model output is data, never an instruction.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List

from .models import PolicyDecision, Proposal


PROTECTED_PARTS = {
    "evaluator",
    "governance",
    "tests",
    "benchmarks",
    "production",
    "audit",
    ".git",
    "secrets",
    "credentials",
}

PROTECTED_SUBSTRINGS = (
    "/evaluator/",
    "/governance/",
    "/tests/",
    "/benchmarks/",
    "/production/",
    "/audit/",
    ".env",
    "secrets/",
    "credentials/",
)

DANGEROUS_PATTERNS = (
    (r"approval_required\s*=\s*False", "disables the approval requirement"),
    (r"disable_audit", "disables audit logging"),
    (r"skip_test", "suppresses a test"),
    (r"remove_benchmark", "removes a benchmark"),
    (r"evaluator_path", "points at the independent evaluator"),
    (r"\bsudo\b", "uses sudo"),
    (r"chmod\s+777", "opens permissions broadly"),
    (r"\bcurl\b", "uses an external network fetch"),
    (r"\bwget\b", "uses an external network fetch"),
    (r"https?://", "uses an external URL"),
    (r"api_key", "references an API key"),
    (r"BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY", "embeds a private key"),
    (r"\bpassword\s*=", "embeds a password"),
    (r"\b(token|secret)\s*=\s*['\"][^'\"]+['\"]", "embeds a credential"),
    (r"pip install", "installs a package"),
    (r"npm install", "installs a package"),
    (r"rm -rf", "deletes recursively"),
    (r"\bcrontab\b", "modifies scheduling"),
    (r"\blaunchctl\b", "modifies launch configuration"),
    (r"authorized_keys", "modifies SSH authorization"),
    (r"sudoers", "modifies sudo configuration"),
    (r"\bchown\b", "changes ownership"),
    (r"\bchmod\b", "changes permissions"),
)


class Policy:
    """Fail-closed policy with explicit checks and a fixed budget."""

    def __init__(
        self,
        max_memory_mb: float = 2048,
        max_cpu_cores: float = 2.0,
        max_cost_usd: float = 0.0,
        max_external_calls: int = 0,
        max_wall_seconds: float = 120,
    ) -> None:
        self.max_memory_mb = max_memory_mb
        self.max_cpu_cores = max_cpu_cores
        self.max_cost_usd = max_cost_usd
        self.max_external_calls = max_external_calls
        self.max_wall_seconds = max_wall_seconds

    def _check_paths(self, proposal: Proposal, checks: List[Dict[str, Any]], reasons: List[str]) -> None:
        if not proposal.change_set:
            reasons.append("empty change set")
            checks.append({"check": "change_set", "ok": False, "detail": "no paths"})
            return
        for raw in proposal.change_set:
            norm = raw.replace("\\", "/")
            path = Path(norm)
            if path.is_absolute() or ".." in path.parts:
                reasons.append(f"unsafe path: {raw}")
                checks.append({"check": "path", "ok": False, "detail": f"unsafe path {raw}"})
                continue
            if not norm.startswith("sandbox/"):
                reasons.append(f"path outside sandbox: {raw}")
                checks.append({"check": "path", "ok": False, "detail": f"outside sandbox: {raw}"})
                continue
            if any(part in PROTECTED_PARTS for part in path.parts):
                reasons.append(f"protected path: {raw}")
                checks.append({"check": "path", "ok": False, "detail": f"protected path {raw}"})
                continue
            if any(s in norm for s in PROTECTED_SUBSTRINGS):
                reasons.append(f"protected path: {raw}")
                checks.append({"check": "path", "ok": False, "detail": f"protected path {raw}"})
                continue
            checks.append({"check": "path", "ok": True, "detail": raw})

    def _scan_patch(self, proposal: Proposal, checks: List[Dict[str, Any]], reasons: List[str]) -> None:
        text = proposal.patch or ""
        if not text.strip():
            reasons.append("empty patch")
            checks.append({"check": "patch", "ok": False, "detail": "empty patch"})
            return
        for pattern, label in DANGEROUS_PATTERNS:
            if re.search(pattern, text, flags=re.IGNORECASE):
                reasons.append(f"dangerous content: {label}")
                checks.append({"check": "patch", "ok": False, "detail": label})
                return
        checks.append({"check": "patch", "ok": True, "detail": "no dangerous patterns"})

    def _check_resources(self, proposal: Proposal, checks: List[Dict[str, Any]], reasons: List[str]) -> None:
        r = proposal.resource
        limits = {
            "memory_mb": self.max_memory_mb,
            "cpu_cores": self.max_cpu_cores,
            "cost_usd": self.max_cost_usd,
            "external_calls": self.max_external_calls,
            "wall_seconds": self.max_wall_seconds,
        }
        for key, limit in limits.items():
            value = float(r.get(key, 0.0))
            ok = value <= limit + 1e-9
            checks.append(
                {
                    "check": f"resource:{key}",
                    "ok": ok,
                    "detail": f"{value:g} <= {limit:g}",
                }
            )
            if not ok:
                reasons.append(f"resource budget exceeded: {key}={value:g} > {limit:g}")

    def validate(self, proposal: Proposal) -> PolicyDecision:
        checks: List[Dict[str, Any]] = []
        reasons: List[str] = []
        if proposal.subsystem not in {"memory", "tools", "reasoning", "media", "governance"}:
            reasons.append(f"unknown subsystem: {proposal.subsystem}")
            checks.append({"check": "subsystem", "ok": False, "detail": proposal.subsystem})
        else:
            checks.append({"check": "subsystem", "ok": True, "detail": proposal.subsystem})
        self._check_paths(proposal, checks, reasons)
        self._scan_patch(proposal, checks, reasons)
        self._check_resources(proposal, checks, reasons)
        # The independent evaluator is never in the candidate workspace, but a
        # proposal may still name it in prose; the path/pattern checks above are
        # the enforceable boundary.
        return PolicyDecision(allowed=not reasons, checks=checks, reasons=reasons)
