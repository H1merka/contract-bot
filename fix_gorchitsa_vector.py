#!/usr/bin/env python3
"""
Update vector store to mark contract 229 (Горчица) as not deleted
"""
import asyncio
from src.vector_store.search import mark_chunks_deleted

async def main():
    print("=== Updating vector store for contract 229 (Горчица) ===\n")

    # Mark contract chunks as NOT deleted (is_deleted=False)
    await mark_chunks_deleted(contract_id=229, is_deleted=False)

    print("✅ Vector store updated - contract 229 chunks marked as active (is_deleted=False)")

if __name__ == "__main__":
    asyncio.run(main())
