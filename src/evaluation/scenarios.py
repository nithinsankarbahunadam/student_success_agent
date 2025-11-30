"""
Golden test scenarios for evaluation.

Defines a set of test scenarios with expected properties for evaluating
the quality and correctness of the multi-agent system.
"""

from typing import Dict, Any, List, Optional
from pathlib import Path
import json
import logging

from ..observability.logger import get_logger

logger = get_logger(__name__)


class Scenario:
    """Represents a single evaluation scenario."""
    
    def __init__(
        self,
        scenario_id: str,
        name: str,
        description: str,
        input_data: Dict[str, Any],
        expected_properties: Dict[str, Any],
        scenario_type: str,
    ):
        """
        Initialize a scenario.
        
        Args:
            scenario_id: Unique scenario identifier
            name: Human-readable scenario name
            description: Scenario description
            input_data: Input data for the scenario
            expected_properties: Expected properties to check
            scenario_type: Type of scenario (basic_planning, overload_detection, etc.)
        """
        self.scenario_id = scenario_id
        self.name = name
        self.description = description
        self.input_data = input_data
        self.expected_properties = expected_properties
        self.scenario_type = scenario_type


def get_default_scenarios() -> List[Scenario]:
    """
    Get default golden scenarios.
    
    Returns:
        List of Scenario objects
    """
    scenarios_data = [
        {
            "scenario_id": "basic_planning_1",
            "name": "Basic Weekly Planning - Light Load",
            "description": "Simple scenario with 3 courses and 2 deadlines, manageable workload",
            "scenario_type": "basic_planning",
            "input_data": {
                "student_id": "student_001",
                "courses": [
                    {"name": "CS101", "credits": 3},
                    {"name": "MATH201", "credits": 4},
                    {"name": "ENG101", "credits": 3},
                ],
                "deadlines": [
                    {"course": "CS101", "date": "2024-01-15", "type": "assignment", "priority": "medium"},
                    {"course": "MATH201", "date": "2024-01-20", "type": "exam", "priority": "high"},
                ],
                "available_hours_per_week": 40,
                "max_hours_per_day": 8,
            },
            "expected_properties": {
                "plan_created": True,
                "tasks_created": True,
                "total_hours": {"max": 40, "min": 15},
            },
        },
        {
            "scenario_id": "overload_detection_1",
            "name": "Overload Detection - Heavy Week",
            "description": "Scenario with too many commitments that should trigger overload detection",
            "scenario_type": "overload_detection",
            "input_data": {
                "student_id": "student_002",
                "courses": [
                    {"name": "CS101", "credits": 3},
                    {"name": "CS102", "credits": 3},
                    {"name": "CS103", "credits": 3},
                    {"name": "MATH201", "credits": 4},
                    {"name": "MATH202", "credits": 4},
                ],
                "deadlines": [
                    {"course": "CS101", "date": "2024-01-10", "type": "exam", "priority": "high"},
                    {"course": "CS102", "date": "2024-01-12", "type": "exam", "priority": "high"},
                    {"course": "CS103", "date": "2024-01-14", "type": "exam", "priority": "high"},
                ],
                "available_hours_per_week": 30,
                "max_hours_per_day": 6,
            },
            "expected_properties": {
                "overload_detected": True,
                "wellness_recommendations": True,
            },
        },
        {
            "scenario_id": "medium_load_1",
            "name": "Medium Load - Balanced Week",
            "description": "Moderate workload with 4 courses and multiple deadlines",
            "scenario_type": "basic_planning",
            "input_data": {
                "student_id": "student_003",
                "courses": [
                    {"name": "CS201", "credits": 3},
                    {"name": "CS202", "credits": 3},
                    {"name": "PHYS101", "credits": 4},
                    {"name": "HIST101", "credits": 3},
                ],
                "deadlines": [
                    {"course": "CS201", "date": "2024-01-16", "type": "project", "priority": "high"},
                    {"course": "CS202", "date": "2024-01-18", "type": "assignment", "priority": "medium"},
                    {"course": "PHYS101", "date": "2024-01-22", "type": "lab", "priority": "medium"},
                ],
                "available_hours_per_week": 35,
                "max_hours_per_day": 7,
            },
            "expected_properties": {
                "plan_created": True,
                "tasks_created": True,
                "total_hours": {"max": 35, "min": 20},
            },
        },
        {
            "scenario_id": "single_course_1",
            "name": "Single Course - Minimal Load",
            "description": "Very light workload with just one course",
            "scenario_type": "basic_planning",
            "input_data": {
                "student_id": "student_004",
                "courses": [
                    {"name": "ENG101", "credits": 3},
                ],
                "deadlines": [
                    {"course": "ENG101", "date": "2024-01-25", "type": "essay", "priority": "medium"},
                ],
                "available_hours_per_week": 20,
                "max_hours_per_day": 4,
            },
            "expected_properties": {
                "plan_created": True,
                "tasks_created": True,
                "total_hours": {"max": 20, "min": 5},
            },
        },
        {
            "scenario_id": "critical_overload_1",
            "name": "Critical Overload - Impossible Week",
            "description": "Extremely overloaded scenario that should trigger critical warnings",
            "scenario_type": "overload_detection",
            "input_data": {
                "student_id": "student_005",
                "courses": [
                    {"name": "CS301", "credits": 4},
                    {"name": "CS302", "credits": 4},
                    {"name": "CS303", "credits": 4},
                    {"name": "MATH301", "credits": 4},
                    {"name": "MATH302", "credits": 4},
                    {"name": "PHYS201", "credits": 4},
                ],
                "deadlines": [
                    {"course": "CS301", "date": "2024-01-08", "type": "project", "priority": "high"},
                    {"course": "CS302", "date": "2024-01-09", "type": "project", "priority": "high"},
                    {"course": "CS303", "date": "2024-01-10", "type": "exam", "priority": "high"},
                    {"course": "MATH301", "date": "2024-01-11", "type": "exam", "priority": "high"},
                ],
                "available_hours_per_week": 25,
                "max_hours_per_day": 5,
            },
            "expected_properties": {
                "overload_detected": True,
                "risk_level": "critical",
            },
        },
        {
            "scenario_id": "rest_days_1",
            "name": "Rest Days - Weekend Off",
            "description": "Scenario with rest days specified",
            "scenario_type": "basic_planning",
            "input_data": {
                "student_id": "student_006",
                "courses": [
                    {"name": "CS101", "credits": 3},
                    {"name": "MATH201", "credits": 4},
                ],
                "deadlines": [
                    {"course": "CS101", "date": "2024-01-17", "type": "assignment", "priority": "medium"},
                ],
                "available_hours_per_week": 30,
                "max_hours_per_day": 6,
                "rest_days": ["Saturday", "Sunday"],
            },
            "expected_properties": {
                "plan_created": True,
                "tasks_created": True,
            },
        },
        {
            "scenario_id": "multiple_deadlines_1",
            "name": "Multiple Deadlines - Same Day",
            "description": "Multiple deadlines on the same day",
            "scenario_type": "basic_planning",
            "input_data": {
                "student_id": "student_007",
                "courses": [
                    {"name": "CS201", "credits": 3},
                    {"name": "CS202", "credits": 3},
                    {"name": "CS203", "credits": 3},
                ],
                "deadlines": [
                    {"course": "CS201", "date": "2024-01-15", "type": "assignment", "priority": "high"},
                    {"course": "CS202", "date": "2024-01-15", "type": "assignment", "priority": "high"},
                    {"course": "CS203", "date": "2024-01-15", "type": "project", "priority": "high"},
                ],
                "available_hours_per_week": 35,
                "max_hours_per_day": 8,
            },
            "expected_properties": {
                "plan_created": True,
                "tasks_created": True,
                "all_deadlines_addressed": True,
            },
        },
        {
            "scenario_id": "spread_deadlines_1",
            "name": "Spread Deadlines - Throughout Week",
            "description": "Deadlines spread across the week",
            "scenario_type": "basic_planning",
            "input_data": {
                "student_id": "student_008",
                "courses": [
                    {"name": "CS301", "credits": 4},
                    {"name": "MATH301", "credits": 4},
                ],
                "deadlines": [
                    {"course": "CS301", "date": "2024-01-14", "type": "assignment", "priority": "medium"},
                    {"course": "MATH301", "date": "2024-01-16", "type": "assignment", "priority": "medium"},
                    {"course": "CS301", "date": "2024-01-18", "type": "lab", "priority": "low"},
                    {"course": "MATH301", "date": "2024-01-20", "type": "exam", "priority": "high"},
                ],
                "available_hours_per_week": 32,
                "max_hours_per_day": 7,
            },
            "expected_properties": {
                "plan_created": True,
                "tasks_created": True,
            },
        },
        {
            "scenario_id": "low_priority_1",
            "name": "Low Priority Tasks",
            "description": "Scenario with mostly low priority tasks",
            "scenario_type": "basic_planning",
            "input_data": {
                "student_id": "student_009",
                "courses": [
                    {"name": "HIST101", "credits": 3},
                    {"name": "PHIL101", "credits": 3},
                ],
                "deadlines": [
                    {"course": "HIST101", "date": "2024-01-25", "type": "reading", "priority": "low"},
                    {"course": "PHIL101", "date": "2024-01-28", "type": "discussion", "priority": "low"},
                ],
                "available_hours_per_week": 25,
                "max_hours_per_day": 5,
            },
            "expected_properties": {
                "plan_created": True,
                "tasks_created": True,
            },
        },
        {
            "scenario_id": "high_priority_1",
            "name": "High Priority Tasks - Urgent Week",
            "description": "All tasks are high priority",
            "scenario_type": "basic_planning",
            "input_data": {
                "student_id": "student_010",
                "courses": [
                    {"name": "CS401", "credits": 4},
                    {"name": "CS402", "credits": 4},
                ],
                "deadlines": [
                    {"course": "CS401", "date": "2024-01-12", "type": "final_project", "priority": "high"},
                    {"course": "CS402", "date": "2024-01-13", "type": "final_exam", "priority": "high"},
                ],
                "available_hours_per_week": 40,
                "max_hours_per_day": 10,
            },
            "expected_properties": {
                "plan_created": True,
                "tasks_created": True,
            },
        },
    ]
    
    scenarios = []
    for data in scenarios_data:
        scenario = Scenario(
            scenario_id=data["scenario_id"],
            name=data["name"],
            description=data["description"],
            input_data=data["input_data"],
            expected_properties=data["expected_properties"],
            scenario_type=data["scenario_type"],
        )
        scenarios.append(scenario)
    
    return scenarios


def load_scenarios(scenarios_path: Optional[str] = None) -> List[Scenario]:
    """
    Load scenarios from a JSON file or return defaults.
    
    Args:
        scenarios_path: Path to scenarios JSON file
        
    Returns:
        List of Scenario objects
    """
    if scenarios_path is None:
        scenarios_path = "data/evaluation/scenarios.json"
    
    scenarios_file = Path(scenarios_path)
    
    if scenarios_file.exists():
        try:
            with open(scenarios_file, "r") as f:
                data = json.load(f)
            
            scenarios = []
            for scenario_data in data.get("scenarios", []):
                scenario = Scenario(
                    scenario_id=scenario_data["scenario_id"],
                    name=scenario_data["name"],
                    description=scenario_data["description"],
                    input_data=scenario_data["input_data"],
                    expected_properties=scenario_data["expected_properties"],
                    scenario_type=scenario_data.get("scenario_type", "generic"),
                )
                scenarios.append(scenario)
            
            logger.info(f"Loaded {len(scenarios)} scenarios from {scenarios_path}")
            return scenarios
        except Exception as e:
            logger.error(f"Error loading scenarios: {e}")
    
    # Return default scenarios if file doesn't exist
    logger.info("Using default scenarios")
    return get_default_scenarios()
