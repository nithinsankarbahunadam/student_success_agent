"""
Calendar Tool - Manages time blocks and availability.

This tool helps agents create, manage, and query time blocks for weekly
schedules. It's designed to be ADK-compatible and MCP-friendly.
Includes simple heuristic schedule generation.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from ..observability.logger import get_logger
from ..models import TimeBlock, Constraints, Task

logger = get_logger(__name__)


class CalendarTool:
    """
    Tool for managing calendar time blocks and availability.
    
    This tool helps with:
    - Creating time blocks for study sessions
    - Checking availability
    - Managing weekly schedules
    - Generating simple heuristic schedules
    """
    
    def __init__(self, storage_path: Optional[str] = None) -> None:
        """
        Initialize the CalendarTool.
        
        Args:
            storage_path: Optional path for calendar storage (JSON file)
        """
        from pathlib import Path
        self.storage_path = Path(storage_path or "data/calendar.json")
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self.time_blocks: List[Dict[str, Any]] = []
        self._load_blocks()
        logger.info(f"CalendarTool initialized with storage: {self.storage_path}")
    
    def _load_blocks(self) -> None:
        """Load time blocks from storage."""
        if self.storage_path.exists():
            try:
                import json
                with open(self.storage_path, "r") as f:
                    self.time_blocks = json.load(f)
                logger.info(f"Loaded {len(self.time_blocks)} time blocks from storage")
            except Exception as e:
                logger.warning(f"Failed to load time blocks: {e}")
                self.time_blocks = []
    
    def _save_blocks(self) -> None:
        """Save time blocks to storage."""
        try:
            import json
            with open(self.storage_path, "w") as f:
                json.dump(self.time_blocks, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save time blocks: {e}")
    
    def create_time_block(
        self,
        start_time: str,
        end_time: str,
        activity: str,
        course: Optional[str] = None,
        task_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Create a time block in the calendar.
        
        Args:
            start_time: Start time in ISO format (YYYY-MM-DDTHH:MM:SS)
            end_time: End time in ISO format
            activity: Activity description
            course: Associated course name (optional)
            task_id: Associated task ID (optional)
            session_id: Session identifier (optional)
            
        Returns:
            Dictionary with created time block details
        """
        block_id = f"block_{int(datetime.now().timestamp() * 1000)}"
        time_block = {
            "block_id": block_id,
            "start_time": start_time,
            "end_time": end_time,
            "activity": activity,
            "course": course,
            "task_id": task_id,
            "session_id": session_id,
            "created_at": datetime.now().isoformat(),
        }
        
        self.time_blocks.append(time_block)
        self._save_blocks()
        logger.info(f"Time block created: {block_id}")
        
        return time_block
    
    def generate_simple_schedule(
        self,
        tasks: List[Task],
        constraints: Constraints,
        week_start: str,
        session_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Generate a simple heuristic schedule from tasks and constraints.
        
        Args:
            tasks: List of Task objects to schedule
            constraints: Constraints object with availability info
            week_start: Week start date (YYYY-MM-DD)
            session_id: Optional session identifier
            
        Returns:
            List of time block dictionaries
        """
        time_blocks = []
        week_start_dt = datetime.fromisoformat(week_start)
        
        # Get rest days
        rest_days = set(constraints.rest_days or [])
        day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        
        # Sort tasks by priority and due date
        sorted_tasks = sorted(
            tasks,
            key=lambda t: (
                {"high": 0, "medium": 1, "low": 2}.get(t.priority.value if hasattr(t.priority, "value") else str(t.priority), 1),
                t.due_date or "9999-12-31"
            )
        )
        
        # Distribute tasks across weekdays (excluding rest days)
        # If all days are rest days, default to weekdays only
        available_days = [i for i, day in enumerate(day_names) if day not in rest_days]
        if not available_days:
            available_days = list(range(5))  # Default to weekdays (Mon-Fri)
        
        hours_per_day = constraints.available_hours_per_week / len(available_days)
        if constraints.max_hours_per_day:
            hours_per_day = min(hours_per_day, constraints.max_hours_per_day)
        
        current_day_idx = 0
        current_hour = 9  # Start at 9 AM
        
        for task in sorted_tasks:
            if current_day_idx >= len(available_days):
                break
            
            task_hours = task.estimated_hours or 2.0
            day_of_week = available_days[current_day_idx % len(available_days)]
            day_date = week_start_dt + timedelta(days=day_of_week)
            
            start_time = day_date.replace(hour=current_hour, minute=0, second=0)
            end_time = start_time + timedelta(hours=task_hours)
            
            time_block = self.create_time_block(
                start_time=start_time.isoformat(),
                end_time=end_time.isoformat(),
                activity=task.description,
                course=task.course,
                task_id=task.task_id,
                session_id=session_id,
            )
            time_blocks.append(time_block)
            
            current_hour += int(task_hours) + 1  # Add 1 hour buffer
            if current_hour >= 18:  # Move to next day if past 6 PM
                current_hour = 9
                current_day_idx += 1
        
        return time_blocks
    
    def get_availability(
        self,
        start_date: str,
        end_date: str,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get available time slots between two dates.
        
        Args:
            start_date: Start date in ISO format (YYYY-MM-DD)
            end_date: End date in ISO format
            session_id: Filter by session (optional)
            
        Returns:
            Dictionary with:
                - available_slots: List of available time slots
                - total_hours: Total available hours
                - booked_hours: Total booked hours
        """
        filtered_blocks = self.time_blocks
        if session_id:
            filtered_blocks = [b for b in filtered_blocks if b.get("session_id") == session_id]
        
        booked_hours = sum([
            (datetime.fromisoformat(b["end_time"]) - datetime.fromisoformat(b["start_time"])).total_seconds() / 3600
            for b in filtered_blocks
            if b["start_time"] >= start_date and b["end_time"] <= end_date
        ])
        
        # Calculate total available hours (assume 8 hours per day)
        start_dt = datetime.fromisoformat(start_date)
        end_dt = datetime.fromisoformat(end_date)
        days = (end_dt - start_dt).days + 1
        total_hours = days * 8
        
        return {
            "available_slots": [],
            "total_hours": total_hours,
            "booked_hours": booked_hours,
            "available_hours": total_hours - booked_hours,
        }
    
    def list_time_blocks(
        self,
        session_id: Optional[str] = None,
        course: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        List time blocks with optional filtering.
        
        Args:
            session_id: Filter by session (optional)
            course: Filter by course (optional)
            start_date: Filter by start date (optional)
            end_date: Filter by end date (optional)
            
        Returns:
            List of time block dictionaries
        """
        filtered_blocks = self.time_blocks
        
        if session_id:
            filtered_blocks = [b for b in filtered_blocks if b.get("session_id") == session_id]
        if course:
            filtered_blocks = [b for b in filtered_blocks if b.get("course") == course]
        if start_date:
            filtered_blocks = [b for b in filtered_blocks if b["start_time"] >= start_date]
        if end_date:
            filtered_blocks = [b for b in filtered_blocks if b["end_time"] <= end_date]
        
        return filtered_blocks
    
    def delete_time_block(self, block_id: str) -> bool:
        """
        Delete a time block.
        
        Args:
            block_id: Block identifier
            
        Returns:
            True if deleted, False if not found
        """
        for i, block in enumerate(self.time_blocks):
            if block["block_id"] == block_id:
                del self.time_blocks[i]
                self._save_blocks()
                logger.info(f"Time block deleted: {block_id}")
                return True
        return False
