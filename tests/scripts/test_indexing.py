#!/usr/bin/env python3
"""
Manual test script for indexing functionality.

Usage:
    python tests/scripts/test_indexing.py --full
    python tests/scripts/test_indexing.py --rows A5:K10
    python tests/scripts/test_indexing.py --help
"""

import asyncio
import argparse
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.indexing.pipeline import run_full_indexing
from src.indexing.incremental import index_contracts_by_rows
from src.utils.logging import setup_logging


async def test_full_indexing(verbose: bool = False):
    """
    Test full indexing pipeline.

    Args:
        verbose: Enable verbose output
    """
    print("=" * 60)
    print("TESTING: Full Indexing")
    print("=" * 60)

    print("\n📊 Starting full reindex...")
    print("This may take several minutes depending on data size.\n")

    try:
        result = await run_full_indexing()

        print("\n✅ Full indexing completed!")
        print(f"\nResults:")
        print(f"  Status: {result.get('status')}")
        print(f"  Total rows: {result.get('total_rows', 0)}")
        print(f"  Indexed contracts: {result.get('indexed_count', 0)}")
        print(f"  Updated contracts: {result.get('updated_count', 0)}")
        print(f"  Errors: {result.get('error_count', 0)}")

        if verbose and result.get('errors'):
            print(f"\n⚠️  Errors encountered:")
            for error in result.get('errors', []):
                print(f"    - {error}")

        return result

    except Exception as e:
        print(f"\n❌ Full indexing failed: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        return None


async def test_incremental_indexing(range_notation: str, verbose: bool = False):
    """
    Test incremental indexing for specific rows.

    Args:
        range_notation: A1 notation for rows (e.g., "A5:K10")
        verbose: Enable verbose output
    """
    print("=" * 60)
    print("TESTING: Incremental Indexing")
    print("=" * 60)

    print(f"\n📊 Indexing rows: {range_notation}\n")

    try:
        result = await index_contracts_by_rows(range_notation)

        print("\n✅ Incremental indexing completed!")
        print(f"\nResults:")
        print(f"  Status: {result.get('status')}")
        print(f"  Inserted: {result.get('inserted_count', 0)}")
        print(f"  Updated: {result.get('updated_count', 0)}")
        print(f"  Deleted: {result.get('deleted_count', 0)}")
        print(f"  Errors: {result.get('errors', 0)}")

        if verbose:
            print(f"\n  Range: {result.get('range_notation')}")
            print(f"  Rows processed: {result.get('row_numbers', [])}")

        return result

    except Exception as e:
        print(f"\n❌ Incremental indexing failed: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        return None


async def test_indexing_performance(verbose: bool = False):
    """
    Test indexing performance with timing.

    Args:
        verbose: Enable verbose output
    """
    import time

    print("=" * 60)
    print("TESTING: Indexing Performance")
    print("=" * 60)

    # Test incremental indexing (single row)
    print("\n📊 Testing incremental indexing (1 row)...")
    start = time.time()
    result = await index_contracts_by_rows("A5:K5")
    incremental_time = time.time() - start

    print(f"  Time: {incremental_time:.2f}s")

    # Test full indexing
    print("\n📊 Testing full indexing...")
    start = time.time()
    result = await run_full_indexing()
    full_time = time.time() - start

    print(f"  Time: {full_time:.2f}s")

    # Summary
    print("\n" + "=" * 60)
    print("PERFORMANCE SUMMARY")
    print("=" * 60)
    print(f"  Incremental (1 row): {incremental_time:.2f}s")
    print(f"  Full reindex: {full_time:.2f}s")
    print(f"  Speed ratio: {full_time / incremental_time:.1f}x")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Test indexing functionality",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python tests/scripts/test_indexing.py --full
  python tests/scripts/test_indexing.py --rows A5:K10
  python tests/scripts/test_indexing.py --performance
  python tests/scripts/test_indexing.py --full --verbose
        """
    )

    parser.add_argument(
        "--full",
        action="store_true",
        help="Test full indexing"
    )

    parser.add_argument(
        "--rows",
        type=str,
        metavar="RANGE",
        help="Test incremental indexing for specific rows (e.g., A5:K10)"
    )

    parser.add_argument(
        "--performance",
        action="store_true",
        help="Run performance tests"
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
    if args.performance:
        asyncio.run(test_indexing_performance(args.verbose))
    elif args.rows:
        asyncio.run(test_incremental_indexing(args.rows, args.verbose))
    elif args.full:
        asyncio.run(test_full_indexing(args.verbose))
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
