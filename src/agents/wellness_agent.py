"""
Wellness Agent - Monitors workload and suggests adjustments.

The WellnessAgent analyzes study plans and tasks to detect overload,
suggest rest periods, and recommend adjustments to prevent burnout.
All LLM calls go through ADK.
"""

from typing import Optional, Dict, Any, List
import logging
import json

from ..adk_client import get_adk_client
from ..memory.memory_bank import MemoryBank
from ..models import WeeklyPlan, Constraints, WellnessReviewResult
from ..tools.wellness_tool import WellnessTool
from ..observability.logger import get_logger

logger = get_logger(__name__)


class WellnessAgent:
    """
    Wellness agent that monitors student workload and wellness using ADK.
    
    This agent:
    - Analyzes weekly plans for overload using ADK
    - Calculates workload metrics
    - Suggests rest periods and breaks
    - Recommends plan adjustments
    """
    
    def __init__(
        self,
        memory_bank: Optional[MemoryBank] = None,
        wellness_tool: Optional[WellnessTool] = None,
    ):
        """
        Initialize the WellnessAgent.
        
        Args:
            memory_bank: MemoryBank instance for student profiles
            wellness_tool: WellnessTool instance for workload analysis
        """
        self.memory_bank = memory_bank
        self.wellness_tool = wellness_tool or WellnessTool()
        
        # Initialize ADK agent
        adk_client = get_adk_client()
        self.llm_agent = adk_client.create_wellness_llm_agent(self.wellness_tool)
        
        logger.info("WellnessAgent initialized with ADK integration")
    
    async def review_and_adjust_plan(
        self,
        student_id: str,
        plan: WeeklyPlan,
        constraints: Constraints,
    ) -> WellnessReviewResult:
        """
        Review plan and provide wellness analysis using ADK.
        
        Args:
            student_id: Student identifier
            plan: Weekly study plan
            constraints: Student constraints
            
        Returns:
            WellnessReviewResult with analysis and recommendations
        """
        logger.info(f"WellnessAgent reviewing plan for student: {student_id}")
        
        # Calculate workload metrics using tool
        total_hours = plan.total_hours
        num_deadlines = len([t for t in plan.tasks if t.due_date])
        num_tasks = len(plan.tasks)
        
        workload_metrics = self.wellness_tool.calculate_workload_score(
            total_hours=total_hours,
            available_hours=constraints.available_hours_per_week,
            num_deadlines=num_deadlines,
            num_tasks=num_tasks,
        )
        
        # Build prompt for ADK agent
        prompt = self._build_wellness_prompt(
            student_id=student_id,
            plan=plan,
            constraints=constraints,
            workload_metrics=workload_metrics,
        )
        
        # Call ADK agent for detailed analysis
        try:
            response = await self.llm_agent.generate_content_async(prompt)
            wellness_analysis = self._parse_llm_response(response.text, workload_metrics)
        except Exception as e:
            logger.error(f"Error calling ADK agent: {e}")
            # Fallback to tool-based analysis
            wellness_analysis = self._create_fallback_analysis(plan, constraints, workload_metrics)
        
        # Get recommendations from tool
        recommendations = self.wellness_tool.recommend_adjustments(
            workload_analysis=workload_metrics,
            weekly_plan=plan.dict() if hasattr(plan, "dict") else plan,
        )
        
        # Suggest breaks
        suggested_breaks = self.wellness_tool.suggest_breaks(
            weekly_plan=plan.dict() if hasattr(plan, "dict") else plan,
        )
        
        # Build result
        result = WellnessReviewResult(
            workload_score=workload_metrics["workload_score"],
            intensity_score=workload_metrics["intensity_score"],
            is_overloaded=workload_metrics["is_overloaded"],
            risk_level=workload_metrics["risk_level"],
            recommendations=wellness_analysis.get("recommendations", []) + [r.get("description", "") for r in recommendations],
            suggested_breaks=suggested_breaks,
            adjusted_plan=wellness_analysis.get("adjusted_plan"),
            explanation=wellness_analysis.get("explanation", ""),
        )
        
        logger.info(f"Wellness review complete: overloaded={result.is_overloaded}, risk={result.risk_level}")
        
        return result
    
    def _build_wellness_prompt(
        self,
        student_id: str,
        plan: WeeklyPlan,
        constraints: Constraints,
        workload_metrics: Dict[str, Any],
    ) -> str:
        """Build the wellness analysis prompt for ADK agent."""
        prompt_parts = [
            "Analyze this weekly study plan for wellness and workload balance:",
            "",
            f"Student ID: {student_id}",
            "",
            "WEEKLY PLAN:",
            f"- Total hours: {plan.total_hours}",
            f"- Number of tasks: {len(plan.tasks)}",
            f"- Number of deadlines: {len([t for t in plan.tasks if t.due_date])}",
            "",
            "CONSTRAINTS:",
            f"- Available hours per week: {constraints.available_hours_per_week}",
            f"- Max hours per day: {constraints.max_hours_per_day or 'No limit'}",
            f"- Rest days: {constraints.rest_days or 'None'}",
            "",
            "WORKLOAD METRICS:",
            f"- Workload score: {workload_metrics['workload_score']:.2f}",
            f"- Intensity score: {workload_metrics['intensity_score']:.2f}",
            f"- Risk level: {workload_metrics['risk_level']}",
            f"- Is overloaded: {workload_metrics['is_overloaded']}",
            "",
            "TASKS:",
        ]
        
        for task in plan.tasks[:10]:  # Limit to first 10 tasks
            prompt_parts.append(
                f"- {task.description} ({task.course or 'N/A'}) - Priority: {task.priority}, "
                f"Due: {task.due_date or 'N/A'}, Hours: {task.estimated_hours or 'N/A'}"
            )
        
        prompt_parts.extend([
            "",
            "ANALYSIS REQUIRED:",
            "1. Assess if the plan is sustainable",
            "2. Identify overload risks",
            "3. Suggest specific adjustments (which tasks to move/deprioritize)",
            "4. Recommend rest periods",
            "5. Provide natural language explanation",
            "",
            "OUTPUT FORMAT (JSON):",
            "{",
            '  "recommendations": ["...", "..."],',
            '  "explanation": "Detailed explanation of wellness analysis",',
            '  "adjusted_plan": null  // Optional: adjusted plan if needed',
            "}",
        ])
        
        return "\n".join(prompt_parts)
    
    def _parse_llm_response(
        self,
        response_text: str,
        workload_metrics: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Parse LLM response into wellness analysis."""
        try:
            # Extract JSON from response
            if "```json" in response_text:
                json_start = response_text.find("```json") + 7
                json_end = response_text.find("```", json_start)
                response_text = response_text[json_start:json_end].strip()
            elif "```" in response_text:
                json_start = response_text.find("```") + 3
                json_end = response_text.find("```", json_start)
                response_text = response_text[json_start:json_end].strip()
            
            analysis = json.loads(response_text)
            return analysis
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse LLM response as JSON: {e}")
            # Extract explanation from text
            explanation = response_text[:500]  # First 500 chars
            return {
                "recommendations": [],
                "explanation": explanation,
                "adjusted_plan": None,
            }
    
    def _create_fallback_analysis(
        self,
        plan: WeeklyPlan,
        constraints: Constraints,
        workload_metrics: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Create fallback analysis if LLM fails."""
        recommendations = []
        
        if workload_metrics["is_overloaded"]:
            recommendations.append("Reduce total study hours to fit within available time")
            recommendations.append("Consider extending deadlines or reducing scope")
        
        if workload_metrics["risk_level"] in ["high", "critical"]:
            recommendations.append("Add more rest periods throughout the week")
            recommendations.append("Prioritize high-priority tasks and defer low-priority ones")
        
        explanation = (
            f"Workload analysis shows a {workload_metrics['risk_level']} risk level. "
            f"Total hours ({plan.total_hours}) vs available ({constraints.available_hours_per_week}) "
            f"indicates {'overload' if workload_metrics['is_overloaded'] else 'manageable workload'}."
        )
        
        return {
            "recommendations": recommendations,
            "explanation": explanation,
            "adjusted_plan": None,
        }
