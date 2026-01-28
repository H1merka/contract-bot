"""
Gemini Embeddings Wrapper for LangChain

Provides LangChain-compatible embeddings using Google Gemini API.
"""

import asyncio
import logging
from typing import List, Optional

from langchain_core.embeddings import Embeddings
from google import genai
from google.genai import types

from src.config import settings
from src.utils.rate_limiter import get_embedding_limiter

logger = logging.getLogger(__name__)


class GeminiEmbeddings(Embeddings):
    """
    LangChain-compatible Gemini embeddings wrapper.

    Uses gemini-embedding-001 model (3072 dimensions).
    """

    def __init__(self, model_name: Optional[str] = None):
        """
        Initialize Gemini embeddings.

        Args:
            model_name: Gemini embedding model name (defaults to config)
        """
        self.model_name = model_name or settings.GEMINI_EMBEDDING_MODEL

        # Configure proxy if GEMINI_PROXY_URL is set
        if settings.GEMINI_PROXY_URL:
            http_options = types.HttpOptions(base_url=settings.GEMINI_PROXY_URL)
            self.client = genai.Client(
                api_key=settings.GOOGLE_API_KEY,
                http_options=http_options
            )
            logger.info(
                f"Initialized Gemini embeddings with model: {self.model_name} "
                f"via proxy: {settings.GEMINI_PROXY_URL}"
            )
        else:
            self.client = genai.Client(api_key=settings.GOOGLE_API_KEY)
            logger.info(f"Initialized Gemini embeddings with model: {self.model_name}")

    async def _embed_single(self, text: str, task_type: str) -> List[float]:
        """
        Embed single text with rate limiting.

        Args:
            text: Text to embed
            task_type: RETRIEVAL_DOCUMENT or RETRIEVAL_QUERY

        Returns:
            Embedding vector
        """
        limiter = get_embedding_limiter()

        async def _do_embed():
            result = await self.client.aio.models.embed_content(
                model=self.model_name,
                contents=text,
                config=types.EmbedContentConfig(task_type=task_type)
            )
            return result.embeddings[0].values

        return await limiter.execute_with_retry(_do_embed)

    async def aembed_documents(self, texts: List[str], batch_size: int = 10) -> List[List[float]]:
        """
        Async embed multiple documents with rate limiting and batching.

        Batching optimization: Process texts in batches to reduce API calls.
        Instead of 100 sequential calls, make 10 concurrent batches of 10.

        Args:
            texts: List of texts to embed
            batch_size: Number of texts to process concurrently (default: 10)

        Returns:
            List of embedding vectors
        """
        embeddings = []

        # Process in batches to balance rate limiting and performance
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]

            # Process batch concurrently (but with rate limiting per request)
            batch_tasks = []
            for text in batch:
                task = self._embed_single(text, "RETRIEVAL_DOCUMENT")
                batch_tasks.append(task)

            try:
                # Wait for all tasks in current batch
                batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)

                # Process results
                for result in batch_results:
                    if isinstance(result, Exception):
                        logger.error(f"Failed to embed document after retries: {result}")
                        # Return zero vector on error to maintain list length
                        embeddings.append([0.0] * 3072)
                    else:
                        embeddings.append(result)

            except Exception as e:
                logger.error(f"Failed to process embedding batch: {e}")
                # Fill with zero vectors for failed batch
                embeddings.extend([[0.0] * 3072] * len(batch))

            # Small pause between batches
            if i + batch_size < len(texts):
                await asyncio.sleep(0.5)

        logger.debug(f"Embedded {len(embeddings)} documents in {(len(texts) + batch_size - 1) // batch_size} batches")
        return embeddings

    async def aembed_query(self, text: str) -> List[float]:
        """
        Async embed a query with rate limiting.

        Args:
            text: Query text to embed

        Returns:
            Embedding vector
        """
        try:
            embedding = await self._embed_single(text, "RETRIEVAL_QUERY")
            logger.debug(f"Embedded query (length: {len(text)})")
            return embedding

        except Exception as e:
            logger.error(f"Failed to embed query after retries: {e}")
            # Return zero vector on error
            return [0.0] * 3072

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Sync embed documents (for LangChain compatibility).

        CRITICAL FIX FOR SYSTEMD: Use asyncio.run() instead of nest_asyncio
        This prevents deadlocks when running under systemd.

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        try:
            # ALWAYS use asyncio.run() for sync methods
            # This creates a new event loop if needed
            return asyncio.run(self.aembed_documents(texts))
        except RuntimeError as e:
            logger.error(f"Failed to run async embed_documents: {e}")
            # Fallback: return zero vectors to avoid complete failure
            return [[0.0] * 3072 for _ in texts]

    def embed_query(self, text: str) -> List[float]:
        """
        Sync embed query (for LangChain compatibility).

        CRITICAL FIX FOR SYSTEMD: Use asyncio.run() instead of nest_asyncio
        This prevents deadlocks when running under systemd.

        Args:
            text: Query text to embed

        Returns:
            Embedding vector
        """
        try:
            # ALWAYS use asyncio.run() for sync methods
            # This creates a new event loop if needed
            return asyncio.run(self.aembed_query(text))
        except RuntimeError as e:
            logger.error(f"Failed to run async embed_query: {e}")
            # Fallback: return zero vector to avoid complete failure
            return [0.0] * 3072


# Singleton instance
_embeddings: Optional[GeminiEmbeddings] = None


def get_embeddings() -> GeminiEmbeddings:
    """
    Get singleton embeddings instance.

    Returns:
        GeminiEmbeddings instance
    """
    global _embeddings
    if _embeddings is None:
        _embeddings = GeminiEmbeddings()
    return _embeddings
