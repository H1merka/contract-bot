#!/usr/bin/env python3
"""
Reindex a specific sheet with unindexed contracts.

This script is useful for re-indexing contracts that failed during
the initial indexing process, without re-processing all sheets.

Usage:
    python scripts/reindex_single_sheet.py "Internal Registry 2024"
"""

import asyncio
import sys
import logging
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.utils.logging import setup_logging
from src.indexing.multi_sheet_indexer import MultiSheetIndexer
from src.database.connection import get_session


async def reindex_single_sheet(sheet_name: str):
    """
    Reindex a single sheet by name.

    Args:
        sheet_name: Name of the sheet to reindex
    """
    logger = logging.getLogger(__name__)
    logger.info(f"="*80)
    logger.info(f"Starting reindex for sheet: {sheet_name}")
    logger.info(f"="*80)

    try:
        # Create indexer with session
        async for session in get_session():
            indexer = MultiSheetIndexer(session)

            # Index the specified sheet
            result = await indexer.index_single_sheet(
                sheet_name=sheet_name,
                update_metadata=True
            )

            # Print results
            logger.info(f"\n{'='*80}")
            logger.info(f"Reindexing completed for '{sheet_name}'")
            logger.info(f"{'='*80}")
            logger.info(f"Status: {result.get('status')}")
            logger.info(f"Indexed contracts: {result.get('indexed_count', 0)}")

            if 'vectorize_stats' in result:
                vstats = result['vectorize_stats']
                logger.info(f"Vectorization stats:")
                logger.info(f"  - Contracts vectorized: {vstats.get('contracts_vectorized', 0)}")
                logger.info(f"  - Total chunks in Qdrant: {vstats.get('total_chunks', 0)}")
                logger.info(f"  - Texts extracted: {vstats.get('texts_extracted', 0)}")
                logger.info(f"  - Texts failed: {vstats.get('texts_failed', 0)}")
                logger.info(f"  - Organizations indexed: {vstats.get('organizations_indexed', 0)}")

                if vstats.get('failed_contracts'):
                    logger.warning(f"\nFailed contracts ({len(vstats['failed_contracts'])}):")
                    for fc in vstats['failed_contracts']:
                        logger.warning(f"  - {fc.get('contract_number')}: {fc.get('error')}")

            if result.get('status') != 'success':
                logger.error(f"Reindexing failed: {result.get('error', 'Unknown error')}")
                return 1

            logger.info(f"\n✅ Reindexing completed successfully!")
            return 0

    except Exception as e:
        logger.error(f"Fatal error during reindexing: {e}", exc_info=True)
        return 1


def main():
    """Main entry point."""
    # Setup logging with file output
    setup_logging(log_level="INFO")

    # Get sheet name from command line
    if len(sys.argv) < 2:
        print("Usage: python scripts/reindex_single_sheet.py <sheet_name>")
        print("\nExample:")
        print('  python scripts/reindex_single_sheet.py "Internal Registry 2024"')
        print("\nAvailable sheets (check config.py GOOGLE_SHEETS_CONFIG):")
        print("  - Internal Registry 2024")
        print("  - Internal Registry 2025")
        print("  - Contract Registry 2025")
        print("  - Contract Registry 2024")
        print("  - etc.")
        sys.exit(1)

    sheet_name = sys.argv[1]

    # Run reindexing
    exit_code = asyncio.run(reindex_single_sheet(sheet_name))
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
