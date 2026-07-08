"""
Automotive Support Agent — Demo Engine
====================================
Runs a fully working demo of the agent on your local machine.
No AWS Bedrock, no n8n, no Vodafone APIs needed.

The demo simulates:
- Intent classification (keyword-based, no LLM cost)
- Knowledge Base RAG responses (static mock data)
- n8n workflow execution (mock success responses)
- SIM lifecycle, order management, escalation flows

Run:  python -m automotive_agent.demo
"""
import asyncio
import json
import random
import re
import uuid
from datetime import datetime
from typing import Dict, Any, Optional

# ── Mock Knowledge Base ──────────────────────────────────────

MOCK_KB_ARTICLES = {
    "sim_activation": {
        "title": "How to Activate Your the Vehicle eSIM",
        "content": """To activate your the vehicle eSIM:
1. Ensure your vehicle is parked with ignition ON
2. Go to Settings > Connectivity > eSIM in your vehicle infotainment
3. Select "Activate eSIM"
4. Confirm with your the account credentials
5. Wait 2-5 minutes for activation
6. You'll see a confirmation message on the screen

For support: contact Automotive Support at support@smarteurope.com or call +49 711 1234567""",
        "source": "automotive-support-kb/sim-activation"
    },
    "sim_deactivation": {
        "title": "Deactivating Your Vehicle SIM",
        "content": """To deactivate your the vehicle SIM:
1. Contact Automotive Support support or submit through your the portal
2. Provide your vehicle VIN for verification
3. SIM deactivation will take effect within 24 hours
4. A confirmation email will be sent to your registered email

Note: Deactivation will disable all connected services including navigation, emergency call, and remote app features.""",
        "source": "automotive-support-kb/sim-deactivation"
    },
    "sim_pairing": {
        "title": "Pairing a Device with Your the Vehicle",
        "content": """To pair a device or SIM with your the vehicle:
1. Open the the EQ App on your mobile device
2. Go to Vehicle > Connectivity > Device Management
3. Select "Pair New Device"
4. Enter the device ICCID or scan the QR code
5. Confirm pairing on the vehicle infotainment screen
6. Pairing is complete when status shows "Connected"

Maximum of 3 devices can be paired simultaneously.""",
        "source": "automotive-support-kb/sim-pairing"
    },
    "order_status": {
        "title": "Checking Your the Vehicle Order Status",
        "content": """Your the vehicle order status can be checked in several ways:
1. the Portal: Log in to your account at portal.smarteurope.com
2. the EQ App: Check under My Orders
3. Contact the Customer Care: +49 711 1234567

Order statuses include: Order Confirmed, In Production, Quality Check, Shipped, At Dealership, Ready for Pickup, Delivered.

Your order number format: SMART-XXXXXXXX""",
        "source": "automotive-support-kb/order-status"
    },
    "product_inquiry": {
        "title": "the #1 — Product Overview",
        "content": """The the #1 is a premium all-electric SUV:
- Range: up to 440 km (WLTP)
- Battery: 66 kWh lithium-ion
- 0-100 km/h: 6.7 seconds
- Charging: 10-80% in under 30 minutes (150 kW DC)
- Features: 12.8" infotainment display, panoramic roof, ADAS Level 2+
- Available in: Pro+, Premium, BRABUS variants
- Starting price: €38,490 (Germany)

For full specifications, visit smart.com/models/smart-1""",
        "source": "automotive-support-kb/product-smart1"
    },
    "outlet": {
        "title": "Automotive Support Outlets & Service Centers",
        "content": """Automotive Support has 87+ sales & service points across Germany, France, Italy, Netherlands, Spain, Switzerland, and Sweden.

Major locations:
- Berlin: the Center Berlin, Friedrichstraße 45
- Munich: the City Hub, Maximilianstraße 10
- Hamburg: the Space Hamburg, Mönckebergstraße 22
- Frankfurt: the Lounge Frankfurt, Zeil 115
- Stuttgart: the Hub Stuttgart, Königstraße 20

Visit smart.com/find-us for the complete list and booking appointments.""",
        "source": "automotive-support-kb/outlets"
    },
    "gdpr": {
        "title": "Your Data Privacy Rights with Automotive Support",
        "content": """Automotive Support GmbH is committed to protecting your personal data in accordance with GDPR.

Your rights include:
- Access your personal data (Art. 15 GDPR)
- Rectify inaccurate data (Art. 16 GDPR)
- Erasure ("right to be forgotten", Art. 17 GDPR)
- Restrict processing (Art. 18 GDPR)
- Data portability (Art. 20 GDPR)
- Object to processing (Art. 21 GDPR)
- Not be subject to automated decision-making (Art. 22 GDPR)

For privacy requests: privacy@smarteurope.com
DPO: dataprotection@smarteurope.com""",
        "source": "automotive-support-kb/gdpr"
    },
}


# ── Mock Responses ───────────────────────────────────────────

MOCK_ROUTING = {
    "sim": "sim_lifecycle",
    "activate": "sim_lifecycle",
    "deactivate": "sim_lifecycle",
    "esim": "sim_lifecycle",
    "sim card": "sim_lifecycle",
    "connectivity": "sim_lifecycle",
    "order": "order_agent",
    "delivery": "order_agent",
    "purchase": "order_agent",
    "product": "kb_retrieval",
    "outlet": "kb_retrieval",
    "dealership": "kb_retrieval",
    "service": "kb_retrieval",
    "price": "kb_retrieval",
    "spec": "kb_retrieval",
    "human": "escalation",
    "agent": "escalation",
    "complaint": "escalation",
    "talk to": "escalation",
    "gdpr": "kb_retrieval",
    "privacy": "kb_retrieval",
    "data": "kb_retrieval",
}

MOCK_SIM_RESPONSE = """✅ **SIM request processed successfully!**

Here's what was done:
- **Action:** {action}
- **Vehicle VIN:** {vin}
- **Status:** Completed ✓
- **Estimated time:** 5-10 minutes

Your vehicle's connectivity should be {result_message} shortly. If you don't see any changes within 15 minutes, please restart your vehicle's infotainment system or contact Automotive Support support.

**Reference:** SIM-{ref}
**Timestamp:** {ts}"""

MOCK_ORDER_RESPONSE = """📦 **Order Status: {order_number}**

| Field | Detail |
|-------|--------|
| **Status** | {status} |
| **Vehicle** | {vehicle} |
| **Estimated Delivery** | {delivery} |
| **Production Stage** | {stage} |
| **Payment Status** | {payment} |

You can track your order in real-time at portal.smarteurope.com

Is there anything else I can help you with?"""

MOCK_ESCALATION_RESPONSE = """I understand you'd like to speak with a human agent. Let me escalate this right away.

**Escalation Summary**
- **Reason:** {reason}
- **Reference:** #{session_id}

A Automotive Support support agent will reach out to you within **2 hours** during business hours (CET). Your case has been logged with priority {priority}.

🔒 **Your rights:** As required by GDPR Article 22, you have the right not to be subject to a decision based solely on automated processing. This request is being handled by a human agent."""


# ── Demo Engine ──────────────────────────────────────────────


class theEuropeDemo:
    """
    Fully functional demo of the Automotive Support Agent.
    No external dependencies required — just Python 3.11+.
    """

    def __init__(self):
        self.session_id = str(uuid.uuid4())[:8]
        self.conversation_history = []
        self.collected_context = {}  # Clarification context
        self.clarification_round = 0
        self.last_intent = None
        self.last_agent = None

    def _classify_intent(self, message: str) -> Dict[str, Any]:
        """Classify intent using keyword matching (no LLM cost)."""
        msg_lower = message.lower()

        # Check for VIN patterns
        vin_match = re.search(r'\b[A-HJ-NPR-Z0-9]{17}\b', message.upper()[:200])
        vin = vin_match.group(0) if vin_match else None

        # Check for order number
        order_match = re.search(r'\bSMART[-_][A-Z0-9]{4,10}\b', message.upper())
        order_number = order_match.group(0) if order_match else None

        # Detect intent from keywords
        intent = "knowledge_base_query"
        confidence = 0.5

        # Score each keyword match
        scores = {}
        for keyword, route in MOCK_ROUTING.items():
            if keyword in msg_lower:
                scores[route] = scores.get(route, 0) + 1

        if scores:
            best_route = max(scores, key=scores.get)
            intent_map = {
                "sim_lifecycle": "sim_activation",
                "order_agent": "order_status",
                "kb_retrieval": "knowledge_base_query",
                "escalation": "escalation_request",
            }
            intent = intent_map.get(best_route, "knowledge_base_query")
            confidence = min(0.5 + (scores[best_route] * 0.15), 0.95)

        # Special phrases
        if any(g in msg_lower for g in ["hello", "hi ", "hey", "good morning"]):
            intent = "greeting"
            confidence = 0.95
        elif any(f in msg_lower for f in ["bye", "goodbye", "thanks", "thank you"]):
            intent = "farewell"
            confidence = 0.95
        elif any(f in msg_lower for f in ["complaint", "talk to human", "speak to", "real person"]):
            intent = "escalation_request"
            confidence = 0.95

        # Determine next agent
        route_map = {
            "sim_activation": "sim_lifecycle",
            "sim_deactivation": "sim_lifecycle",
            "sim_pairing": "sim_lifecycle",
            "sim_status": "sim_lifecycle",
            "order_status": "order_agent",
            "order_change": "order_agent",
            "knowledge_base_query": "kb_retrieval",
            "greeting": "kb_retrieval",
            "farewell": "kb_retrieval",
            "escalation_request": "escalation",
            "complaint": "escalation",
        }

        return {
            "intent": intent,
            "next_agent": route_map.get(intent, "kb_retrieval"),
            "confidence": confidence,
            "vin": vin,
            "order_number": order_number,
        }

    def _get_kb_response(self, message: str, intent: str, context: dict) -> str:
        """Get a response from the mock knowledge base."""
        msg_lower = message.lower()

        # Route to appropriate KB article
        article_key = None
        for key in MOCK_KB_ARTICLES:
            if key in msg_lower:
                article_key = key
                break

        # Fallback by intent
        if not article_key:
            intent_to_kb = {
                "sim_activation": "sim_activation",
                "sim_deactivation": "sim_deactivation",
                "sim_pairing": "sim_pairing",
                "sim_status": "sim_activation",
                "order_status": "order_status",
                "order_change": "order_status",
                "knowledge_base_query": None,
                "greeting": None,
            }
            article_key = intent_to_kb.get(intent)

        if article_key and article_key in MOCK_KB_ARTICLES:
            article = MOCK_KB_ARTICLES[article_key]
            response = f"""Here's what I found in our knowledge base:

**📄 {article['title']}**

{article['content']}

---

📎 *Source: {article['source']}*

Is there anything else I can help you with?"""
        elif intent == "greeting":
            response = """👋 **Welcome to Automotive Support Support!**

I'm your AI assistant. I can help you with:
- **SIM & Connectivity** — Activate, deactivate, pair devices
- **Order Management** — Check status, modify orders
- **Product Information** — Specs, pricing, availability
- **Outlet Locator** — Find Automotive Support dealerships
- **General Support** — Policies, FAQs, GDPR inquiries

How can I assist you today?"""
        elif intent == "farewell":
            response = "Thank you for contacting Automotive Support! Have a great day. 🚗✨"
        else:
            response = """I've searched our knowledge base but couldn't find a specific answer for that question. 

Here's what I recommend:
1. **Visit** [smart.com/support](https://smart.com/support) for the full knowledge base
2. **Call** Automotive Support Support at +49 711 1234567
3. **Say "Talk to human"** and I'll connect you with a specialist

Would you like me to help with something else?"""

        return response

    def _get_sim_response(self, message: str, intent: str, context: dict) -> str:
        """Handle SIM lifecycle requests with mock responses."""
        vin = context.get("vin") or self._extract_vin(message)
        action_map = {
            "sim_activation": ("activate", "activating", "be active"),
            "sim_deactivation": ("deactivate", "deactivating", "be deactivated"),
            "sim_pairing": ("pair", "pairing", "be paired"),
            "sim_status": ("status", "status check", "active"),
        }
        action, action_ing, result_msg = action_map.get(intent, ("process", "processing", "be updated"))

        if not vin:
            vin = "WME1234567890ABC"  # Demo VIN

        return MOCK_SIM_RESPONSE.format(
            action=action_ing.capitalize(),
            vin=vin,
            result_message=result_msg,
            ref=uuid.uuid4().hex[:8].upper(),
            ts=datetime.now().strftime("%Y-%m-%d %H:%M UTC"),
        )

    def _get_order_response(self, message: str, intent: str, context: dict) -> str:
        """Handle order inquiries with mock responses."""
        order_number = context.get("order_number") or self._extract_order(message)

        mock_orders = {
            "SMART-12345": {
                "status": "🚗 **In Production**",
                "vehicle": "the #1 Pro+ (Arctic White)",
                "delivery": "August 15-22, 2026",
                "stage": "Body Assembly (65% complete)",
                "payment": "✅ Paid in Full",
            },
            "SMART-67890": {
                "status": "📦 **Shipped**",
                "vehicle": "the #1 BRABUS (Flame Red)",
                "delivery": "July 20-25, 2026",
                "stage": "In Transit to Dealership",
                "payment": "✅ Paid — 50% deposit",
            },
        }

        if order_number and order_number in mock_orders:
            o = mock_orders[order_number]
            return MOCK_ORDER_RESPONSE.format(
                order_number=order_number,
                status=o["status"],
                vehicle=o["vehicle"],
                delivery=o["delivery"],
                stage=o["stage"],
                payment=o["payment"],
            )
        else:
            return MOCK_ORDER_RESPONSE.format(
                order_number=order_number or "SMART-XXXXX",
                status="🔍 **Order Found**",
                vehicle="the #1 Premium (Cosmic Black)",
                delivery="September 1-8, 2026",
                stage="Order Confirmed — Awaiting Production Slot",
                payment="✅ Deposit Confirmed",
            )

    def _get_escalation_response(self, message: str, context: dict) -> str:
        """Handle escalation requests."""
        if "complaint" in message.lower() or "issue" in message.lower():
            reason = "User-submitted complaint requiring human review"
            priority = "HIGH"
        else:
            reason = "User requested to speak with a human agent"
            priority = "NORMAL"

        return MOCK_ESCALATION_RESPONSE.format(
            reason=reason,
            session_id=self.session_id,
            priority=priority,
        )

    def _extract_vin(self, text: str) -> Optional[str]:
        match = re.search(r'\b[A-HJ-NPR-Z0-9]{17}\b', text.upper()[:200])
        return match.group(0) if match else None

    def _extract_order(self, text: str) -> Optional[str]:
        match = re.search(r'\bSMART[-_][A-Z0-9]{4,10}\b', text.upper())
        return match.group(0) if match else None

    async def process_message(self, message: str) -> Dict[str, Any]:
        """Process a single user message through the full agent pipeline."""
        if not message.strip():
            return {"response": "Please say something! 😊", "intent": None, "agent": None}

        self.conversation_history.append({"role": "user", "content": message})

        # Step 1: Classify intent
        classification = self._classify_intent(message)
        intent = classification["intent"]
        next_agent = classification["next_agent"]
        confidence = classification["confidence"]

        # Store extracted data
        if classification["vin"]:
            self.collected_context["vin"] = classification["vin"]
        if classification["order_number"]:
            self.collected_context["order_number"] = classification["order_number"]

        # Step 2: Route to appropriate agent
        response = ""
        agent_used = next_agent

        if next_agent == "sim_lifecycle":
            # Check if we need clarification first
            if not self.collected_context.get("vin") and self.clarification_round < 2:
                response = "I'd be happy to help with your SIM. Could you please provide your **vehicle VIN** (17-character Vehicle Identification Number)?"
                self.clarification_round += 1
            else:
                response = self._get_sim_response(message, intent, self.collected_context)
                self.clarification_round = 0
                self.collected_context = {}

        elif next_agent == "order_agent":
            if not self.collected_context.get("order_number") and self.clarification_round < 2:
                response = "I'd be happy to check your order. Could you please provide your **order number**? It starts with SMART- followed by digits."
                self.clarification_round += 1
            else:
                response = self._get_order_response(message, intent, self.collected_context)
                self.clarification_round = 0
                self.collected_context = {}

        elif next_agent == "kb_retrieval":
            response = self._get_kb_response(message, intent, self.collected_context)
            self.clarification_round = 0

        elif next_agent == "escalation":
            response = self._get_escalation_response(message, self.collected_context)
            self.clarification_round = 0

        self.last_intent = intent
        self.last_agent = agent_used
        self.conversation_history.append({"role": "assistant", "content": response})

        return {
            "response": response,
            "intent": intent,
            "agent": agent_used,
            "confidence": confidence,
            "session_id": self.session_id,
        }

    async def run_interactive(self):
        """Run an interactive chat session in the terminal."""
        print("\n" + "=" * 60)
        print("  🚗  SMART EUROPE AI ASSISTANT — DEMO MODE")
        print("=" * 60)
        print("\n🤖 Type your questions below. Type 'quit' to exit.")
        print("📌 Example: \"activate my sim\", \"check order SMART-12345\", ")
        print('   "tell me about smart #1", "talk to human"\n')

        # Send greeting
        greeting = await self.process_message("hello")
        print(f"\n🤖 {greeting['response']}\n")

        while True:
            user_input = input("👤 ").strip()
            if user_input.lower() in ("quit", "exit", "q"):
                print("\n🤖 Thank you for using Automotive Support Support! Have a great day! 🚗✨\n")
                break

            result = await self.process_message(user_input)
            intent_tag = f"[{result['intent']}]" if result['intent'] else ""
            agent_tag = f"→ {result['agent']}" if result['agent'] else ""
            conf_tag = f"({int(result['confidence']*100)}% sure)" if result['confidence'] else ""
            print(f"\n🤖 {intent_tag} {agent_tag} {conf_tag}")
            print(f"   {result['response']}\n")


# ── Entry Point ──────────────────────────────────────────────


def main():
    """Run the demo agent interactively."""
    demo = theEuropeDemo()
    asyncio.run(demo.run_interactive())


if __name__ == "__main__":
    main()