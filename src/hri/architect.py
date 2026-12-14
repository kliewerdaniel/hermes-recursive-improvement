"""Architect: isolated candidate workspaces, patch application, rollback.

The original target is never modified. The candidate is a copy; the patch is
applied there; a separate restore snapshot proves the original can come back.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from typing import Dict, List

from .audit import AuditLog

IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".cache", "*.pyc", "build", "dist")


def copy_tree(source: str, destination: str) -> None:
    if os.path.exists(destination):
        shutil.rmtree(destination)
    shutil.copytree(source, destination, ignore=IGNORE)


def tree_manifest(root: str) -> Dict[str, str]:
    """SHA-256 of every regular file, relative to root."""
    manifest: Dict[str, str] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in ("__pycache__", ".pytest_cache", ".cache")]
        for name in filenames:
            if name.endswith(".pyc"):
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root)
            manifest[rel] = _sha256(full)
    return manifest


def _sha256(path: str) -> str:
    import hashlib

    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def apply_patch(candidate_dir: str, patch_path: str, audit: AuditLog) -> Dict:
    with open(patch_path, encoding="utf-8") as fh:
        patch_text = fh.read()
    proc = subprocess.run(
        ["patch", "-p1", "--batch", "--forward"],
        cwd=candidate_dir,
        input=patch_text,
        capture_output=True,
        text=True,
    )
    result = {
        "ok": proc.returncode == 0,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "patch_sha256": _sha256(patch_path),
    }
    audit.record({"event": "patch_applied", "ok": result["ok"], "patch": patch_path,
                  "stdout": proc.stdout[-2000:], "stderr": proc.stderr[-2000:]})
    return result
