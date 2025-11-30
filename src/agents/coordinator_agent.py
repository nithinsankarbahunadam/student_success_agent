"""
Coordinator Agent - Main entry point for routing user requests.

The CoordinatorAgent analyzes user input and routes missions to the appropriate
specialized agent (Planner, Task, or Wellness). All LLM calls go through ADK.
"""

from typing import Optional, Dict, Any, TYPE_CHECKING
import json
import time
from datetime import datetime

if TYPE_CHECKING:
    from ..agents.planner_agent import PlannerAgent
    from ..agents.task_agent import TaskAgent
    from ..agents.wellness_agent import WellnessAgent

from ..adk_client import get_adk_client
from ..memory.session_manager import SessionManager
from ..memory.memory_bank import MemoryBank
from ..observability.tracer import Tracer
from ..observability.metrics import Metrics
from ..observability.logger import get_logger

logger = get_logger(__name__)


class CoordinatorAgent:
    """
    Main coordinator agent that routes user requests to specialized agents.
    
    This agent:
    - Interprets user intent from natural language input using ADK
    - Routes requests to PlannerAgent, TaskAgent, or WellnessAgent
    - Maintains conversation flow and context
    - Manages session state
    - Integrates observability (tracing, metrics, logging)
    """
    
    def __init__(
        self,
        planner_agent: Optional["PlannerAgent"] = None,
        task_agent: Optional["TaskAgent"] = None,
        wellness_agent: Optional["WellnessAgent"] = None,
        session_manager: Optional[SessionManager] = None,
        memory_bank: Optional[MemoryBank] = None,
        tracer: Optional[Tracer] = None,
        metrics: Optional[Metrics] = None,
    ) -> None:
        """
        Initialize the CoordinatorAgent.
        
        Args:
            planner_agent: Instance of PlannerAgent
            task_agent: Instance of TaskAgent
            wellness_agent: Instance of WellnessAgent
            session_manager: SessionManager instance
            memory_bank: MemoryBank instance
            tracer: Tracer instance for observability
            metrics: Metrics instance for observability
        """
        self.planner_agent = planner_agent
        self.task_agent = task_agent
        self.wellness_agent = wellness_agent
        self.session_manager = session_manager
        self.memory_bank = memory_bank
        self.tracer = tracer
        self.metrics = metrics
        
        # Initialize ADK agent for routing
        adk_client = get_adk_client()
        self.llm_agent = adk_client.create_coordinator_llm_agent()
        
        logger.info("CoordinatorAgent initialized with ADK integration")
    
    async def run_mission(
        self,
        student_id: str,
        mission: str,
        payload: Dict[str, Any],
        term: Optional[str] = None,
        week_number: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Run a mission by routing to the appropriate agent.
        
        Args:
            student_id: Student identifier
            mission: Mission type (plan_week, get_tasks, adjust_plan, etc.)
            payload: Mission payload with input data
            term: Optional term identifier
            week_number: Optional week number
            
        Returns:
            Dictionary with mission results
        """
        # Get or create session
        if not term:
            term = payload.get("term", "default")
        if not week_number:
            week_number = payload.get("week_number", 1)
        
        # Get or create session
        if self.session_manager:
            session_id = self.session_manager.create_session(
                student_id=student_id,
                term=term,
                week_number=week_number,
            )
            # Add user request to session
            self.session_manager.add_message(
                session_id=session_id,
                role="user",
                content=json.dumps(payload),
                metadata={"mission": mission},
            )
        else:
            session_id = f"{student_id}_{term}_{week_number}"
        
        # Ensure student profile exists in memory
        if self.memory_bank:
            profile = self.memory_bank.get_student_profile(student_id)
            if not profile:
                # Create placeholder profile
                self.memory_bank.save_student_profile(student_id, {
                    "student_id": student_id,
                    "created_at": datetime.now().isoformat(),
                    "courses": [],
                    "preferences": {},
                })
        
        # Start trace
        trace_id = ""
        if self.tracer:
            trace_id = self.tracer.start_mission(
                mission_type=mission,
                session_id=session_id,
                user_input=json.dumps(payload),
            )
        
        # Record metrics
        if self.metrics:
            self.metrics.increment_counter("missions_total")
            self.metrics.increment_counter(f"missions_{mission}")
        
        mission_start_time = time.time()
        
        logger.info(
            "Mission started",
            student_id=student_id,
            mission=mission,
            session_id=session_id,
            trace_id=trace_id,
        )
        
        try:
            # Route to appropriate agent based on mission type
            if mission == "plan_week":
                result = await self._handle_plan_week(student_id, payload, session_id, trace_id)
            elif mission == "get_tasks":
                result = await self._handle_get_tasks(student_id, payload, session_id, trace_id)
            elif mission == "adjust_plan":
                result = await self._handle_adjust_plan(student_id, payload, session_id, trace_id)
            elif mission == "create_task":
                result = await self._handle_create_task(student_id, payload, session_id, trace_id)
            elif mission == "wellness_check":
                result = await self._handle_wellness_check(student_id, payload, session_id, trace_id)
            else:
                # Use ADK to interpret intent and route
                result = await self._route_with_llm(mission, payload, session_id, trace_id)
            
            # Complete trace
            mission_duration_ms = (time.time() - mission_start_time) * 1000
            if self.tracer and trace_id:
                self.tracer.complete_mission(trace_id, success=True)
            
            # Record success metrics
            if self.metrics:
                self.metrics.increment_counter("missions_success")
                self.metrics.record_timing(f"mission_latency_{mission}", mission_duration_ms)
                self.metrics.record_timing("mission_latency_all", mission_duration_ms)
            
            logger.info(
                "Mission completed successfully",
                student_id=student_id,
                mission=mission,
                duration_ms=round(mission_duration_ms, 2),
                trace_id=trace_id,
            )
            
            return result
        
        except Exception as e:
            mission_duration_ms = (time.time() - mission_start_time) * 1000
            
            logger.error(
                "Mission failed",
                student_id=student_id,
                mission=mission,
                error=str(e),
                duration_ms=round(mission_duration_ms, 2),
                trace_id=trace_id,
                exc_info=True,
            )
            
            # Complete trace with error
            if self.tracer and trace_id:
                self.tracer.complete_mission(trace_id, success=False, error=str(e))
            
            # Record error metrics
            if self.metrics:
                self.metrics.increment_counter("missions_errors")
                self.metrics.increment_counter(f"missions_errors_{mission}")
                self.metrics.record_timing(f"mission_latency_{mission}", mission_duration_ms)
            
            return {
                "success": False,
                "error": str(e),
                "mission": mission,
            }
    
    async def _handle_plan_week(
        self,
        student_id: str,
        payload: Dict[str, Any],
        session_id: str,
        trace_id: str,
    ) -> Dict[str, Any]:
        """
        Handle plan_week mission by delegating to PlannerAgent.
        
        Args:
            student_id: Student identifier
            payload: Mission payload containing goals and constraints
            session_id: Current session identifier
            trace_id: Trace identifier for observability
            
        Returns:
            Dictionary with plan, tasks, and wellness results
            
        Side Effects:
            - Creates tasks via TaskAgent
            - Performs wellness check via WellnessAgent
            - Saves weekly summary to memory bank
            - Updates session with response message
        """
        if not self.planner_agent:
            raise ValueError("PlannerAgent not configured")
        
        # Record agent call
        if self.tracer and trace_id:
            self.tracer.record_agent_call(trace_id, "PlannerAgent", input_data=payload)
        
        # Get student profile from memory
        student_profile = None
        if self.memory_bank:
            student_profile = self.memory_bank.get_student_profile(student_id)
        
        # Call planner agent
        from ..models import WeeklyGoals, Constraints
        
        goals = WeeklyGoals(**payload.get("goals", {}))
        constraints = Constraints(**payload.get("constraints", {}))
        
        plan = await self.planner_agent.plan_week(
            student_id=student_id,
            weekly_goals=goals,
            constraints=constraints,
            trace_id=trace_id,
        )
        
        # Create tasks from plan
        tasks = []
        if self.task_agent:
            if self.tracer and trace_id:
                self.tracer.record_agent_call(trace_id, "TaskAgent", input_data={"action": "persist_plan"})
            tasks = await self.task_agent.persist_plan_as_tasks(student_id, plan)
            if self.metrics:
                self.metrics.increment_counter("tasks_created_total", len(tasks))
        
        # Wellness check
        wellness_result = None
        if self.wellness_agent:
            if self.tracer and trace_id:
                self.tracer.record_agent_call(trace_id, "WellnessAgent", input_data={"action": "review_plan"})
            wellness_result = await self.wellness_agent.review_and_adjust_plan(
                student_id=student_id,
                plan=plan,
                constraints=constraints,
                trace_id=trace_id,
            )
        
        # Save week summary to memory
        if self.memory_bank:
            week_start = plan.week_start
            summary = {
                "plan": plan.dict() if hasattr(plan, "dict") else plan,
                "tasks_count": len(tasks),
                "wellness": wellness_result.dict() if wellness_result and hasattr(wellness_result, "dict") else None,
            }
            self.memory_bank.add_weekly_summary(student_id, week_start, summary)
        
        # Add response to session
        if self.session_manager:
            self.session_manager.add_message(
                session_id=session_id,
                role="assistant",
                content=f"Plan created with {len(tasks)} tasks",
                metadata={"mission": "plan_week", "tasks_count": len(tasks)},
            )
            self.session_manager.save_session(session_id)
        
        return {
            "success": True,
            "mission": "plan_week",
            "plan": plan.dict() if hasattr(plan, "dict") else plan,
            "tasks": [t.dict() if hasattr(t, "dict") else t for t in tasks],
            "wellness": wellness_result.dict() if wellness_result and hasattr(wellness_result, "dict") else wellness_result,
            "meta": {
                "trace_id": trace_id,
                "session_id": session_id,
            },
        }
    
    async def _handle_get_tasks(
        self,
        student_id: str,
        payload: Dict[str, Any],
        session_id: str,
        trace_id: str,
    ) -> Dict[str, Any]:
        """
        Handle get_tasks mission by delegating to TaskAgent.
        
        Args:
            student_id: Student identifier
            payload: Mission payload containing filters
            session_id: Current session identifier
            trace_id: Trace identifier for observability
            
        Returns:
            Dictionary with list of tasks matching filters
        """
        if not self.task_agent:
            raise ValueError("TaskAgent not configured")
        
        if self.tracer and trace_id:
            self.tracer.record_agent_call(trace_id, "TaskAgent", input_data=payload)
        
        filters = payload.get("filters", {})
        tasks = await self.task_agent.list_tasks(student_id, filters)
        
        # Record tool call
        if self.tracer and trace_id:
            self.tracer.record_tool_call(
                trace_id,
                "TaskTool",
                "list_tasks",
                parameters={"student_id": student_id, "filters": filters},
            )
        
        return {
            "success": True,
            "mission": "get_tasks",
            "tasks": [t.dict() if hasattr(t, "dict") else t for t in tasks],
            "meta": {
                "trace_id": trace_id,
                "session_id": session_id,
            },
        }
    
    async def _handle_adjust_plan(
        self,
        student_id: str,
        payload: Dict[str, Any],
        session_id: str,
        trace_id: str,
    ) -> Dict[str, Any]:
        """
        Handle adjust_plan mission by delegating to WellnessAgent.
        
        Args:
            student_id: Student identifier
            payload: Mission payload containing plan and constraints
            session_id: Current session identifier
            trace_id: Trace identifier for observability
            
        Returns:
            Dictionary with wellness review results and adjusted plan
        """
        if not self.wellness_agent:
            raise ValueError("WellnessAgent not configured")
        
        if self.tracer and trace_id:
            self.tracer.record_agent_call(trace_id, "WellnessAgent", input_data=payload)
        
        from ..models import WeeklyPlan, Constraints
        
        plan = WeeklyPlan(**payload.get("plan", {}))
        constraints = Constraints(**payload.get("constraints", {}))
        
        result = await self.wellness_agent.review_and_adjust_plan(
            student_id=student_id,
            plan=plan,
            constraints=constraints,
            trace_id=trace_id,
        )
        
        return {
            "success": True,
            "mission": "adjust_plan",
            "wellness_result": result.dict() if hasattr(result, "dict") else result,
        }
    
    async def _handle_create_task(
        self,
        student_id: str,
        payload: Dict[str, Any],
        session_id: str,
        trace_id: str,
    ) -> Dict[str, Any]:
        """
        Handle create_task mission by delegating to TaskAgent.
        
        Args:
            student_id: Student identifier
            payload: Mission payload containing task details
            session_id: Current session identifier
            trace_id: Trace identifier for observability
            
        Returns:
            Dictionary with created task details
        """
        if not self.task_agent:
            raise ValueError("TaskAgent not configured")
        
        if self.tracer and trace_id:
            self.tracer.record_agent_call(trace_id, "TaskAgent", input_data=payload)
        
        task = await self.task_agent.create_task(
            student_id=student_id,
            description=payload.get("description"),
            course=payload.get("course"),
            due_date=payload.get("due_date"),
            priority=payload.get("priority", "medium"),
        )
        
        return {
            "success": True,
            "mission": "create_task",
            "task": task.dict() if hasattr(task, "dict") else task,
        }
    
    async def _handle_wellness_check(
        self,
        student_id: str,
        payload: Dict[str, Any],
        session_id: str,
        trace_id: str,
    ) -> Dict[str, Any]:
        """
        Handle wellness_check mission by delegating to WellnessAgent.
        
        Args:
            student_id: Student identifier
            payload: Mission payload containing plan and constraints
            session_id: Current session identifier
            trace_id: Trace identifier for observability
            
        Returns:
            Dictionary with wellness analysis results
        """
        if not self.wellness_agent:
            raise ValueError("WellnessAgent not configured")
        
        if self.tracer and trace_id:
            self.tracer.record_agent_call(trace_id, "WellnessAgent", input_data=payload)
        
        from ..models import WeeklyPlan, Constraints
        
        plan = WeeklyPlan(**payload.get("plan", {}))
        constraints = Constraints(**payload.get("constraints", {}))
        
        result = await self.wellness_agent.review_and_adjust_plan(
            student_id=student_id,
            plan=plan,
            constraints=constraints,
            trace_id=trace_id,
        )
        
        return {
            "success": True,
            "mission": "wellness_check",
            "wellness_result": result.dict() if hasattr(result, "dict") else result,
        }
    
    async def _route_with_llm(
        self,
        mission: str,
        payload: Dict[str, Any],
        session_id: str,
        trace_id: str,
    ) -> Dict[str, Any]:
        """
        Use ADK LLM to interpret intent and route.
        
        This is a fallback when mission type is not explicitly recognized.
        """
        # Build prompt for routing
        prompt = f"""User request: {mission}
Payload: {json.dumps(payload, indent=2)}

Determine which agent should handle this request:
- PlannerAgent: for planning, scheduling, creating weekly plans
- TaskAgent: for task management, creating/updating tasks
- WellnessAgent: for workload analysis, wellness checks

Respond with JSON: {{"agent": "agent_name", "reasoning": "explanation"}}"""
        
        # Call ADK agent for intent routing
        # Note: ADK agent interprets user intent and routes to appropriate handler
        response = await self.llm_agent.generate_content_async(prompt)
        
        # Parse response
        try:
            routing = json.loads(response.text)
            agent_name = routing.get("agent", "").lower()
            
            # Route to appropriate handler
            if "planner" in agent_name:
                return await self._handle_plan_week(
                    payload.get("student_id", ""),
                    payload,
                    session_id,
                    trace_id,
                )
            elif "task" in agent_name:
                return await self._handle_get_tasks(
                    payload.get("student_id", ""),
                    payload,
                    session_id,
                    trace_id,
                )
            elif "wellness" in agent_name:
                return await self._handle_wellness_check(
                    payload.get("student_id", ""),
                    payload,
                    session_id,
                    trace_id,
                )
        except Exception as e:
            logger.warning(f"Failed to parse LLM routing response: {e}")
        
        return {
            "success": False,
            "error": "Could not route request",
            "mission": mission,
        }
