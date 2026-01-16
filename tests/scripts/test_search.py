#!/usr/bin/env python3
"""
Manual test script for search functionality.

Usage:
    python tests/scripts/test_search.py --org "Страйкпланет"
    python tests/scripts/test_search.py --contract "условия оплаты" --org-id 1
    python tests/scripts/test_search.py --help
"""

import asyncio
import argparse
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.vector_store.search import search_organizations, search_contract_chunks
from src.utils.logging import setup_logging


async def test_organization_search(query: str, limit: int = 10, verbose: bool = False):
    """
    Test organization search.

    Args:
        query: Search query
        limit: Maximum results
        verbose: Enable verbose output
    """
    print("=" * 60)
    print("TESTING: Organization Search")
    print("=" * 60)

    print(f"\n🔍 Searching for: '{query}'")
    print(f"   Limit: {limit}\n")

    try:
        results = await search_organizations(query, limit=limit)

        if not results:
            print("❌ No organizations found")
            return []

        print(f"✅ Found {len(results)} organizations:\n")

        for i, result in enumerate(results, 1):
            print(f"{i}. {result.get('canonical_name', 'N/A')}")
            print(f"   ID: {result.get('org_id')}")
            print(f"   Score: {result.get('score', 0):.4f}")

            if verbose:
                print(f"   Alias: {result.get('alias', 'N/A')}")
                print(f"   Source: {result.get('alias_source', 'N/A')}")

            print()

        return results

    except Exception as e:
        print(f"❌ Organization search failed: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        return []


async def test_contract_search(
    query: str,
    org_id: int,
    limit: int = 5,
    verbose: bool = False
):
    """
    Test contract chunk search.

    Args:
        query: Search query
        org_id: Organization ID to filter by
        limit: Maximum results
        verbose: Enable verbose output
    """
    print("=" * 60)
    print("TESTING: Contract Chunk Search")
    print("=" * 60)

    print(f"\n🔍 Searching for: '{query}'")
    print(f"   Organization ID: {org_id}")
    print(f"   Limit: {limit}\n")

    try:
        results = await search_contract_chunks(
            query=query,
            organization_id=org_id,
            limit=limit
        )

        if not results:
            print("❌ No contract chunks found")
            return []

        print(f"✅ Found {len(results)} relevant chunks:\n")

        for i, result in enumerate(results, 1):
            print(f"{i}. Contract: {result.get('contract_number', 'N/A')}")
            print(f"   Score: {result.get('score', 0):.4f}")
            print(f"   Section: {result.get('section_hint', 'N/A')}")

            # Show text preview
            text = result.get('text', '')
            preview = text[:200] + "..." if len(text) > 200 else text
            print(f"   Text: {preview}")

            if verbose:
                print(f"   Organization: {result.get('organization_name', 'N/A')}")
                print(f"   Chunk index: {result.get('chunk_index', 0)}")
                print(f"   Full text:\n{text}")

            print()

        return results

    except Exception as e:
        print(f"❌ Contract search failed: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        return []


async def test_search_workflow(org_query: str, contract_query: str, verbose: bool = False):
    """
    Test complete search workflow: find org → search contracts.

    Args:
        org_query: Organization search query
        contract_query: Contract search query
        verbose: Enable verbose output
    """
    print("=" * 60)
    print("TESTING: Complete Search Workflow")
    print("=" * 60)

    # Step 1: Find organization
    print(f"\n📍 Step 1: Finding organization '{org_query}'...")
    orgs = await search_organizations(org_query, limit=5)

    if not orgs:
        print("❌ No organizations found. Cannot proceed.")
        return

    top_org = orgs[0]
    org_id = top_org['org_id']
    org_name = top_org['canonical_name']

    print(f"✅ Selected: {org_name} (ID: {org_id}, Score: {top_org['score']:.4f})")

    # Step 2: Search contracts
    print(f"\n📍 Step 2: Searching contracts for '{contract_query}'...")
    chunks = await search_contract_chunks(
        query=contract_query,
        organization_id=org_id,
        limit=5
    )

    if not chunks:
        print("❌ No relevant contract chunks found.")
        return

    print(f"✅ Found {len(chunks)} relevant chunks")

    # Step 3: Show results
    print(f"\n📍 Step 3: Top result:")
    top_chunk = chunks[0]
    print(f"\n  Contract: {top_chunk.get('contract_number')}")
    print(f"  Section: {top_chunk.get('section_hint', 'N/A')}")
    print(f"  Score: {top_chunk.get('score', 0):.4f}")
    print(f"\n  Content:")
    print(f"  {top_chunk.get('text', '')[:300]}...")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Test search functionality",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Search organizations
  python tests/scripts/test_search.py --org "Страйкпланет"

  # Search contracts
  python tests/scripts/test_search.py --contract "условия оплаты" --org-id 1

  # Complete workflow
  python tests/scripts/test_search.py --workflow "Страйкпланет" "условия оплаты"

  # With more results
  python tests/scripts/test_search.py --org "Страйкпланет" --top 20
        """
    )

    parser.add_argument(
        "--org",
        type=str,
        metavar="QUERY",
        help="Search organizations by query"
    )

    parser.add_argument(
        "--contract",
        type=str,
        metavar="QUERY",
        help="Search contract chunks by query"
    )

    parser.add_argument(
        "--org-id",
        type=int,
        metavar="ID",
        help="Organization ID for contract search"
    )

    parser.add_argument(
        "--workflow",
        nargs=2,
        metavar=("ORG_QUERY", "CONTRACT_QUERY"),
        help="Test complete search workflow"
    )

    parser.add_argument(
        "--top",
        type=int,
        default=10,
        metavar="N",
        help="Number of results to return (default: 10)"
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose output"
    )

    args = parser.parse_args()

    # Setup logging
    log_level = "DEBUG" if args.verbose else "INFO"
    setup_logging(log_level=log_level)

    # Run tests
    if args.workflow:
        org_query, contract_query = args.workflow
        asyncio.run(test_search_workflow(org_query, contract_query, args.verbose))

    elif args.org:
        asyncio.run(test_organization_search(args.org, args.top, args.verbose))

    elif args.contract:
        if not args.org_id:
            print("❌ Error: --org-id required for contract search")
            sys.exit(1)
        asyncio.run(test_contract_search(args.contract, args.org_id, args.top, args.verbose))

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
