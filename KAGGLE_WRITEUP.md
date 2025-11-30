# Student Success CoPilot: A Multi-Agent System for Intelligent Study Planning and Wellness Management

## Subtitle

An ADK-Powered Multi-Agent System That Helps University Students Balance Coursework, Deadlines, and Well-Being Through Intelligent Planning and Workload Analysis

## Track

**Agents for Good (Education)**

---

## Problem

University students today face an overwhelming challenge: managing multiple courses, assignments, exams, part-time work, and personal commitments simultaneously. Traditional tools like static calendars and to-do apps are fragmented—they don't understand the relationships between academic goals, available time, deadlines, and student wellness. Students often find themselves either overcommitting (leading to burnout) or underplanning (leading to missed deadlines).

Existing solutions require constant manual maintenance and lack intelligent reasoning about workload distribution, priority balancing, and wellness thresholds. There's no system that takes a student's goals and constraints and actively helps plan, prioritize, and re-balance their schedule while protecting their mental and physical health.

**Student Success CoPilot** addresses this gap by providing an intelligent, multi-agent system that reasons about study planning, task management, and wellness holistically—using AI to generate feasible plans, detect overload, and suggest adjustments before burnout occurs.

---

## Solution

Student Success CoPilot is a **multi-agent system** built entirely with **Google Agent Development Kit (ADK)** that orchestrates specialized AI agents to help students:

- **Plan weekly schedules** that respect available time and constraints
- **Manage study tasks** with intelligent prioritization
- **Monitor workload** and detect overload before it becomes critical
- **Suggest adjustments** to maintain sustainable study habits

### Core Principles

- **ADK-Only Architecture**: All LLM-powered reasoning goes through Google ADK—no direct generative AI API calls. This ensures we leverage ADK's orchestration, tool integration, and best practices.
- **Multi-Agent Design**: Specialized agents (Coordinator, Planner, Task, Wellness) each handle distinct responsibilities, working together through the Coordinator.
- **Tool-Based Operations**: MCP-friendly tools (TaskTool, CalendarTool, WellnessTool) provide clean, composable interfaces for agents.
- **Session & Memory**: Maintains student profiles, conversation history, and weekly summaries for context-aware planning.
- **Observability**: Comprehensive logging, tracing, and metrics for understanding system behavior.
- **Evaluation Framework**: Golden scenarios with rule-based and LM-as-judge evaluation to ensure quality.

---

## Architecture Overview

The system follows a multi-agent architecture with four specialized agents, all powered by ADK:

1. **CoordinatorAgent**: Main entry point that routes user requests to appropriate sub-agents, manages session lifecycle, and integrates observability.

2. **PlannerAgent**: Generates weekly study plans from courses, deadlines, and constraints using ADK LLM reasoning. Considers student preferences and historical patterns.

3. **TaskAgent**: Manages study tasks (create, update, list, complete) using TaskTool for persistent storage. Optional ADK-based prioritization.

4. **WellnessAgent**: Analyzes plans for overload and burnout risk using WellnessTool for metrics and ADK LLM for reasoning about adjustments.

### Data Flow

User requests flow through the CoordinatorAgent, which routes to specialized agents. Each agent uses ADK for LLM reasoning and tools for operations. Results are tracked via Tracer, Metrics, and Logger, and persisted via SessionManager and MemoryBank. The system returns structured responses (WeeklyPlan, Task, WellnessReviewResult) to the user.

---

## Key Agent Features

### Multi-Agent System

The system demonstrates a true multi-agent architecture:

- **CoordinatorAgent** orchestrates the workflow, routing missions to PlannerAgent, TaskAgent, or WellnessAgent based on intent.
- **PlannerAgent** uses ADK LLM to reason about task distribution, time blocking, and priority assignment.
- **TaskAgent** handles task CRUD operations and can use ADK for intelligent prioritization.
- **WellnessAgent** uses ADK LLM to analyze workload and suggest adjustments.

All agents are implemented using ADK abstractions (`src/adk_client.py`), ensuring no direct API calls to Gemini or other LLMs.

### Tools

Four MCP-friendly tools provide clean interfaces:

- **TaskTool**: CRUD operations for study tasks with JSON persistence
- **CalendarTool**: Time block management and heuristic schedule generation
- **CourseTool**: Course and deadline management
- **WellnessTool**: Workload metrics calculation and overload detection

Each tool has clear input parameters, return types, and docstrings, making them composable and MCP-compatible.

### Sessions & Memory

The system maintains both short-term and long-term memory:

- **SessionManager**: Manages per-student sessions with conversation history, session expiration, and persistence.
- **MemoryBank**: Stores student profiles (courses, preferences) and historical weekly summaries (last 20 weeks).
- **Context Compaction**: Summarizes older conversation messages when context grows large, preserving important decisions.

This enables the system to remember student preferences, learn from past weeks, and provide context-aware planning.

### Observability

Three modules provide comprehensive observability:

- **Logger**: Structured logging with `structlog`, JSON output, configurable levels.
- **Tracer**: Tracks missions with trace IDs, records agent calls and tool invocations, captures timestamps and durations.
- **Metrics**: Counters (missions_total, tasks_created_total) and averages (agent_latency, tool_error_rate).

All agents and tools integrate observability, enabling debugging, performance analysis, and system understanding.

### Evaluation

The system includes a robust evaluation framework:

- **10+ Golden Scenarios**: Covering basic planning, overload detection, edge cases (single course, multiple deadlines, rest days).
- **Evaluator**: Rule-based evaluation (checks expected properties) and optional LM-as-judge evaluation (uses ADK agent to score outputs).
- **Programmatic Execution**: Runs all scenarios automatically, prints summary table, saves results to JSON.

This ensures the system meets quality standards and can be continuously improved.

---

## Results

### Qualitative Outcomes

The system successfully demonstrates:

1. **Intelligent Planning**: Generates feasible weekly plans that respect available hours, max hours per day, and rest days. Plans include appropriate task priorities and time blocks.

2. **Overload Detection**: WellnessAgent correctly identifies overload scenarios (e.g., 60+ hours planned with only 30 available) and provides actionable recommendations.

3. **Context Awareness**: MemoryBank enables the system to remember student preferences and historical patterns, improving plan quality over time.

4. **Observability**: Tracer and Metrics provide clear visibility into system behavior, making debugging and optimization straightforward.

5. **Evaluation Coverage**: 10+ scenarios test various workload conditions, ensuring the system handles edge cases and common scenarios.

### Example Scenario Results

- **Basic Planning**: System creates plans with appropriate task distribution and time blocks.
- **Overload Detection**: System correctly flags overload and suggests adjustments (reduce hours, add breaks, reprioritize).
- **Rest Days**: System respects rest day constraints and distributes work across available days.

---

## Future Work

1. **Enhanced Planning**: Integrate more sophisticated scheduling algorithms (e.g., constraint satisfaction, optimization) for better time block distribution.

2. **Predictive Analytics**: Use historical data to predict workload patterns and proactively suggest adjustments.

3. **Integration**: Connect with university course management systems (Canvas, Blackboard) to automatically import courses and deadlines.

4. **Mobile Interface**: Develop a mobile app for on-the-go planning and task management.

5. **Collaborative Features**: Support study groups with shared planning and task coordination.

6. **Advanced Wellness**: Integrate with wearable devices or health apps to incorporate actual sleep, exercise, and stress data into wellness analysis.

7. **Deployment**: Deploy to production on Cloud Run or Agent Engine with proper authentication, rate limiting, and monitoring.

---

## Technical Highlights

- **100% ADK-Based**: All LLM calls go through Google ADK—no direct API usage.
- **Structured Outputs**: Pydantic models ensure type safety and clear interfaces.
- **MCP-Compatible Tools**: Tools designed for Model Context Protocol integration.
- **Production-Ready Observability**: Logging, tracing, and metrics integrated throughout.
- **Comprehensive Evaluation**: Rule-based and LM-as-judge evaluation ensures quality.

---

## Conclusion

Student Success CoPilot demonstrates how multi-agent systems, powered by Google ADK, can solve real-world problems in education. By combining specialized agents, MCP-friendly tools, session memory, observability, and evaluation, we've created a system that helps students balance academic success with personal wellness—a critical need in today's demanding academic environment.

