"""
ADK Client - Central configuration for Google Agent Development Kit.

This module provides a centralized way to initialize and configure ADK agents
for use throughout the system. All LLM calls MUST go through ADK.
"""

import os
from typing import Optional, Any, List, TYPE_CHECKING
from dotenv import load_dotenv

if TYPE_CHECKING:
    from google.genai import Client as ADKClient

# Load environment variables
load_dotenv()

from .observability.logger import get_logger

logger = get_logger(__name__)

# ADK imports - using latest stable ADK-Python API
try:
    from google.genai import Client
    from google.genai.types import Tool, FunctionDeclaration, Schema, Type
    ADK_AVAILABLE = True
except ImportError:
    logger.warning(
        "ADK (google-genai) not available. Install with: pip install google-genai[agent-builder]"
    )
    ADK_AVAILABLE = False
    Client = None
    Tool = None
    FunctionDeclaration = None
    Schema = None
    Type = None


class ADKLLMAgent:
    """
    Wrapper for ADK LLM agent that provides a consistent interface.
    
    All LLM calls go through this wrapper to ensure ADK compliance.
    """
    
    def __init__(
        self,
        client: Any,
        model_name: str,
        system_prompt: Optional[str] = None,
        tools: Optional[List[Any]] = None,
        temperature: Optional[float] = None,
    ) -> None:
        """
        Initialize the ADK LLM agent wrapper.
        
        Args:
            client: ADK Client instance
            model_name: Model name to use
            system_prompt: Optional system prompt
            tools: Optional list of tools
            temperature: Optional temperature setting
        """
        self.client = client
        self.model_name = model_name
        self.system_prompt = system_prompt
        self.tools = tools or []
        self.temperature = temperature
    
    async def generate_content_async(self, prompt: str) -> Any:
        """
        Generate content using ADK asynchronously.
        
        Args:
            prompt: Input prompt text
            
        Returns:
            Response object with .text attribute containing the generated content
        """
        import asyncio
        
        # TODO: Confirm ADK API shape here against official docs
        # Using ADK client's generate_content method with proper configuration
        # This wraps ADK calls to ensure all LLM interactions go through ADK
        config = {
            "temperature": self.temperature,
        }
        
        if self.system_prompt:
            config["system_instruction"] = self.system_prompt
        
        # Build the request content with prompt and system instruction
        content_parts = []
        if self.system_prompt:
            content_parts.append(self.system_prompt)
        content_parts.append(prompt)
        
        # Call ADK client's generate_content method in executor to make it async
        # Note: This uses the ADK client, not direct LLM APIs
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self.client.models.generate_content(
                model=self.model_name,
                contents=content_parts,
                config=config,
            )
        )
        
        # Wrap response to provide consistent interface
        class ResponseWrapper:
            def __init__(self, response):
                self._response = response
                # Extract text from ADK response
                if hasattr(response, 'text'):
                    self.text = response.text
                elif hasattr(response, 'candidates') and response.candidates:
                    # Extract from candidates if needed
                    candidate = response.candidates[0]
                    if hasattr(candidate, 'content'):
                        self.text = candidate.content.parts[0].text if candidate.content.parts else ""
                    else:
                        self.text = str(candidate)
                else:
                    self.text = str(response)
        
        return ResponseWrapper(response)


class ADKClient:
    """
    Central ADK client for managing LLM agents.
    
    This class ensures all LLM calls go through Google ADK, not direct API calls.
    """
    
    def __init__(self, api_key: Optional[str] = None) -> None:
        """
        Initialize the ADK client.
        
        Args:
            api_key: Google API key (defaults to GEMINI_API_KEY or GOOGLE_API_KEY env var)
        """
        if not ADK_AVAILABLE:
            raise ImportError(
                "ADK is not available. Install with: pip install google-genai[agent-builder]"
            )
        
        # Get API key from parameter or environment
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        
        if not self.api_key:
            raise ValueError(
                "API key required. Set GEMINI_API_KEY or GOOGLE_API_KEY environment variable."
            )
        
        # Initialize ADK client
        # All LLM calls must go through this client to ensure ADK compliance
        self.client = Client(api_key=self.api_key)
        self.default_model = os.getenv("AGENT_MODEL", "gemini-1.5-pro")
        
        logger.info(f"ADKClient initialized with model: {self.default_model}")
    
    def get_llm_agent(
        self,
        model_name: Optional[str] = None,
        system_prompt: Optional[str] = None,
        tools: Optional[List[Any]] = None,
        temperature: Optional[float] = None,
    ) -> ADKLLMAgent:
        """
        Create an ADK LLM agent instance.
        
        Args:
            model_name: Model name (defaults to AGENT_MODEL env var or "gemini-1.5-pro")
            system_prompt: System prompt for the agent
            tools: List of tools to make available to the agent
            temperature: Temperature for generation (defaults to AGENT_TEMPERATURE env var)
            
        Returns:
            ADKLLMAgent instance configured for LLM calls
        """
        model = model_name or self.default_model
        temp = temperature or float(os.getenv("AGENT_TEMPERATURE", "0.7"))
        
        # Return configured agent wrapper
        return ADKLLMAgent(
            client=self.client,
            model_name=model,
            system_prompt=system_prompt,
            tools=tools,
            temperature=temp,
        )
    
    def create_planner_llm_agent(self, calendar_tool: Optional[Any] = None) -> Any:
        """
        Create a specialized LLM agent for planning.
        
        Args:
            calendar_tool: Optional calendar tool for time blocking
            
        Returns:
            Configured planner agent
        """
        system_prompt = """You are a study planning assistant. Your role is to:
1. Analyze student courses, deadlines, and constraints
2. Generate structured weekly study plans with time blocks
3. Create tasks with appropriate priorities and estimated hours
4. Ensure plans are feasible and balanced

Always return structured plans that respect available hours and student preferences."""
        
        tools = []
        if calendar_tool:
            tools.append(calendar_tool)
        
        return self.get_llm_agent(
            system_prompt=system_prompt,
            tools=tools,
            temperature=0.7,
        )
    
    def create_wellness_llm_agent(self, wellness_tool: Optional[Any] = None) -> Any:
        """
        Create a specialized LLM agent for wellness analysis.
        
        Args:
            wellness_tool: Optional wellness tool for metrics calculation
            
        Returns:
            Configured wellness agent
        """
        system_prompt = """You are a wellness and workload analysis assistant. Your role is to:
1. Analyze study plans for overload and burnout risk
2. Calculate workload scores and intensity metrics
3. Suggest rest periods and schedule adjustments
4. Recommend task prioritization changes

Always prioritize student wellness and sustainable study habits."""
        
        tools = []
        if wellness_tool:
            tools.append(wellness_tool)
        
        return self.get_llm_agent(
            system_prompt=system_prompt,
            tools=tools,
            temperature=0.7,
        )
    
    def create_coordinator_llm_agent(self) -> Any:
        """
        Create a specialized LLM agent for routing and coordination.
        
        Returns:
            Configured coordinator agent
        """
        system_prompt = """You are a coordinator assistant that routes user requests to specialized agents.
Your role is to:
1. Understand user intent from natural language
2. Route requests to PlannerAgent, TaskAgent, or WellnessAgent
3. Maintain conversation context and flow

Route requests based on keywords:
- Planning/planning/week/schedule -> PlannerAgent
- Task/todo/create task/update task -> TaskAgent
- Wellness/workload/overload/rest -> WellnessAgent"""
        
        return self.get_llm_agent(
            system_prompt=system_prompt,
            temperature=0.5,  # Lower temperature for more consistent routing
        )
    
    def create_evaluator_llm_agent(self) -> Any:
        """
        Create a specialized LLM agent for LM-as-judge evaluation.
        
        Returns:
            Configured evaluator agent
        """
        system_prompt = """You are an evaluation assistant for assessing agent outputs.
Your role is to evaluate agent responses on:
1. Coverage of goals and requirements
2. Feasibility vs constraints
3. Clarity and completeness of explanations
4. Overall quality and helpfulness

Provide scores (0-100) and detailed feedback for each criterion."""
        
        return self.get_llm_agent(
            system_prompt=system_prompt,
            temperature=0.3,  # Low temperature for consistent evaluation
        )


# Global ADK client instance (lazy initialization)
_adk_client: Optional[ADKClient] = None


def get_adk_client() -> ADKClient:
    """
    Get or create the global ADK client instance.
    
    Returns:
        ADKClient instance
    """
    global _adk_client
    if _adk_client is None:
        _adk_client = ADKClient()
    return _adk_client


def get_llm_agent(
    model_name: Optional[str] = None,
    system_prompt: Optional[str] = None,
    tools: Optional[List[Any]] = None,
) -> ADKLLMAgent:
    """
    Convenience function to get an LLM agent.
    
    Args:
        model_name: Model name
        system_prompt: System prompt
        tools: List of tools
        
    Returns:
        ADKLLMAgent instance
    """
    client = get_adk_client()
    return client.get_llm_agent(
        model_name=model_name,
        system_prompt=system_prompt,
        tools=tools,
    )

