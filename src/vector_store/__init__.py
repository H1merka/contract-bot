"""
Vector Store Layer

Qdrant embedded vector database for semantic search:
- Organization search by name/alias
- Contract chunk retrieval for RAG
"""

from src.vector_store.client import (
    get_qdrant_client,
    init_collections,
    reset_collections,
    close_qdrant_client
)
from src.vector_store.collections import (
    ORGANIZATIONS_COLLECTION,
    CONTRACT_CHUNKS_COLLECTION,
    VECTOR_SIZE
)
from src.vector_store.search import (
    search_organization,
    search_contract_chunks,
    index_organization,
    index_contract_chunks
)

__all__ = [
    "get_qdrant_client",
    "init_collections",
    "reset_collections",
    "close_qdrant_client",
    "ORGANIZATIONS_COLLECTION",
    "CONTRACT_CHUNKS_COLLECTION",
    "VECTOR_SIZE",
    "search_organization",
    "search_contract_chunks",
    "index_organization",
    "index_contract_chunks",
]
