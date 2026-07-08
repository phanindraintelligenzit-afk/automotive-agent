"""
Automotive Support Agent — Clarification Agent
===========================================
Handles ambiguous or incomplete user requests by asking targeted
follow-up questions. Accumulates context until the intent is clear.
"""
import logging
from typing import Dict, Any

from ..state.agent_state import AgentState
from ..tools.n8n_tools import N8nClient
from ..config.settings import settings


# Clarification question templates by intent
CLARIFICATION_TEMPLATES = {
    "sim_activation": {
        "question": "I'd be happy to help with your SIM. Could you please tell me:",
        "fields": [
            {"key": "vehicle_vin", "question": "What is your vehicle's VIN (Vehicle Identification Number)?", "optional": False},
            {"key": "sim_type", "question": "Are you activating an eSIM or a physical SIM?", "optional": True},
            {"key": "purpose", "question": "Is this for personal use or a fleet/company vehicle?", "optional": True},
        ],
    },
    "sim_deactivation": {
        "question": "I can help deactivate a SIM. Let me get some details:",
        "fields": [
            {"key": "vehicle_vin", "question": "Please provide your vehicle VIN.", "optional": False},
            {"key": "reason", "question": "Can you tell me why you want to deactivate the SIM?", "optional": True},
            {"key": "transfer_plan", "question": "Would you like to transfer the data plan to a new SIM?", "optional": True},
        ],
    },
    "sim_status": {
        "question": "Let me check your SIM status. I'll need:",
        "fields": [
            {"key": "vehicle_vin", "question": "What is your vehicle VIN?", "optional": False},
        ],
    },
    "order_status": {
        "question": "I'll look up your order. Please provide:",
        "fields": [
            {"key": "order_number", "question": "What is your order number?", "optional": False},
            {"key": "customer_id", "question": "What is your customer ID or email address?", "optional": True},
        ],
    },
    "order_change": {
        "question": "I can help modify your order. Let me gather some details:",
        "fields": [
            {"key": "order_number", "question": "What is your order number?", "optional": False},
            {"key": "change_description", "question": "What would you like to change?", "optional": False},
            {"key": "urgency", "question": "Is this change urgent? (Yes/No)", "optional": True},
        ],
    },
    "product_inquiry": {
        "question": "I'd be happy to tell you more! What specific product are you interested in?",
        "fields": [
            {"key": "product_name", "question": "Which the product or model are you asking about?", "optional": True},
            {"key": "topic", "question": "Are you looking for specs, pricing, availability, or something else?", "optional": True},
        ],
    },
}


async def clarification_node(state: AgentState) -> Dict[str, Any]:
    """
    Clarification Agent: Asks structured follow-up questions when the
    user's intent is ambiguous or more information is needed.
    
    Manages multiple rounds of Q&A (up to MAX_CLARIFICATION_ROUNDS).
    When enough context is gathered, routes back to the appropriate agent.
    """
    intent = state.get("current_intent", "knowledge_base_query")
    clarification_context = state.get("clarification_context") or {}
    last_message = state["messages"][-1]["content"] if state["messages"] else ""

    # ── If user just answered a clarification question, store the answer ──
    if clarification_context.get("_last_asked_field"):
        field = clarification_context["_last_asked_field"]
        clarification_context[field] = last_message
        clarification_context["_last_asked_field"] = None
        clarification_context["_round"] = clarification_context.get("_round", 0) + 1

    # ── Get the template for this intent ──
    template = CLARIFICATION_TEMPLATES.get(intent)
    if not template:
        # Generic clarification
        response = (
            "I'd like to help you with that! Could you please provide a bit more detail "
            "so I can understand exactly what you need?"
        )
        return {
            "messages": [{"role": "assistant", "content": response}],
            "clarification_context": clarification_context,
            "current_agent": "clarification",
            "next_agent": None,
            "end_conversation": False,
        }

    # ── Find the next unanswered required field ──
    next_field = None
    for field in template["fields"]:
        if field["key"] not in clarification_context and not field.get("optional", False):
            next_field = field
            break

    if next_field is None:
        # All required fields collected — check optional fields
        for field in template["fields"]:
            if field["key"] not in clarification_context and field.get("optional", True):
                next_field = field
                break

    # ── Build the question ──
    max_rounds = settings.MAX_CLARIFICATION_ROUNDS
    current_round = clarification_context.get("_round", 0)

    if next_field:
        # Still need more info
        response = f"{template['question']}\n\n{next_field['question']}"

        if current_round >= max_rounds:
            # Hit max rounds — offer escalation
            response = (
                "I've asked all the required questions. Let me connect you with a "
                "Automotive Support specialist who can take it from here."
            )
            return {
                "messages": [{"role": "assistant", "content": response}],
                "clarification_context": clarification_context,
                "current_agent": "clarification",
                "escalation_needed": True,
                "escalation_reason": f"Max clarification rounds ({max_rounds}) reached for intent: {intent}",
                "next_agent": None,
                "end_conversation": True,
            }

        # Store which field we're asking about
        clarification_context["_last_asked_field"] = next_field["key"]

        return {
            "messages": [{"role": "assistant", "content": response}],
            "clarification_context": clarification_context,
            "current_agent": "clarification",
            "next_agent": None,
            "end_conversation": False,
        }
    else:
        # All fields collected — route to the right agent
        intent_routes = {
            "sim_activation": "sim_lifecycle",
            "sim_deactivation": "sim_lifecycle",
            "sim_pairing": "sim_lifecycle",
            "sim_status": "sim_lifecycle",
            "order_status": "order_agent",
            "order_change": "order_agent",
            "product_inquiry": "kb_retrieval",
        }
        next_agent = intent_routes.get(intent, "kb_retrieval")

        audit_entry = {
            "node": "clarification",
            "rounds": current_round,
            "collected_fields": {k: v for k, v in clarification_context.items() if not k.startswith("_")},
            "routing_to": next_agent,
            "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
        }

        return {
            "current_agent": "clarification",
            "next_agent": next_agent,
            "clarification_needed": False,
            "end_conversation": False,
            "audit_log": [audit_entry],
        }