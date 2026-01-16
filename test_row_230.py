#!/usr/bin/env python3
"""
Test script to check row 230 indexing
"""
import asyncio
from src.indexing.incremental import load_contracts_by_rows, index_contracts_by_rows
from src.database.connection import get_session
from src.database.repository import OrganizationRepository, ContractRepository

async def main():
    print("=== Checking row 230 ===\n")

    # 1. Load from Google Sheets
    print("1. Loading row 230 from Google Sheets...")
    contracts = await load_contracts_by_rows([230])
    if contracts:
        contract = contracts[0]
        print(f"   ✅ Found in Sheets: {contract.get('organization_canonical_name')}")
        print(f"   Contract number: {contract.get('contract_number')}")
        print(f"   Row ID: {contract.get('spreadsheet_row_id')}")
    else:
        print("   ❌ Not found in Sheets")

    # 2. Check database
    print("\n2. Checking database...")
    async for session in get_session():
        # Find contract by row
        db_contract = await ContractRepository.get_contract_by_row(session, 230)
        if db_contract:
            org = await OrganizationRepository.get(session, db_contract.organization_id)
            print(f"   ✅ Found in DB: {org.canonical_name if org else 'NO ORG'}")
            print(f"   Contract number: {db_contract.contract_number}")
            print(f"   is_deleted: {db_contract.is_deleted}")
            print(f"   last_indexed: {db_contract.last_indexed_at}")
        else:
            print("   ❌ Not found in DB")

    # 3. Try incremental indexing
    print("\n3. Testing incremental indexing for row 230...")
    result = await index_contracts_by_rows(
        edited_range="A230:K230",
        trigger="manual_test"
    )
    print(f"   Status: {result.get('status')}")
    print(f"   Contracts indexed: {result.get('contracts_indexed', 0)}/{result.get('processed_contracts', 0)}")
    if result.get('error'):
        print(f"   Error: {result.get('error')}")

    # 4. Check database again
    print("\n4. Checking database after indexing...")
    async for session in get_session():
        db_contract = await ContractRepository.get_contract_by_row(session, 230)
        if db_contract:
            org = await OrganizationRepository.get(session, db_contract.organization_id)
            print(f"   ✅ Found in DB: {org.canonical_name if org else 'NO ORG'}")
            print(f"   Contract number: {db_contract.contract_number}")
            print(f"   is_deleted: {db_contract.is_deleted}")
        else:
            print("   ❌ Not found in DB")

if __name__ == "__main__":
    asyncio.run(main())
