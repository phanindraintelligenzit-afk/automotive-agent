"""
Automotive Support Agent — Configuration
====================================
Central config loaded from environment variables with sensible defaults.
All AWS resources are in eu-central-1 (Frankfurt) for GDPR compliance.
"""
import os
from typing import Optional


class Settings:
    """Application settings, loaded from environment variables."""

    # ── AWS (all in eu-central-1 for GDPR) ────────────────────
    AWS_REGION: str = os.getenv("AWS_REGION", "eu-central-1")
    BEDROCK_MODEL_ID: str = os.getenv(
        "BEDROCK_MODEL_ID",
        "anthropic.claude-sonnet-4-20250514"  # Claude Sonnet 4 on Bedrock
    )
    BEDROCK_EMBEDDING_MODEL: str = os.getenv(
        "BEDROCK_EMBEDDING_MODEL",
        "amazon.titan-embed-text-v2:0"
    )
    BEDROCK_KB_ID: str = os.getenv("BEDROCK_KB_ID", "")
    """Bedrock Knowledge Base ID for RAG on the's KB articles."""

    # ── n8n (self-hosted in EU) ────────────────────────────────
    N8N_BASE_URL: str = os.getenv("N8N_BASE_URL", "http://localhost:5678")
    N8N_API_KEY: str = os.getenv("N8N_API_KEY", "")

    # n8n Workflow IDs (set after deployment)
    N8N_WF_ORDER_INGESTION: str = os.getenv("N8N_WF_ORDER_INGESTION", "wf_order_ingestion")
    N8N_WF_OUTLET_CHANGE: str = os.getenv("N8N_WF_OUTLET_CHANGE", "wf_outlet_change")
    N8N_WF_PRODUCT_CHANGE: str = os.getenv("N8N_WF_PRODUCT_CHANGE", "wf_product_change")
    N8N_WF_SIM_LIFECYCLE: str = os.getenv("N8N_WF_SIM_LIFECYCLE", "wf_sim_lifecycle")
    N8N_WF_DATA_CONSISTENCY: str = os.getenv("N8N_WF_DATA_CONSISTENCY", "wf_data_consistency")

    # ── PostgreSQL (session/state persistence) ─────────────────
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:***@localhost:5432/automotive_agent"
    )

    # ── Redis (conversation cache) ─────────────────────────────
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # ── Agent Behaviour ────────────────────────────────────────
    MAX_CLARIFICATION_ROUNDS: int = int(os.getenv("MAX_CLARIFICATION_ROUNDS", "3"))
    """Max clarification Q&A turns before escalating."""

    AGENT_TEMPERATURE: float = float(os.getenv("AGENT_TEMPERATURE", "0.1"))
    """Low temperature for deterministic/consistent responses."""

    CONFIDENCE_THRESHOLD: float = float(os.getenv("CONFIDENCE_THRESHOLD", "0.7"))
    """Minimum confidence to act on an intent without clarification."""

    ENABLE_AUDIT_LOGGING: bool = os.getenv("ENABLE_AUDIT_LOGGING", "true").lower() == "true"
    """Audit trail for every agent decision (GDPR)."""

    # ── GDPR / Compliance ─────────────────────────────────────
    DATA_RETENTION_DAYS: int = int(os.getenv("DATA_RETENTION_DAYS", "90"))
    """How long to retain conversation data (GDPR: keep minimal)."""

    MANDATORY_HUMAN_INTENTS: list = [
        "financial_transaction",
        "account_closure",
        "personal_data_export",
        "legal_request",
        "escalation_request"
    ]
    """Intents that MUST be escalated to a human."""
    
    DATA_CATEGORIES_SENSITIVE: list = [
        "personal_identifiable_information",
        "vehicle_location_data",
        "payment_information",
        "biometric_data"
    ]
    """Data categories requiring special handling under GDPR Art. 9."""


settings = Settings()