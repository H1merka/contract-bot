#!/usr/bin/env python3
"""
Diagnostic Script: Google Sheets Structure Analyzer

Analyzes the structure of Google Sheets to determine correct column mapping.
This helps identify misalignment between expected and actual column positions.

Usage:
    python scripts/diagnose_sheets_structure.py
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.google_api.sheets import get_sheet_data
from src.config import settings


def print_separator(char="=", length=100):
    """Print a separator line."""
    print(char * length)


def analyze_sheet_structure(data):
    """
    Analyze and display Google Sheets structure.

    Args:
        data: List of rows from Google Sheets
    """
    if not data:
        print("❌ No data received from Google Sheets")
        return

    print_separator()
    print("📊 GOOGLE SHEETS STRUCTURE ANALYSIS")
    print_separator()

    # Display basic info
    print(f"\n✅ Total rows fetched: {len(data)}")
    print(f"✅ Spreadsheet ID: {settings.GOOGLE_SPREADSHEET_ID}")
    print(f"✅ Sheet Name: {settings.GOOGLE_SHEET_NAME}")

    # Display headers
    print_separator("-")
    print("📋 HEADERS (Row 1):")
    print_separator("-")

    headers = data[0] if data else []
    for idx, header in enumerate(headers):
        print(f"  [{idx:2d}] {header}")

    # Display sample rows
    print_separator("-")
    print("📄 SAMPLE DATA (First 3 rows):")
    print_separator("-")

    sample_rows = data[1:4] if len(data) > 1 else []

    for row_num, row in enumerate(sample_rows, start=2):
        print(f"\n🔹 ROW {row_num}:")
        for idx, cell in enumerate(row):
            # Truncate long values
            cell_str = str(cell)
            if len(cell_str) > 60:
                cell_str = cell_str[:57] + "..."

            # Highlight empty cells
            if not cell or str(cell).strip() == "":
                cell_str = "⚠️  <EMPTY>"

            print(f"  [{idx:2d}] {cell_str}")

    # Analyze expected vs actual structure
    print_separator("-")
    print("🔍 STRUCTURE COMPARISON:")
    print_separator("-")

    print("\n📌 EXPECTED STRUCTURE (current code):")
    expected = [
        "0. Тип документа",
        "1. Номер договора",
        "2. Дата договора",
        "3. Организация",
        "4. Номер основного договора",
        "5. Вид услуг",
        "6. Статус",
        "7. Носитель",
        "8. Сумма",
        "9. Ссылка на документ (Google Doc)",
        "10. Срок действия",
        "11. Пролонгация",
        "12. Папка-источник",
        "13. Скан",
        "14. Дата подписания",
        "15. Комментарии",
        "16. Проект",
        "17. Ответственный"
    ]

    for line in expected:
        print(f"  {line}")

    print("\n📌 ACTUAL STRUCTURE (from headers):")
    for idx, header in enumerate(headers[:18]):  # Show first 18 columns
        print(f"  {idx}. {header}")

    # Recommendations
    print_separator("-")
    print("💡 RECOMMENDATIONS:")
    print_separator("-")

    if len(headers) > 0:
        # Check if first column looks like organization
        first_sample = sample_rows[0][0] if sample_rows and len(sample_rows[0]) > 0 else ""
        if "ООО" in str(first_sample) or "ИП" in str(first_sample) or "АО" in str(first_sample):
            print("\n⚠️  Column 0 appears to be ORGANIZATION (not document type)")
            print("   → Code expects document type in column 0")
            print("   → Mapping needs to be adjusted!")

        # Check for responsible person in column 1
        if len(sample_rows) > 0 and len(sample_rows[0]) > 1:
            second_sample = str(sample_rows[0][1])
            if len(second_sample) < 50 and not second_sample.startswith("http"):
                print("\n⚠️  Column 1 appears to be RESPONSIBLE PERSON")
                print("   → Code expects contract number in column 1")

        # Check if column 9 contains amounts instead of URLs
        if len(sample_rows) > 0 and len(sample_rows[0]) > 9:
            ninth_sample = str(sample_rows[0][9])
            if "р." in ninth_sample or ninth_sample.replace(" ", "").replace(",", "").isdigit():
                print("\n⚠️  Column 9 contains AMOUNT (not Google Doc URL)")
                print("   → Code expects Google Doc URL in column 9")
                print("   → This is why document extraction fails!")

    print_separator()


async def main():
    """Main diagnostic function."""
    try:
        print("\n🔄 Fetching data from Google Sheets...\n")
        data = await get_sheet_data()

        if not data:
            print("❌ Failed to fetch data from Google Sheets")
            return 1

        analyze_sheet_structure(data)

        print("\n✅ Diagnostic completed successfully!")
        print("\n📝 Next steps:")
        print("   1. Compare EXPECTED vs ACTUAL structure above")
        print("   2. Update column indices in src/google_api/sheets.py")
        print("   3. Run /reindex in Telegram bot")
        print()

        return 0

    except Exception as e:
        print(f"\n❌ Error during diagnostic: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
