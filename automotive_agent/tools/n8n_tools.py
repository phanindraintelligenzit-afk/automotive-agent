"""
Automotive Support Agent — n8n Tools
=================================
Tools that allow the LangGraph agent to trigger and query n8n workflows.
Each of the 5 use cases maps to a dedicated n8n workflow.
"""
import json
import logging
from typing import Dict, Any, Optional
from datetime import datetime
import httpx

from ..config.settings import settings

logger = logging.getLogger(__name__)


class N8nClient:
    """Client for interacting with self-hosted n8n workflows."""

    def __init__(self, base_url: str = None, api_key: str = None):
        self.base_url = base_url or settings.N8N_BASE_URL
        self.api_key = api_key or settings.N8N_API_KEY
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={
                    "X-N8N-API-KEY": self.api_key,
                    "Content-Type": "application/json",
                },
                timeout=30.0,
            )
        return self._client

    async def execute_workflow(
        self, workflow_id: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute an n8n workflow with the given payload.
        This triggers the webhook endpoint of the specified workflow.
        """
        client = await self._get_client()
        try:
            response = await client.post(
                f"/webhook/{workflow_id}",
                json={
                    "source": "langgraph_agent",
                    "timestamp": datetime.utcnow().isoformat(),
                    **payload,
                }
            )
            response.raise_for_status()
            result = response.json()
            logger.info(f"n8n workflow {workflow_id} executed: {result.get('status', 'unknown')}")
            return {
                "success": True,
                "workflow_id": workflow_id,
                "status": "completed",
                "result": result,
                "timestamp": datetime.utcnow().isoformat(),
            }
        except httpx.HTTPStatusError as e:
            logger.error(f"n8n workflow {workflow_id} failed: {e}")
            return {
                "success": False,
                "workflow_id": workflow_id,
                "status": "failed",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
            }
        except httpx.RequestError as e:
            logger.error(f"n8n connection error: {e}")
            return {
                "success": False,
                "workflow_id": workflow_id,
                "status": "error",
                "error": f"Could not reach n8n: {str(e)}",
                "timestamp": datetime.utcnow().isoformat(),
            }

    async def get_workflow_status(self, workflow_id: str, execution_id: str) -> Dict[str, Any]:
        """Check the status of a specific workflow execution."""
        client = await self._get_client()
        try:
            response = await client.get(
                f"/rest/workflows/{workflow_id}/executions/{execution_id}"
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return {"status": "unknown", "error": str(e)}

    # ── Use Case Helpers ──────────────────────────────────────

    async def trigger_order_ingestion(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        """WF#1: Ingest an order from the the portal."""
        return await self.execute_workflow(
            settings.N8N_WF_ORDER_INGESTION,
            {"action": "ingest_order", "data": order_data}
        )

    async def trigger_outlet_change(self, change_request: Dict[str, Any]) -> Dict[str, Any]:
        """WF#2: Process an outlet change request."""
        return await self.execute_workflow(
            settings.N8N_WF_OUTLET_CHANGE,
            {"action": "process_outlet_change", "data": change_request}
        )

    async def trigger_product_change(self, change_request: Dict[str, Any]) -> Dict[str, Any]:
        """WF#3: Process a product/PNO18 change."""
        return await self.execute_workflow(
            settings.N8N_WF_PRODUCT_CHANGE,
            {"action": "process_product_change", "data": change_request}
        )

    async def trigger_sim_activation(self, sim_action: str, sim_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        WF#4: SIM lifecycle management.
        sim_action: 'activate', 'deactivate', 'pair', 'unpair', 'status'
        """
        allowed_actions = {"activate", "deactivate", "pair", "unpair", "status"}
        if sim_action not in allowed_actions:
            return {
                "success": False,
                "status": "error",
                "error": f"Invalid SIM action: {sim_action}. Must be one of: {allowed_actions}",
            }
        return await self.execute_workflow(
            settings.N8N_WF_SIM_LIFECYCLE,
            {"action": sim_action, "data": sim_data}
        )

    async def trigger_data_consistency_check(self) -> Dict[str, Any]:
        """WF#5: Trigger a cross-system data consistency check."""
        return await self.execute_workflow(
            settings.N8N_WF_DATA_CONSISTENCY,
            {"action": "run_consistency_check", "data": {"triggered_by": "langgraph_agent"}}
        )

    async def close(self):
        if self._client:
            await self._client.aclose()