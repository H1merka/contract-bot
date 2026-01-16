#!/usr/bin/env python3
"""
Test ПАО Алмаз search WITH bot's active contract filtering
This simulates the actual bot search behavior
"""
import asyncio
from src.vector_store.search import search_organization
from src.rag.embeddings import get_embeddings
from src.database.connection import get_session
from src.database.repository import OrganizationRepository

async def main():
    print("=== Testing ПАО Алмаз Search with Bot Filtering ===\n")

    embeddings = get_embeddings()

    # Test query
    query = "ПАО Алмаз"
    print(f"Query: '{query}'")

    # Get embedding
    query_embedding = await embeddings.aembed_query(query)

    # Search (like the bot does)
    raw_matches = await search_organization(
        query_vector=query_embedding,
        top_k=5,
        score_threshold=0.5
    )

    print(f"\nRaw search results: {len(raw_matches)} organizations found")
    for i, match in enumerate(raw_matches, 1):
        print(f"  {i}. {match['canonical_name']} (score: {match['score']:.4f}, id: {match['organization_id']})")

    # Apply bot's filtering (has_active_contracts)
    print(f"\nApplying bot's active contract filter...")
    filtered_matches = []

    async for session in get_session():
        for match in raw_matches:
            org_id = match["organization_id"]

            # Check if organization has active contracts (EXACT bot logic)
            has_active = await OrganizationRepository.has_active_contracts(
                session, org_id
            )

            if has_active:
                filtered_matches.append(match)
                status = "✅ PASSED (has active contracts)"
            else:
                status = "❌ FILTERED OUT (no active contracts)"

            print(f"  {match['canonical_name']} (ID: {org_id}): {status}")

    print(f"\n{'='*60}")
    print(f"Final results AFTER filtering: {len(filtered_matches)} organizations")
    print(f"{'='*60}")

    if filtered_matches:
        for i, match in enumerate(filtered_matches, 1):
            is_almaz = "⭐" if match['organization_id'] == 115 else "  "
            print(f"{is_almaz} {i}. {match['canonical_name']} (score: {match['score']:.4f}, id: {match['organization_id']})")

        # Check if ПАО Алмаз is in results
        almaz_found = any(m['organization_id'] == 115 for m in filtered_matches)
        print(f"\n{'='*60}")
        if almaz_found:
            print("✅ SUCCESS! ПАО Алмаз (ID: 115) APPEARS in filtered results!")
        else:
            print("❌ FAILED! ПАО Алмаз (ID: 115) NOT in filtered results")
        print(f"{'='*60}")
    else:
        print("❌ No organizations passed the filter!")

if __name__ == "__main__":
    asyncio.run(main())
