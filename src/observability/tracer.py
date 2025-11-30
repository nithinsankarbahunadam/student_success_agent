"""
Tracing for agent and tool call tracking.

Tracks the flow of requests through agents and tools with timestamps
for performance analysis and debugging.
"""

from typing import Dict, Any, Optional, List
from datetime import datetime
import uuid
import logging

logger = logging.getLogger(__name__)


class Tracer:
    """
    Tracer for tracking agent and tool calls within missions.
    
    Each mission (e.g., "plan my week") gets a trace ID and records:
    - Which agents were called
    - Which tools were used
    - Timestamps for each operation
    - Duration of operations
    """
    
    def __init__(self, enabled: bool = True):
        """
        Initialize the Tracer.
        
        Args:
            enabled: Whether tracing is enabled
        """
        self.enabled = enabled
        self.traces: Dict[str, Dict[str, Any]] = {}
        logger.info(f"Tracer initialized (enabled={enabled})")
    
    def start_mission(
        self,
        mission_type: str,
        session_id: str,
        user_input: Optional[str] = None,
    ) -> str:
        """
        Start a new mission trace.
        
        Args:
            mission_type: Type of mission (e.g., "plan_week", "create_task")
            session_id: Session identifier
            user_input: Optional user input that triggered the mission
            
        Returns:
            Trace ID string
        """
        if not self.enabled:
            return ""
        
        trace_id = str(uuid.uuid4())
        
        trace = {
            "trace_id": trace_id,
            "mission_type": mission_type,
            "session_id": session_id,
            "user_input": user_input,
            "started_at": datetime.now().isoformat(),
            "agent_calls": [],
            "tool_calls": [],
            "completed": False,
            "completed_at": None,
        }
        
        self.traces[trace_id] = trace
        logger.info(f"Mission started: {trace_id} ({mission_type})")
        
        return trace_id
    
    def record_agent_call(
        self,
        trace_id: str,
        agent_name: str,
        input_data: Optional[Dict[str, Any]] = None,
        output_data: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Record an agent call in the trace.
        
        Args:
            trace_id: Trace identifier
            agent_name: Name of the agent (e.g., "PlannerAgent")
            input_data: Optional input data
            output_data: Optional output data
        """
        if not self.enabled or not trace_id:
            return
        
        trace = self.traces.get(trace_id)
        if not trace:
            logger.warning(f"Trace not found: {trace_id}")
            return
        
        agent_call = {
            "agent_name": agent_name,
            "timestamp": datetime.now().isoformat(),
            "input_data": input_data,
            "output_data": output_data,
        }
        
        trace["agent_calls"].append(agent_call)
        logger.debug(f"Agent call recorded: {agent_name} in {trace_id}")
    
    def record_tool_call(
        self,
        trace_id: str,
        tool_name: str,
        function_name: str,
        parameters: Optional[Dict[str, Any]] = None,
        result: Optional[Any] = None,
        duration_ms: Optional[float] = None,
    ) -> None:
        """
        Record a tool call in the trace.
        
        Args:
            trace_id: Trace identifier
            tool_name: Name of the tool (e.g., "TaskTool")
            function_name: Function name called
            parameters: Tool parameters
            result: Tool result
            duration_ms: Duration in milliseconds
        """
        if not self.enabled or not trace_id:
            return
        
        trace = self.traces.get(trace_id)
        if not trace:
            logger.warning(f"Trace not found: {trace_id}")
            return
        
        tool_call = {
            "tool_name": tool_name,
            "function_name": function_name,
            "timestamp": datetime.now().isoformat(),
            "parameters": parameters,
            "result": result,
            "duration_ms": duration_ms,
        }
        
        trace["tool_calls"].append(tool_call)
        logger.debug(f"Tool call recorded: {tool_name}.{function_name} in {trace_id}")
    
    def complete_mission(
        self,
        trace_id: str,
        success: bool = True,
        error: Optional[str] = None,
    ) -> None:
        """
        Mark a mission as completed.
        
        Args:
            trace_id: Trace identifier
            success: Whether the mission succeeded
            error: Optional error message
        """
        if not self.enabled or not trace_id:
            return
        
        trace = self.traces.get(trace_id)
        if not trace:
            logger.warning(f"Trace not found: {trace_id}")
            return
        
        trace["completed"] = True
        trace["completed_at"] = datetime.now().isoformat()
        trace["success"] = success
        if error:
            trace["error"] = error
        
        logger.info(f"Mission completed: {trace_id} (success={success})")
    
    def get_trace(self, trace_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a trace by ID.
        
        Args:
            trace_id: Trace identifier
            
        Returns:
            Trace dictionary or None
        """
        return self.traces.get(trace_id)
    
    def get_traces_for_session(self, session_id: str) -> List[Dict[str, Any]]:
        """
        Get all traces for a session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            List of trace dictionaries
        """
        return [
            trace
            for trace in self.traces.values()
            if trace.get("session_id") == session_id
        ]

