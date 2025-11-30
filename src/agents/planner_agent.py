"""
Planner Agent - Generates weekly study plans from goals and deadlines.

The PlannerAgent takes student courses, deadlines, and constraints, then
generates a structured weekly study plan with time blocking. All LLM calls go through ADK.
"""

from typing import Optional, Dict, Any, List, TYPE_CHECKING
import json
from datetime import datetime, timedelta

if TYPE_CHECKING:
    from ..tools.calendar_tool import CalendarTool

from ..adk_client import get_adk_client
from ..memory.memory_bank import MemoryBank
from ..memory.session_manager import SessionManager
from ..models import WeeklyPlan, WeeklyGoals, Constraints, Task, TimeBlock, Priority, TaskStatus
from ..observability.logger import get_logger
from ..observability.tracer import Tracer
from ..observability.metrics import Metrics
import time

logger = get_logger(__name__)


class PlannerAgent:
    """
    Planner agent that generates weekly study plans using ADK.
    
    This agent:
    - Takes courses, deadlines, and constraints as input
    - Uses ADK LLM to generate a weekly schedule with time blocks
    - Considers student preferences and availability
    - Returns structured WeeklyPlan objects
    """
    
    def __init__(
        self,
        memory_bank: Optional[MemoryBank] = None,
        session_manager: Optional[SessionManager] = None,
        calendar_tool: Optional["CalendarTool"] = None,
        tracer: Optional[Tracer] = None,
        metrics: Optional[Metrics] = None,
    ) -> None:
        """
        Initialize the PlannerAgent.
        
        Args:
            memory_bank: MemoryBank instance for student profiles
            session_manager: SessionManager instance
            calendar_tool: Calendar tool for managing time blocks
            tracer: Optional Tracer for observability
            metrics: Optional Metrics for observability
        """
        self.memory_bank = memory_bank
        self.session_manager = session_manager
        self.calendar_tool = calendar_tool
        self.tracer = tracer
        self.metrics = metrics
        
        # Initialize ADK agent
        adk_client = get_adk_client()
        self.llm_agent = adk_client.create_planner_llm_agent(calendar_tool)
        
        logger.info("PlannerAgent initialized with ADK integration")
    
    async def plan_week(
        self,
        student_id: str,
        weekly_goals: WeeklyGoals,
        constraints: Constraints,
        trace_id: Optional[str] = None,
    ) -> WeeklyPlan:
        """
        Generate a weekly study plan using ADK.
        
        Args:
            student_id: Student identifier
            weekly_goals: Weekly goals with courses and deadlines
            constraints: Student constraints and preferences
            trace_id: Optional trace identifier for observability
            
        Returns:
            WeeklyPlan object with time blocks and tasks
        """
        start_time = time.time()
        logger.info(
            "Planning week started",
            student_id=student_id,
            courses_count=len(weekly_goals.courses),
            deadlines_count=len(weekly_goals.deadlines),
            trace_id=trace_id,
        )
        
        # Record agent call in trace
        if self.tracer and trace_id:
            self.tracer.record_agent_call(
                trace_id,
                "PlannerAgent",
                input_data={
                    "student_id": student_id,
                    "courses_count": len(weekly_goals.courses),
                    "deadlines_count": len(weekly_goals.deadlines),
                },
            )
        
        # Get student profile from memory
        student_profile = None
        if self.memory_bank:
            student_profile = self.memory_bank.get_student_profile(student_id)
            logger.debug(
                "Student profile loaded",
                student_id=student_id,
                has_profile=student_profile is not None,
                trace_id=trace_id,
            )
        
        # Get historical summaries for context
        historical_summaries = []
        if self.memory_bank:
            historical_summaries = self.memory_bank.get_weekly_summaries(student_id, limit=3)
            logger.debug(
                "Historical summaries loaded",
                student_id=student_id,
                summaries_count=len(historical_summaries),
                trace_id=trace_id,
            )
        
        # Build prompt for ADK agent
        prompt = self._build_planning_prompt(
            student_id=student_id,
            student_profile=student_profile,
            weekly_goals=weekly_goals,
            constraints=constraints,
            historical_summaries=historical_summaries,
        )
        
        # Call ADK agent to generate weekly plan
        # ADK agent uses the planning prompt to create structured plan with tasks and time blocks
        llm_start = time.time()
        try:
            response = await self.llm_agent.generate_content_async(prompt)
            llm_duration_ms = (time.time() - llm_start) * 1000
            plan_data = self._parse_llm_response(response.text)
            
            logger.info(
                "LLM plan generation completed",
                student_id=student_id,
                duration_ms=round(llm_duration_ms, 2),
                trace_id=trace_id,
            )
            
            if self.metrics:
                self.metrics.record_agent_latency("PlannerAgent", llm_duration_ms)
        except Exception as e:
            llm_duration_ms = (time.time() - llm_start) * 1000
            logger.error(
                "Error calling ADK agent",
                student_id=student_id,
                error=str(e),
                duration_ms=round(llm_duration_ms, 2),
                trace_id=trace_id,
                exc_info=True,
            )
            # Fallback to basic plan
            plan_data = self._create_fallback_plan(weekly_goals, constraints)
            
            if self.metrics:
                self.metrics.increment_counter("planner_agent_errors")
        
        # Convert to WeeklyPlan model
        week_start = datetime.now().strftime("%Y-%m-%d")
        week_end = (datetime.now() + timedelta(days=6)).strftime("%Y-%m-%d")
        
        # Create tasks first
        tasks = []
        for task_data in plan_data.get("tasks", []):
            # Ensure required fields
            if "task_id" not in task_data:
                task_data["task_id"] = f"task_{int(datetime.now().timestamp() * 1000)}_{len(tasks)}"
            if "created_at" not in task_data:
                task_data["created_at"] = datetime.now().isoformat()
            if "updated_at" not in task_data:
                task_data["updated_at"] = datetime.now().isoformat()
            if "status" not in task_data:
                task_data["status"] = TaskStatus.PENDING.value
            if "priority" not in task_data:
                task_data["priority"] = Priority.MEDIUM.value
            
            tasks.append(Task(**task_data))
        
        # Generate time blocks using CalendarTool if available
        time_blocks = []
        if self.calendar_tool and tasks:
            # Use calendar tool to generate schedule
            block_data_list = self.calendar_tool.generate_simple_schedule(
                tasks=tasks,
                constraints=constraints,
                week_start=week_start,
            )
            for block_data in block_data_list:
                time_blocks.append(TimeBlock(**block_data))
        else:
            # Use time blocks from LLM response
            for block_data in plan_data.get("time_blocks", []):
                time_blocks.append(TimeBlock(**block_data))
        
        # Calculate total hours from tasks
        total_hours = sum([t.estimated_hours or 0.0 for t in tasks])
        
        plan = WeeklyPlan(
            week_start=week_start,
            week_end=week_end,
            time_blocks=time_blocks,
            tasks=tasks,
            total_hours=total_hours,
            metadata={
                "student_id": student_id,
                "courses_count": len(weekly_goals.courses),
                "deadlines_count": len(weekly_goals.deadlines),
            },
        )
        
        total_duration_ms = (time.time() - start_time) * 1000
        
        logger.info(
            "Plan created successfully",
            student_id=student_id,
            tasks_count=len(tasks),
            time_blocks_count=len(time_blocks),
            total_hours=total_hours,
            duration_ms=round(total_duration_ms, 2),
            trace_id=trace_id,
        )
        
        # Record metrics
        if self.metrics:
            self.metrics.record_agent_latency("PlannerAgent.plan_week", total_duration_ms)
            self.metrics.increment_counter("plans_created")
        
        # Record agent call output in trace
        if self.tracer and trace_id:
            self.tracer.record_agent_call(
                trace_id,
                "PlannerAgent",
                output_data={
                    "tasks_count": len(tasks),
                    "time_blocks_count": len(time_blocks),
                    "total_hours": total_hours,
                },
            )
        
        return plan
    
    def _build_planning_prompt(
        self,
        student_id: str,
        student_profile: Optional[Dict[str, Any]],
        weekly_goals: WeeklyGoals,
        constraints: Constraints,
        historical_summaries: List[Dict[str, Any]],
    ) -> str:
        """
        Build the planning prompt for ADK agent.
        
        Constructs a comprehensive prompt including:
        - Student profile and historical context
        - Weekly goals (courses and deadlines)
        - Constraints (available hours, rest days, etc.)
        - Requirements for plan structure
        
        Args:
            student_id: Student identifier
            student_profile: Optional student profile from memory
            weekly_goals: Weekly goals with courses and deadlines
            constraints: Student constraints and preferences
            historical_summaries: Recent weekly summaries for context
            
        Returns:
            Formatted prompt string for ADK agent
        """
        prompt_parts = [
            "Generate a weekly study plan based on the following information:",
            "",
            f"Student ID: {student_id}",
            "",
            "COURSES:",
            json.dumps(weekly_goals.courses, indent=2),
            "",
            "DEADLINES:",
            json.dumps(weekly_goals.deadlines, indent=2),
            "",
            "CONSTRAINTS:",
            f"- Available hours per week: {constraints.available_hours_per_week}",
            f"- Max hours per day: {constraints.max_hours_per_day or 'No limit'}",
            f"- Rest days: {constraints.rest_days or 'None specified'}",
            "",
            "REQUIREMENTS:",
            "1. Create tasks for each deadline and course objective",
            "2. Assign priorities (high, medium, low) based on urgency",
            "3. Estimate hours for each task",
            "4. Create time blocks that fit within available hours",
            "5. Ensure no day exceeds max_hours_per_day if specified",
            "6. Include rest periods on rest days",
            "",
            "OUTPUT FORMAT (JSON):",
            "{",
            '  "time_blocks": [',
            '    {"block_id": "...", "start_time": "YYYY-MM-DDTHH:MM:SS", "end_time": "...", "activity": "...", "course": "..."}',
            "  ],",
            '  "tasks": [',
            '    {"description": "...", "course": "...", "due_date": "YYYY-MM-DD", "priority": "high|medium|low", "estimated_hours": 2.0}',
            "  ],",
            '  "total_hours": 40.0',
            "}",
        ]
        
        if student_profile:
            prompt_parts.insert(2, f"STUDENT PROFILE:\n{json.dumps(student_profile, indent=2)}\n")
        
        if historical_summaries:
            prompt_parts.append("\nRECENT HISTORY:")
            for summary in historical_summaries[-2:]:  # Last 2 summaries
                prompt_parts.append(f"Week {summary.get('week_start')}: {summary.get('summary', {}).get('summary', 'N/A')}")
        
        return "\n".join(prompt_parts)
    
    def _parse_llm_response(self, response_text: str) -> Dict[str, Any]:
        """
        Parse LLM response into structured plan data.
        
        Handles JSON extraction from markdown code blocks and validates structure.
        
        Args:
            response_text: Raw response text from ADK agent
            
        Returns:
            Dictionary with time_blocks, tasks, and total_hours
            Returns empty structure if parsing fails
        """
        try:
            # Try to extract JSON from response
            # Handle cases where response may have markdown code blocks
            if "```json" in response_text:
                json_start = response_text.find("```json") + 7
                json_end = response_text.find("```", json_start)
                response_text = response_text[json_start:json_end].strip()
            elif "```" in response_text:
                json_start = response_text.find("```") + 3
                json_end = response_text.find("```", json_start)
                response_text = response_text[json_start:json_end].strip()
            
            plan_data = json.loads(response_text)
            return plan_data
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse LLM response as JSON: {e}")
            # Return empty plan structure
            return {
                "time_blocks": [],
                "tasks": [],
                "total_hours": 0.0,
            }
    
    def _create_fallback_plan(
        self,
        weekly_goals: WeeklyGoals,
        constraints: Constraints,
    ) -> Dict[str, Any]:
        """
        Create a basic fallback plan if LLM fails.
        
        Generates a simple plan from deadlines with default estimates.
        Used when ADK agent call fails or returns invalid response.
        
        Args:
            weekly_goals: Weekly goals with deadlines
            constraints: Student constraints
            
        Returns:
            Dictionary with tasks and total_hours (no time blocks)
        """
        tasks = []
        total_hours = 0.0
        
        # Create tasks from deadlines
        for deadline in weekly_goals.deadlines:
            course = deadline.get("course", "Unknown")
            due_date = deadline.get("date", "")
            task_hours = 4.0  # Default estimate
            
            tasks.append({
                "description": f"Complete {deadline.get('type', 'assignment')} for {course}",
                "course": course,
                "due_date": due_date,
                "priority": "high" if deadline.get("priority") == "high" else "medium",
                "estimated_hours": task_hours,
            })
            total_hours += task_hours
        
        # Distribute hours across week
        hours_per_day = min(total_hours / 5, constraints.max_hours_per_day or 8)
        
        return {
            "time_blocks": [],
            "tasks": tasks,
            "total_hours": total_hours,
        }
