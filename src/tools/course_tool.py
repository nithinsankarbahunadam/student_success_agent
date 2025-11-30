"""
Course Tool - Manages course information and deadlines.

This tool provides course-level operations for managing course data,
deadlines, and course-related information. It's ADK-compatible and MCP-friendly.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime

from ..observability.logger import get_logger

logger = get_logger(__name__)


class CourseTool:
    """
    Tool for managing course information and deadlines.
    
    This tool helps with:
    - Storing course information
    - Managing deadlines
    - Querying course data
    """
    
    def __init__(self, storage_path: Optional[str] = None) -> None:
        """
        Initialize the CourseTool.
        
        Args:
            storage_path: Optional path for course storage (JSON file)
        """
        self.storage_path = storage_path or "data/courses.json"
        self.courses: Dict[str, Dict[str, Any]] = {}
        self.deadlines: List[Dict[str, Any]] = []
        logger.info(f"CourseTool initialized with storage: {self.storage_path}")
    
    def add_course(
        self,
        course_name: str,
        credits: Optional[int] = None,
        term: Optional[str] = None,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Add a course to the system.
        
        Args:
            course_name: Name of the course
            credits: Number of credits (optional)
            term: Term/semester (optional)
            session_id: Session identifier (optional)
            metadata: Additional course metadata (optional)
            
        Returns:
            Dictionary with course details including course_id
        """
        course_id = f"course_{course_name.lower().replace(' ', '_')}"
        course = {
            "course_id": course_id,
            "course_name": course_name,
            "credits": credits,
            "term": term,
            "session_id": session_id,
            "metadata": metadata or {},
            "created_at": datetime.now().isoformat(),
        }
        
        self.courses[course_id] = course
        logger.info(f"Course added: {course_id}")
        
        return course
    
    def get_course(self, course_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a course by ID.
        
        Args:
            course_id: Course identifier
            
        Returns:
            Course dictionary or None if not found
        """
        return self.courses.get(course_id)
    
    def add_deadline(
        self,
        course_id: str,
        deadline_date: str,
        deadline_type: str,
        description: Optional[str] = None,
        priority: str = "medium",
    ) -> Dict[str, Any]:
        """
        Add a deadline for a course.
        
        Args:
            course_id: Course identifier
            deadline_date: Deadline date in ISO format (YYYY-MM-DD)
            deadline_type: Type of deadline (exam, assignment, project, etc.)
            description: Deadline description (optional)
            priority: Priority level (high, medium, low)
            
        Returns:
            Dictionary with deadline details including deadline_id
        """
        deadline_id = f"deadline_{datetime.now().timestamp()}"
        deadline = {
            "deadline_id": deadline_id,
            "course_id": course_id,
            "deadline_date": deadline_date,
            "deadline_type": deadline_type,
            "description": description,
            "priority": priority,
            "created_at": datetime.now().isoformat(),
        }
        
        self.deadlines.append(deadline)
        logger.info(f"Deadline added: {deadline_id}")
        
        return deadline
    
    def list_deadlines(
        self,
        course_id: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        List deadlines with optional filtering.
        
        Args:
            course_id: Filter by course (optional)
            start_date: Filter by start date (optional)
            end_date: Filter by end date (optional)
            
        Returns:
            List of deadline dictionaries
        """
        filtered_deadlines = self.deadlines
        
        if course_id:
            filtered_deadlines = [d for d in filtered_deadlines if d.get("course_id") == course_id]
        if start_date:
            filtered_deadlines = [d for d in filtered_deadlines if d["deadline_date"] >= start_date]
        if end_date:
            filtered_deadlines = [d for d in filtered_deadlines if d["deadline_date"] <= end_date]
        
        return filtered_deadlines
    
    def list_courses(self, session_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        List all courses with optional filtering.
        
        Args:
            session_id: Filter by session (optional)
            
        Returns:
            List of course dictionaries
        """
        filtered_courses = list(self.courses.values())
        
        if session_id:
            filtered_courses = [c for c in filtered_courses if c.get("session_id") == session_id]
        
        return filtered_courses

