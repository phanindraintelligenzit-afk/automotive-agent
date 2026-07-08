"""
Automotive Support Agent — Knowledge Base Retrieval Agent
======================================================
Handles RAG on the knowledge base using Bedrock Knowledge Bases.
Returns answers with citations.
"""
import logging
from typing import Dict, Any

from ..state.agent_state import AgentState
from ..tools.kb_tools import BedrockKnowledgeBase
from ..config.settings import settings

logger = logging.getLogger(__name__)


async def kb_retrieval_node(state: AgentState) -> Dict[str, Any]:
    """
    KB Retrieval Agent: Queries the knowledge base for relevant articles
    and generates a response with citations.

    Triggered when:
    - User asks a general knowledge/FAQ question
    - Router routes 'knowledge_base_query' or 'greeting' here
    - Clarification is complete and needs KB info
    """
    last_message = state["messages"][-1]["content"] if state["messages"] else ""
    intent = state.get("current_intent", "")
    clarification_context = state.get("clarification_context")

    # Build the query from the user's message + clarification context
    query = last_message
    if clarification_context:
        extra = " ".join(
            f"{k}: {v}" for k, v in clarification_context.items()
            if isinstance(v, str)
        )
        if extra:
            query = f"{last_message} | Context: {extra}"

    # ── Query the knowledge base ──
    kb = BedrockKnowledgeBase()
    
    # Try retrieve+generate first (best quality)
    rag_result = await kb.generate_with_kb(query, user_context=last_message)
    
    # Also retrieve raw results for citation tracking
    kb_results = await kb.query(query, max_results=5)

    answer = rag_result.get("answer", "")
    sources = rag_result.get("sources", [])

    # ── Generate response via Bedrock ──
    response_text = await _generate_response(last_message, answer, sources, intent)
    
    if not response_text:
        # Fallback if both KB and LLM fail
        response_text = (
            "I'm sorry, I couldn't find that information in the knowledge base right now. "
            "Would you like me to connect you with a Automotive Support specialist who can help?"
        )

    # ── Audit logging ──
    audit_entry = {
        "node": "kb_retrieval",
        "query": query[:200],
        "results_count": len(kb_results),
        "sources_used": [s.get("source", "") for s in sources],
        "rag_generated": bool(answer),
        "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
    }

    return {
        "messages": [{"role": "assistant", "content": response_text}],
        "kb_query": query,
        "kb_results": kb_results,
        "kb_used": True,
        "next_agent": None,
        "current_agent": "kb_retrieval",
        "end_conversation": True,
        "audit_log": [audit_entry],
        "data_accessed": ["knowledge_base"],
    }


async def _generate_response(
    user_message: str, kb_answer: str, sources: list, intent: str
) -> str:
    """Generate a friendly response incorporating KB results."""
    try:
        import json, boto3

        client = boto3.client("bedrock-runtime", region_name=settings.AWS_REGION)
        
        # Format citations
        citations_text = ""
        if sources:
            citations_text = "\n\n**Sources:**"
            seen = set()
            for i, src in enumerate(sources[:3], 1):
                url = src.get("source", "")
                if url and url not in seen:
                    citations_text += f"\n{i}. {url}"
                    seen.add(url)

        # Build the prompt
        kb_section = kb_answer if kb_answer else "No relevant information found."
        
        prompt = f"""You are a Automotive Support customer support assistant. Respond to the user in German or English (match their language).

User question: {user_message}

Knowledge base context: {kb_section}

Requirements:
- Be helpful, clear, and professional
- If KB has the answer, summarize it concisely with the source
- If KB doesn't have the answer, say so honestly and offer to connect them to a human
- For SIM/order-specific requests, explain what information you need to proceed
- Keep responses under 300 words unless detailed instructions are needed
- Do NOT invent information not in the KB context"""

        response = client.invoke_model(
            modelId=settings.BEDROCK_MODEL_ID,
            contentType="application/json",
            accept="application/json",
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 1000,
                "temperature": settings.AGENT_TEMPERATURE,
                "messages": [{"role": "user", "content": prompt}],
            }),
        )

        body = json.loads(response["body"].read())
        answer = body.get("content", [{}])[0].get("text", "")

        # Append citations if we have sources
        if sources and kb_answer:
            answer += citations_text

        return answer.strip()

    except Exception as e:
        logger.error(f"Response generation failed: {e}")
        return kb_answer if kb_answer else ""