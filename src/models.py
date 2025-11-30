"""
Pydantic models for structured data types used across the system.

These models ensure type safety and structured outputs from agents.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum


class TaskStatus(str, Enum):
    """Task status enumeration."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Priority(str, Enum):
    """Priority level enumeration."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Task(BaseModel):
    """Study task model."""
    task_id: str
    description: str
    course: Optional[str] = None
    due_date: Optional[str] = None
    priority: Priority = Priority.MEDIUM
    estimated_hours: Optional[float] = None
    status: TaskStatus = TaskStatus.PENDING
    session_id: Optional[str] = None
    created_at: str
    updated_at: str


class TimeBlock(BaseModel):
    """Time block for calendar scheduling."""
    block_id: str
    start_time: str  # ISO format
    end_time: str  # ISO format
    activity: str
    course: Optional[str] = None
    task_id: Optional[str] = None
    session_id: Optional[str] = None


class WeeklyPlan(BaseModel):
    """Weekly study plan model."""
    week_start: str  # YYYY-MM-DD
    week_end: str  # YYYY-MM-DD
    time_blocks: List[TimeBlock] = Field(default_factory=list)
    tasks: List[Task] = Field(default_factory=list)
    total_hours: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Constraints(BaseModel):
    """Student constraints and preferences."""
    available_hours_per_week: int
    preferred_study_times: Optional[List[str]] = None
    max_hours_per_day: Optional[int] = None
    rest_days: Optional[List[str]] = None  # e.g., ["Saturday", "Sunday"]
    preferences: Dict[str, Any] = Field(default_factory=dict)


class WeeklyGoals(BaseModel):
    """Weekly goals and objectives."""
    courses: List[Dict[str, Any]] = Field(default_factory=list)
    deadlines: List[Dict[str, Any]] = Field(default_factory=list)
    objectives: Optional[List[str]] = None
    focus_areas: Optional[List[str]] = None


class WellnessReviewResult(BaseModel):
    """Result of wellness analysis."""
    workload_score: float
    intensity_score: float
    is_overloaded: bool
    risk_level: str  # low, medium, high, critical
    recommendations: List[str] = Field(default_factory=list)
    suggested_breaks: List[Dict[str, Any]] = Field(default_factory=list)
    adjusted_plan: Optional[WeeklyPlan] = None
    explanation: str


class EvaluationResult(BaseModel):
    """Evaluation result for a scenario."""
    scenario_id: str
    scenario_name: str
    success: bool
    passed: bool
    checks: Dict[str, bool] = Field(default_factory=dict)
    evaluation_method: str
    score: Optional[float] = None
    feedback: Optional[str] = None
    error: Optional[str] = None

