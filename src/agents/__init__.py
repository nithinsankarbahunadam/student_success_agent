"""
Agent implementations for the Student Success CoPilot system.

Agents:
    - CoordinatorAgent: Routes user requests to appropriate sub-agents
    - PlannerAgent: Generates weekly study plans
    - TaskAgent: Manages study tasks
    - WellnessAgent: Monitors workload and suggests adjustments
"""

from .coordinator_agent import CoordinatorAgent
from .planner_agent import PlannerAgent
from .task_agent import TaskAgent
from .wellness_agent import WellnessAgent

__all__ = [
    "CoordinatorAgent",
    "PlannerAgent",
    "TaskAgent",
    "WellnessAgent",
]

