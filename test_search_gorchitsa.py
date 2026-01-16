#!/usr/bin/env python3
"""
Test search for Горчица
"""
import asyncio
from src.rag.embeddings import get_embeddings
from src.vector_store.search import search_organization

async def main():
    print("=== Testing search for Горчица ===\n")

    # Get embeddings
    embeddings = get_embeddings()
    query = "Горчица"
    query_embedding = await embeddings.aembed_query(query)

    # Search in vector store
    results = await search_organization(
        query_vector=query_embedding,
        top_k=5,
        score_threshold=0.5
    )

    print(f"Search query: '{query}'")
    print(f"Results found: {len(results)}\n")

    for i, result in enumerate(results, 1):
        print(f"{i}. {result.get('canonical_name')} (score: {result.get('score', 0):.4f})")
        if result.get('aliases'):
            print(f"   Aliases: {', '.join(result.get('aliases', [])[:3])}")

if __name__ == "__main__":
    asyncio.run(main())
