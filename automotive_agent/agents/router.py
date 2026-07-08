"""
Automotive Support Agent — Router Agent
====================================
First node in the LangGraph. Classifies user intent and routes to the
correct agent sub-graph. If intent is ambiguous, routes to Clarification.
"""
import logging
from typing import Dict, Any

from ..state.agent_state import AgentState
from ..config.settings import settings

logger = logging.getLogger(__name__)

# Intent categories mapped to target agents
INTENT_ROUTES = {
    "knowledge_base_query": "kb_retrieval",
    "sim_activation": "sim_lifecycle",
    "sim_deactivation": "sim_lifecycle",
    "sim_pairing": "sim_lifecycle",
    "sim_status": "sim_lifecycle",
    "order_status": "order_agent",
    "order_change": "order_agent",
    "product_inquiry": "order_agent",
    "outlet_inquiry": "order_agent",
    "account_inquiry": "escalation",
    "complaint": "escalation",
    "financial_transaction": "escalation",  # Mandatory human
    "greeting": "kb_retrieval",  # Greetings route to KB for general info
    "farewell": "kb_retrieval",
}


INTENT_DESCRIPTIONS = {
    "knowledge_base_query": "User wants general information about Automotive Support products, services, or policies",
    "sim_activation": "User wants to activate a new SIM card for their vehicle's connectivity",
    "sim_deactivation": "User wants to deactivate a SIM card",
    "sim_pairing": "User wants to pair or unpair a device/SIM with their account",
    "sim_status": "User wants to check the status of their SIM/connectivity",
    "order_status": "User wants to check the status of their order",
    "order_change": "User wants to modify an existing order",
    "product_inquiry": "User has questions about a specific product (vehicle, accessory, service)",
    "outlet_inquiry": "User wants information about the outlets/dealerships",
    "account_inquiry": "User has questions about their account, billing, or personal data",
    "complaint": "User has a complaint or issue that needs human attention",
    "financial_transaction": "User wants to make a payment, refund, or financial operation (MUST escalate)",
    "greeting": "User is greeting the assistant or starting a conversation",
    "farewell": "User is ending the conversation",
}


async def router_node(state: AgentState) -> Dict[str, Any]:
    """
    Router Agent: Classifies the user's latest message and determines the intent.
    Uses Claude Sonnet on Bedrock for classification.

    Returns state updates including:
    - current_intent: classified intent
    - confidence: classification confidence
    - next_agent: where to route next
    - clarification_needed: if intent is unclear
    """
    last_message = state["messages"][-1]["content"] if state["messages"] else ""

    # ── Simple keyword fallback routing (for cold-start / Bedrock unavailable) ──
    intent = _keyword_routing(last_message)

    # ── LLM-based classification (primary path) ──
    llm_intent, confidence = await _llm_classify(last_message, state.get("clarification_context"))

    # Use LLM result if confidence is higher than keyword fallback
    if llm_intent and confidence > 0.5:
        intent, confidence = llm_intent, confidence
    else:
        confidence = 0.5  # Moderate confidence for keyword match

    # ── Decision: route or clarify? ──
    clarification_needed = confidence < settings.CONFIDENCE_THRESHOLD

    if clarification_needed:
        next_agent = "clarification"
    elif intent in INTENT_ROUTES:
        next_agent = INTENT_ROUTES[intent]
    else:
        # Unknown intent — route to KB for general response
        next_agent = "kb_retrieval"
        intent = "knowledge_base_query"

    # ── Audit log ──
    audit_entry = {
        "node": "router",
        "input": last_message[:200],
        "classified_intent": intent,
        "confidence": confidence,
        "next_agent": next_agent,
        "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
    }

    return {
        "current_intent": intent,
        "sub_intent": None,
        "confidence": confidence,
        "clarification_needed": clarification_needed,
        "next_agent": next_agent,
        "current_agent": "router",
        "audit_log": [audit_entry],
    }


async def _llm_classify(message: str, context: Dict = None) -> tuple:
    """
    Use Bedrock Claude Sonnet to classify intent.
    Falls back to keyword matching if Bedrock is unavailable.
    """
    try:
        import boto3
        import json

        client = boto3.client("bedrock-runtime", region_name=settings.AWS_REGION)

        intent_options = "\n".join(
            [f"  - {k}: {v}" for k, v in INTENT_DESCRIPTIONS.items()]
        )

        prompt = f"""Given the following user message, classify their intent.

Available intents:
{intent_options}

User message: "{message}"

Respond with valid JSON only:
{{
  "intent": "one_of_the_above_intents",
  "confidence": 0.0-1.0,
  "reasoning": "brief one-line explanation"
}}"""

        response = client.invoke_model(
            modelId=settings.BEDROCK_MODEL_ID,
            contentType="application/json",
            accept="application/json",
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 200,
                "temperature": 0.0,
                "messages": [{"role": "user", "content": prompt}],
            }),
        )

        response_body = json.loads(response["body"].read())
        content = response_body.get("content", [{}])[0].get("text", "{}")

        # Parse JSON from response
        result = json.loads(content)
        intent = result.get("intent", "knowledge_base_query")
        confidence = float(result.get("confidence", 0.5))

        # Validate intent is in our list
        if intent not in INTENT_ROUTES:
            intent = "knowledge_base_query"
            confidence = 0.5

        return intent, confidence

    except Exception as e:
        logger.warning(f"LLM intent classification failed: {e}. Using keyword fallback.")
        return None, 0.0


def _keyword_routing(message: str) -> str:
    """Simple keyword-based routing fallback."""
    msg_lower = message.lower()

    greetings = {"hello", "hi ", "hey", "good morning", "good afternoon"}
    farewells = {"bye", "goodbye", "thanks", "thank you"}
    sim_kw = {"sim", "activate", "deactivate", "connectivity", "data plan"}
    order_kw = {"order", "delivery", "purchase", "booking"}
    kb_kw = {"what", "how", "when", "where", "tell me", "information", "policy"}

    if any(g in msg_lower for g in greetings):
        return "greeting"
    if any(f in msg_lower for f in farewells):
        return "farewell"
    if any(s in msg_lower for s in sim_kw):
        ratio = sum(1 for s in sim_kw if s in msg_lower) / len(sim_kw)
        return "sim_activation" if ratio > 0.2 else "knowledge_base_query"
    if any(o in msg_lower for o in order_kw):
        return "order_status"

    return "knowledge_base_query"