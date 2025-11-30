"""
Task Tool - CRUD operations for study tasks.

This tool provides task-level operations (create, read, update, delete, list)
designed to be ADK-compatible and MCP-friendly. Persists data to JSON.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
from pathlib import Path
import json

from ..observability.logger import get_logger

logger = get_logger(__name__)


class TaskTool:
    """
    Tool for managing study tasks with CRUD operations.
    
    This tool is designed to be used by ADK agents and is MCP-friendly.
    All operations work at the task level, not raw data level.
    Persists data to JSON file for durability.
    """
    
    def __init__(self, storage_path: Optional[str] = None) -> None:
        """
        Initialize the TaskTool.
        
        Args:
            storage_path: Optional path for task storage (JSON file)
        """
        self.storage_path = Path(storage_path or "data/tasks.json")
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self.tasks: Dict[str, Dict[str, Any]] = {}
        self._load_tasks()
        logger.info(f"TaskTool initialized with storage: {self.storage_path}")
    
    def _load_tasks(self) -> None:
        """Load tasks from storage file."""
        if self.storage_path.exists():
            try:
                with open(self.storage_path, "r") as f:
                    self.tasks = json.load(f)
                logger.info(f"Loaded {len(self.tasks)} tasks from storage")
            except Exception as e:
                logger.error(
                    "Failed to load tasks",
                    error=str(e),
                    storage_path=str(self.storage_path),
                    exc_info=True,
                )
                self.tasks = {}
    
    def _save_tasks(self) -> None:
        """Save tasks to storage file."""
        try:
            with open(self.storage_path, "w") as f:
                json.dump(self.tasks, f, indent=2)
        except Exception as e:
            logger.error(
                "Failed to save tasks",
                error=str(e),
                storage_path=str(self.storage_path),
                tasks_count=len(self.tasks),
                exc_info=True,
            )
    
    def create_task(
        self,
        description: str,
        course: Optional[str] = None,
        due_date: Optional[str] = None,
        priority: str = "medium",
        estimated_hours: Optional[float] = None,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Create a new study task.
        
        Args:
            description: Task description (required)
            course: Associated course name
            due_date: Due date in ISO format (YYYY-MM-DD)
            priority: Priority level (high, medium, low)
            estimated_hours: Estimated hours to complete
            session_id: Session identifier for task ownership
            
        Returns:
            Dictionary with created task details including task_id
        """
        task_id = f"task_{int(datetime.now().timestamp() * 1000)}"
        task = {
            "task_id": task_id,
            "description": description,
            "course": course,
            "due_date": due_date,
            "priority": priority,
            "estimated_hours": estimated_hours,
            "status": "pending",
            "session_id": session_id,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
        }
        
        self.tasks[task_id] = task
        self._save_tasks()
        logger.info(
            "Task created",
            task_id=task_id,
            course=course,
            priority=priority,
            session_id=session_id,
        )
        
        return task
    
    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a task by ID.
        
        Args:
            task_id: Task identifier
            
        Returns:
            Task dictionary or None if not found
        """
        return self.tasks.get(task_id)
    
    def update_task(
        self,
        task_id: str,
        description: Optional[str] = None,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        due_date: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Update an existing task.
        
        Args:
            task_id: Task identifier
            description: New description (optional)
            status: New status (pending, in_progress, completed, cancelled)
            priority: New priority (optional)
            due_date: New due date (optional)
            
        Returns:
            Updated task dictionary or None if not found
        """
        task = self.tasks.get(task_id)
        if not task:
            return None
        
        if description is not None:
            task["description"] = description
        if status is not None:
            task["status"] = status
        if priority is not None:
            task["priority"] = priority
        if due_date is not None:
            task["due_date"] = due_date
        
        task["updated_at"] = datetime.now().isoformat()
        self._save_tasks()
        logger.info(
            "Task updated",
            task_id=task_id,
            status=status,
            priority=priority,
        )
        
        return task
    
    def delete_task(self, task_id: str) -> bool:
        """
        Delete a task.
        
        Args:
            task_id: Task identifier
            
        Returns:
            True if deleted, False if not found
        """
        if task_id in self.tasks:
            del self.tasks[task_id]
            self._save_tasks()
            logger.info("Task deleted", task_id=task_id)
            return True
        logger.warning("Task deletion failed - task not found", task_id=task_id)
        return False
    
    def list_tasks(
        self,
        session_id: Optional[str] = None,
        course: Optional[str] = None,
        status: Optional[str] = None,
        student_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        List tasks with optional filtering.
        
        Args:
            session_id: Filter by session (optional)
            course: Filter by course (optional)
            status: Filter by status (optional)
            student_id: Filter by student (via session_id pattern)
            
        Returns:
            List of task dictionaries matching the filters
        """
        filtered_tasks = list(self.tasks.values())
        
        if session_id:
            filtered_tasks = [t for t in filtered_tasks if t.get("session_id") == session_id]
        elif student_id:
            # Filter by student_id pattern in session_id
            # Session IDs follow format: {student_id}_{term}_{week_number}
            filtered_tasks = [
                t for t in filtered_tasks
                if t.get("session_id", "").startswith(f"{student_id}_")
            ]
        
        if course:
            filtered_tasks = [t for t in filtered_tasks if t.get("course") == course]
        if status:
            filtered_tasks = [t for t in filtered_tasks if t.get("status") == status]
        
        return filtered_tasks
