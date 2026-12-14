"""Bounded recursive self-improvement framework.

The system separates observation, proposal, isolated implementation, independent
evaluation, and governance. Model output is never trusted as an instruction:
proposals are data, patches are checked against policy, and evaluation is
executed by code the proposing agent cannot reconfigure.
"""

__version__ = "0.1.0"

from .models import Proposal, SuiteResult, TestResult

__all__ = ["Proposal", "SuiteResult", "TestResult", "__version__"]
