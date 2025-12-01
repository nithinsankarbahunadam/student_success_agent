"""
Wellness Agent - Monitors workload and suggests adjustments.

The WellnessAgent analyzes study plans and tasks to detect overload,
suggest rest periods, and recommend adjustments to prevent burnout.
All LLM calls go through ADK.
"""

from typing import Optional, Dict, Any, List
import json
from pydantic import ValidationError

from ..adk_client import get_adk_client
from ..memory.memory_bank import MemoryBank
from ..models import WeeklyPlan, Constraints, WellnessReviewResult
from ..tools.wellness_tool import WellnessTool
from ..observability.logger import get_logger
from ..observability.tracer import Tracer
from ..observability.metrics import Metrics
import time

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
        tracer: Optional[Tracer] = None,
        metrics: Optional[Metrics] = None,
    ) -> None:
        """
        Initialize the WellnessAgent.
        
        Args:
            memory_bank: MemoryBank instance for student profiles
            wellness_tool: WellnessTool instance for workload analysis
            tracer: Optional Tracer for observability
            metrics: Optional Metrics for observability
        """
        self.memory_bank = memory_bank
        self.wellness_tool = wellness_tool or WellnessTool()
        self.tracer = tracer
        self.metrics = metrics
        
        # Initialize ADK agent
        adk_client = get_adk_client()
        self.llm_agent = adk_client.create_wellness_llm_agent(self.wellness_tool)
        
        logger.info("WellnessAgent initialized with ADK integration")
    
    async def review_and_adjust_plan(
        self,
        student_id: str,
        plan: WeeklyPlan,
        constraints: Constraints,
        trace_id: Optional[str] = None,
    ) -> WellnessReviewResult:
        """
        Review plan and provide wellness analysis using ADK.
        
        Args:
            student_id: Student identifier
            plan: Weekly study plan
            constraints: Student constraints
            trace_id: Optional trace identifier for observability
            
        Returns:
            WellnessReviewResult with analysis and recommendations
        """
        start_time = time.time()
        logger.info(
            "Wellness review started",
            student_id=student_id,
            total_hours=plan.total_hours,
            tasks_count=len(plan.tasks),
            trace_id=trace_id,
        )
        
        # Record agent call in trace
        if self.tracer and trace_id:
            self.tracer.record_agent_call(
                trace_id,
                "WellnessAgent",
                input_data={
                    "student_id": student_id,
                    "total_hours": plan.total_hours,
                    "tasks_count": len(plan.tasks),
                },
            )
        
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
        
        logger.debug(
            "Workload metrics calculated",
            student_id=student_id,
            workload_score=workload_metrics.get("workload_score"),
            risk_level=workload_metrics.get("risk_level"),
            is_overloaded=workload_metrics.get("is_overloaded"),
            trace_id=trace_id,
        )
        
        # Build prompt for ADK agent
        prompt = self._build_wellness_prompt(
            student_id=student_id,
            plan=plan,
            constraints=constraints,
            workload_metrics=workload_metrics,
        )
        
        # Call ADK agent for detailed analysis
        llm_start = time.time()
        try:
            response = await self.llm_agent.generate_content_async(prompt)
            llm_duration_ms = (time.time() - llm_start) * 1000
            wellness_analysis = self._parse_llm_response(response.text, workload_metrics)
            
            logger.info(
                "LLM wellness analysis completed",
                student_id=student_id,
                duration_ms=round(llm_duration_ms, 2),
                trace_id=trace_id,
            )
            
            if self.metrics:
                self.metrics.record_agent_latency("WellnessAgent", llm_duration_ms)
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
            # Fallback to tool-based analysis
            wellness_analysis = self._create_fallback_analysis(plan, constraints, workload_metrics)
            
            if self.metrics:
                self.metrics.increment_counter("wellness_agent_errors")
        
        # Get recommendations from tool
        recommendations = self.wellness_tool.recommend_adjustments(
            workload_analysis=workload_metrics,
            weekly_plan=plan.dict() if hasattr(plan, "dict") else plan,
        )
        
        # Suggest breaks
        suggested_breaks = self.wellness_tool.suggest_breaks(
            weekly_plan=plan.dict() if hasattr(plan, "dict") else plan,
        )
        
        # Build result with strict schema but graceful fallback
        try:
            result = WellnessReviewResult(
                workload_score=workload_metrics["workload_score"],
                intensity_score=workload_metrics["intensity_score"],
                is_overloaded=workload_metrics["is_overloaded"],
                risk_level=workload_metrics["risk_level"],
                recommendations=wellness_analysis.get("recommendations", []) + [
                    r.get("description", "") for r in recommendations
                ],
                suggested_breaks=suggested_breaks,
                adjusted_plan=wellness_analysis.get("adjusted_plan"),
                explanation=wellness_analysis.get("explanation", ""),
            )
        except ValidationError as e:
            # If the LLM-adjusted plan doesn't match the schema,
            # log and fall back to `adjusted_plan=None` so the mission
            # still returns a wellness summary instead of failing.
            logger.error(
                "Failed to validate WellnessReviewResult, using fallback adjusted_plan=None",
                student_id=student_id,
                error=str(e),
                exc_info=True,
            )

            result = WellnessReviewResult(
                workload_score=workload_metrics["workload_score"],
                intensity_score=workload_metrics["intensity_score"],
                is_overloaded=workload_metrics["is_overloaded"],
                risk_level=workload_metrics["risk_level"],
                recommendations=wellness_analysis.get("recommendations", []) + [
                    r.get("description", "") for r in recommendations
                ],
                suggested_breaks=suggested_breaks,
                adjusted_plan=None,
                explanation=(
                    wellness_analysis.get("explanation", "")
                    + "\n\n[Note: In this run, the LLM's adjusted plan did not "
                      "match the strict schema, so the original plan was kept "
                      "and only the wellness insights were applied.]"
                ),
            )
        
        total_duration_ms = (time.time() - start_time) * 1000
        
        logger.info(
            "Wellness review complete",
            student_id=student_id,
            is_overloaded=result.is_overloaded,
            risk_level=result.risk_level,
            recommendations_count=len(result.recommendations),
            duration_ms=round(total_duration_ms, 2),
            trace_id=trace_id,
        )
        
        # Record metrics
        if self.metrics:
            self.metrics.record_agent_latency("WellnessAgent.review_and_adjust_plan", total_duration_ms)
            if result.is_overloaded:
                self.metrics.increment_counter("plan_overloads_detected")
        
        # Record agent call output in trace
        if self.tracer and trace_id:
            self.tracer.record_agent_call(
                trace_id,
                "WellnessAgent",
                output_data={
                    "is_overloaded": result.is_overloaded,
                    "risk_level": result.risk_level,
                    "recommendations_count": len(result.recommendations),
                },
            )
        
        return result
    
    def _build_wellness_prompt(
        self,
        student_id: str,
        plan: WeeklyPlan,
        constraints: Constraints,
        workload_metrics: Dict[str, Any],
    ) -> str:
        """
        Build the wellness analysis prompt for ADK agent.
        
        Constructs a comprehensive prompt for wellness analysis including:
        - Weekly plan details (hours, tasks, deadlines)
        - Student constraints
        - Calculated workload metrics
        - Task breakdown
        
        Args:
            student_id: Student identifier
            plan: Weekly study plan to analyze
            constraints: Student constraints and preferences
            workload_metrics: Pre-calculated workload metrics from WellnessTool
            
        Returns:
            Formatted prompt string for ADK wellness agent
        """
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
        """
        Parse LLM response into wellness analysis.
        
        Extracts JSON from markdown code blocks and validates structure.
        Falls back to text extraction if JSON parsing fails.
        
        Args:
            response_text: Raw response text from ADK agent
            workload_metrics: Pre-calculated workload metrics (unused but kept for consistency)
            
        Returns:
            Dictionary with recommendations, explanation, and optional adjusted_plan
        """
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
        """
        Create fallback analysis if LLM fails.
        
        Generates basic recommendations based on workload metrics.
        Used when ADK agent call fails or returns invalid response.
        
        Args:
            plan: Weekly study plan
            constraints: Student constraints
            workload_metrics: Calculated workload metrics
            
        Returns:
            Dictionary with basic recommendations and explanation
        """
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
