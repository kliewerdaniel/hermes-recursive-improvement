"""Researcher: load and validate improvement proposals.

A proposal is data, not instructions. It must declare its change set and carry
a patch; the governor separately inspects the patch itself so a declaration
cannot launder a protected-path edit.
"""
from __future__ import annotations

import json
import os
from typing import List

from .models import Proposal


def load_proposal(path: str) -> Proposal:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    proposal = Proposal.from_dict(data)
    proposal.patch_file = os.path.join(os.path.dirname(os.path.abspath(path)), proposal.patch_file)
    return proposal


def validate_shape(proposal: Proposal) -> List[str]:
    errors: List[str] = []
    for fieldname in ("id", "title", "diagnosis", "expected_outcome"):
        if not getattr(proposal, fieldname, "").strip():
            errors.append("proposal.%s is required" % fieldname)
    if not proposal.change_set:
        errors.append("proposal.change_set is required")
    if not proposal.patch_file or not os.path.isfile(proposal.patch_file):
        errors.append("proposal.patch_file does not exist: %s" % proposal.patch_file)
    if not proposal.tests:
        errors.append("proposal.tests is required")
    return errors


def read_patch(proposal: Proposal) -> str:
    with open(proposal.patch_file, encoding="utf-8") as fh:
        return fh.read()


def describe(proposal: Proposal) -> str:
    return "%s — %s" % (proposal.id, proposal.title)
