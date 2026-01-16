#!/usr/bin/env python3
"""
Test that debounce time is correctly set to 20 seconds
"""
import asyncio
from src.webhooks.debouncer import get_debouncer
from src.config import settings

async def main():
    print("=== Testing Debounce Configuration ===\n")

    # Check config value
    print(f"1. Config value (WEBHOOK_DEBOUNCE_SECONDS): {settings.WEBHOOK_DEBOUNCE_SECONDS} seconds")

    # Get debouncer instance
    debouncer = get_debouncer()
    print(f"2. Debouncer instance debounce_seconds: {debouncer.debounce_seconds} seconds")

    # Verify
    if debouncer.debounce_seconds == 20:
        print(f"\n✅ SUCCESS! Debounce time correctly set to 20 seconds")
    else:
        print(f"\n❌ FAILED! Expected 20 seconds, got {debouncer.debounce_seconds} seconds")

    # Show what this means
    print(f"\n📊 What this means:")
    print(f"   - Multiple edits within 20 seconds will be batched together")
    print(f"   - Indexing starts 20 seconds after the LAST edit")
    print(f"   - Previous setting: 60 seconds (3x slower response)")
    print(f"   - New setting: 20 seconds (3x faster response)")

if __name__ == "__main__":
    asyncio.run(main())
