"""
Automotive Support Agent — Order Agent
====================================
Handles order status inquiries and change requests.
Calls n8n Workflows #1 (Order Ingestion) and #3 (Product Change).
"""
import logging
from typing import Dict, Any

from ..state.agent_state import AgentState
from ..tools.n8n_tools import N8nClient
from ..config.settings import settings

logger = logging.getLogger(__name__)


async def order_agent_node(state: AgentState) -> Dict[str, Any]:
    """
    Order Agent: Handles order inquiries, modifications, and
    product/outlet related requests by invoking n8n workflows.
    """
    intent = state.get("current_intent", "")
    clarification_context = state.get("clarification_context") or {}
    last_message = state["messages"][-1]["content"] if state["messages"] else ""

    n8n = N8nClient()

    # ── Route by sub-intent ──
    if intent == "order_status":
        return await _handle_order_status(state, clarification_context, last_message, n8n)
    elif intent == "order_change":
        return await _handle_order_change(state, clarification_context, last_message, n8n)
    elif intent == "outlet_inquiry":
        return await _handle_outlet_inquiry(state, clarification_context, last_message, n8n)
    else:
        # Fallback: KB query for generic product info
        from ..agents.kb_retrieval import kb_retrieval_node
        return await kb_retrieval_node(state)


async def _handle_order_status(
    state: AgentState, context: dict, message: str, n8n: N8nClient
) -> Dict[str, Any]:
    """Check order status via n8n (connects to the Order API)."""
    order_number = context.get("order_number") or _extract_order_number(message)

    if not order_number:
        return {
            "messages": [{"role": "assistant", "content": "I need your order number to check the status. It should start with 'SMART-' followed by digits."}],
            "current_agent": "order_agent",
            "next_agent": None,
            "end_conversation": False,
        }

    result = await n8n.trigger_order_ingestion({
        "action": "check_status",
        "order_number": order_number,
        "customer_id": context.get("customer_id", ""),
    })

    if result.get("success"):
        status_data = result.get("result", {})
        order_status = status_data.get("status", "Processing")
        eta = status_data.get("estimated_delivery", "to be confirmed")
        response = (
            f"📦 **Order {order_number}**\n"
            f"**Status:** {order_status}\n"
            f"**Estimated Delivery:** {eta}\n\n"
            f"Is there anything else I can help you with regarding this order?"
        )
    else:
        response = f"⚠️ I couldn't retrieve the status for order {order_number}. The order system may be temporarily unavailable. Please try again later."

    audit_entry = {
        "node": "order_agent",
        "action": "order_status",
        "order_number": order_number,
        "success": result.get("success", False),
        "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
    }

    return {
        "messages": [{"role": "assistant", "content": response}],
        "action_result": result,
        "current_agent": "order_agent",
        "next_agent": None,
        "end_conversation": True,
        "audit_log": [audit_entry],
        "data_accessed": ["order_information"],
    }


async def _handle_order_change(
    state: AgentState, context: dict, message: str, n8n: N8nClient
) -> Dict[str, Any]:
    """Handle order modification requests."""
    order_number = context.get("order_number") or _extract_order_number(message)
    change_desc = context.get("change_description") or message

    if not order_number:
        return {
            "messages": [{"role": "assistant", "content": "I need your order number to process the change. Your order number should start with 'SMART-'."}],
            "current_agent": "order_agent",
            "next_agent": None,
            "end_conversation": False,
        }

    result = await n8n.trigger_product_change({
        "action": "modify_order",
        "order_number": order_number,
        "change_request": change_desc,
        "urgency": context.get("urgency", "normal"),
    })

    if result.get("success"):
        response = (
            f"✅ Your change request for order **{order_number}** has been submitted for review. "
            f"A Automotive Support representative will confirm within 24 hours.\n\n"
            f"**Requested change:** {change_desc[:200]}"
        )
    else:
        response = f"⚠️ I couldn't submit the change for order {order_number}. This may require manual processing. Let me connect you with a specialist."

    audit_entry = {
        "node": "order_agent",
        "action": "order_change",
        "order_number": order_number,
        "success": result.get("success", False),
        "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
    }

    return {
        "messages": [{"role": "assistant", "content": response}],
        "current_agent": "order_agent",
        "next_agent": None,
        "end_conversation": True,
        "audit_log": [audit_entry],
    }


async def _handle_outlet_inquiry(
    state: AgentState, context: dict, message: str, n8n: N8nClient
) -> Dict[str, Any]:
    """Handle outlet/dealership inquiries via KB."""
    from ..agents.kb_retrieval import kb_retrieval_node
    return await kb_retrieval_node(state)


def _extract_order_number(text: str) -> str:
    """Extract order number from text. Automotive Support orders: SMART-XXXXX."""
    import re
    matches = re.findall(r'\bSMART[-_][A-Z0-9]{4,10}\b', text.upper())
    return matches[0] if matches else ""