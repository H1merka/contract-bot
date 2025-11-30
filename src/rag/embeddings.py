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

logger = logging.getLogger(__name__)


class GeminiEmbeddings(Embeddings):
    """
    LangChain-compatible Gemini embeddings wrapper.

    Uses gemini-embedding-001 model (768 dimensions).
    """

    def __init__(self, model_name: Optional[str] = None):
        """
        Initialize Gemini embeddings.

        Args:
            model_name: Gemini embedding model name (defaults to config)
        """
        self.model_name = model_name or settings.GEMINI_EMBEDDING_MODEL
        self.client = genai.Client(api_key=settings.GOOGLE_API_KEY)
        logger.info(f"Initialized Gemini embeddings with model: {self.model_name}")

    async def aembed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Async embed multiple documents.

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        embeddings = []

        for text in texts:
            try:
                result = await self.client.aio.models.embed_content(
                    model=self.model_name,
                    contents=text,
                    config=types.EmbedContentConfig(
                        task_type="RETRIEVAL_DOCUMENT"
                    )
                )
                embeddings.append(result.embeddings[0].values)

            except Exception as e:
                logger.error(f"Failed to embed document: {e}")
                # Return zero vector on error to maintain list length
                embeddings.append([0.0] * 768)

        logger.debug(f"Embedded {len(embeddings)} documents")
        return embeddings

    async def aembed_query(self, text: str) -> List[float]:
        """
        Async embed a query.

        Args:
            text: Query text to embed

        Returns:
            Embedding vector
        """
        try:
            result = await self.client.aio.models.embed_content(
                model=self.model_name,
                contents=text,
                config=types.EmbedContentConfig(
                    task_type="RETRIEVAL_QUERY"
                )
            )
            embedding = result.embeddings[0].values
            logger.debug(f"Embedded query (length: {len(text)})")
            return embedding

        except Exception as e:
            logger.error(f"Failed to embed query: {e}")
            # Return zero vector on error
            return [0.0] * 768

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Sync embed documents (for LangChain compatibility).

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If loop is already running, use nest_asyncio
                import nest_asyncio
                nest_asyncio.apply()
                return loop.run_until_complete(self.aembed_documents(texts))
            return asyncio.run(self.aembed_documents(texts))
        except RuntimeError:
            # If no loop exists, create new one
            return asyncio.run(self.aembed_documents(texts))

    def embed_query(self, text: str) -> List[float]:
        """
        Sync embed query (for LangChain compatibility).

        Args:
            text: Query text to embed

        Returns:
            Embedding vector
        """
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                import nest_asyncio
                nest_asyncio.apply()
                return loop.run_until_complete(self.aembed_query(text))
            return asyncio.run(self.aembed_query(text))
        except RuntimeError:
            return asyncio.run(self.aembed_query(text))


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
