"""
Qdrant Client

Supports two modes:
- EMBEDDED: Runs within the Python process, no external server needed.
- SERVER: Connects to external Qdrant server (Docker or standalone).

Mode is controlled by QDRANT_MODE environment variable.
"""

import logging
from pathlib import Path
from typing import Optional

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

from src.config import settings
from src.vector_store.collections import (
    ORGANIZATIONS_COLLECTION,
    CONTRACT_CHUNKS_COLLECTION,
    ORGANIZATIONS_CONFIG,
    CONTRACT_CHUNKS_CONFIG
)

logger = logging.getLogger(__name__)

# Singleton client instance
_client: Optional[QdrantClient] = None


def get_qdrant_client() -> QdrantClient:
    """
    Get Qdrant client in EMBEDDED or SERVER mode based on settings.

    EMBEDDED mode: Data is stored locally, runs within the Python process.
    SERVER mode: Connects to external Qdrant server (Docker or standalone).

    Returns:
        QdrantClient instance configured for the selected mode
    """
    global _client

    if _client is None:
        if settings.QDRANT_MODE == "server":
            # Server mode: connect to external Qdrant (Docker or standalone)
            _client = QdrantClient(
                host=settings.QDRANT_HOST,
                port=settings.QDRANT_PORT
            )
            logger.info(
                f"Qdrant client connected to server at "
                f"{settings.QDRANT_HOST}:{settings.QDRANT_PORT}"
            )
        else:
            # Embedded mode: run Qdrant in-process with local storage
            storage_path = settings.get_qdrant_storage_path()
            storage_path.mkdir(parents=True, exist_ok=True)
            _client = QdrantClient(path=str(storage_path))
            logger.info(f"Qdrant embedded client initialized (storage: {storage_path})")

    return _client


async def init_collections() -> None:
    """
    Initialize Qdrant collections if they don't exist.

    This is safe to call multiple times - will not recreate existing collections.
    Should be called during application startup.
    """
    client = get_qdrant_client()

    # Get existing collections
    collections = client.get_collections().collections
    collection_names = [c.name for c in collections]

    # Create organizations collection if it doesn't exist
    if ORGANIZATIONS_COLLECTION not in collection_names:
        client.create_collection(
            collection_name=ORGANIZATIONS_COLLECTION,
            vectors_config=ORGANIZATIONS_CONFIG
        )
        logger.info(f"Created collection: {ORGANIZATIONS_COLLECTION}")
    else:
        logger.debug(f"Collection already exists: {ORGANIZATIONS_COLLECTION}")

    # Create contract chunks collection if it doesn't exist
    if CONTRACT_CHUNKS_COLLECTION not in collection_names:
        client.create_collection(
            collection_name=CONTRACT_CHUNKS_COLLECTION,
            vectors_config=CONTRACT_CHUNKS_CONFIG
        )
        logger.info(f"Created collection: {CONTRACT_CHUNKS_COLLECTION}")
    else:
        logger.debug(f"Collection already exists: {CONTRACT_CHUNKS_COLLECTION}")


async def reset_collections() -> None:
    """
    Delete and recreate all collections.

    ⚠️ WARNING: This will DELETE ALL VECTORS in Qdrant!
    Use only for testing or admin /reset command.
    """
    client = get_qdrant_client()

    # Delete existing collections
    for collection_name in [ORGANIZATIONS_COLLECTION, CONTRACT_CHUNKS_COLLECTION]:
        try:
            client.delete_collection(collection_name)
            logger.warning(f"Deleted collection: {collection_name}")
        except Exception as e:
            logger.debug(f"Collection {collection_name} not found: {e}")

    # Recreate empty collections
    await init_collections()
    logger.info("All collections reset successfully")


def close_qdrant_client() -> None:
    """
    Close Qdrant client connection.

    Should be called during application shutdown.
    """
    global _client

    if _client is not None:
        _client.close()
        _client = None
        logger.info("Qdrant client closed")


def get_collection_info(collection_name: str) -> dict:
    """
    Get information about a collection.

    Args:
        collection_name: Name of the collection

    Returns:
        Dictionary with collection info (vectors count, config, etc.)
    """
    client = get_qdrant_client()

    try:
        info = client.get_collection(collection_name)
        return {
            "name": collection_name,
            "vectors_count": info.indexed_vectors_count,
            "points_count": info.points_count,
            "status": info.status,
            "vector_size": info.config.params.vectors.size,
            "distance": info.config.params.vectors.distance
        }
    except Exception as e:
        logger.error(f"Failed to get collection info for {collection_name}: {e}")
        return {"error": str(e)}


def get_all_collections_info() -> dict:
    """
    Get information about all collections.

    Returns:
        Dictionary with info about all collections
    """
    client = get_qdrant_client()

    try:
        collections = client.get_collections()
        result = {
            "total_collections": len(collections.collections),
            "collections": []
        }

        for collection in collections.collections:
            info = get_collection_info(collection.name)
            result["collections"].append(info)

        logger.info(
            f"Qdrant collections: {result['total_collections']} total, "
            f"{sum(c.get('points_count', 0) for c in result['collections'])} total points"
        )

        return result

    except Exception as e:
        logger.error(f"Failed to get collections info: {e}")
        return {"error": str(e)}


def debug_qdrant_client() -> dict:
    """
    Debug Qdrant client to check available methods and status.

    Returns:
        Dictionary with debug information
    """
    client = get_qdrant_client()

    try:
        # Get all public methods
        methods = [m for m in dir(client) if not m.startswith('_')]

        # Check if critical methods exist
        critical_methods = ['search', 'upsert', 'delete', 'get_collection', 'get_collections']
        available_methods = {method: hasattr(client, method) for method in critical_methods}

        # Get collections info
        collections_info = get_all_collections_info()

        result = {
            "client_type": type(client).__name__,
            "available_methods": available_methods,
            "all_methods_count": len(methods),
            "collections": collections_info
        }

        logger.info(
            f"Qdrant Client Debug:\n"
            f"  Type: {result['client_type']}\n"
            f"  Methods: {result['all_methods_count']}\n"
            f"  Critical methods available: {all(available_methods.values())}\n"
            f"  Collections: {collections_info.get('total_collections', 0)}"
        )

        return result

    except Exception as e:
        logger.error(f"Failed to debug Qdrant client: {e}", exc_info=True)
        return {"error": str(e)}
