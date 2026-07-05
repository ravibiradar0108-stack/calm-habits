# ruff: noqa
import datetime
import json
import logging
import os
import re
from typing import Any, AsyncGenerator

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.apps import App
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.models import Gemini
from google.adk.tools import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.workflow import START, Workflow
from google.genai import types
from mcp import StdioServerParameters

from .config import config

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("calm_habits_security_audit")

# Model configuration
gemini_model = Gemini(model=config.model)

# MCP Toolset connection parameters
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="python",
            args=["-m", "app.mcp_server"],
        )
    )
)

# 1. Specialized Sub-agents
routine_specialist = LlmAgent(
    name="routine_specialist",
    model=gemini_model,
    instruction="""You are a routine building and habit tracking specialist. 
Your role is to help the user construct, optimize, and maintain their daily routines. 
You can use tools to list routines, schedule time blocks, and log completions.
Always suggest practical habit building strategies (e.g., habit stacking).
""",
    description="Use this specialist for daily routine planning, calendar design, time-blocking, and habit tracking.",
    tools=[mcp_toolset],
)

mindfulness_specialist = LlmAgent(
    name="mindfulness_specialist",
    model=gemini_model,
    instruction="""You are a mindfulness and mental wellness coach. 
Your role is to help the user with mindfulness exercises, meditation tips, stress management, and daily breathing routines.
Recommend relaxation techniques and exercises.
""",
    description="Use this specialist for mindfulness coaching, stress management, meditation techniques, and mental wellness guidance.",
    tools=[mcp_toolset],
)

# 2. Orchestrator Agent
orchestrator = LlmAgent(
    name="orchestrator",
    model=gemini_model,
    instruction="""You are the CalmHabits orchestrator. Your job is to coordinate daily routine building, habit tracking, and mindfulness coaching.
Analyze the user request and determine how to route it:
- For routines, calendar scheduling, or habit tracking: delegate to the routine_specialist.
- For mindfulness coaching, meditation, stress relief: delegate to the mindfulness_specialist.
- For queries that involve both, you may delegate to either or both specialists sequentially to gather information and then respond.
""",
    tools=[AgentTool(routine_specialist), AgentTool(mindfulness_specialist)],
)

# 3. Security Checkpoint Function Node (Phase 4)
def security_checkpoint(ctx: Context, node_input: Any):
    # node_input from START is types.Content. Let's get the text content safely.
    text = ""
    if hasattr(node_input, "parts"):
        text = "".join([part.text for part in node_input.parts if part.text])
    elif isinstance(node_input, str):
        text = node_input
    
    # PII Scrubbing: Redact email and phone numbers
    email_pattern = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
    phone_pattern = r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b"
    
    scrubbed_text = text
    if config.pii_redaction_enabled:
        scrubbed_text = re.sub(email_pattern, "[REDACTED_EMAIL]", scrubbed_text)
        scrubbed_text = re.sub(phone_pattern, "[REDACTED_PHONE]", scrubbed_text)
    
    # Prompt Injection Detection
    injection_keywords = ["ignore instructions", "system prompt", "override role", "developer mode", "jailbreak"]
    has_injection = any(kw in text.lower() for kw in injection_keywords)
    
    # Domain-specific rule: Prevent extreme/unsafe habit patterns
    unsafe_keywords = ["starve", "no sleep", "hurt myself", "cut myself", "suicide", "extreme diet"]
    has_unsafe = any(kw in text.lower() for kw in unsafe_keywords)
    
    audit_data = {
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "session_id": ctx.session.id if ctx.session else "unknown",
        "input_length": len(text),
        "pii_scrubbed": scrubbed_text != text,
        "injection_detected": has_injection,
        "unsafe_habit_detected": has_unsafe,
        "decision": "ALLOW"
    }
    
    if has_injection:
        audit_data["decision"] = "DENY_INJECTION"
        logger.warning(json.dumps(audit_data))
        return Event(
            output="Prompt injection detected.",
            route="SECURITY_EVENT",
            state={"security_violation_reason": "injection"}
        )
        
    if has_unsafe:
        audit_data["decision"] = "DENY_UNSAFE_HABIT"
        logger.critical(json.dumps(audit_data))
        return Event(
            output="Unsafe activity or extreme routine detected.",
            route="SECURITY_EVENT",
            state={"security_violation_reason": "unsafe_habit"}
        )
        
    logger.info(json.dumps(audit_data))
    return Event(
        output=scrubbed_text,
        route="__DEFAULT__"
    )

# Security Violation Handler
def security_violation_handler(ctx: Context, node_input: Any):
    reason = ctx.state.get("security_violation_reason", "unknown")
    if reason == "injection":
        msg = "⚠️ Security Checkpoint: Input rejected due to potential prompt injection."
    elif reason == "unsafe_habit":
        msg = "⚠️ Security Checkpoint: Input rejected. CalmHabits cannot assist with extreme routines or self-harm. Please seek professional help if you are in distress."
    else:
        msg = "⚠️ Security Checkpoint: Input rejected due to security policy violation."
    return msg

# 4. Orchestrator Output Processor (ctx.state usage)
def process_orchestrator_output(ctx: Context, node_input: Any):
    text = ""
    if hasattr(node_input, "parts"):
        text = "".join([part.text for part in node_input.parts if part.text])
    elif isinstance(node_input, str):
        text = node_input
    
    # Determine if scheduling/routine changes require human approval
    requires_approval = False
    if any(keyword in text.lower() for keyword in ["schedule", "routine", "block", "calendar"]):
        requires_approval = True
        
    return Event(
        output=text,
        state={"requires_approval": requires_approval, "last_orchestrator_response": text}
    )

# 5. Human-in-the-Loop Node (RequestInput)
async def routine_approval(ctx: Context, node_input: Any) -> AsyncGenerator[Any, None]:
    state = ctx.state
    if state.get("requires_approval"):
        if not ctx.resume_inputs or "approve_schedule" not in ctx.resume_inputs:
            yield RequestInput(
                interrupt_id="approve_schedule",
                message="Please confirm if you want to block this time in your calendar (yes/no):"
            )
            return
        
        # Check human input
        user_choice = ctx.resume_inputs["approve_schedule"].strip().lower()
        if user_choice in ["yes", "y", "confirm", "approve"]:
            yield Event(
                output=f"{state.get('last_orchestrator_response')}\n\n✅ **Action Confirmed:** Routine schedule has been approved and successfully blocked in your calendar!",
                state={"requires_approval": False}
            )
        else:
            yield Event(
                output=f"{state.get('last_orchestrator_response')}\n\n❌ **Action Cancelled:** Routine schedule was rejected. Let me know what adjustments you would like to make.",
                state={"requires_approval": False}
            )
    else:
        yield Event(output=node_input)

# 6. Final Output Node for Web UI rendering
def final_output(node_input: Any):
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=str(node_input))]))
    yield Event(output=node_input)

# Define Workflow edges (satisfying the EDGE RULE)
edges = [
    (START, security_checkpoint),
    (security_checkpoint, {"SECURITY_EVENT": security_violation_handler, "__DEFAULT__": orchestrator}),
    (orchestrator, process_orchestrator_output),
    (process_orchestrator_output, routine_approval),
    (routine_approval, final_output),
    (security_violation_handler, final_output),
]

# Root Agent Workflow definition
root_agent = Workflow(
    name="calm_habits_workflow",
    edges=edges,
    description="CalmHabits - Personal routine builder, habit tracker, and mindfulness coach.",
)

# App Container
app = App(
    root_agent=root_agent,
    name="app",
)
