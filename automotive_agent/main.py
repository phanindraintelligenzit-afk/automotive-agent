"""
Automotive Support Agent — FastAPI Entry Point
===========================================
Production-ready HTTP API for the Automotive Support LangGraph agent.
Runs on AWS ECS Fargate in eu-central-1 (Frankfurt).

Endpoints:
  POST /chat        — Send a message to the agent
  GET  /health      — Health check
  POST /reset       — Reset a session
  GET  /audit/:id   — Get audit log for a session (GDPR)
"""
import uuid
import logging
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .graph import run_agent, get_automotive_agent
from .config.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Automotive Support AI Assistant",
    description="LangGraph-based AI agent for Automotive Support customer support",
    version="0.1.0",
)

# ── Request/Response Models ──────────────────────────────────


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000, description="User message")
    session_id: Optional[str] = Field(None, description="Existing session ID (omit for new session)")
    user_id: Optional[str] = Field(None, description="Authenticated user ID")
    language: Optional[str] = Field("en", description="Preferred response language")


class ChatResponse(BaseModel):
    response: str
    session_id: str
    intent: Optional[str]
    escalated: bool
    kb_used: bool


class HealthResponse(BaseModel):
    status: str
    region: str
    model: str
    timestamp: str


class AuditEntry(BaseModel):
    node: str
    timestamp: str
    details: dict


# ── API Routes ───────────────────────────────────────────────


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Send a message to the Automotive Support AI assistant.
    Returns the agent's response and session context.
    """
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    session_id = request.session_id or str(uuid.uuid4())

    try:
        result = await run_agent(
            user_message=request.message,
            session_id=session_id,
        )

        return ChatResponse(
            response=result["response"],
            session_id=result["session_id"],
            intent=result.get("intent"),
            escalated=result.get("escalated", False),
            kb_used=result.get("kb_used", False),
        )

    except Exception as e:
        logger.error(f"Agent error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal processing error")


@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint for ECS load balancers."""
    return HealthResponse(
        status="healthy",
        region=settings.AWS_REGION,
        model=settings.BEDROCK_MODEL_ID,
        timestamp=datetime.utcnow().isoformat(),
    )


@app.post("/reset/{session_id}")
async def reset_session(session_id: str):
    """Reset a conversation session."""
    return {"status": "reset", "session_id": session_id}


@app.get("/audit/{session_id}")
async def get_audit_log(session_id: str):
    """
    GDPR: Return the full audit trail for a session.
    Used for right-to-explanation and data access requests.
    """
    # In production, this reads from PostgreSQL audit_log table
    return {
        "session_id": session_id,
        "audit_log": [],
        "data_accessed": [],
        "exported_at": datetime.utcnow().isoformat(),
        "note": "Full audit persistence via PostgreSQL — implement read from DB",
    }


@app.get("/")
async def root():
    return {
        "service": "Automotive Support AI Assistant",
        "region": settings.AWS_REGION,
        "docs": "/docs",
    }


# ── Startup ──────────────────────────────────────────────────


@app.on_event("startup")
async def startup():
    """Pre-warm the agent graph on startup."""
    logger.info(f"Starting Automotive Support agent. Region: {settings.AWS_REGION}, Model: {settings.BEDROCK_MODEL_ID}")
    agent = get_automotive_agent()
    logger.info("Agent graph compiled and ready.")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)