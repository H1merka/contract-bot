#!/usr/bin/env python3
"""
Test script for Qdrant search functionality.

Verifies:
1. Qdrant client initialization
2. Available methods
3. Collections status
4. Organization search

Usage:
    python scripts/test_qdrant_search.py
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.vector_store.client import (
    get_qdrant_client,
    debug_qdrant_client,
    get_all_collections_info,
    init_collections
)
from src.vector_store.search import search_organization
from src.rag.embeddings import get_embeddings


async def main():
    """Main test function."""
    print("=" * 60)
    print("QDRANT CLIENT TEST")
    print("=" * 60)

    # Step 1: Test client initialization
    print("\n1. Testing Qdrant client initialization...")
    try:
        client = get_qdrant_client()
        print(f"   ✅ Client initialized: {type(client).__name__}")
    except Exception as e:
        print(f"   ❌ Failed to initialize client: {e}")
        return

    # Step 2: Debug client
    print("\n2. Debugging Qdrant client...")
    debug_info = debug_qdrant_client()

    if "error" in debug_info:
        print(f"   ❌ Debug failed: {debug_info['error']}")
        return

    print(f"   Client type: {debug_info['client_type']}")
    print(f"   Total methods: {debug_info['all_methods_count']}")
    print(f"\n   Critical methods:")
    for method, available in debug_info['available_methods'].items():
        status = "✅" if available else "❌"
        print(f"     {status} {method}")

    # Check for new method
    has_query_points = hasattr(client, 'query_points')
    print(f"     {'✅' if has_query_points else '❌'} query_points (new method)")

    # Step 3: Initialize collections
    print("\n3. Initializing collections...")
    try:
        await init_collections()
        print("   ✅ Collections initialized")
    except Exception as e:
        print(f"   ❌ Failed to initialize collections: {e}")
        return

    # Step 4: Get collections info
    print("\n4. Getting collections info...")
    collections_info = get_all_collections_info()

    if "error" in collections_info:
        print(f"   ❌ Failed to get collections: {collections_info['error']}")
        return

    print(f"   Total collections: {collections_info['total_collections']}")
    for coll in collections_info.get('collections', []):
        if "error" in coll:
            print(f"   ❌ {coll.get('name', 'unknown')}: {coll['error']}")
        else:
            print(f"   ✅ {coll['name']}")
            print(f"      Points: {coll.get('points_count', 0)}")
            print(f"      Vectors: {coll.get('vectors_count', 0)}")
            print(f"      Status: {coll.get('status', 'unknown')}")

    # Step 5: Test organization search
    print("\n5. Testing organization search...")

    # Check if there are any organizations indexed
    total_orgs = sum(
        coll.get('points_count', 0)
        for coll in collections_info.get('collections', [])
        if coll.get('name') == 'organizations'
    )

    if total_orgs == 0:
        print("   ⚠️  No organizations indexed yet. Run /reindex first.")
    else:
        print(f"   Found {total_orgs} organizations in index")

        # Test search with a sample query
        test_query = "ООО"
        print(f"\n   Testing search for: '{test_query}'")

        try:
            embeddings = get_embeddings()
            query_embedding = await embeddings.aembed_query(test_query)

            results = await search_organization(
                query_vector=query_embedding,
                top_k=5,
                score_threshold=0.3
            )

            if results:
                print(f"   ✅ Found {len(results)} results:")
                for i, result in enumerate(results, 1):
                    print(f"      {i}. {result['canonical_name']} (score: {result['score']:.3f})")
            else:
                print(f"   ⚠️  No results found")

        except Exception as e:
            print(f"   ❌ Search failed: {e}")
            import traceback
            traceback.print_exc()

    # Step 6: Test BITTECH search specifically
    print("\n6. Testing BITTECH organization search...")

    try:
        test_query = "БИТТЕХ"
        print(f"   Searching for: '{test_query}'")

        embeddings = get_embeddings()
        query_embedding = await embeddings.aembed_query(test_query)

        results = await search_organization(
            query_vector=query_embedding,
            top_k=5,
            score_threshold=0.3
        )

        if results:
            print(f"   ✅ Found {len(results)} BITTECH results:")
            for i, result in enumerate(results, 1):
                print(f"      {i}. {result['canonical_name']} (ID: {result['organization_id']}, score: {result['score']:.3f})")
        else:
            print(f"   ⚠️  No BITTECH results found (may need lower threshold)")

            # Try with lower threshold
            print(f"   Retrying with lower threshold (0.0)...")
            results = await search_organization(
                query_vector=query_embedding,
                top_k=5,
                score_threshold=0.0
            )

            if results:
                print(f"   ✅ Found {len(results)} results with threshold=0.0:")
                for i, result in enumerate(results, 1):
                    print(f"      {i}. {result['canonical_name']} (score: {result['score']:.3f})")

    except Exception as e:
        print(f"   ❌ BITTECH search failed: {e}")
        import traceback
        traceback.print_exc()

    print("\n" + "=" * 60)
    print("TEST COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
