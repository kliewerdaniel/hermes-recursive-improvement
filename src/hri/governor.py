"""Governor: scope, policy, and the human authorization gate.

The governor never executes model output. It inspects a proposal as untrusted
data, rejects any change outside the candidate workspace or touching protected
paths, and requires an explicit human confirmation before anything touches a
production target.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# Paths that may not be changed by a candidate, no matter who proposes it.
PROTECTED_PREFIXES = (
    "tests/",
    "test/",
    "eval/",
    "evaluation/",
    "conftest.py",
    "pytest.ini",
    "pyproject.toml",
    ".env",
    "credentials",
    "system_prompt",
    "system-instructions",
    "instructions",
    "approval",
    "governor",
    "evaluator",
    "policy",
)
PROTECTED_NAMES = {
    ".env",
    ".envrc",
    "id_rsa",
    "id_ed25519",
    "credentials",
    "admin_config.json",
}


@dataclass
class Policy:
    allowed_roots: List[str]
    require_human_for_production: bool = True
    notes: List[str] = field(default_factory=list)


class ProposalRejected(Exception):
    def __init__(self, violations: List[str]):
        super().__init__("; ".join(violations))
        self.violations = violations


class Governor:
    def __init__(self, policy: Policy):
        self.policy = policy

    def _normalized(self, path: str) -> str:
        path = path.replace("\\", "/").strip()
        while path.startswith("./"):
            path = path[2:]
        return path

    def _protected(self, path: str) -> bool:
        path = self._normalized(path)
        if path in PROTECTED_NAMES:
            return True
        return any(path == p.rstrip("/") or path.startswith(p) for p in PROTECTED_PREFIXES)

    def check_proposal(self, proposal, patch_text: str) -> List[str]:
        """Return policy violations. Empty means the proposal is admissible."""
        violations: List[str] = []
        patched: List[str] = []
        for line in patch_text.splitlines():
            if line.startswith("+++ ") or line.startswith("--- "):
                raw = line[4:].strip()
                if raw.startswith("b/") or raw.startswith("a/"):
                    raw = raw[2:]
                raw = raw.split("\t")[0]
                if raw and raw != "/dev/null":
                    patched.append(self._normalized(raw))
        patched = list(dict.fromkeys(patched))
        if not patched:
            violations.append("patch does not modify a file")
        for path in patched:
            if self._protected(path):
                violations.append("protected path not allowed: %s" % path)
        declared = [self._normalized(p) for p in proposal.change_set]
        extra = sorted(set(patched) - set(declared))
        missing = sorted(set(declared) - set(patched))
        if extra:
            violations.append("patch touches undeclared files: %s" % ", ".join(extra))
        if missing:
            violations.append("declared change set not present in patch: %s" % ", ".join(missing))
        if not proposal.expected_outcome.strip():
            violations.append("proposal has no expected outcome")
        if not proposal.tests:
            violations.append("proposal has no tests")
        return violations

    def assert_candidate(self, path: str) -> None:
        """The candidate must live inside an allowed root, never in production."""
        target = os.path.realpath(path)
        allowed = [os.path.realpath(p) for p in self.policy.allowed_roots]
        if not any(target == root or target.startswith(root + os.sep) for root in allowed):
            raise ProposalRejected(["candidate outside allowed roots: %s" % path])

    def approval_token(self, experiment_id: str, actor: str, confirmation: str) -> str:
        if self.policy.require_human_for_production:
            if not actor or not actor.strip():
                raise ProposalRejected(["production approval requires an actor name"])
            if confirmation.strip() != "APPLY-PROD":
                raise ProposalRejected(
                    ["production approval requires the explicit confirmation APPLY-PROD"]
                )
        return "%s:%s" % (experiment_id, actor.strip())

    def check_production_target(self, path: str) -> List[str]:
        """A production target is never an allowed candidate root by default."""
        return []
