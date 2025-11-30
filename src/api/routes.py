"""
FastAPI routes for Student Success CoPilot API.
"""

from typing import Optional, Dict, Any
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..models import WeeklyGoals, Constraints, WeeklyPlan
from ..system import create_system
from ..observability.logger import get_logger
from ..observability.metrics import Metrics

logger = get_logger(__name__)

# Create system instance (singleton pattern)
_system = None

def get_system() -> Any:
    """
    Get or create the system instance (singleton pattern).
    
    Returns:
        CoordinatorAgent instance (system singleton)
    """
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
    start_time = time.time()
    request_id = f"req_{int(time.time() * 1000)}"
    
    logger.info(
        "Plan week request received",
        student_id=request.student_id,
        term=request.term,
        week_number=request.week_number,
        request_id=request_id,
    )
    
    coordinator = get_system()
    metrics: Optional[Metrics] = coordinator.metrics if coordinator else None
    
    try:
        if metrics:
            metrics.increment_counter("api_requests_total")
            metrics.increment_counter("api_requests_plan_week")
        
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
        
        duration_ms = (time.time() - start_time) * 1000
        success = result.get("success", False)
        
        logger.info(
            "Plan week request completed",
            student_id=request.student_id,
            success=success,
            duration_ms=round(duration_ms, 2),
            request_id=request_id,
            trace_id=result.get("meta", {}).get("trace_id"),
        )
        
        if metrics:
            metrics.record_timing("api_latency_plan_week", duration_ms)
            if success:
                metrics.increment_counter("api_requests_success")
            else:
                metrics.increment_counter("api_requests_errors")
        
        return result
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        logger.error(
            "Error in plan_week endpoint",
            student_id=request.student_id,
            error=str(e),
            duration_ms=round(duration_ms, 2),
            request_id=request_id,
            exc_info=True,
        )
        
        if metrics:
            metrics.increment_counter("api_requests_errors")
            metrics.increment_counter("api_errors_plan_week")
        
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
    start_time = time.time()
    request_id = f"req_{int(time.time() * 1000)}"
    
    logger.info(
        "Get tasks request received",
        student_id=student_id,
        course=course,
        status=status,
        request_id=request_id,
    )
    
    coordinator = get_system()
    metrics: Optional[Metrics] = coordinator.metrics if coordinator else None
    
    try:
        if metrics:
            metrics.increment_counter("api_requests_total")
            metrics.increment_counter("api_requests_get_tasks")
        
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
        
        duration_ms = (time.time() - start_time) * 1000
        success = result.get("success", False)
        tasks_count = len(result.get("tasks", []))
        
        logger.info(
            "Get tasks request completed",
            student_id=student_id,
            success=success,
            tasks_count=tasks_count,
            duration_ms=round(duration_ms, 2),
            request_id=request_id,
            trace_id=result.get("meta", {}).get("trace_id"),
        )
        
        if metrics:
            metrics.record_timing("api_latency_get_tasks", duration_ms)
            if success:
                metrics.increment_counter("api_requests_success")
            else:
                metrics.increment_counter("api_requests_errors")
        
        return result
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        logger.error(
            "Error in get_tasks endpoint",
            student_id=student_id,
            error=str(e),
            duration_ms=round(duration_ms, 2),
            request_id=request_id,
            exc_info=True,
        )
        
        if metrics:
            metrics.increment_counter("api_requests_errors")
            metrics.increment_counter("api_errors_get_tasks")
        
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics")
async def get_metrics() -> Dict[str, Any]:
    """
    Get observability metrics from the system.
    
    Returns:
        Dictionary with metrics summary or error message if metrics not enabled
    """
    request_id = f"req_{int(time.time() * 1000)}"
    
    logger.debug("Get metrics request received", request_id=request_id)
    
    try:
        coordinator = get_system()
        if coordinator.metrics:
            summary = coordinator.metrics.get_metrics_summary()
            logger.debug("Metrics retrieved", request_id=request_id)
            return summary
        logger.warning("Metrics not enabled", request_id=request_id)
        return {"error": "Metrics not enabled"}
    except Exception as e:
        logger.error(
            "Error in get_metrics endpoint",
            error=str(e),
            request_id=request_id,
            exc_info=True,
        )
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sessions")
async def create_session(
    student_id: str,
    term: str = "default",
    week_number: int = 1,
):
    """Create a new session."""
    start_time = time.time()
    request_id = f"req_{int(time.time() * 1000)}"
    
    logger.info(
        "Create session request received",
        student_id=student_id,
        term=term,
        week_number=week_number,
        request_id=request_id,
    )
    
    coordinator = get_system()
    metrics: Optional[Metrics] = coordinator.metrics if coordinator else None
    
    try:
        if metrics:
            metrics.increment_counter("api_requests_total")
            metrics.increment_counter("api_requests_create_session")
        
        if coordinator.session_manager:
            session_id = coordinator.session_manager.create_session(
                student_id=student_id,
                term=term,
                week_number=week_number,
            )
            
            duration_ms = (time.time() - start_time) * 1000
            logger.info(
                "Session created",
                student_id=student_id,
                session_id=session_id,
                duration_ms=round(duration_ms, 2),
                request_id=request_id,
            )
            
            if metrics:
                metrics.increment_counter("api_requests_success")
                metrics.increment_counter("sessions_created")
            
            return {
                "session_id": session_id,
                "status": "created",
            }
        
        session_id = f"{student_id}_{term}_{week_number}"
        duration_ms = (time.time() - start_time) * 1000
        
        logger.info(
            "Session created (fallback)",
            student_id=student_id,
            session_id=session_id,
            duration_ms=round(duration_ms, 2),
            request_id=request_id,
        )
        
        return {
            "session_id": session_id,
            "status": "created",
        }
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        logger.error(
            "Error in create_session endpoint",
            student_id=student_id,
            error=str(e),
            duration_ms=round(duration_ms, 2),
            request_id=request_id,
            exc_info=True,
        )
        
        if metrics:
            metrics.increment_counter("api_requests_errors")
            metrics.increment_counter("api_errors_create_session")
        
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sessions/{session_id}/history")
async def get_session_history(session_id: str):
    """Get conversation history for a session."""
    start_time = time.time()
    request_id = f"req_{int(time.time() * 1000)}"
    
    logger.info(
        "Get session history request received",
        session_id=session_id,
        request_id=request_id,
    )
    
    coordinator = get_system()
    metrics: Optional[Metrics] = coordinator.metrics if coordinator else None
    
    try:
        if metrics:
            metrics.increment_counter("api_requests_total")
            metrics.increment_counter("api_requests_get_session_history")
        
        if coordinator.session_manager:
            messages = coordinator.session_manager.get_conversation_history(session_id)
            duration_ms = (time.time() - start_time) * 1000
            
            logger.info(
                "Session history retrieved",
                session_id=session_id,
                messages_count=len(messages),
                duration_ms=round(duration_ms, 2),
                request_id=request_id,
            )
            
            if metrics:
                metrics.increment_counter("api_requests_success")
            
            return {
                "session_id": session_id,
                "messages": messages,
            }
        
        duration_ms = (time.time() - start_time) * 1000
        logger.info(
            "Session history retrieved (empty)",
            session_id=session_id,
            duration_ms=round(duration_ms, 2),
            request_id=request_id,
        )
        
        return {
            "session_id": session_id,
            "messages": [],
        }
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        logger.error(
            "Error in get_session_history endpoint",
            session_id=session_id,
            error=str(e),
            duration_ms=round(duration_ms, 2),
            request_id=request_id,
            exc_info=True,
        )
        
        if metrics:
            metrics.increment_counter("api_requests_errors")
            metrics.increment_counter("api_errors_get_session_history")
        
        raise HTTPException(status_code=500, detail=str(e))
