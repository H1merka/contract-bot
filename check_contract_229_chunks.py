#!/usr/bin/env python3
"""
Check Qdrant chunks for contract 229 to verify is_deleted flag is reset
"""
import asyncio
from src.vector_store.client import get_qdrant_client
from qdrant_client.models import Filter, FieldCondition, MatchValue

async def main():
    print("=== Checking Contract 229 Chunks in Qdrant ===\n")

    client = get_qdrant_client()

    # Get chunks for contract 229
    results = client.scroll(
        collection_name="contract_chunks",
        scroll_filter=Filter(
            must=[
                FieldCondition(
                    key="contract_id",
                    match=MatchValue(value=229)
                )
            ]
        ),
        limit=10,
        with_payload=True
    )

    if results and results[0]:
        print(f"Found {len(results[0])} chunks for contract 229:\n")
        for i, point in enumerate(results[0], 1):
            print(f"Chunk {i}:")
            print(f"  Point ID: {point.id}")
            print(f"  contract_id: {point.payload.get('contract_id')}")
            print(f"  organization_id: {point.payload.get('organization_id')}")
            print(f"  is_deleted: {point.payload.get('is_deleted')}")

            if point.payload.get('is_deleted'):
                print(f"  ❌ STILL MARKED AS DELETED!")
            else:
                print(f"  ✅ Not deleted (correct)")
            print()
    else:
        print("❌ No chunks found for contract 229")
        print("   This might mean chunks need to be reindexed")

if __name__ == "__main__":
    asyncio.run(main())
