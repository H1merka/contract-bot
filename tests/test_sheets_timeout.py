#!/usr/bin/env python3
"""
Test script for Google Sheets API timeout configuration.

This script verifies that:
1. Google Sheets API connection works with new timeout settings
2. Data can be fetched from the configured spreadsheet
3. Timeout configuration is properly applied

Run with: python test_sheets_timeout.py
"""

import asyncio
import sys
from pathlib import Path
import time

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.config import settings
from src.google_api.sheets import get_sheet_data
from src.utils.logging import setup_logging


async def test_sheets_fetch():
    """Test Google Sheets data fetch with timeout settings."""
    print("=" * 80)
    print("GOOGLE SHEETS API TIMEOUT TEST")
    print("=" * 80)

    print(f"\nConfiguration:")
    print(f"  Spreadsheet ID: {settings.GOOGLE_SPREADSHEET_ID}")
    print(f"  Sheet Name: {settings.GOOGLE_SHEET_NAME}")
    print(f"  Timeout: {settings.GOOGLE_API_TIMEOUT_SECONDS}s (HTTP)")
    print(f"  Timeout: {settings.GOOGLE_API_TIMEOUT_SECONDS + 5}s (asyncio)")

    print("\n" + "-" * 80)
    print("Fetching data from Google Sheets...")
    print("-" * 80)

    start_time = time.time()

    try:
        data = await get_sheet_data()
        elapsed = time.time() - start_time

        print(f"\n✅ SUCCESS!")
        print(f"   Rows fetched: {len(data)}")
        print(f"   Time elapsed: {elapsed:.2f}s")

        if data:
            print(f"   Columns: {len(data[0]) if data[0] else 0}")
            print(f"   Headers: {data[0][:5]}..." if len(data[0]) > 5 else f"   Headers: {data[0]}")

        return True

    except asyncio.TimeoutError as e:
        elapsed = time.time() - start_time
        print(f"\n❌ TIMEOUT ERROR after {elapsed:.2f}s")
        print(f"   {e}")
        print(f"\n   Solutions:")
        print(f"   1. Increase GOOGLE_API_TIMEOUT_SECONDS in .env")
        print(f"      Current: {settings.GOOGLE_API_TIMEOUT_SECONDS}s")
        print(f"      Suggested: {settings.GOOGLE_API_TIMEOUT_SECONDS * 2}s")
        print(f"   2. Check network connection to Google APIs")
        print(f"   3. Verify spreadsheet size (very large sheets may need more time)")
        return False

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\n❌ ERROR after {elapsed:.2f}s")
        print(f"   {type(e).__name__}: {e}")
        print(f"\n   Possible causes:")
        print(f"   1. Invalid GOOGLE_SPREADSHEET_ID in .env")
        print(f"   2. Service account doesn't have access to spreadsheet")
        print(f"   3. Invalid service_account.json credentials")
        print(f"   4. Network connectivity issues")
        return False


async def main():
    """Run test."""
    # Setup logging
    setup_logging()

    # Run test
    success = await test_sheets_fetch()

    # Summary
    print("\n" + "=" * 80)
    if success:
        print("🎉 GOOGLE SHEETS API TEST PASSED!")
        print("=" * 80)
        print("\nYour Google Sheets API configuration is working correctly.")
        print("You can now run the full reindexing process.")
        print("\nNext steps:")
        print("  1. Start your application: python -m src.main")
        print("  2. Use /reindex command in Telegram bot")
    else:
        print("⚠️  GOOGLE SHEETS API TEST FAILED")
        print("=" * 80)
        print("\nPlease resolve the issues above before running reindexing.")
    print("=" * 80)

    return 0 if success else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
