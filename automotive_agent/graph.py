"""
Automotive Support Agent — LangGraph Definition
============================================
Compiles all agent nodes into the state graph with routing logic.
"""
import logging
from typing import Dict, Any, Literal

# LangGraph imports
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from .state.agent_state import AgentState, create_initial_state
from .config.settings import settings

# Agent nodes
from .agents.router import router_node
from .agents.kb_retrieval import kb_retrieval_node
from .agents.clarification import clarification_node
from .agents.sim_lifecycle import sim_lifecycle_node
from .agents.order_agent import order_agent_node
from .agents.escalation import escalation_node

logger = logging.getLogger(__name__)


def build_automotive_graph() -> StateGraph:
    """
    Build the complete Automotive Support LangGraph.
    
    Graph structure:
    
        [ENTRY] → router
                    │
           ┌────────┼──────────┐
           ▼        ▼          ▼
      clarification  kb      sim/order
           │        │          │
           └──┬─────┘          │
              ▼                ▼
           router          escalation
           (re-entry)          │
                               ▼
                              END
    """
    workflow = StateGraph(AgentState)

    # ── Register all nodes ──
    workflow.add_node("router", router_node)
    workflow.add_node("clarification", clarification_node)
    workflow.add_node("kb_retrieval", kb_retrieval_node)
    workflow.add_node("sim_lifecycle", sim_lifecycle_node)
    workflow.add_node("order_agent", order_agent_node)
    workflow.add_node("escalation", escalation_node)

    # ── Set entry point ──
    workflow.set_entry_point("router")

    # ── Router conditional edges ──
    workflow.add_conditional_edges(
        "router",
        _route_from_router,
        {
            "clarification": "clarification",
            "kb_retrieval": "kb_retrieval",
            "sim_lifecycle": "sim_lifecycle",
            "order_agent": "order_agent",
            "escalation": "escalation",
            END: END,
        }
    )

    # ── Clarification → Router (re-entry after getting answers) ──
    workflow.add_conditional_edges(
        "clarification",
        _route_from_clarification,
        {
            "router": "router",  # Route back to router for re-classification
            "kb_retrieval": "kb_retrieval",
            "sim_lifecycle": "sim_lifecycle",
            "order_agent": "order_agent",
            "escalation": "escalation",
            END: END,
        }
    )

    # ── KB Retrieval → END ──
    workflow.add_conditional_edges(
        "kb_retrieval",
        _should_escalate,
        {END: END, "escalation": "escalation"}
    )

    # ── SIM Lifecycle → END ──
    workflow.add_conditional_edges(
        "sim_lifecycle",
        _should_escalate,
        {END: END, "escalation": "escalation"}
    )

    # ── Order Agent → END ──
    workflow.add_conditional_edges(
        "order_agent",
        _should_escalate,
        {END: END, "escalation": "escalation"}
    )

    # ── Escalation → END ──
    workflow.add_edge("escalation", END)

    # ── Compile with memory checkpointing ──
    memory = MemorySaver()
    app = workflow.compile(checkpointer=memory)

    return app


def _route_from_router(state: AgentState) -> Literal[
    "clarification", "kb_retrieval", "sim_lifecycle",
    "order_agent", "escalation", "__end__"
]:
    """
    Route from router to the appropriate agent node
    based on the classified intent.
    """
    next_agent = state.get("next_agent")
    clarification_needed = state.get("clarification_needed", False)
    intent = state.get("current_intent", "")

    if clarification_needed and next_agent == "clarification":
        return "clarification"

    # Check if intent requires mandatory human escalation
    if intent in settings.MANDATORY_HUMAN_INTENTS:
        return "escalation"

    # Check for end of conversation
    if state.get("end_conversation", False):
        return "__end__"

    if next_agent and next_agent in (
        "kb_retrieval", "sim_lifecycle", "order_agent", "escalation"
    ):
        return next_agent

    # Default: try KB
    return "kb_retrieval"


def _route_from_clarification(state: AgentState) -> Literal[
    "router", "kb_retrieval", "sim_lifecycle",
    "order_agent", "escalation", "__end__"
]:
    """
    Route from clarification after collecting user information.
    Goes to the target agent or back to router for re-classification.
    """
    next_agent = state.get("next_agent")

    if state.get("end_conversation", False):
        return "__end__"
    if state.get("escalation_needed", False):
        return "escalation"

    if next_agent in ("kb_retrieval", "sim_lifecycle", "order_agent"):
        return next_agent

    # Default: re-route through router for re-classification
    return "router"


def _should_escalate(state: AgentState) -> Literal["__end__", "escalation"]:
    """
    After any agent node completes, check if escalation is needed.
    Default is to end the conversation.
    """
    if state.get("escalation_needed", False) or state.get("end_conversation", False):
        if state.get("escalation_needed", False) and not state.get("human_intervention_offered", False):
            return "escalation"
        return "__end__"
    return "__end__"


# ── Singleton ──
_graph_instance = None


def get_automotive_agent():
    """Get or create the compiled Automotive Support agent graph."""
    global _graph_instance
    if _graph_instance is None:
        _graph_instance = build_automotive_graph()
    return _graph_instance


async def run_agent(user_message: str, session_id: str = None):
    """
    Run the Automotive Support agent with a single user message.
    Returns the final state and response.
    """
    import uuid
    
    session_id = session_id or str(uuid.uuid4())
    initial_state = create_initial_state(session_id, user_message)
    
    agent = get_automotive_agent()
    config = {"configurable": {"thread_id": session_id}}
    
    result = await agent.ainvoke(initial_state, config)
    
    # Extract the last assistant message
    last_message = None
    for msg in reversed(result.get("messages", [])):
        if msg.get("role") == "assistant":
            last_message = msg["content"]
            break
    
    return {
        "response": last_message or "I'm sorry, I couldn't process that request.",
        "session_id": session_id,
        "intent": result.get("current_intent"),
        "escalated": result.get("escalation_needed", False),
        "kb_used": result.get("kb_used", False),
        "audit_log": result.get("audit_log", []),
    }