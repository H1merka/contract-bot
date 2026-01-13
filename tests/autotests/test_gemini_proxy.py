#!/usr/bin/env python3
"""
Test script for Gemini API proxy configuration.

This script verifies that:
1. Gemini embeddings work through the proxy
2. Gemini LLM works through the proxy
3. Configuration is correctly loaded from .env

Run with: python test_gemini_proxy.py
"""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.config import settings
from src.rag.embeddings import GeminiEmbeddings
from src.rag.llm import GeminiLLM
from src.utils.logging import setup_logging


async def test_embeddings():
    """Test Gemini embeddings through proxy."""
    print("\n" + "=" * 80)
    print("TESTING GEMINI EMBEDDINGS")
    print("=" * 80)

    try:
        embeddings = GeminiEmbeddings()
        test_text = "Проверка работы embeddings через прокси"

        print(f"\nTest text: {test_text}")
        print("Generating embedding...")

        # Test query embedding
        embedding = await embeddings.aembed_query(test_text)

        print(f"✅ SUCCESS!")
        print(f"   Embedding dimension: {len(embedding)}")
        print(f"   First 5 values: {embedding[:5]}")

        return True

    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_llm():
    """Test Gemini LLM through proxy."""
    print("\n" + "=" * 80)
    print("TESTING GEMINI LLM")
    print("=" * 80)

    try:
        llm = GeminiLLM()
        test_prompt = "Ответь одним словом: какой сегодня день недели?"

        print(f"\nTest prompt: {test_prompt}")
        print("Generating response...")

        from langchain_core.messages import HumanMessage
        messages = [HumanMessage(content=test_prompt)]

        response = await llm._agenerate(messages)
        answer = response.generations[0].message.content

        print(f"✅ SUCCESS!")
        print(f"   Response: {answer}")

        return True

    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def print_configuration():
    """Print current proxy configuration."""
    print("=" * 80)
    print("GEMINI API PROXY CONFIGURATION")
    print("=" * 80)

    print(f"\nProxy URL: {settings.GEMINI_PROXY_URL or '(not set - direct connection)'}")
    print(f"Embedding Model: {settings.GEMINI_EMBEDDING_MODEL}")
    print(f"LLM Model: {settings.GEMINI_LLM_MODEL}")
    print(f"Temperature: {settings.GEMINI_TEMPERATURE}")

    if settings.GEMINI_PROXY_URL:
        print("\n⚠️  PROXY MODE ENABLED")
        print(f"   All requests will be routed through: {settings.GEMINI_PROXY_URL}")
        print("   Expected flow:")
        print("   Python app → nginx proxy → Gemini API")
        print(f"   ({settings.GEMINI_PROXY_URL} → generativelanguage.googleapis.com)")
    else:
        print("\n⚠️  DIRECT CONNECTION MODE")
        print("   Requests will go directly to Gemini API")
        print("   This may not work in regions with Gemini restrictions!")


async def main():
    """Run all tests."""
    # Setup logging
    setup_logging()

    # Print configuration
    print_configuration()

    # Run tests
    results = []

    # Test 1: Embeddings
    results.append(("Embeddings", await test_embeddings()))

    # Test 2: LLM
    results.append(("LLM", await test_llm()))

    # Summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)

    for test_name, success in results:
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{test_name:20} {status}")

    all_passed = all(success for _, success in results)

    print("\n" + "=" * 80)
    if all_passed:
        print("🎉 ALL TESTS PASSED!")
        print("Your Gemini API proxy configuration is working correctly.")
    else:
        print("⚠️  SOME TESTS FAILED")
        print("Please check:")
        print("  1. nginx proxy is running on your-proxy-server:8888")
        print("  2. Firewall allows connection from this server")
        print("  3. GEMINI_PROXY_URL in .env is correct")
        print("  4. GOOGLE_API_KEY is valid")
    print("=" * 80)

    return 0 if all_passed else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
