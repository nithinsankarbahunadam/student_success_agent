# Student Success CoPilot – Multi-Agent Study & Wellness Coach

**A multi-agent system powered by Google Agent Development Kit (ADK) that helps university students plan their studies, manage tasks, and maintain wellness by intelligently balancing workload, deadlines, and personal constraints.**

---

## Problem

University students face an increasingly complex challenge: juggling multiple courses, assignments, exams, part-time work, and personal commitments. Traditional tools like static calendars and to-do apps are fragmented—they don't understand the relationships between goals, deadlines, available time, and student wellness. Students often find themselves either overcommitting (leading to burnout) or underplanning (leading to missed deadlines).

Existing solutions require manual effort to maintain and lack intelligent reasoning about workload distribution, priority balancing, and wellness thresholds. There's no system that takes a student's goals and constraints and actively helps plan, prioritize, and re-balance their schedule while protecting their mental and physical health.

**Student Success CoPilot** addresses this gap by providing an intelligent, multi-agent system that reasons about study planning, task management, and wellness holistically—using AI to generate feasible plans, detect overload, and suggest adjustments before burnout occurs.

---

## Solution

Student Success CoPilot is a **multi-agent system** built with **Google Agent Development Kit (ADK)** that orchestrates specialized AI agents to help students:

- **Plan weekly schedules** that respect available time and constraints
- **Manage study tasks** with intelligent prioritization
- **Monitor workload** and detect overload before it becomes critical
- **Suggest adjustments** to maintain sustainable study habits

### Key Principles

- **ADK-Only Architecture**: All LLM-powered reasoning goes through Google ADK—no direct generative AI API calls. This ensures we use ADK's orchestration, tool integration, and best practices.
- **Multi-Agent Design**: Specialized agents (Coordinator, Planner, Task, Wellness) each handle distinct responsibilities, working together through the Coordinator.
- **Tool-Based Operations**: MCP-friendly tools (TaskTool, CalendarTool, WellnessTool) provide clean, composable interfaces for agents.
- **Session & Memory**: Maintains student profiles, conversation history, and weekly summaries for context-aware planning.
- **Observability**: Comprehensive logging, tracing, and metrics for understanding system behavior.
- **Evaluation Framework**: Golden scenarios with rule-based and LM-as-judge evaluation to ensure quality.

---

## Architecture

### Agents

The system consists of four specialized agents, all powered by ADK:

1. **CoordinatorAgent** (Main Entry Point)
   - Routes user requests to appropriate sub-agents
   - Manages session lifecycle and conversation flow
   - Integrates observability (tracing, metrics, logging)
   - Uses ADK LLM for intent classification when needed

2. **PlannerAgent** (Planning & Scheduling)
   - Generates weekly study plans from courses, deadlines, and constraints
   - Uses ADK LLM to reason about task distribution and time blocking
   - Considers student preferences and historical patterns
   - Returns structured `WeeklyPlan` objects with time blocks and tasks

3. **TaskAgent** (Task Management)
   - Creates, updates, lists, and completes study tasks
   - Uses `TaskTool` for persistent storage
   - Optional ADK-based prioritization
   - Returns structured `Task` objects

4. **WellnessAgent** (Workload Analysis)
   - Analyzes plans for overload and burnout risk
   - Uses `WellnessTool` for metrics calculation
   - Uses ADK LLM for reasoning about adjustments
   - Suggests rest periods and plan modifications
   - Returns `WellnessReviewResult` with recommendations

### Tools

All tools are designed to be **MCP-friendly** (Model Context Protocol) with clear interfaces:

- **TaskTool**: CRUD operations for study tasks (create, read, update, delete, list)
  - Persists to JSON file (`data/tasks.json`)
  - Supports filtering by session, course, status

- **CalendarTool**: Time block management and schedule generation
  - Creates time blocks for study sessions
  - Generates simple heuristic schedules from tasks and constraints
  - Tracks availability and booked hours

- **CourseTool**: Course and deadline management
  - Stores course information (name, credits, term)
  - Manages deadlines with types and priorities

- **WellnessTool**: Workload metrics and wellness calculations
  - Calculates workload scores (hours ratio, intensity)
  - Detects overload conditions
  - Suggests breaks and adjustments

### Memory

The system maintains both short-term and long-term memory:

- **SessionManager** (`src/memory/session_manager.py`)
  - Manages per-student sessions (identified by `{student_id}_{term}_{week_number}`)
  - Stores conversation history within sessions
  - Handles session expiration (default: 1 week)
  - Persists sessions to JSON files

- **MemoryBank** (`src/memory/memory_bank.py`)
  - Stores student profiles (courses, preferences, constraints)
  - Maintains historical weekly summaries (last 20 weeks)
  - Updates student preferences over time
  - Persists to JSON files (`data/students/{student_id}_profile.json`)

- **Context Compaction** (`src/memory/context_compaction.py`)
  - Summarizes older conversation messages when context grows large
  - Keeps recent messages verbatim
  - Preserves important decisions and constraints in summaries

### Observability

Three modules provide comprehensive observability:

- **Logger** (`src/observability/logger.py`)
  - Structured logging with `structlog`
  - JSON output for machine parsing
  - Configurable log levels and file output

- **Tracer** (`src/observability/tracer.py`)
  - Tracks missions (e.g., "plan_week") with trace IDs
  - Records agent calls and tool invocations
  - Captures timestamps and durations
  - Stores traces in-memory (can be persisted)

- **Metrics** (`src/observability/metrics.py`)
  - Counters: `missions_total`, `tasks_created_total`, `plan_adjustments_total`
  - Averages: `agent_latency_{agent_name}`, `tool_error_rate`
  - Convenience methods for common metrics

### Evaluation

- **Scenarios** (`src/evaluation/scenarios.py`)
  - 10+ golden test scenarios covering:
    - Basic planning (light, medium, heavy loads)
    - Overload detection (should trigger wellness warnings)
    - Edge cases (single course, multiple deadlines same day, rest days)
  - Each scenario has expected properties (plan_created, tasks_created, overload_detected, etc.)

- **Evaluator** (`src/evaluation/evaluator.py`)
  - Rule-based evaluation: checks expected properties against actual results
  - LM-as-judge evaluation: uses ADK agent to score outputs on coverage, feasibility, clarity
  - Runs all scenarios programmatically
  - Prints summary table with pass/fail status
  - Saves results to JSON

### System Flow

```
User Request
    │
    ▼
CoordinatorAgent (routes mission)
    │
    ├─→ PlannerAgent ──→ ADK LLM ──→ CalendarTool ──→ WeeklyPlan
    │                           │
    │                           └─→ MemoryBank (student profile, history)
    │
    ├─→ TaskAgent ──→ TaskTool ──→ Task objects
    │
    └─→ WellnessAgent ──→ ADK LLM ──→ WellnessTool ──→ WellnessReviewResult
                                │
                                └─→ Metrics calculation
    
    │
    ▼
Tracer (records agent/tool calls)
Metrics (increments counters, records latencies)
SessionManager (saves conversation)
MemoryBank (saves weekly summary)
    │
    ▼
Response to User
```

---

## Setup & Usage

### Requirements

- **Python 3.10+**
- **Google API Key** for Gemini (via ADK)

### Installation

1. Clone the repository:
```bash
git clone <repo-url>
cd student_success_agent
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

### Environment Variables

Create a `.env` file in the project root (see `.env.example`):

```bash
# Required: Google API Key for ADK/Gemini
GEMINI_API_KEY=your_api_key_here

# Optional: Agent configuration
AGENT_MODEL=gemini-1.5-pro
AGENT_TEMPERATURE=0.7

# Optional: Session and memory settings
SESSION_EXPIRY_HOURS=168
MAX_CONTEXT_TOKENS=8000
COMPACTION_THRESHOLD=6000

# Optional: Observability
LOG_LEVEL=INFO
LOG_FILE=logs/app.log
ENABLE_TRACING=true
ENABLE_METRICS=true
```

**Important**: Never commit API keys or secrets. The `.env` file is in `.gitignore`.

### Running the API

Start the FastAPI server:

```bash
uvicorn src.api.main:app --reload
```

The API will be available at:
- **Base URL**: `http://localhost:8000`
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

#### Key Endpoints

- **`POST /api/v1/plan-week`**: Plan a week for a student
  ```json
  {
    "student_id": "student_001",
    "weekly_goals": {
      "courses": [{"name": "CS101", "credits": 3}],
      "deadlines": [{"course": "CS101", "date": "2024-01-15", "type": "assignment"}]
    },
    "constraints": {
      "available_hours_per_week": 40,
      "max_hours_per_day": 8
    }
  }
  ```

- **`GET /api/v1/tasks/{student_id}`**: Get all tasks for a student
  - Optional query params: `course`, `status`

- **`GET /api/v1/metrics`**: Get observability metrics (counters, averages)

- **`POST /api/v1/sessions`**: Create a new session
- **`GET /api/v1/sessions/{session_id}/history`**: Get conversation history

### Running the CLI

Interactive command-line interface:

```bash
# Plan a week interactively
python -m cli.main plan-week --student-id student_001

# List tasks for a student
python -m cli.main list-tasks --student-id student_001
```

### Running Evaluation

Run all evaluation scenarios:

```bash
python -m src.evaluation.evaluator
```

This will:
1. Load 10+ scenarios from `src/evaluation/scenarios.py`
2. Run each scenario through the system
3. Evaluate results (rule-based by default)
4. Print a summary table with pass/fail status
5. Save results to `data/evaluation/results.json`

To use LM-as-judge evaluation:
```python
from src.evaluation.evaluator import Evaluator
evaluator = Evaluator(use_lm_judge=True)
```

---

## Mapping to Kaggle Capstone Criteria

This project demonstrates all required concepts for the **Agents for Good (Education)** track:

| Criteria | Implementation | Location |
|----------|---------------|----------|
| **Multi-agent system** | Four specialized agents (Coordinator, Planner, Task, Wellness) orchestrated via CoordinatorAgent. All use ADK for LLM reasoning. | `src/agents/` |
| **Tools** | Four MCP-friendly tools (TaskTool, CalendarTool, CourseTool, WellnessTool) with clear interfaces and persistence. | `src/tools/` |
| **Sessions & Memory** | SessionManager (conversation history) + MemoryBank (student profiles, weekly summaries) + ContextCompaction (summarization). | `src/memory/` |
| **Observability** | Logger (structured logging), Tracer (request tracing), Metrics (counters, averages, latencies). All integrated into agents. | `src/observability/` |
| **Evaluation** | 10+ golden scenarios + Evaluator (rule-based + optional LM-as-judge via ADK). Runs programmatically and outputs summary. | `src/evaluation/` |
| **Bonus: ADK Usage** | All LLM calls go through Google ADK (`src/adk_client.py`). No direct Gemini/OpenAI API calls. Agents configured with ADK abstractions. | `src/adk_client.py`, `src/agents/*.py` |
| **Bonus: Deployment Plan** | Code is structured for containerization. Can be deployed to Cloud Run or Agent Engine with minimal changes. | See "Deployment Plan" section |

---

## Deployment Plan

### Docker Containerization

The system can be containerized for deployment on Cloud Run or Agent Engine:

**Dockerfile** (example):
```dockerfile
FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONPATH=/app
ENV LOG_LEVEL=INFO

CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8080"]
```

**Build and run locally**:
```bash
docker build -t student-success-copilot .
docker run -p 8080:8080 --env-file .env student-success-copilot
```

### Cloud Run Deployment

1. Build and push to Google Container Registry:
```bash
gcloud builds submit --tag gcr.io/PROJECT_ID/student-success-copilot
```

2. Deploy to Cloud Run:
```bash
gcloud run deploy student-success-copilot \
  --image gcr.io/PROJECT_ID/student-success-copilot \
  --platform managed \
  --region us-central1 \
  --set-env-vars GEMINI_API_KEY=your_key
```

### Agent Engine Deployment

The system is designed to work with Google's Agent Engine:
- All agents use ADK, which is compatible with Agent Engine
- Tools are MCP-friendly and can be exposed as Agent Engine tools
- Session and memory can be backed by Cloud Storage or Firestore
- Observability can integrate with Cloud Logging and Cloud Monitoring

### Environment Variables in Production

Set via Cloud Run environment variables or Secret Manager:
- `GEMINI_API_KEY`: From Secret Manager
- `AGENT_MODEL`: `gemini-1.5-pro` (or `gemini-1.5-flash` for lower latency)
- `LOG_LEVEL`: `INFO` or `WARNING` for production
- `ENABLE_TRACING`: `true` for production debugging
- `ENABLE_METRICS`: `true` for monitoring

---

## Project Structure

```
student_success_agent/
├── src/
│   ├── agents/          # Agent implementations (Coordinator, Planner, Task, Wellness)
│   ├── tools/           # MCP-friendly tools (Task, Calendar, Course, Wellness)
│   ├── memory/          # SessionManager, MemoryBank, ContextCompaction
│   ├── observability/   # Logger, Tracer, Metrics
│   ├── evaluation/      # Scenarios and Evaluator
│   ├── api/             # FastAPI application and routes
│   ├── models.py        # Pydantic models (Task, WeeklyPlan, etc.)
│   ├── adk_client.py    # ADK configuration and agent creation
│   └── system.py        # System initialization and wiring
├── cli/                 # Command-line interface
├── data/                # Data storage (JSON files)
│   ├── students/        # Student profiles and history
│   ├── sessions/        # Session data
│   └── evaluation/      # Evaluation results
├── logs/                # Application logs
├── tests/               # Test suite
├── notebooks/           # Evaluation notebooks
├── requirements.txt     # Python dependencies
├── .env.example         # Environment variables template
└── README.md            # This file
```

---

## License

**License**: TODO – Decide final license (must be OSI-approved / CC-BY-SA 4.0-compatible for Kaggle winners).

The project intends to use a license compatible with Kaggle's requirement for open-source submissions. Options include:
- MIT License (permissive)
- Apache 2.0 (permissive with patent grant)
- CC-BY-SA 4.0 (Creative Commons, required for some Kaggle tracks)

---

## Contributing

This is a capstone project for the Kaggle + Google "Agents Intensive" program. For questions or feedback, please open an issue in the repository.

---

## Acknowledgments

- Built with **Google Agent Development Kit (ADK)** for multi-agent orchestration
- Uses **Gemini** models via ADK for LLM-powered reasoning
- Designed following **MCP (Model Context Protocol)** principles for tool integration
- Evaluation framework inspired by best practices from the Agents Intensive course
