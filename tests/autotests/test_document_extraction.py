#!/usr/bin/env python3
"""
Test script for document text extraction.

Tests both Google Docs and .docx file extraction.
"""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.google_api.docs import extract_document_text, get_file_metadata
from src.utils.logging import setup_logging


async def test_document(url: str, name: str):
    """Test document extraction."""
    print(f"\n{'=' * 80}")
    print(f"Testing: {name}")
    print(f"URL: {url}")
    print('=' * 80)

    # Extract text
    text = await extract_document_text(url)

    if text:
        print(f"\n✅ SUCCESS!")
        print(f"   Extracted {len(text)} characters")
        print(f"   First 200 chars: {text[:200]}...")
        return True
    else:
        print(f"\n❌ FAILED to extract text")
        return False


async def main():
    """Run tests."""
    setup_logging()

    print("=" * 80)
    print("DOCUMENT EXTRACTION TEST")
    print("=" * 80)

    # Test documents from your spreadsheet that were failing
    test_docs = [
        # This one was failing with "operation not supported"
        (
            "https://docs.google.com/document/d/1In-Smg-CEaOCRyKe307nPP58N83AjO8T/edit",
            "Document 25-03-SUP-DP (.docx file)"
        ),
        (
            "https://docs.google.com/document/d/1REjpdhMyDWrAMhVKQo6ZbCfgKT1UFjw7/edit",
            "Document #7 (.docx file)"
        ),
    ]

    results = []
    for url, name in test_docs:
        success = await test_document(url, name)
        results.append((name, success))

    # Summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)

    for name, success in results:
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{name:50} {status}")

    all_passed = all(success for _, success in results)

    print("\n" + "=" * 80)
    if all_passed:
        print("🎉 ALL TESTS PASSED!")
        print("Document extraction is working correctly for both types.")
    else:
        print("⚠️  SOME TESTS FAILED")
        print("Check the errors above for details.")
    print("=" * 80)

    return 0 if all_passed else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
