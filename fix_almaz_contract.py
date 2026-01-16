#!/usr/bin/env python3
"""
Fix contract 229 (ПАО Алмаз) by resetting deletion flags
"""
import asyncio
from src.database.repository import ContractRepository
from src.database.connection import get_session
from src.vector_store.search import mark_chunks_deleted

async def main():
    print("=== Fixing Contract 229 (ПАО Алмаз) ===\n")

    contract_id = 229

    # Step 1: Check current state
    print(f"1. Checking current state of contract {contract_id}...")
    async for session in get_session():
        contract = await ContractRepository.get_by_id(session, contract_id)
        if contract:
            print(f"   Contract Number: {contract.contract_number}")
            print(f"   Organization ID: {contract.organization_id}")
            print(f"   Spreadsheet Row: {contract.spreadsheet_row_id}")
            print(f"   is_deleted: {contract.is_deleted}")
            print(f"   deleted_at: {contract.deleted_at}")
        else:
            print(f"   ❌ Contract not found!")
            return

    # Step 2: Update database
    print(f"\n2. Resetting deletion flags in database...")
    async for session in get_session():
        await ContractRepository.update_contract(
            session,
            contract_id,
            is_deleted=False,
            deleted_at=None
        )
        print(f"   ✅ Database updated")

    # Step 3: Update Qdrant chunks
    print(f"\n3. Marking chunks as not deleted in Qdrant...")
    await mark_chunks_deleted(contract_id=contract_id, is_deleted=False)
    print(f"   ✅ Qdrant chunks updated")

    # Step 4: Verify
    print(f"\n4. Verifying fix...")
    async for session in get_session():
        contract = await ContractRepository.get_by_id(session, contract_id)
        if contract:
            print(f"   is_deleted: {contract.is_deleted}")
            print(f"   deleted_at: {contract.deleted_at}")

            if not contract.is_deleted and contract.deleted_at is None:
                print(f"\n✅ SUCCESS! Contract {contract_id} is now active")
            else:
                print(f"\n❌ FAILED! Flags still set")
        else:
            print(f"   ❌ Contract not found!")

    print("\n=== Fix Complete ===")
    print("Next step: Test search for 'ПАО Алмаз' in the bot")

if __name__ == "__main__":
    asyncio.run(main())
