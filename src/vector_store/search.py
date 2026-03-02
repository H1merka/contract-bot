"""
Vector Search Operations

Semantic search functions for organizations and contract chunks.
"""

import logging
import uuid
from typing import List, Dict, Optional

from qdrant_client.models import (
    Filter,
    FieldCondition,
    MatchValue,
    PointStruct,
    ScoredPoint
)

from src.vector_store.client import get_qdrant_client
from src.vector_store.collections import (
    ORGANIZATIONS_COLLECTION,
    CONTRACT_CHUNKS_COLLECTION
)

logger = logging.getLogger(__name__)


async def search_organization(
    query_vector: List[float],
    top_k: int = 5,
    score_threshold: float = 0.5
) -> List[Dict]:
    """
    Semantic search for organizations using embedding vector.

    Args:
        query_vector: Query embedding from Gemini
        top_k: Number of results to return
        score_threshold: Minimum similarity score (0.0-1.0)

    Returns:
        List of dictionaries with organization data and scores
    """
    client = get_qdrant_client()

    try:
        # Qdrant Client embedded mode: use query_points method
        # Note: This is a synchronous call even in async function
        # because embedded Qdrant client doesn't have async methods
        results = client.query_points(
            collection_name=ORGANIZATIONS_COLLECTION,
            query=query_vector,
            limit=top_k,
            score_threshold=score_threshold
        )

        matches = []
        for hit in results.points:
            matches.append({
                "organization_id": hit.payload["organization_id"],
                "canonical_name": hit.payload["canonical_name"],
                "aliases": hit.payload.get("aliases", []),
                "score": hit.score
            })

        logger.debug(f"Organization search found {len(matches)} matches (vector search)")
        return matches

    except AttributeError as e:
        logger.error(
            f"Qdrant query_points method not available: {e}. "
            f"Available methods: {[m for m in dir(client) if not m.startswith('_')]}"
        )
        return []
    except Exception as e:
        logger.error(f"Organization search failed: {e}", exc_info=True)
        return []


async def search_contract_chunks(
    query_vector: List[float],
    organization_id: int,
    top_k: int = 7,
    score_threshold: float = 0.3
) -> List[Dict]:
    """
    Search contract chunks filtered by organization.

    Automatically filters out soft-deleted contracts (is_deleted=True).

    Args:
        query_vector: Query embedding from Gemini
        organization_id: Organization ID to filter by
        top_k: Number of results to return
        score_threshold: Minimum similarity score

    Returns:
        List of dictionaries with chunk data and scores
    """
    client = get_qdrant_client()

    try:
        # Create filter for organization AND exclude deleted contracts
        organization_filter = Filter(
            must=[
                FieldCondition(
                    key="organization_id",
                    match=MatchValue(value=organization_id)
                ),
                FieldCondition(
                    key="is_deleted",
                    match=MatchValue(value=False)
                )
            ]
        )

        results = client.query_points(
            collection_name=CONTRACT_CHUNKS_COLLECTION,
            query=query_vector,
            query_filter=organization_filter,
            limit=top_k,
            score_threshold=score_threshold
        )

        chunks = []
        for hit in results.points:
            chunks.append({
                "text": hit.payload["chunk_text"],
                "contract_number": hit.payload["contract_number"],
                "document_type": hit.payload.get("document_type"),
                "section_hint": hit.payload.get("section_hint"),
                "chunk_index": hit.payload.get("chunk_index", 0),
                "score": hit.score,
                # ✅ Metadata from Google Sheets
                "amount": hit.payload.get("amount"),
                "status": hit.payload.get("status"),
                "validity_period": hit.payload.get("validity_period"),
                "signing_date": hit.payload.get("signing_date"),
                "contract_date": hit.payload.get("contract_date"),
                "service_type": hit.payload.get("service_type"),
                "carrier": hit.payload.get("carrier"),
                "prolongation": hit.payload.get("prolongation"),
                "responsible_person": hit.payload.get("responsible_person"),
                # ✅ Additional metadata fields
                "folder_source": hit.payload.get("folder_source"),
                "comments": hit.payload.get("comments"),
                "project": hit.payload.get("project"),
                "deadline_extension": hit.payload.get("deadline_extension"),
                # ✅ Document links
                "google_doc_url": hit.payload.get("google_doc_url"),
                "scan_url": hit.payload.get("scan_url"),
                "source_sheet_name": hit.payload.get("source_sheet_name"),
            })

        logger.debug(
            f"Contract chunk search found {len(chunks)} matches "
            f"for organization {organization_id} (vector search)"
        )
        return chunks

    except AttributeError as e:
        logger.error(
            f"Qdrant query_points method not available: {e}. "
            f"Available methods: {[m for m in dir(client) if not m.startswith('_')]}"
        )
        return []
    except Exception as e:
        logger.error(f"Contract chunk search failed: {e}", exc_info=True)
        return []


async def is_organization_indexed(organization_id: int) -> bool:
    """
    Check if an organization is already indexed in Qdrant.

    Args:
        organization_id: Organization ID to check

    Returns:
        True if organization is indexed, False otherwise
    """
    client = get_qdrant_client()

    try:
        # Scroll to find any points with this organization_id
        results = client.scroll(
            collection_name=ORGANIZATIONS_COLLECTION,
            scroll_filter=Filter(
                must=[
                    FieldCondition(
                        key="organization_id",
                        match=MatchValue(value=organization_id)
                    )
                ]
            ),
            limit=1  # We only need to know if at least one exists
        )

        # Check if any points were found
        found = len(results[0]) > 0 if results and results[0] else False

        if found:
            logger.debug(f"Organization {organization_id} is already indexed in Qdrant")
        else:
            logger.debug(f"Organization {organization_id} is NOT indexed in Qdrant")

        return found

    except Exception as e:
        logger.error(f"Failed to check if organization {organization_id} is indexed: {e}")
        return False


async def index_organization(
    organization_id: int,
    canonical_name: str,
    aliases: List[str],
    embedding: List[float]
) -> bool:
    """
    Index organization in vector database.

    Args:
        organization_id: Organization ID
        canonical_name: Canonical name
        aliases: List of all aliases
        embedding: Embedding vector for combined name + aliases

    Returns:
        True if successful, False otherwise
    """
    client = get_qdrant_client()

    try:
        point = PointStruct(
            id=str(uuid.uuid4()),  # Generate unique ID
            vector=embedding,
            payload={
                "organization_id": organization_id,
                "canonical_name": canonical_name,
                "aliases": aliases
            }
        )

        client.upsert(
            collection_name=ORGANIZATIONS_COLLECTION,
            points=[point]
        )

        logger.info(f"Indexed organization: {canonical_name} (ID: {organization_id})")
        return True

    except Exception as e:
        logger.error(f"Failed to index organization {organization_id}: {e}")
        return False


async def index_contract_chunks(
    chunks: List[Dict],
    embeddings: List[List[float]]
) -> int:
    """
    Index contract chunks in vector database.

    Args:
        chunks: List of chunk dictionaries with metadata
        embeddings: List of embedding vectors (same order as chunks)

    Returns:
        Number of successfully indexed chunks
    """
    client = get_qdrant_client()

    if len(chunks) != len(embeddings):
        logger.error(
            f"Chunk count ({len(chunks)}) doesn't match "
            f"embedding count ({len(embeddings)})"
        )
        return 0

    try:
        points = []
        for chunk, embedding in zip(chunks, embeddings):
            point = PointStruct(
                id=str(uuid.uuid4()),
                vector=embedding,
                payload={
                    "chunk_text": chunk["text"],
                    "organization_id": chunk["organization_id"],
                    "organization_name": chunk["organization_name"],
                    "contract_id": chunk["contract_id"],
                    "contract_number": chunk["contract_number"],
                    "document_type": chunk.get("document_type"),
                    "parent_contract_number": chunk.get("parent_contract_number"),
                    "section_hint": chunk.get("section_hint"),
                    "chunk_index": chunk.get("chunk_index", 0),
                    # ✅ Soft delete flag (default False for new chunks)
                    "is_deleted": chunk.get("is_deleted", False),
                    # ✅ Metadata from Google Sheets (for RAG context)
                    "amount": chunk.get("amount"),
                    "status": chunk.get("status"),
                    "validity_period": chunk.get("validity_period"),
                    "signing_date": chunk.get("signing_date"),
                    "contract_date": chunk.get("contract_date"),
                    "service_type": chunk.get("service_type"),
                    "carrier": chunk.get("carrier"),
                    "prolongation": chunk.get("prolongation"),
                    "responsible_person": chunk.get("responsible_person"),
                    # ✅ Additional metadata fields
                    "folder_source": chunk.get("folder_source"),
                    "comments": chunk.get("comments"),
                    "project": chunk.get("project"),
                    "deadline_extension": chunk.get("deadline_extension"),
                    # ✅ Document links
                    "google_doc_url": chunk.get("google_doc_url"),
                    "scan_url": chunk.get("scan_url"),
                    "source_sheet_name": chunk.get("source_sheet_name"),
                }
            )
            points.append(point)

        # Batch upsert for efficiency
        client.upsert(
            collection_name=CONTRACT_CHUNKS_COLLECTION,
            points=points
        )

        logger.info(f"Indexed {len(points)} contract chunks")
        return len(points)

    except Exception as e:
        logger.error(f"Failed to index contract chunks: {e}")
        return 0


async def delete_organization_vectors(organization_id: int) -> bool:
    """
    Delete all vectors for a specific organization.

    Args:
        organization_id: Organization ID

    Returns:
        True if successful
    """
    client = get_qdrant_client()

    try:
        # Delete from organizations collection
        client.delete(
            collection_name=ORGANIZATIONS_COLLECTION,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="organization_id",
                        match=MatchValue(value=organization_id)
                    )
                ]
            )
        )

        # Delete from contract chunks collection
        client.delete(
            collection_name=CONTRACT_CHUNKS_COLLECTION,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="organization_id",
                        match=MatchValue(value=organization_id)
                    )
                ]
            )
        )

        logger.info(f"Deleted all vectors for organization {organization_id}")
        return True

    except Exception as e:
        logger.error(f"Failed to delete organization vectors: {e}")
        return False


async def delete_chunks_by_contract(contract_id: int) -> bool:
    """
    Delete all chunks for a specific contract from vector database.

    This is used when updating a contract to remove old chunks before re-indexing.

    Args:
        contract_id: Contract ID

    Returns:
        True if successful
    """
    client = get_qdrant_client()

    try:
        client.delete(
            collection_name=CONTRACT_CHUNKS_COLLECTION,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="contract_id",
                        match=MatchValue(value=contract_id)
                    )
                ]
            )
        )

        logger.info(f"Deleted all chunks for contract ID {contract_id}")
        return True

    except Exception as e:
        logger.error(f"Failed to delete chunks for contract {contract_id}: {e}")
        return False


async def mark_chunks_deleted(contract_id: int, is_deleted: bool = True) -> bool:
    """
    Mark all chunks of a contract as deleted (or restore them) in vector database.

    Updates the 'is_deleted' flag in payload without deleting the vectors.
    This allows filtering soft-deleted contracts from search results.

    Args:
        contract_id: Contract ID
        is_deleted: True to mark as deleted, False to restore

    Returns:
        True if successful
    """
    client = get_qdrant_client()

    try:
        # Qdrant's set_payload updates payload for all matching points
        client.set_payload(
            collection_name=CONTRACT_CHUNKS_COLLECTION,
            payload={"is_deleted": is_deleted},
            points=Filter(
                must=[
                    FieldCondition(
                        key="contract_id",
                        match=MatchValue(value=contract_id)
                    )
                ]
            )
        )

        action = "deleted" if is_deleted else "restored"
        logger.info(f"Marked chunks as {action} for contract ID {contract_id}")
        return True

    except Exception as e:
        logger.error(f"Failed to mark chunks as deleted for contract {contract_id}: {e}")
        return False


async def delete_chunks_by_sheet(sheet_name: str) -> int:
    """
    Delete all chunks for a specific sheet from vector database.

    Used when a sheet is deleted from Google Sheets.

    Args:
        sheet_name: Source sheet name

    Returns:
        Number of deleted points (approximate, may be 0 if collection doesn't track count)
    """
    client = get_qdrant_client()

    try:
        # Delete all chunks with matching source_sheet_name
        result = client.delete(
            collection_name=CONTRACT_CHUNKS_COLLECTION,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="source_sheet_name",
                        match=MatchValue(value=sheet_name)
                    )
                ]
            )
        )

        logger.info(f"Deleted all chunks for sheet '{sheet_name}' from Qdrant")
        return 1  # Qdrant doesn't return count, return 1 to indicate success

    except Exception as e:
        logger.error(f"Failed to delete chunks for sheet '{sheet_name}': {e}")
        return 0
