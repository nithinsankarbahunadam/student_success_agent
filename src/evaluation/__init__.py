"""
Evaluation framework for the Student Success CoPilot.

This module provides:
    - Scenarios: Golden test scenarios
    - Evaluator: Evaluation engine (LM-as-judge or rule-based)
"""

from .scenarios import load_scenarios, Scenario
from .evaluator import Evaluator

__all__ = [
    "load_scenarios",
    "Scenario",
    "Evaluator",
]

