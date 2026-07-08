"""
Automotive Support Agent — Shared State Schema
=========================================
Defines the LangGraph state that flows through all agent nodes.
"""
from typing import Dict, List, Optional, Literal, Any, TypedDict, Annotated
import operator


class UserInfo(TypedDict, total=False):
    """Information about the authenticated user making the request."""
    user_id: str
    name: str
    role: str  # customer, dealer, admin
    account_type: str  # individual, fleet, corporate
    region: str  # EU country


class KBResult(TypedDict, total=False):
    """A single knowledge base article result."""
    article_id: str
    title: str
    content: str
    relevance_score: float
    source_url: str


class ActionRequest(TypedDict, total=False):
    """A structured action request that will be forwarded to n8n or external system."""
    action_type: str  # sim_activate, sim_deactivate, order_status, order_change, etc.
    parameters: Dict[str, Any]
    workflow_id: Optional[str]  # n8n workflow ID
    status: str  # pending, in_progress, completed, failed
    result: Optional[Dict[str, Any]]
    error: Optional[str]


class AgentState(TypedDict):
    """
    The shared state object for the Automotive Support LangGraph agent.
    All agent nodes read from and write to this state.
    """
    # ── Conversation ──────────────────────────────────────────
    messages: Annotated[List[Dict[str, Any]], operator.add]
    """List of conversation messages (human + AI)."""

    session_id: str
    """Unique session identifier."""

    # ── Context ───────────────────────────────────────────────
    user_info: Optional[UserInfo]
    """Information about the current user (set after auth)."""

    current_intent: Optional[str]
    """Classified intent of the current query."""

    sub_intent: Optional[str]
    """More specific subclassification (e.g., 'activate_sim', 'check_order')."""

    confidence: Optional[float]
    """Confidence of intent classification (0.0 - 1.0)."""

    # ── Clarification ─────────────────────────────────────────
    clarification_needed: bool
    """True if the agent needs to ask clarifying questions."""

    clarification_question: Optional[str]
    """The current question to ask the user."""

    clarification_context: Optional[Dict[str, Any]]
    """Accumulated clarification data from user answers."""

    # ── Knowledge Base ────────────────────────────────────────
    kb_query: Optional[str]
    """The query sent to the knowledge base."""

    kb_results: Annotated[List[KBResult], operator.add]
    """Results retrieved from knowledge base (RAG)."""

    kb_used: bool
    """Whether KB was consulted for the current turn."""

    # ── Action / Execution ────────────────────────────────────
    action_requests: Annotated[List[ActionRequest], operator.add]
    """Actions that need to be (or have been) executed via n8n."""

    current_action: Optional[ActionRequest]
    """The action currently being processed."""

    action_result: Optional[Dict[str, Any]]
    """Result from the n8n action execution."""

    # ── Escalation ────────────────────────────────────────────
    escalation_needed: bool
    """True if the conversation needs to be escalated to a human."""

    escalation_reason: Optional[str]
    """Reason for escalation."""

    escalation_recipient: Optional[str]
    """Who to escalate to (e.g., 'tier2_support', 'dealer_ops')."""

    # ── Routing ───────────────────────────────────────────────
    current_agent: str
    """Which agent node is currently active."""

    next_agent: Optional[str]
    """Next agent to route to (set by router)."""

    end_conversation: bool
    """True when the conversation flow is complete."""

    # ── GDPR / Audit ──────────────────────────────────────────
    audit_log: Annotated[List[Dict[str, Any]], operator.add]
    """Audit trail of every action taken by the agent (for GDPR compliance)."""

    data_accessed: Annotated[List[str], operator.add]
    """List of data types/categories accessed during this session."""

    human_intervention_offered: bool
    """Whether the user was informed of their right to human intervention."""


def create_initial_state(session_id: str, user_message: str, user_info: Optional[UserInfo] = None) -> AgentState:
    """Create a fresh agent state for a new conversation turn."""
    return {
        "messages": [
            {"role": "human", "content": user_message}
        ],
        "session_id": session_id,
        "user_info": user_info,
        "current_intent": None,
        "sub_intent": None,
        "confidence": None,
        "clarification_needed": False,
        "clarification_question": None,
        "clarification_context": None,
        "kb_query": None,
        "kb_results": [],
        "kb_used": False,
        "action_requests": [],
        "current_action": None,
        "action_result": None,
        "escalation_needed": False,
        "escalation_reason": None,
        "escalation_recipient": None,
        "current_agent": "router",
        "next_agent": None,
        "end_conversation": False,
        "audit_log": [],
        "data_accessed": [],
        "human_intervention_offered": False,
    }