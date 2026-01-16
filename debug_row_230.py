#!/usr/bin/env python3
"""
Debug script to check exactly what's in row 230
"""
import asyncio
from src.google_api.sheets import get_sheet_data, parse_contract_row

async def main():
    print("=== Debugging row 230 ===\n")

    # Fetch all data
    data = await get_sheet_data()
    print(f"Total rows in sheet: {len(data)}")

    if len(data) < 230:
        print(f"ERROR: Sheet has only {len(data)} rows, but we need row 230")
        return

    # Get row 230 (index 229, since 0-indexed)
    headers = data[0]
    row_230 = data[229]  # Row 230 is at index 229

    print("\n=== Headers (first 10 columns) ===")
    for i, header in enumerate(headers[:10]):
        print(f"  Column {i}: {header}")

    print("\n=== Raw row 230 data ===")
    print(f"  Length: {len(row_230)} columns")
    for i, cell in enumerate(row_230[:10]):
        print(f"  Column {i}: '{cell}' (type: {type(cell).__name__})")

    # Parse row
    print("\n=== Parsed contract data ===")
    contract = parse_contract_row(row_230, headers, row_number=230)
    if contract:
        print(f"  ✅ Successfully parsed!")
        print(f"  organization_name: '{contract.get('organization_name')}'")
        print(f"  contract_number: '{contract.get('contract_number')}'")
        print(f"  document_type: '{contract.get('document_type')}'")
        print(f"  responsible_person: '{contract.get('responsible_person')}'")

        # Check if this translates to organization_canonical_name
        # This happens in pipeline/indexing, let's check the logic
        org_name = contract.get('organization_name', '').strip()
        print(f"\n  Checking organization_name processing:")
        print(f"    Raw: '{contract.get('organization_name')}'")
        print(f"    Stripped: '{org_name}'")
        print(f"    Empty: {not org_name}")
    else:
        print(f"  ❌ Failed to parse")

if __name__ == "__main__":
    asyncio.run(main())
