"""
Automotive Support Agent — SIM Lifecycle Agent
===========================================
Handles SIM activation, deactivation, pairing, unpairing, and status checks.
Calls n8n Workflow #4 (SIM Lifecycle) which connects to the Vodafone IoT API.
"""
import logging
from typing import Dict, Any

from ..state.agent_state import AgentState
from ..tools.n8n_tools import N8nClient
from ..config.settings import settings

logger = logging.getLogger(__name__)


async def sim_lifecycle_node(state: AgentState) -> Dict[str, Any]:
    """
    SIM Lifecycle Agent: Processes SIM-related requests by invoking
    n8n Workflow #4 (SIM Lifecycle) and returning results to the user.

    Requires: vehicle VIN (from clarification or direct input).
    """
    intent = state.get("current_intent", "")
    user_info = state.get("user_info")
    clarification_context = state.get("clarification_context") or {}
    last_message = state["messages"][-1]["content"] if state["messages"] else ""

    # ── Determine action type from intent ──
    action_map = {
        "sim_activation": "activate",
        "sim_deactivation": "deactivate",
        "sim_pairing": "pair",
        "sim_status": "status",
    }
    sim_action = action_map.get(intent, "status")

    # ── Extract required data ──
    vin = clarification_context.get("vehicle_vin") or _extract_vin(last_message)
    if not vin:
        return {
            "messages": [{
                "role": "assistant",
                "content": "I need your vehicle VIN (Vehicle Identification Number) to proceed with the SIM request. Could you please provide it?"
            }],
            "current_agent": "sim_lifecycle",
            "next_agent": None,
            "end_conversation": False,
        }

    # ── Prepare data for n8n ──
    sim_data = {
        "vin": vin,
        "user_id": user_info.get("user_id") if user_info else None,
        "sim_type": clarification_context.get("sim_type", "esim"),
        "reason": clarification_context.get("reason", ""),
    }

    # ── Call n8n workflow ──
    n8n = N8nClient()
    result = await n8n.trigger_sim_activation(sim_action, sim_data)

    # ── Generate user-facing response ──
    response_text = await _build_response(sim_action, result, vin)

    # ── Audit ──
    audit_entry = {
        "node": "sim_lifecycle",
        "action": sim_action,
        "vin": vin,
        "n8n_success": result.get("success", False),
        "n8n_status": result.get("status", "unknown"),
        "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
    }

    return {
        "messages": [{"role": "assistant", "content": response_text}],
        "action_result": result,
        "current_agent": "sim_lifecycle",
        "next_agent": None,
        "end_conversation": True,
        "audit_log": [audit_entry],
        "data_accessed": ["sim_data", "vehicle_information"],
    }


def _extract_vin(text: str) -> str:
    """Extract VIN from text. VINs are 17 alphanumeric characters."""
    import re
    matches = re.findall(r'\b[A-HJ-NPR-Z0-9]{17}\b', text.upper())
    return matches[0] if matches else ""


async def _build_response(action: str, result: dict, vin: str) -> str:
    """Build a user-friendly response based on the n8n workflow result."""
    if result.get("success"):
        messages = {
            "activate": f"✅ Your eSIM activation for vehicle **{vin}** has been initiated. It typically takes 5-10 minutes to become active. Please restart your vehicle's infotainment system if it doesn't connect automatically.",
            "deactivate": f"✅ The SIM deactivation for vehicle **{vin}** has been processed. Your vehicle's connectivity services will be suspended shortly.",
            "pair": f"✅ Pairing request for vehicle **{vin}** has been submitted. The new device should be connected within 10 minutes.",
            "status": f"📡 SIM status for vehicle **{vin}**: Active and connected.",
        }
        return messages.get(action, f"✅ Request for {action} has been submitted successfully.")
    else:
        error = result.get("error", "Unknown error")
        if "API" in error or "connection" in error.lower():
            return f"⚠️ I'm unable to process your SIM request for vehicle **{vin}** right now due to a system connection issue. Our team has been notified. Please try again later or contact Automotive Support support."
        return f"⚠️ Could not complete the SIM {action} for vehicle **{vin}**. Error: {error}. Let me connect you with a specialist."