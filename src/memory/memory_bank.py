"""
Memory Bank - Long-term memory storage for student profiles and summaries.

This module provides persistent storage for student data, course history,
and weekly summaries using JSON-based storage.
"""

from typing import Dict, Any, Optional, List
from pathlib import Path
import json
from datetime import datetime

from ..observability.logger import get_logger

logger = get_logger(__name__)


class MemoryBank:
    """
    Long-term memory storage for student profiles and historical data.
    
    Stores:
    - Student profiles (courses, preferences, constraints)
    - Historical weekly plans and summaries
    - Course history
    - Student preferences and patterns
    """
    
    def __init__(self, storage_dir: Optional[str] = None) -> None:
        """
        Initialize the MemoryBank.
        
        Args:
            storage_dir: Directory for storing memory files (default: data/students)
        """
        self.storage_dir = Path(storage_dir or "data/students")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"MemoryBank initialized with storage: {self.storage_dir}")
    
    def get_student_profile(self, student_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a student profile.
        
        Args:
            student_id: Student identifier
            
        Returns:
            Student profile dictionary or None if not found
        """
        profile_path = self.storage_dir / f"{student_id}_profile.json"
        
        if not profile_path.exists():
            return None
        
        try:
            with open(profile_path, "r") as f:
                return json.load(f)
        except Exception as e:
            logger.error(
                "Error loading student profile",
                student_id=student_id,
                error=str(e),
                profile_path=str(profile_path),
                exc_info=True,
            )
            return None
    
    def save_student_profile(self, student_id: str, profile: Dict[str, Any]) -> bool:
        """
        Save or update a student profile.
        
        Args:
            student_id: Student identifier
            profile: Profile dictionary with courses, preferences, etc.
            
        Returns:
            True if saved successfully
        """
        profile_path = self.storage_dir / f"{student_id}_profile.json"
        
        try:
            profile["updated_at"] = datetime.now().isoformat()
            with open(profile_path, "w") as f:
                json.dump(profile, f, indent=2)
            logger.info(
                "Student profile saved",
                student_id=student_id,
                profile_path=str(profile_path),
            )
            return True
        except Exception as e:
            logger.error(
                "Error saving student profile",
                student_id=student_id,
                error=str(e),
                profile_path=str(profile_path),
                exc_info=True,
            )
            return False
    
    def add_weekly_summary(
        self,
        student_id: str,
        week_start: str,
        summary: Dict[str, Any],
    ) -> bool:
        """
        Add a weekly summary to the student's history.
        
        Args:
            student_id: Student identifier
            week_start: Week start date (YYYY-MM-DD)
            summary: Summary dictionary with plan, tasks, outcomes, etc.
            
        Returns:
            True if saved successfully
        """
        history_path = self.storage_dir / f"{student_id}_history.json"
        
        # Load existing history
        history = {"summaries": []}
        if history_path.exists():
            try:
                with open(history_path, "r") as f:
                    history = json.load(f)
            except Exception as e:
                logger.error(
                    "Error loading history",
                    student_id=student_id,
                    error=str(e),
                    history_path=str(history_path),
                    exc_info=True,
                )
        
        # Add new summary
        summary_entry = {
            "week_start": week_start,
            "summary": summary,
            "created_at": datetime.now().isoformat(),
        }
        history["summaries"].append(summary_entry)
        
        # Keep only last 20 summaries to prevent unbounded growth
        # TODO: Consider more sophisticated retention policy based on recency and importance
        history["summaries"] = history["summaries"][-20:]
        
        try:
            with open(history_path, "w") as f:
                json.dump(history, f, indent=2)
            logger.info(
                "Weekly summary added",
                student_id=student_id,
                week_start=week_start,
                history_path=str(history_path),
            )
            return True
        except Exception as e:
            logger.error(
                "Error saving weekly summary",
                student_id=student_id,
                week_start=week_start,
                error=str(e),
                history_path=str(history_path),
                exc_info=True,
            )
            return False
    
    def get_weekly_summaries(
        self,
        student_id: str,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve recent weekly summaries for a student.
        
        Args:
            student_id: Student identifier
            limit: Maximum number of summaries to return
            
        Returns:
            List of summary dictionaries
        """
        history_path = self.storage_dir / f"{student_id}_history.json"
        
        if not history_path.exists():
            return []
        
        try:
            with open(history_path, "r") as f:
                history = json.load(f)
            summaries = history.get("summaries", [])
            return summaries[-limit:]
        except Exception as e:
            logger.error(
                "Error loading weekly summaries",
                student_id=student_id,
                limit=limit,
                error=str(e),
                history_path=str(history_path),
                exc_info=True,
            )
            return []
    
    def update_student_preferences(
        self,
        student_id: str,
        preferences: Dict[str, Any],
    ) -> bool:
        """
        Update student preferences in their profile.
        
        Args:
            student_id: Student identifier
            preferences: Dictionary with preference updates
            
        Returns:
            True if updated successfully
        """
        profile = self.get_student_profile(student_id) or {}
        
        if "preferences" not in profile:
            profile["preferences"] = {}
        
        profile["preferences"].update(preferences)
        
        return self.save_student_profile(student_id, profile)

