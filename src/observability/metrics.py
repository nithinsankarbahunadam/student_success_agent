"""
Metrics collection for the Student Success CoPilot.

Tracks metrics such as:
- tasks_created_per_session
- plan_adjustments
- avg_agent_latency_ms
- tool_error_rate
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)


class Metrics:
    """
    Metrics collector for tracking system performance and usage.
    
    Tracks counters, averages, and rates for observability.
    """
    
    def __init__(self):
        """Initialize the Metrics collector."""
        self.counters: Dict[str, int] = defaultdict(int)
        self.histograms: Dict[str, List[float]] = defaultdict(list)
        self.timestamps: Dict[str, List[datetime]] = defaultdict(list)
        
        logger.info("Metrics initialized")
    
    def increment_counter(self, metric_name: str, value: int = 1) -> None:
        """
        Increment a counter metric.
        
        Args:
            metric_name: Name of the metric
            value: Value to increment by (default: 1)
        """
        self.counters[metric_name] += value
        logger.debug(f"Counter incremented: {metric_name} += {value}")
    
    def record_value(self, metric_name: str, value: float) -> None:
        """
        Record a value for histogram/average calculation.
        
        Args:
            metric_name: Name of the metric
            value: Value to record
        """
        self.histograms[metric_name].append(value)
        logger.debug(f"Value recorded: {metric_name} = {value}")
    
    def record_timing(self, metric_name: str, duration_ms: float) -> None:
        """
        Record a timing metric in milliseconds.
        
        Args:
            metric_name: Name of the timing metric
            duration_ms: Duration in milliseconds
        """
        self.record_value(metric_name, duration_ms)
    
    def get_counter(self, metric_name: str) -> int:
        """
        Get the current value of a counter.
        
        Args:
            metric_name: Name of the metric
            
        Returns:
            Counter value
        """
        return self.counters.get(metric_name, 0)
    
    def get_average(self, metric_name: str) -> float:
        """
        Get the average value for a metric.
        
        Args:
            metric_name: Name of the metric
            
        Returns:
            Average value, or 0.0 if no values recorded
        """
        values = self.histograms.get(metric_name, [])
        if not values:
            return 0.0
        return sum(values) / len(values)
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """
        Get a summary of all metrics.
        
        Returns:
            Dictionary with metric summaries
        """
        summary = {
            "counters": dict(self.counters),
            "averages": {},
            "totals": {},
        }
        
        for metric_name, values in self.histograms.items():
            summary["averages"][metric_name] = self.get_average(metric_name)
            summary["totals"][metric_name] = len(values)
        
        return summary
    
    # Convenience methods for common metrics
    def record_task_created(self, session_id: str) -> None:
        """Record a task creation event."""
        self.increment_counter("tasks_created_total")
        self.increment_counter(f"tasks_created_session_{session_id}")
    
    def record_plan_adjustment(self) -> None:
        """Record a plan adjustment event."""
        self.increment_counter("plan_adjustments_total")
    
    def record_agent_latency(self, agent_name: str, latency_ms: float) -> None:
        """Record agent latency."""
        self.record_timing(f"agent_latency_{agent_name}", latency_ms)
        self.record_timing("agent_latency_all", latency_ms)
    
    def record_tool_error(self, tool_name: str) -> None:
        """Record a tool error."""
        self.increment_counter("tool_errors_total")
        self.increment_counter(f"tool_errors_{tool_name}")
    
    def get_tool_error_rate(self, tool_name: Optional[str] = None) -> float:
        """
        Calculate tool error rate.
        
        Args:
            tool_name: Optional tool name for specific error rate
            
        Returns:
            Error rate (errors per total calls) - simplified calculation
        """
        if tool_name:
            errors = self.get_counter(f"tool_errors_{tool_name}")
            # This is simplified - would need total calls tracked separately
            return errors / max(self.get_counter("tool_calls_total"), 1)
        
        errors = self.get_counter("tool_errors_total")
        return errors / max(self.get_counter("tool_calls_total"), 1)

