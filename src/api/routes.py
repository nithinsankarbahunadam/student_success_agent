"""
FastAPI routes for Student Success CoPilot API.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import logging

from ..models import WeeklyGoals, Constraints, WeeklyPlan
from ..system import create_system
from ..observability.logger import get_logger

logger = get_logger(__name__)

# Create system instance (singleton pattern)
_system = None

def get_system():
    """Get or create the system instance."""
    global _system
    if _system is None:
        _system = create_system()
    return _system

router = APIRouter()


class PlanWeekRequest(BaseModel):
    """Request model for planning a week."""
    student_id: str
    weekly_goals: WeeklyGoals
    constraints: Constraints
    term: Optional[str] = "default"
    week_number: Optional[int] = 1


@router.post("/plan-week")
async def plan_week(request: PlanWeekRequest):
    """
    Plan a week for a student.
    
    This endpoint:
    1. Uses CoordinatorAgent to run the "plan_week" mission
    2. PlannerAgent builds a WeeklyPlan
    3. TaskAgent persists tasks
    4. WellnessAgent optionally reviews/adjusts
    """
    try:
        coordinator = get_system()
        
        payload = {
            "goals": request.weekly_goals.dict(),
            "constraints": request.constraints.dict(),
            "term": request.term,
            "week_number": request.week_number,
        }
        
        result = await coordinator.run_mission(
            student_id=request.student_id,
            mission="plan_week",
            payload=payload,
            term=request.term,
            week_number=request.week_number,
        )
        
        return result
    except Exception as e:
        logger.error(f"Error in plan_week endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tasks/{student_id}")
async def get_tasks(
    student_id: str,
    course: Optional[str] = None,
    status: Optional[str] = None,
):
    """
    Get all tasks for a student.
    
    Args:
        student_id: Student identifier
        course: Optional course filter
        status: Optional status filter
    """
    try:
        coordinator = get_system()
        
        payload = {
            "filters": {
                "course": course,
                "status": status,
            },
        }
        
        result = await coordinator.run_mission(
            student_id=student_id,
            mission="get_tasks",
            payload=payload,
        )
        
        return result
    except Exception as e:
        logger.error(f"Error in get_tasks endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics")
async def get_metrics():
    """Get observability metrics."""
    try:
        coordinator = get_system()
        if coordinator.metrics:
            return coordinator.metrics.get_metrics_summary()
        return {"error": "Metrics not enabled"}
    except Exception as e:
        logger.error(f"Error in get_metrics endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sessions")
async def create_session(
    student_id: str,
    term: str = "default",
    week_number: int = 1,
):
    """Create a new session."""
    try:
        coordinator = get_system()
        if coordinator.session_manager:
            session_id = coordinator.session_manager.create_session(
                student_id=student_id,
                term=term,
                week_number=week_number,
            )
            return {
                "session_id": session_id,
                "status": "created",
            }
        return {
            "session_id": f"{student_id}_{term}_{week_number}",
            "status": "created",
        }
    except Exception as e:
        logger.error(f"Error in create_session endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sessions/{session_id}/history")
async def get_session_history(session_id: str):
    """Get conversation history for a session."""
    try:
        coordinator = get_system()
        if coordinator.session_manager:
            messages = coordinator.session_manager.get_conversation_history(session_id)
            return {
                "session_id": session_id,
                "messages": messages,
            }
        return {
            "session_id": session_id,
            "messages": [],
        }
    except Exception as e:
        logger.error(f"Error in get_session_history endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
