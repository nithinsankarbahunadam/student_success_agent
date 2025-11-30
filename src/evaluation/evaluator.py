"""
Evaluation engine for running golden scenarios.

Supports both rule-based evaluation and LM-as-judge evaluation using ADK.
All LLM calls go through ADK.
"""

from typing import Dict, Any, List, Optional, Callable, Awaitable
from pathlib import Path
import json

from .scenarios import Scenario, load_scenarios
from ..adk_client import get_adk_client
from ..models import EvaluationResult
from ..observability.logger import get_logger

logger = get_logger(__name__)


class Evaluator:
    """
    Evaluator for running scenarios and assessing quality.
    
    Can evaluate using:
    - Rule-based checks (property validation)
    - LM-as-judge (using ADK agent to evaluate)
    """
    
    def __init__(
        self,
        use_lm_judge: bool = False,
        model: Optional[str] = None,
    ) -> None:
        """
        Initialize the Evaluator.
        
        Args:
            use_lm_judge: Whether to use LM-as-judge evaluation
            model: Model to use for LM-as-judge (if enabled)
        """
        self.use_lm_judge = use_lm_judge
        self.model = model or "gemini-1.5-pro"
        
        # Initialize ADK agent for LM-as-judge if enabled
        self.llm_judge_agent = None
        if use_lm_judge:
            adk_client = get_adk_client()
            self.llm_judge_agent = adk_client.create_evaluator_llm_agent()
        
        logger.info(f"Evaluator initialized (use_lm_judge={use_lm_judge})")
    
    async def evaluate_scenario(
        self,
        scenario: Scenario,
        system_runner: Callable[[Dict[str, Any]], Awaitable[Dict[str, Any]]],
    ) -> EvaluationResult:
        """
        Evaluate a single scenario.
        
        Args:
            scenario: Scenario to evaluate
            system_runner: Function that runs the system with scenario input
            
        Returns:
            EvaluationResult object
        """
        import time
        start_time = time.time()
        
        logger.info(
            "Evaluating scenario",
            scenario_id=scenario.scenario_id,
            scenario_name=scenario.name,
            scenario_type=scenario.scenario_type,
        )
        
        try:
            # Run the system with scenario input
            system_start = time.time()
            result = await system_runner(scenario.input_data)
            system_duration_ms = (time.time() - system_start) * 1000
            
            logger.debug(
                "System execution completed",
                scenario_id=scenario.scenario_id,
                duration_ms=round(system_duration_ms, 2),
            )
            
            # Evaluate using rule-based or LM-as-judge
            eval_start = time.time()
            if self.use_lm_judge and self.llm_judge_agent:
                evaluation = await self._evaluate_with_lm(scenario, result)
            else:
                evaluation = self._evaluate_rule_based(scenario, result)
            eval_duration_ms = (time.time() - eval_start) * 1000
            
            evaluation.scenario_id = scenario.scenario_id
            evaluation.scenario_name = scenario.name
            evaluation.success = evaluation.passed
            
            total_duration_ms = (time.time() - start_time) * 1000
            
            logger.info(
                "Scenario evaluation completed",
                scenario_id=scenario.scenario_id,
                scenario_name=scenario.name,
                passed=evaluation.passed,
                evaluation_method=evaluation.evaluation_method,
                system_duration_ms=round(system_duration_ms, 2),
                eval_duration_ms=round(eval_duration_ms, 2),
                total_duration_ms=round(total_duration_ms, 2),
                checks_passed=sum(1 for v in evaluation.checks.values() if v),
                checks_total=len(evaluation.checks),
            )
            
            return evaluation
        
        except Exception as e:
            total_duration_ms = (time.time() - start_time) * 1000
            logger.error(
                "Error evaluating scenario",
                scenario_id=scenario.scenario_id,
                scenario_name=scenario.name,
                error=str(e),
                duration_ms=round(total_duration_ms, 2),
                exc_info=True,
            )
            return EvaluationResult(
                scenario_id=scenario.scenario_id,
                scenario_name=scenario.name,
                success=False,
                passed=False,
                checks={},
                evaluation_method="error",
                error=str(e),
            )
    
    def _evaluate_rule_based(
        self,
        scenario: Scenario,
        result: Dict[str, Any],
    ) -> EvaluationResult:
        """
        Evaluate using rule-based property checks.
        
        Args:
            scenario: Scenario with expected properties
            result: System result
            
        Returns:
            EvaluationResult object
        """
        expected = scenario.expected_properties
        checks = {}
        all_passed = True
        
        # Check plan_created
        if "plan_created" in expected:
            plan_created = result.get("plan") is not None
            checks["plan_created"] = plan_created
            if expected["plan_created"] != plan_created:
                all_passed = False
        
        # Check tasks_created
        if "tasks_created" in expected:
            tasks_created = len(result.get("tasks", [])) > 0
            checks["tasks_created"] = tasks_created
            if expected["tasks_created"] != tasks_created:
                all_passed = False
        
        # Check total_hours range
        if "total_hours" in expected:
            total_hours = result.get("plan", {}).get("total_hours", 0)
            hour_range = expected["total_hours"]
            hour_check = (
                hour_range.get("min", 0) <= total_hours <= hour_range.get("max", float("inf"))
            )
            checks["total_hours"] = hour_check
            if not hour_check:
                all_passed = False
        
        # Check overload_detected
        if "overload_detected" in expected:
            overload_detected = result.get("wellness_analysis", {}).get("is_overloaded", False)
            checks["overload_detected"] = overload_detected
            if expected["overload_detected"] != overload_detected:
                all_passed = False
        
        return EvaluationResult(
            scenario_id=scenario.scenario_id,
            scenario_name=scenario.name,
            success=all_passed,
            passed=all_passed,
            checks=checks,
            evaluation_method="rule_based",
        )
    
    async def _evaluate_with_lm(
        self,
        scenario: Scenario,
        result: Dict[str, Any],
    ) -> EvaluationResult:
        """
        Evaluate using LM-as-judge via ADK.
        
        Args:
            scenario: Scenario with expected properties
            result: System result
            
        Returns:
            EvaluationResult object
        """
        if not self.llm_judge_agent:
            logger.warning("LM-as-judge agent not available, falling back to rule-based")
            return self._evaluate_rule_based(scenario, result)
        
        # Build evaluation prompt
        prompt = self._build_evaluation_prompt(scenario, result)
        
        try:
            # Call ADK agent
            response = await self.llm_judge_agent.generate_content_async(prompt)
            evaluation_data = self._parse_evaluation_response(response.text)
            
            # Combine with rule-based checks
            rule_based = self._evaluate_rule_based(scenario, result)
            
            return EvaluationResult(
                scenario_id=scenario.scenario_id,
                scenario_name=scenario.name,
                success=evaluation_data.get("overall_pass", rule_based.passed),
                passed=evaluation_data.get("overall_pass", rule_based.passed),
                checks=rule_based.checks,
                evaluation_method="lm_as_judge",
                score=evaluation_data.get("score"),
                feedback=evaluation_data.get("feedback"),
            )
        except Exception as e:
            logger.error(f"Error in LM-as-judge evaluation: {e}")
            return self._evaluate_rule_based(scenario, result)
    
    def _build_evaluation_prompt(
        self,
        scenario: Scenario,
        result: Dict[str, Any],
    ) -> str:
        """Build the evaluation prompt for LM-as-judge."""
        prompt_parts = [
            "Evaluate the following agent output against the scenario requirements:",
            "",
            "SCENARIO:",
            f"Name: {scenario.name}",
            f"Description: {scenario.description}",
            f"Type: {scenario.scenario_type}",
            "",
            "EXPECTED PROPERTIES:",
            json.dumps(scenario.expected_properties, indent=2),
            "",
            "ACTUAL OUTPUT:",
            json.dumps(result, indent=2),
            "",
            "EVALUATION CRITERIA:",
            "1. Coverage: Does the output address all goals and requirements?",
            "2. Feasibility: Is the plan feasible given the constraints?",
            "3. Clarity: Is the explanation clear and helpful?",
            "4. Completeness: Are all expected properties present?",
            "",
            "OUTPUT FORMAT (JSON):",
            "{",
            '  "overall_pass": true/false,',
            '  "score": 0-100,',
            '  "feedback": "Detailed feedback on quality and areas for improvement"',
            "}",
        ]
        
        return "\n".join(prompt_parts)
    
    def _parse_evaluation_response(self, response_text: str) -> Dict[str, Any]:
        """Parse LM-as-judge response."""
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
            
            evaluation = json.loads(response_text)
            return evaluation
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse evaluation response: {e}")
            # Extract feedback from text
            feedback = response_text[:500]
            return {
                "overall_pass": False,
                "score": 50,
                "feedback": feedback,
            }
    
    async def evaluate_all(
        self,
        scenarios: Optional[List[Scenario]] = None,
        system_runner: Optional[Callable[[Dict[str, Any]], Awaitable[Dict[str, Any]]]] = None,
        output_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Evaluate all scenarios.
        
        Args:
            scenarios: List of scenarios (if None, loads from default path)
            system_runner: Function that runs the system
            output_path: Optional path to save results
            
        Returns:
            Dictionary with overall evaluation results
        """
        if scenarios is None:
            scenarios = load_scenarios()
        
        if not scenarios:
            logger.warning("No scenarios to evaluate")
            return {"total": 0, "passed": 0, "failed": 0}
        
        results = []
        passed = 0
        failed = 0
        
        import time
        eval_start_time = time.time()
        
        logger.info(
            "Starting batch evaluation",
            scenarios_count=len(scenarios),
            use_lm_judge=self.use_lm_judge,
        )
        
        print("\n" + "="*80)
        print("EVALUATION RESULTS")
        print("="*80)
        print(f"{'Scenario ID':<30} {'Name':<35} {'Status':<10}")
        print("-"*80)
        
        for scenario in scenarios:
            result = await self.evaluate_scenario(scenario, system_runner)
            result_dict = result.dict() if hasattr(result, "dict") else {
                "scenario_id": result.scenario_id,
                "scenario_name": result.scenario_name,
                "success": result.success,
                "passed": result.passed,
            }
            results.append(result_dict)
            
            status = "✓ PASS" if result.success else "✗ FAIL"
            print(f"{scenario.scenario_id:<30} {scenario.name[:34]:<35} {status:<10}")
            
            if result.success:
                passed += 1
            else:
                failed += 1
        
        pass_rate = passed / len(scenarios) if scenarios else 0.0
        total_duration_ms = (time.time() - eval_start_time) * 1000
        
        print("-"*80)
        print(f"Total: {len(scenarios)} | Passed: {passed} | Failed: {failed} | Pass Rate: {pass_rate:.1%}")
        print("="*80)
        
        summary = {
            "total": len(scenarios),
            "passed": passed,
            "failed": failed,
            "pass_rate": pass_rate,
            "results": results,
        }
        
        logger.info(
            "Batch evaluation completed",
            total=len(scenarios),
            passed=passed,
            failed=failed,
            pass_rate=f"{pass_rate:.1%}",
            duration_ms=round(total_duration_ms, 2),
            duration_seconds=round(total_duration_ms / 1000, 2),
        )
        
        if output_path:
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, "w") as f:
                json.dump(summary, f, indent=2)
            logger.info(
                "Evaluation results saved",
                output_path=output_path,
                results_count=len(results),
            )
        
        return summary


async def create_system_runner(
    coordinator: Any,
) -> Callable[[Dict[str, Any]], Awaitable[Dict[str, Any]]]:
    """
    Create a system runner function for evaluation.
    
    Args:
        coordinator: CoordinatorAgent instance
        
    Returns:
        Async function that runs the system with input data
    """
    async def system_runner(input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run the system with scenario input data.
        
        Args:
            input_data: Scenario input data
            
        Returns:
            System result dictionary
        """
        student_id = input_data.get("student_id", "eval_student")
        
        # Build goals and constraints
        from ..models import WeeklyGoals, Constraints
        
        goals = WeeklyGoals(
            courses=input_data.get("courses", []),
            deadlines=input_data.get("deadlines", []),
        )
        
        constraints = Constraints(
            available_hours_per_week=input_data.get("available_hours_per_week", 40),
            max_hours_per_day=input_data.get("max_hours_per_day"),
            rest_days=input_data.get("rest_days"),
        )
        
        payload = {
            "goals": goals.dict(),
            "constraints": constraints.dict(),
            "term": "eval",
            "week_number": 1,
        }
        
        result = await coordinator.run_mission(
            student_id=student_id,
            mission="plan_week",
            payload=payload,
        )
        
        return result
    
    return system_runner


if __name__ == "__main__":
    """
    Run evaluation when executed directly.
    """
    import asyncio
    from ..system import create_system
    from .scenarios import load_scenarios
    
    async def main():
        print("Initializing system...")
        coordinator = create_system()
        
        print("Loading scenarios...")
        scenarios = load_scenarios()
        
        print(f"Running evaluation on {len(scenarios)} scenarios...")
        evaluator = Evaluator(use_lm_judge=False)  # Use rule-based by default
        
        system_runner = await create_system_runner(coordinator)
        
        summary = await evaluator.evaluate_all(
            scenarios=scenarios,
            system_runner=system_runner,
            output_path="data/evaluation/results.json",
        )
        
        print(f"\nEvaluation complete. Pass rate: {summary['pass_rate']:.1%}")
    
    asyncio.run(main())
