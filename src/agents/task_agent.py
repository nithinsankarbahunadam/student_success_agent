"""
Task Agent - Manages study tasks using task tools.

The TaskAgent handles CRUD operations for study tasks. It primarily uses tools
but can use ADK for prioritization if needed. All LLM calls go through ADK.
"""

from typing import Optional, Dict, Any, List
from datetime import datetime

from ..tools.task_tool import TaskTool
from ..models import Task, TaskStatus, Priority
from ..observability.logger import get_logger
from ..observability.tracer import Tracer
from ..observability.metrics import Metrics

logger = get_logger(__name__)


class TaskAgent:
    """
    Task agent that manages study tasks.
    
    This agent:
    - Creates tasks from natural language descriptions (using ADK if needed)
    - Updates task status and properties
    - Lists tasks with filtering
    - Deletes tasks
    - Uses TaskTool for all task operations
    """
    
    def __init__(
        self,
        task_tool: TaskTool,
        tracer: Optional[Tracer] = None,
        metrics: Optional[Metrics] = None,
        use_llm_for_prioritization: bool = False,
    ) -> None:
        """
        Initialize the TaskAgent.
        
        Args:
            task_tool: TaskTool instance for task CRUD operations
            tracer: Optional Tracer for observability
            metrics: Optional Metrics for observability
            use_llm_for_prioritization: Whether to use ADK for task prioritization
        """
        self.task_tool = task_tool
        self.tracer = tracer
        self.metrics = metrics
        self.use_llm_for_prioritization = use_llm_for_prioritization
        
        # Initialize ADK agent only if needed for prioritization
        self.llm_agent = None
        if use_llm_for_prioritization:
            from ..adk_client import get_adk_client
            adk_client = get_adk_client()
            self.llm_agent = adk_client.get_llm_agent(
                system_prompt="You are a task prioritization assistant. Assign priorities (high, medium, low) to tasks based on urgency, deadlines, and importance.",
            )
        
        logger.info(f"TaskAgent initialized (use_llm_for_prioritization={use_llm_for_prioritization})")
    
    async def create_task(
        self,
        student_id: str,
        description: str,
        course: Optional[str] = None,
        due_date: Optional[str] = None,
        priority: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> Task:
        """
        Create a new task.
        
        Args:
            student_id: Student identifier
            description: Task description
            course: Associated course name
            due_date: Due date in ISO format
            priority: Priority level (high, medium, low) - auto-assigned if None and LLM enabled
            session_id: Current session identifier
            
        Returns:
            Task object
        """
        logger.info(f"TaskAgent creating task: {description}")
        
        # Use ADK to determine priority if needed
        if priority is None and self.use_llm_for_prioritization and self.llm_agent:
            priority = await self._determine_priority_with_llm(description, course, due_date)
        
        if priority is None:
            priority = Priority.MEDIUM.value
        
        # Create task using tool
        task_data = self.task_tool.create_task(
            description=description,
            course=course,
            due_date=due_date,
            priority=priority,
            session_id=session_id,
        )
        
        # Record metrics
        if self.metrics:
            self.metrics.record_task_created(session_id or student_id)
        
        # Record tool call
        # Note: tracer needs trace_id, which should be passed from coordinator
        # TODO: Pass trace_id from coordinator to enable full tracing
        if self.tracer:
            pass
        
        # Convert to Task model
        return Task(**task_data)
    
    async def persist_plan_as_tasks(
        self,
        student_id: str,
        plan: "WeeklyPlan",
    ) -> List[Task]:
        """
        Persist tasks from a weekly plan.
        
        Args:
            student_id: Student identifier
            plan: WeeklyPlan object with tasks
            
        Returns:
            List of created Task objects
        """
        logger.info(f"TaskAgent persisting {len(plan.tasks)} tasks from plan")
        
        created_tasks = []
        for task in plan.tasks:
            # Create task using tool
            task_data = self.task_tool.create_task(
                description=task.description,
                course=task.course,
                due_date=task.due_date,
                priority=task.priority.value if isinstance(task.priority, Priority) else task.priority,
                estimated_hours=task.estimated_hours,
                session_id=task.session_id,
            )
            
            created_tasks.append(Task(**task_data))
            
            # Record metrics
            if self.metrics:
                self.metrics.record_task_created(student_id)
        
        return created_tasks
    
    async def list_tasks(
        self,
        student_id: str,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Task]:
        """
        List tasks with optional filtering.
        
        Args:
            student_id: Student identifier
            filters: Optional filters (session_id, course, status)
            
        Returns:
            List of Task objects
        """
        if filters is None:
            filters = {}
        
        task_data_list = self.task_tool.list_tasks(
            session_id=filters.get("session_id"),
            course=filters.get("course"),
            status=filters.get("status"),
        )
        
        # Convert to Task models
        tasks = []
        for task_data in task_data_list:
            try:
                tasks.append(Task(**task_data))
            except Exception as e:
                logger.warning(f"Failed to convert task data to Task model: {e}")
        
        return tasks
    
    async def complete_task(
        self,
        student_id: str,
        task_id: str,
    ) -> Optional[Task]:
        """
        Mark a task as completed.
        
        Args:
            student_id: Student identifier
            task_id: Task identifier
            
        Returns:
            Updated Task object or None if not found
        """
        updated_task_data = self.task_tool.update_task(
            task_id=task_id,
            status=TaskStatus.COMPLETED.value,
        )
        
        if updated_task_data:
            return Task(**updated_task_data)
        return None
    
    async def update_task(
        self,
        student_id: str,
        task_id: str,
        description: Optional[str] = None,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        due_date: Optional[str] = None,
    ) -> Optional[Task]:
        """
        Update a task.
        
        Args:
            student_id: Student identifier
            task_id: Task identifier
            description: New description
            status: New status
            priority: New priority
            due_date: New due date
            
        Returns:
            Updated Task object or None if not found
        """
        updated_task_data = self.task_tool.update_task(
            task_id=task_id,
            description=description,
            status=status,
            priority=priority,
            due_date=due_date,
        )
        
        if updated_task_data:
            return Task(**updated_task_data)
        return None
    
    async def _determine_priority_with_llm(
        self,
        description: str,
        course: Optional[str],
        due_date: Optional[str],
    ) -> str:
        """
        Use ADK to determine task priority.
        
        Args:
            description: Task description
            course: Course name
            due_date: Due date
            
        Returns:
            Priority string (high, medium, low)
        """
        if not self.llm_agent:
            return Priority.MEDIUM.value
        
        prompt = f"""Task description: {description}
Course: {course or "N/A"}
Due date: {due_date or "N/A"}

Determine the priority (high, medium, low) based on:
- Urgency (how soon is the due date?)
- Importance (course difficulty, assignment type)
- Current workload

Respond with only: high, medium, or low"""
        
        try:
            # Call ADK agent
            response = await self.llm_agent.generate_content_async(prompt)
            priority_text = response.text.strip().lower()
            
            # Validate response
            if "high" in priority_text:
                return Priority.HIGH.value
            elif "low" in priority_text:
                return Priority.LOW.value
            else:
                return Priority.MEDIUM.value
        except Exception as e:
            logger.warning(f"Failed to determine priority with LLM: {e}")
            return Priority.MEDIUM.value
