#!/usr/bin/env python3
"""
Check if ПАО Алмаз is indexed in Qdrant and test search
"""
import asyncio
from src.vector_store.client import get_qdrant_client
from src.vector_store.search import is_organization_indexed, search_organization
from src.rag.embeddings import get_embeddings
from qdrant_client.models import Filter, FieldCondition, MatchValue

async def main():
    print("=== Checking ПАО Алмаз in Qdrant ===\n")

    # Step 1: Check if indexed
    print("1. Checking if organization ID 115 is indexed...")
    is_indexed = await is_organization_indexed(115)
    print(f"   {'✅' if is_indexed else '❌'} Organization 115 is {'indexed' if is_indexed else 'NOT indexed'}")

    # Step 2: Get details from Qdrant
    print("\n2. Getting organization details from Qdrant...")
    client = get_qdrant_client()

    results = client.scroll(
        collection_name="organizations",
        scroll_filter=Filter(
            must=[
                FieldCondition(
                    key="organization_id",
                    match=MatchValue(value=115)
                )
            ]
        ),
        limit=10
    )

    if results and results[0]:
        for point in results[0]:
            print(f"   Point ID: {point.id}")
            print(f"   canonical_name: {point.payload.get('canonical_name')}")
            print(f"   aliases: {point.payload.get('aliases')}")
            if point.vector:
                print(f"   Vector length: {len(point.vector)}")
            else:
                print(f"   ❌ Vector: None (THIS IS THE PROBLEM!)")
    else:
        print("   ❌ No points found")

    # Step 3: Test search with different queries
    print("\n3. Testing search queries...")
    embeddings = get_embeddings()

    test_queries = [
        "ПАО Алмаз",
        "Алмаз",
        "PAO Almaz",
        "Almaz"
    ]

    for query in test_queries:
        print(f"\n   Query: '{query}'")
        query_embedding = await embeddings.aembed_query(query)

        results = await search_organization(
            query_vector=query_embedding,
            top_k=5,
            score_threshold=0.5
        )

        print(f"   Results ({len(results)}):")
        for i, result in enumerate(results, 1):
            is_almaz = "⭐" if result['organization_id'] == 115 else "  "
            print(f"     {is_almaz} {i}. {result['canonical_name']} (score: {result['score']:.4f}, id: {result['organization_id']})")

if __name__ == "__main__":
    asyncio.run(main())
