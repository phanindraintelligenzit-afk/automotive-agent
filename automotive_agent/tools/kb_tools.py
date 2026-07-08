"""
Automotive Support Agent — Knowledge Base Tools
============================================
RAG tools for querying the knowledge base articles
via AWS Bedrock Knowledge Bases (eu-central-1).
"""
import logging
from typing import List, Dict, Any, Optional

from ..config.settings import settings
from ..state.agent_state import KBResult

logger = logging.getLogger(__name__)


class BedrockKnowledgeBase:
    """
    Interface to AWS Bedrock Knowledge Bases for RAG.
    All queries run through eu-central-1 (Frankfurt) for GDPR compliance.
    """

    def __init__(self):
        self.kb_id = settings.BEDROCK_KB_ID
        self.region = settings.AWS_REGION
        self._client = None

    async def _get_client(self):
        """
        Lazy-initialize the Bedrock Agent Runtime client.
        Requires boto3 to be configured with appropriate IAM credentials
        (Bedrock access in eu-central-1).
        """
        if self._client is None:
            try:
                import boto3
                self._client = boto3.client(
                    "bedrock-agent-runtime",
                    region_name=self.region,
                )
            except ImportError:
                logger.error("boto3 not installed. Run: pip install boto3")
                raise
            except Exception as e:
                logger.error(f"Failed to create Bedrock client: {e}")
                raise
        return self._client

    async def query(
        self,
        query_text: str,
        max_results: int = 5,
        metadata_filter: Optional[Dict[str, Any]] = None,
    ) -> List[KBResult]:
        """
        Query the knowledge base for relevant articles.

        Args:
            query_text: The natural language query about Automotive Support products/services
            max_results: Maximum number of articles to return
            metadata_filter: Optional filter by metadata fields (e.g., topic, region)

        Returns:
            List of KBResult with article id, title, content, relevance, source
        """
        if not self.kb_id:
            logger.warning("Bedrock KB ID not configured. Returning empty results.")
            return []

        client = await self._get_client()

        retrieval_kwargs = {
            "knowledgeBaseId": self.kb_id,
            "retrievalQuery": {"text": query_text},
            "retrievalConfiguration": {
                "vectorSearchConfiguration": {
                    "numberOfResults": max_results,
                }
            },
        }

        if metadata_filter:
            retrieval_kwargs["retrievalConfiguration"]["vectorSearchConfiguration"][
                "filter"
            ] = metadata_filter

        try:
            response = client.retrieve(**retrieval_kwargs)
            results = []
            for result in response.get("retrievalResults", []):
                content = result.get("content", {}).get("text", "")
                metadata = result.get("metadata", {})
                results.append(KBResult(
                    article_id=metadata.get("x-amz-bedrock-kb-source-uri", ""),
                    title=metadata.get("title", "KB Article"),
                    content=content[:5000],  # Truncate for context window
                    relevance_score=result.get("score", 0.0),
                    source_url=metadata.get("x-amz-bedrock-kb-source-uri", ""),
                ))
            return results
        except Exception as e:
            logger.error(f"Bedrock KB query failed: {e}")
            # Fallback: return a graceful error response
            return []

    async def generate_with_kb(
        self,
        query_text: str,
        user_context: str = "",
        max_results: int = 5,
    ) -> Dict[str, Any]:
        """
        Retrieve and generate using Bedrock Knowledge Bases RAG.
        Returns both the generated answer and the source references.
        """
        try:
            import boto3
        except ImportError:
            return {"answer": "Knowledge base unavailable (boto3 missing).", "sources": []}

        if not self.kb_id:
            return {"answer": "", "sources": []}

        client = await self._get_client()

        try:
            response = client.retrieve_and_generate(
                knowledgeBaseId=self.kb_id,
                retrievalQuery={"text": query_text},
                generationConfiguration={
                    "promptTemplate": {
                        "textPromptTemplate": (
                            "You are a helpful Automotive Support support assistant. "
                            "Answer the customer's question based on the knowledge base context below. "
                            "If the context doesn't contain enough information, say so.\n\n"
                            "Context:\n{context}\n\n"
                            "Question: {query}\n\n"
                            "Provide a clear, helpful answer with citations to the sources used."
                        )
                    },
                    "inferenceConfig": {
                        "textInferenceConfig": {
                            "maxTokens": 2000,
                            "temperature": 0.1,
                        }
                    },
                },
            )
            output = response.get("output", {}).get("text", "")
            citations = response.get("citations", [])
            sources = []
            for citation in citations:
                for ref in citation.get("retrievedReferences", []):
                    sources.append({
                        "content": ref.get("content", {}).get("text", "")[:500],
                        "source": ref.get("metadata", {}).get("x-amz-bedrock-kb-source-uri", ""),
                        "score": ref.get("score", 0.0),
                    })
            return {"answer": output, "sources": sources}
        except Exception as e:
            logger.error(f"Bedrock retrieve_and_generate failed: {e}")
            return {"answer": "", "sources": []}