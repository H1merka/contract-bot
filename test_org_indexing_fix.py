#!/usr/bin/env python3
"""
Test the fix for indexing existing organizations in Qdrant
"""
import asyncio
from src.database.connection import get_session
from src.database.repository import OrganizationRepository
from src.vector_store.search import is_organization_indexed, delete_organization_vectors
from src.indexing.pipeline import index_single_contract

async def main():
    print("=== Testing Organization Indexing Fix ===\n")

    # Step 1: Find an organization that exists in DB
    print("Step 1: Finding an existing organization in database...")
    async for session in get_session():
        org = await OrganizationRepository.get_organization_by_name(session, "ООО Браво")
        if not org:
            print("  ❌ Test organization 'ООО Браво' not found")
            return

        print(f"  ✅ Found: {org.canonical_name} (ID: {org.id})")

        # Step 2: Check if it's indexed in Qdrant
        print("\nStep 2: Checking if organization is indexed in Qdrant...")
        is_indexed = await is_organization_indexed(org.id)
        print(f"  {'✅' if is_indexed else '❌'} Organization is {'already' if is_indexed else 'NOT'} indexed in Qdrant")

        # Step 3: Delete it from Qdrant to simulate the problem
        if is_indexed:
            print("\nStep 3: Deleting organization from Qdrant to simulate the problem...")
            await delete_organization_vectors(org.id)
            print("  ✅ Deleted from Qdrant")

            # Verify deletion
            is_indexed_after = await is_organization_indexed(org.id)
            print(f"  {'✅' if not is_indexed_after else '❌'} Verified: organization is {'NOT' if not is_indexed_after else 'still'} in Qdrant")
        else:
            print("\nStep 3: Organization already not indexed, perfect for testing")

        # Step 4: Create a fake contract to trigger index_single_contract
        print("\nStep 4: Testing index_single_contract with existing organization...")
        test_contract_data = {
            "organization_name": "ООО Браво",
            "responsible_person": "Test Person",
            "contract_number": "TEST-FIX-001",
            "document_type": "Договор",
            "spreadsheet_row_id": 99999  # Fake row ID
        }

        result = await index_single_contract(test_contract_data)

        print(f"\nStep 5: Checking results...")
        print(f"  organization_created: {result.get('organization_created')}")
        print(f"  organization_indexed: {result.get('organization_indexed')}")

        # Step 6: Verify organization is now in Qdrant
        print("\nStep 6: Verifying organization is now indexed in Qdrant...")
        is_indexed_final = await is_organization_indexed(org.id)
        print(f"  {'✅' if is_indexed_final else '❌'} Organization is {'NOW' if is_indexed_final else 'STILL NOT'} indexed in Qdrant")

        # Cleanup: Delete test contract
        print("\nStep 7: Cleanup - deleting test contract...")
        from src.database.repository import ContractRepository
        test_contract = await ContractRepository.get_contract_by_number_and_org(session, "TEST-FIX-001", org.id)
        if test_contract:
            from src.vector_store.search import delete_chunks_by_contract
            await delete_chunks_by_contract(test_contract.id)
            await ContractRepository.delete_contract(session, test_contract.id)
            print("  ✅ Test contract deleted")

        print("\n" + "="*50)
        if is_indexed_final and result.get('organization_indexed'):
            print("✅ FIX WORKS! Existing organizations are now auto-indexed in Qdrant")
        else:
            print("❌ FIX FAILED! Organization was not indexed")

if __name__ == "__main__":
    asyncio.run(main())
