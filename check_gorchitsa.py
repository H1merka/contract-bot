#!/usr/bin/env python3
"""
Quick script to check for Горчица in Google Sheets
"""
import asyncio
from src.google_api.sheets import get_sheet_data

async def main():
    print("Fetching data from Google Sheets...")
    data = await get_sheet_data()
    print(f"Total rows: {len(data)}")

    # Check last 10 rows
    print("\n=== Last 10 rows ===")
    start_idx = max(0, len(data) - 10)
    for i in range(start_idx, len(data)):
        row = data[i]
        row_num = i + 1
        org = row[0] if len(row) > 0 else ""
        contract_num = row[2] if len(row) > 2 else ""

        print(f"Row {row_num}: Org=\"{org[:50]}\" Contract=\"{contract_num}\"")

        if "Горчиц" in org or "горчиц" in org:
            print(f"  ✅ FOUND Горчица in row {row_num}!")
            print(f"  Full row data: {row[:5]}")  # First 5 columns

if __name__ == "__main__":
    asyncio.run(main())
