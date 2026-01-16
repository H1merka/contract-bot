#!/usr/bin/env python3
"""
Check if Горчица is indexed in Qdrant
"""
import asyncio
from src.vector_store.client import get_qdrant_client
from src.config import settings

async def main():
    print("=== Checking Горчица in Qdrant ===\n")

    client = get_qdrant_client()

    # Search for organization with id=114 (Горчица from DB)
    from qdrant_client.models import Filter, FieldCondition, MatchValue

    results = client.scroll(
        collection_name="organizations",
        scroll_filter=Filter(
            must=[
                FieldCondition(
                    key="organization_id",
                    match=MatchValue(value=114)
                )
            ]
        ),
        limit=10
    )

    print(f"Results for organization_id=114 (Горчица):")
    if results and results[0]:
        for point in results[0]:
            print(f"  Point ID: {point.id}")
            print(f"  Payload: {point.payload}")
    else:
        print("  ❌ No points found with organization_id=114")

    # Also search by canonical_name
    print("\n\nSearching by canonical_name containing 'Горчица':")
    all_orgs = client.scroll(
        collection_name="organizations",
        limit=200
    )

    found = False
    for point in all_orgs[0]:
        canonical_name = point.payload.get('canonical_name', '')
        if 'Горчиц' in canonical_name or 'горчиц' in canonical_name:
            print(f"  ✅ Found: {canonical_name} (org_id: {point.payload.get('organization_id')})")
            print(f"     Aliases: {point.payload.get('aliases', [])}")
            found = True

    if not found:
        print("  ❌ No organizations found with 'Горчица' in name")

if __name__ == "__main__":
    asyncio.run(main())
