"""
Automotive Support Agent — Escalation Agent
========================================
Handles escalation to human agents when:
1. User explicitly requests a human
2. Intent requires mandatory human intervention (financial, legal)
3. Agent cannot resolve the request
4. Max clarification rounds reached
"""
import logging
from typing import Dict, Any

from ..state.agent_state import AgentState
from ..config.settings import settings

logger = logging.getLogger(__name__)


async def escalation_node(state: AgentState) -> Dict[str, Any]:
    """
    Escalation Agent: Creates a structured escalation ticket and
    informs the user about the handoff process.

    GDPR requirement: Must inform user of their right to human intervention
    and document the escalation reason.
    """
    intent = state.get("current_intent", "")
    escalation_reason = state.get("escalation_reason") or _derive_reason(intent)
    user_info = state.get("user_info")
    clarification_context = state.get("clarification_context") or {}
    last_message = state["messages"][-1]["content"] if state["messages"] else ""

    # ── Build escalation summary ──
    escalation_data = {
        "reason": escalation_reason,
        "intent": intent,
        "user_summary": user_info.get("name", "Unknown user") if user_info else "Unknown user",
        "context": {
            "last_message": last_message[:500],
            "clarification_data": {k: v for k, v in clarification_context.items() if not k.startswith("_")},
            "kb_used": state.get("kb_used", False),
            "sessions": state["session_id"],
        },
        "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
    }

    # ── Generate appropriate response ──
    if intent in settings.MANDATORY_HUMAN_INTENTS:
        human_rights_notice = (
            "\n\n🔒 **Your rights:** As required by GDPR Article 22, you have the right "
            "not to be subject to a decision based solely on automated processing. "
            "This request is being handled by a human agent as required."
        )
    else:
        human_rights_notice = ""

    if state.get("human_intervention_offered"):
        # Returning user — already offered human intervention
        response = (
            f"I understand you'd like to speak with a human agent. Let me escalate this right away.\n\n"
            f"**Escalation Summary**\n"
            f"- **Reason:** {escalation_reason}\n"
            f"- **Reference:** #{state['session_id'][:8]}\n\n"
            f"A Automotive Support support agent will reach out to you shortly. "
            f"Typical response time is within 2 hours during business hours (CET)."
            f"{human_rights_notice}"
        )
    else:
        # First escalation offer
        response = (
            f"I'm sorry I couldn't fully resolve this for you. Let me connect you with a "
            f"Automotive Support specialist who can help.\n\n"
            f"**Escalation Summary**\n"
            f"- **Reason:** {escalation_reason}\n"
            f"- **Reference:** #{state['session_id'][:8]}\n\n"
            f"A member of our support team will follow up with you soon. "
            f"You should hear back within **2 hours** during business hours (CET)."
            f"{human_rights_notice}"
        )

    # ── Audit ──
    audit_entry = {
        "node": "escalation",
        "reason": escalation_reason,
        "intent": intent,
        "mandatory_human": intent in settings.MANDATORY_HUMAN_INTENTS,
        "escalation_data": escalation_data,
        "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
    }

    return {
        "messages": [{"role": "assistant", "content": response}],
        "escalation_needed": True,
        "escalation_reason": escalation_reason,
        "human_intervention_offered": True,
        "current_agent": "escalation",
        "next_agent": None,
        "end_conversation": True,
        "audit_log": [audit_entry],
        "data_accessed": ["user_profile", "escalation_data"],
    }


def _derive_reason(intent: str) -> str:
    """Derive a human-readable escalation reason from the intent."""
    REASONS = {
        "financial_transaction": "User requested a financial transaction — requires human authorization",
        "account_closure": "User requested account closure — requires manual processing",
        "personal_data_export": "User requested personal data export (GDPR Article 15/20) — requires verification",
        "legal_request": "User made a legal or compliance request — requires legal team review",
        "complaint": "User submitted a complaint — requires human review",
        "escalation_request": "User explicitly requested to speak with a human agent",
    }
    return REASONS.get(intent, f"Unable to resolve intent '{intent}' automatically — escalated to human agent")