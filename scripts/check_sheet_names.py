#!/usr/bin/env python3
"""
Check Sheet Names in Google Sheets Workbook

Fetches all sheet names from the Google Sheets workbook
and compares them with the configuration in src/config.py
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.google_api.auth import get_sheets_service
from src.config import settings


def get_all_sheet_names(spreadsheet_id: str) -> list[str]:
    """
    Get all sheet names from a Google Sheets workbook.

    Args:
        spreadsheet_id: Google Spreadsheet ID

    Returns:
        List of sheet names
    """
    service = get_sheets_service()

    # Get spreadsheet metadata
    spreadsheet = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()

    # Extract sheet names
    sheets = spreadsheet.get('sheets', [])
    sheet_names = [sheet['properties']['title'] for sheet in sheets]

    return sheet_names


def main():
    """Main function to check sheet names."""
    print("=" * 80)
    print("CHECKING SHEET NAMES IN GOOGLE SHEETS WORKBOOK")
    print("=" * 80)

    spreadsheet_id = settings.GOOGLE_SPREADSHEET_ID
    print(f"\nSpreadsheet ID: {spreadsheet_id}")

    # Get actual sheet names from Google Sheets
    print("\n📊 Fetching sheet names from Google Sheets...")
    try:
        actual_sheets = get_all_sheet_names(spreadsheet_id)
        print(f"✅ Found {len(actual_sheets)} sheets in workbook:\n")

        for i, sheet_name in enumerate(actual_sheets, 1):
            print(f"   {i:2d}. {sheet_name}")

    except Exception as e:
        print(f"❌ Error fetching sheet names: {e}")
        sys.exit(1)

    # Get configured sheet names from config.py
    print("\n" + "=" * 80)
    print("📋 Sheets configured in src/config.py:")
    print("=" * 80)

    configured_sheets = list(settings.GOOGLE_SHEETS_CONFIG.keys())
    print(f"\nTotal configured: {len(configured_sheets)}\n")

    for i, sheet_name in enumerate(configured_sheets, 1):
        config = settings.GOOGLE_SHEETS_CONFIG[sheet_name]
        enabled = "✅" if config.get("enabled") else "⚪"
        print(f"   {i:2d}. {enabled} {sheet_name}")

    # Compare
    print("\n" + "=" * 80)
    print("🔍 COMPARISON RESULTS:")
    print("=" * 80)

    actual_set = set(actual_sheets)
    configured_set = set(configured_sheets)

    # Sheets in Google but not in config
    missing_in_config = actual_set - configured_set
    if missing_in_config:
        print("\n⚠️  Sheets in Google Sheets but NOT in config.py:")
        for sheet in sorted(missing_in_config):
            print(f"   ❌ {sheet}")
    else:
        print("\n✅ All sheets from Google Sheets are in config.py")

    # Sheets in config but not in Google
    missing_in_google = configured_set - actual_set
    if missing_in_google:
        print("\n⚠️  Sheets in config.py but NOT in Google Sheets:")
        for sheet in sorted(missing_in_google):
            print(f"   ❌ {sheet}")
    else:
        print("\n✅ All sheets from config.py exist in Google Sheets")

    # Summary
    print("\n" + "=" * 80)
    print("📊 SUMMARY:")
    print("=" * 80)
    print(f"Sheets in Google Sheets:  {len(actual_sheets)}")
    print(f"Sheets in config.py:      {len(configured_sheets)}")
    print(f"Missing in config:        {len(missing_in_config)}")
    print(f"Missing in Google:        {len(missing_in_google)}")

    if missing_in_config or missing_in_google:
        print("\n⚠️  ACTION REQUIRED: Update src/config.py to match Google Sheets")
        sys.exit(1)
    else:
        print("\n✅ Configuration is in sync with Google Sheets")
        sys.exit(0)


if __name__ == "__main__":
    main()
