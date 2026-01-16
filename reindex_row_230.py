#!/usr/bin/env python3
"""
Force reindex row 230 to fix Горчица indexing
"""
import asyncio
from src.indexing.incremental import index_contracts_by_rows

async def main():
    print("=== Force reindexing row 230 ===\n")

    # Run incremental indexing for full row range A230:K230
    result = await index_contracts_by_rows(
        edited_range="A230:K230",
        trigger="manual_fix_gorchitsa"
    )

    print(f"\nStatus: {result.get('status')}")
    print(f"Processed: {result.get('processed_contracts', 0)} contracts")
    print(f"Indexed: {result.get('contracts_indexed', 0)} contracts")
    print(f"Rows: {result.get('total_rows', 0)}")
    print(f"Duration: {result.get('duration_seconds', 0):.1f}s")

    if result.get('error'):
        print(f"Error: {result.get('error')}")

if __name__ == "__main__":
    asyncio.run(main())
