"""
System initialization - Creates and wires all components together.

This module provides a factory function to create a fully configured
multi-agent system with all dependencies wired.
"""

from typing import Optional
import os

from .agents.coordinator_agent import CoordinatorAgent
from .agents.planner_agent import PlannerAgent
from .agents.task_agent import TaskAgent
from .agents.wellness_agent import WellnessAgent
from .tools.task_tool import TaskTool
from .tools.calendar_tool import CalendarTool
from .tools.wellness_tool import WellnessTool
from .memory.memory_bank import MemoryBank
from .memory.session_manager import SessionManager
from .observability.tracer import Tracer
from .observability.metrics import Metrics
from .observability.logger import setup_logger, get_logger

logger = get_logger(__name__)


def create_system(
    storage_dir: Optional[str] = None,
    enable_tracing: bool = True,
    enable_metrics: bool = True,
) -> CoordinatorAgent:
    """
    Create a fully configured multi-agent system.
    
    Args:
        storage_dir: Base directory for data storage
        enable_tracing: Whether to enable request tracing
        enable_metrics: Whether to enable metrics collection
        
    Returns:
        Configured CoordinatorAgent instance
    """
    # Set up logging
    log_level = os.getenv("LOG_LEVEL", "INFO")
    log_file = os.getenv("LOG_FILE", "logs/app.log")
    setup_logger(log_level=log_level, log_file=log_file)
    
    # Initialize storage
    if storage_dir is None:
        storage_dir = "data"
    
    # Initialize memory components
    memory_bank = MemoryBank(storage_dir=f"{storage_dir}/students")
    session_manager = SessionManager(
        storage_dir=f"{storage_dir}/sessions",
        expiry_hours=int(os.getenv("SESSION_EXPIRY_HOURS", "168")),
    )
    
    # Initialize observability
    tracer = Tracer(enabled=enable_tracing and os.getenv("ENABLE_TRACING", "true").lower() == "true")
    metrics = Metrics()
    
    # Initialize tools
    task_tool = TaskTool(storage_path=f"{storage_dir}/tasks.json")
    calendar_tool = CalendarTool(storage_path=f"{storage_dir}/calendar.json")
    wellness_tool = WellnessTool()
    
    # Initialize agents
    planner_agent = PlannerAgent(
        memory_bank=memory_bank,
        session_manager=session_manager,
        calendar_tool=calendar_tool,
        tracer=tracer,
        metrics=metrics,
    )
    
    task_agent = TaskAgent(
        task_tool=task_tool,
        tracer=tracer,
        metrics=metrics,
        use_llm_for_prioritization=False,  # Can be enabled if needed
    )
    
    wellness_agent = WellnessAgent(
        memory_bank=memory_bank,
        wellness_tool=wellness_tool,
        tracer=tracer,
        metrics=metrics,
    )
    
    # Initialize coordinator
    coordinator = CoordinatorAgent(
        planner_agent=planner_agent,
        task_agent=task_agent,
        wellness_agent=wellness_agent,
        session_manager=session_manager,
        memory_bank=memory_bank,
        tracer=tracer,
        metrics=metrics,
    )
    
    logger.info("System initialized successfully")
    
    return coordinator

