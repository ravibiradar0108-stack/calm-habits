# Submission Write-Up: CalmHabits

## Problem Statement

In today's fast-paced world, individuals struggle to build healthy daily habits and maintain mental wellbeing. While there are countless calendar and habit-tracking apps, they are typically static, manual, and isolated. Users must plan schedules themselves and seek mindfulness advice elsewhere.

**CalmHabits** addresses this problem by acting as an intelligent, unified personal concierge. It helps users design structured daily routines, schedules those blocks directly into their calendar, and coaches them in real-time with mindfulness and meditation exercises.

---

## Solution Architecture

```mermaid
graph TD
    START[START] --> SC[Security Checkpoint]
    SC -- "SECURITY_EVENT" --> SVH[Security Violation Handler]
    SC -- "__DEFAULT__" --> ORCH[Orchestrator Agent]
    
    ORCH -- "AgentTool" --> RS[Routine Specialist]
    ORCH -- "AgentTool" --> MS[Mindfulness Specialist]
    
    RS <--> MCP[MCP Server]
    MS <--> MCP
    
    ORCH --> PROC[Orchestrator Output Processor]
    PROC --> RA{Routine Approval Node}
    RA -- "Need Confirmation?" --> HITL[Human ✋ RequestInput]
    HITL --> RA
    RA --> FO[Final Output Node]
    SVH --> FO
```

---

## Concepts Used & File References

* **ADK Workflow:** Used to define the deterministic graph structure, managing routing between the security checkpoint, orchestrator, and approval gates.
  * *Reference:* Defined in [`app/agent.py`](file:///c:/Users/Dell/agentic-capstone-ravibiradar/calm-habits/app/agent.py#L199-L215).
* **LlmAgent:** The intelligent units driving conversational reasoning, configured to use Gemini 2.5 Flash.
  * *Reference:* Defined in [`app/agent.py`](file:///c:/Users/Dell/agentic-capstone-ravibiradar/calm-habits/app/agent.py#L38-L76).
* **AgentTool:** Enables the parent `orchestrator` agent to delegate tasks to sub-agents while maintaining control.
  * *Reference:* Defined in [`app/agent.py`](file:///c:/Users/Dell/agentic-capstone-ravibiradar/calm-habits/app/agent.py#L75).
* **MCP Server:** Exposes custom, domain-specific tools for daily schedule and exercise management.
  * *Reference:* Implemented in [`app/mcp_server.py`](file:///c:/Users/Dell/agentic-capstone-ravibiradar/calm-habits/app/mcp_server.py).
* **Security Checkpoint:** Handles safety checks (PII scrubbing, injection detection, and unsafe habit rules) and logs decisions.
  * *Reference:* Implemented in [`app/agent.py`](file:///c:/Users/Dell/agentic-capstone-ravibiradar/calm-habits/app/agent.py#L79-L141).
* **Agents CLI:** Used to scaffold the project structure, install skill packages, and host the web testing playground.
  * *Reference:* Configured in [`pyproject.toml`](file:///c:/Users/Dell/agentic-capstone-ravibiradar/calm-habits/pyproject.toml) and [`Makefile`](file:///c:/Users/Dell/agentic-capstone-ravibiradar/calm-habits/Makefile).

---

## Security Design

1. **PII Scrubbing:** Automatically redacts email addresses and phone numbers. This protects user privacy before payloads reach the LLM or external logs.
2. **Prompt Injection Detection:** Blocks queries containing developer-mode overrides (e.g., `"ignore instructions"`), preventing malicious prompts from manipulating agent behavior.
3. **Domain-Specific Unsafe Habit Filter:** Daily routines must be healthy. The checkpoint blocks requests containing keywords related to self-harm or extreme schedules (e.g., `"starve"`, `"no sleep"`), preventing the generation of harmful habits.
4. **Structured JSON Audit Logs:** Every security checkpoint decision is output as a structured JSON log with severity ratings (`INFO`, `WARNING`, `CRITICAL`), providing clear auditability.

---

## MCP Server Design

Exposes 4 tools to connect the specialists to calendar data and a guided content library:
1. `list_routines`: Lists currently scheduled routine blocks.
2. `add_routine_block`: Commits a new scheduled block to the calendar.
3. `get_mindfulness_exercises`: Returns guided Box Breathing, PMR, or sensory grounding exercises.
4. `log_habit_completion`: Increments and tracks daily completion counts.

---

## Human-in-the-Loop (HITL) Flow

Modifying calendar blocks is an action with real-world impact. To prevent the LLM from making unauthorized or incorrect schedule changes, we implement a **Human-in-the-Loop (HITL)** gate.

When a routine addition or modification is requested, the workflow transitions to the `routine_approval` node. This node uses `RequestInput` to pause execution and ask the user to confirm. The action only runs if the user explicitly approves, keeping control in human hands.

---

## Demo Walkthrough

1. **Mindfulness Guidance:** User asks for stress relief. The orchestrator routes to `Mindfulness Specialist`, which fetches the Box Breathing guide from the MCP server.
2. **Routine Blocking:** User asks to schedule "Evening Reading". The workflow pauses, prompting the user for approval. Once the user replies "yes", the routine is blocked and saved in the JSON database.
3. **Guardrail Check:** User tries to input a prompt injection or extreme habit (e.g., "starving daily"). The checkpoint flags the violation, logs it, and displays a safety rejection message.

---

## Impact & Value Statement

CalmHabits bridges the gap between active productivity and mental wellness. It benefits busy professionals, students, or anyone struggling with daily routine structure by:
* Automating routine planning while ensuring human agency (via HITL).
* Enforcing wellness safety guardrails to discourage self-harm and unhealthy routines.
* Providing immediate, contextual coaching when stress levels spike.
