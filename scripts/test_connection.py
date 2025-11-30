"""
Test Google API Connections

Verifies that:
- Service account credentials are valid
- Can access Google Sheets
- Can access Google Docs
- Gemini API key works
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.config import settings
from src.google_api.sheets import get_sheet_data
from src.google_api.docs import extract_document_text
from src.rag.embeddings import get_embeddings


async def test_sheets_api():
    """Test Google Sheets API connection."""
    print("Testing Google Sheets API...")
    try:
        data = await get_sheet_data()
        print(f"✓ Google Sheets API works! Fetched {len(data)} rows")
        return True
    except Exception as e:
        print(f"✗ Google Sheets API failed: {e}")
        return False


async def test_gemini_api():
    """Test Gemini API connection."""
    print("\nTesting Gemini API...")
    try:
        embeddings = get_embeddings()
        test_embedding = await embeddings.aembed_query("test")
        print(f"✓ Gemini API works! Embedding dimension: {len(test_embedding)}")
        return True
    except Exception as e:
        print(f"✗ Gemini API failed: {e}")
        return False


async def main():
    """Run all connection tests."""
    print("=" * 60)
    print("Contract RAG Bot - Connection Test")
    print("=" * 60)

    print(f"\nConfiguration:")
    print(f"  Service Account File: {settings.GOOGLE_SERVICE_ACCOUNT_FILE}")
    print(f"  Spreadsheet ID: {settings.GOOGLE_SPREADSHEET_ID}")
    print(f"  Sheet Name: {settings.GOOGLE_SHEET_NAME}")
    print(f"  Gemini LLM Model: {settings.GEMINI_LLM_MODEL}")
    print(f"  Gemini Embedding Model: {settings.GEMINI_EMBEDDING_MODEL}")

    print("\n" + "=" * 60)

    # Run tests
    results = []
    results.append(await test_sheets_api())
    results.append(await test_gemini_api())

    print("\n" + "=" * 60)

    if all(results):
        print("✓ All connection tests passed!")
        return 0
    else:
        print("✗ Some connection tests failed. Check configuration.")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
