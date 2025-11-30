"""
Planner Agent - Generates weekly study plans from goals and deadlines.

The PlannerAgent takes student courses, deadlines, and constraints, then
generates a structured weekly study plan with time blocking. All LLM calls go through ADK.
"""

from typing import Optional, Dict, Any, List
import logging
import json
from datetime import datetime, timedelta

from ..adk_client import get_adk_client
from ..memory.memory_bank import MemoryBank
from ..memory.session_manager import SessionManager
from ..models import WeeklyPlan, WeeklyGoals, Constraints, Task, TimeBlock, Priority, TaskStatus
from ..observability.logger import get_logger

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
        calendar_tool: Optional[Any] = None,
    ):
        """
        Initialize the PlannerAgent.
        
        Args:
            memory_bank: MemoryBank instance for student profiles
            session_manager: SessionManager instance
            calendar_tool: Calendar tool for managing time blocks
        """
        self.memory_bank = memory_bank
        self.session_manager = session_manager
        self.calendar_tool = calendar_tool
        
        # Initialize ADK agent
        adk_client = get_adk_client()
        self.llm_agent = adk_client.create_planner_llm_agent(calendar_tool)
        
        logger.info("PlannerAgent initialized with ADK integration")
    
    async def plan_week(
        self,
        student_id: str,
        weekly_goals: WeeklyGoals,
        constraints: Constraints,
    ) -> WeeklyPlan:
        """
        Generate a weekly study plan using ADK.
        
        Args:
            student_id: Student identifier
            weekly_goals: Weekly goals with courses and deadlines
            constraints: Student constraints and preferences
            
        Returns:
            WeeklyPlan object with time blocks and tasks
        """
        logger.info(f"PlannerAgent creating weekly plan for student: {student_id}")
        
        # Get student profile from memory
        student_profile = None
        if self.memory_bank:
            student_profile = self.memory_bank.get_student_profile(student_id)
        
        # Get historical summaries for context
        historical_summaries = []
        if self.memory_bank:
            historical_summaries = self.memory_bank.get_weekly_summaries(student_id, limit=3)
        
        # Build prompt for ADK agent
        prompt = self._build_planning_prompt(
            student_id=student_id,
            student_profile=student_profile,
            weekly_goals=weekly_goals,
            constraints=constraints,
            historical_summaries=historical_summaries,
        )
        
        # Call ADK agent
        # Note: Adjust based on actual ADK-Python API
        try:
            response = await self.llm_agent.generate_content_async(prompt)
            plan_data = self._parse_llm_response(response.text)
        except Exception as e:
            logger.error(f"Error calling ADK agent: {e}")
            # Fallback to basic plan
            plan_data = self._create_fallback_plan(weekly_goals, constraints)
        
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
        
        logger.info(f"Plan created with {len(tasks)} tasks and {len(time_blocks)} time blocks")
        
        return plan
    
    def _build_planning_prompt(
        self,
        student_id: str,
        student_profile: Optional[Dict[str, Any]],
        weekly_goals: WeeklyGoals,
        constraints: Constraints,
        historical_summaries: List[Dict[str, Any]],
    ) -> str:
        """Build the planning prompt for ADK agent."""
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
        """Parse LLM response into structured plan data."""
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
        """Create a basic fallback plan if LLM fails."""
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
