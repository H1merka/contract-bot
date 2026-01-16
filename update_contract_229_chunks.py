#!/usr/bin/env python3
"""
Update Qdrant chunks for contract 229 to mark as not deleted
"""
import asyncio
from src.vector_store.search import mark_chunks_deleted

async def main():
    print("=== Updating Contract 229 Chunks in Qdrant ===\n")

    contract_id = 229

    print(f"Marking chunks for contract {contract_id} as NOT deleted...")

    success = await mark_chunks_deleted(contract_id=contract_id, is_deleted=False)

    if success:
        print(f"✅ Successfully updated chunks for contract {contract_id}")
    else:
        print(f"❌ Failed to update chunks for contract {contract_id}")

    print("\n=== Update Complete ===")

if __name__ == "__main__":
    asyncio.run(main())
