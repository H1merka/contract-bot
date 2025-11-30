"""
RAG (Retrieval-Augmented Generation) Components

LangChain-based RAG pipeline with Gemini:
- Embeddings for vector search
- LLM for answer generation
- RAG chain for question answering
"""

from src.rag.embeddings import GeminiEmbeddings, get_embeddings
from src.rag.llm import GeminiLLM, get_llm
from src.rag.chain import get_rag_answer, format_chunks
from src.rag.prompts import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE

__all__ = [
    "GeminiEmbeddings",
    "get_embeddings",
    "GeminiLLM",
    "get_llm",
    "get_rag_answer",
    "format_chunks",
    "SYSTEM_PROMPT",
    "USER_PROMPT_TEMPLATE",
]
