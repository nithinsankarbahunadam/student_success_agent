"""
Wellness Tool - Calculates workload metrics and suggests breaks.

This tool analyzes study plans and calculates workload metrics to help
agents suggest wellness adjustments. It's ADK-compatible and MCP-friendly.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from ..observability.logger import get_logger

logger = get_logger(__name__)


class WellnessTool:
    """
    Tool for calculating workload metrics and wellness recommendations.
    
    This tool helps with:
    - Calculating workload scores
    - Detecting overload
    - Suggesting break periods
    - Recommending schedule adjustments
    """
    
    def __init__(self) -> None:
        """Initialize the WellnessTool."""
        logger.info("WellnessTool initialized")
    
    def calculate_workload_score(
        self,
        total_hours: float,
        available_hours: float,
        num_deadlines: int,
        num_tasks: int,
    ) -> Dict[str, Any]:
        """
        Calculate a workload score based on various factors.
        
        Args:
            total_hours: Total planned study hours
            available_hours: Available hours per week
            num_deadlines: Number of upcoming deadlines
            num_tasks: Number of active tasks
            
        Returns:
            Dictionary containing:
                - workload_score: Ratio of hours (0.0 to 2.0+)
                - intensity_score: Combined score considering deadlines and tasks
                - is_overloaded: Boolean indicating if overloaded (>1.0)
                - risk_level: Risk level (low, medium, high, critical)
        """
        workload_score = total_hours / available_hours if available_hours > 0 else 0.0
        
        # Calculate intensity score (0.0 to 1.0+)
        deadline_factor = min(num_deadlines / 5.0, 1.0)  # Normalize to max 5 deadlines
        task_factor = min(num_tasks / 20.0, 1.0)  # Normalize to max 20 tasks
        intensity_score = (workload_score * 0.6) + (deadline_factor * 0.2) + (task_factor * 0.2)
        
        is_overloaded = workload_score > 1.0
        
        if intensity_score < 0.5:
            risk_level = "low"
        elif intensity_score < 0.8:
            risk_level = "medium"
        elif intensity_score < 1.2:
            risk_level = "high"
        else:
            risk_level = "critical"
        
        return {
            "workload_score": round(workload_score, 2),
            "intensity_score": round(intensity_score, 2),
            "is_overloaded": is_overloaded,
            "risk_level": risk_level,
            "calculated_at": datetime.now().isoformat(),
        }
    
    def suggest_breaks(
        self,
        weekly_plan: Dict[str, Any],
        min_break_duration_hours: float = 1.0,
        study_hours_before_break: float = 4.0,
    ) -> List[Dict[str, Any]]:
        """
        Suggest break periods based on the weekly plan.
        
        Args:
            weekly_plan: Weekly plan dictionary with time_blocks
            min_break_duration_hours: Minimum break duration in hours
            study_hours_before_break: Recommended study hours before a break
            
        Returns:
            List of suggested break periods with start_time and end_time
        """
        suggested_breaks = []
        
        # TODO: Analyze time blocks and suggest breaks
        # For now, return empty list
        time_blocks = weekly_plan.get("time_blocks", [])
        
        if not time_blocks:
            return suggested_breaks
        
        # Simple logic: suggest breaks every study_hours_before_break hours
        # TODO: Implement actual break suggestion logic that analyzes time block sequences
        # and identifies optimal break periods based on study intensity
        
        return suggested_breaks
    
    def recommend_adjustments(
        self,
        workload_analysis: Dict[str, Any],
        weekly_plan: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """
        Recommend specific adjustments to reduce workload or improve wellness.
        
        Args:
            workload_analysis: Results from calculate_workload_score
            weekly_plan: Current weekly plan
            
        Returns:
            List of recommendation dictionaries with:
                - type: Type of recommendation
                - priority: Priority level
                - description: Recommendation description
                - suggested_action: Specific action to take
        """
        recommendations = []
        
        if workload_analysis.get("is_overloaded"):
            recommendations.append({
                "type": "reduce_hours",
                "priority": "high",
                "description": "Workload exceeds available hours",
                "suggested_action": "Reduce planned study hours or extend timeline",
            })
        
        risk_level = workload_analysis.get("risk_level", "medium")
        if risk_level in ["high", "critical"]:
            recommendations.append({
                "type": "add_breaks",
                "priority": "high",
                "description": f"Risk level is {risk_level}",
                "suggested_action": "Add more break periods and rest time",
            })
        
        total_hours = weekly_plan.get("total_hours", 0)
        if total_hours > 50:
            recommendations.append({
                "type": "balance_schedule",
                "priority": "medium",
                "description": "Very high weekly hours",
                "suggested_action": "Consider spreading work across more weeks",
            })
        
        return recommendations

