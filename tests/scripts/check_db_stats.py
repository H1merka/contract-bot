#!/usr/bin/env python3
"""
Database Statistics Checker

Quick utility to check database and Qdrant statistics.

Usage:
    python tests/scripts/check_db_stats.py
    python tests/scripts/check_db_stats.py --detailed
"""

import asyncio
import argparse
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.config import settings
from src.database.connection import get_session
from src.database.repository import OrganizationRepository, ContractRepository, IndexingLogRepository


def print_header(text: str):
    """Print formatted header."""
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70)


def print_stat(label: str, value, unit: str = ""):
    """Print formatted statistic."""
    value_str = f"{value:,}" if isinstance(value, int) else str(value)
    print(f"  {label:<45} {value_str:>15} {unit}")


async def get_database_stats(detailed: bool = False):
    """Get database statistics."""
    print_header("📊 DATABASE STATISTICS")

    async for session in get_session():
        # Organizations
        all_orgs = await OrganizationRepository.get_all_organizations(session)
        total_orgs = len(all_orgs)

        # Count orgs with/without contracts
        orgs_with_contracts = 0
        orgs_without_contracts = 0

        for org in all_orgs:
            contracts = await ContractRepository.get_contracts_by_organization(session, org.id)
            if contracts:
                orgs_with_contracts += 1
            else:
                orgs_without_contracts += 1

        # Organization aliases
        from sqlalchemy import select, func
        from src.database.models import OrganizationAlias
        alias_count_result = await session.execute(
            select(func.count()).select_from(OrganizationAlias)
        )
        total_aliases = alias_count_result.scalar()

        print("\n🏢 ORGANIZATIONS")
        print_stat("Total organizations", total_orgs)
        print_stat("With contracts", orgs_with_contracts)
        print_stat("Without contracts", orgs_without_contracts, f"({orgs_without_contracts/total_orgs*100:.1f}%)" if total_orgs > 0 else "")
        print_stat("Total aliases", total_aliases)
        print_stat("Avg aliases per org", f"{total_aliases/total_orgs:.1f}" if total_orgs > 0 else "0")

        # Contracts
        from src.database.models import Contract
        total_contracts_result = await session.execute(
            select(func.count()).select_from(Contract)
        )
        total_contracts = total_contracts_result.scalar()

        indexed_result = await session.execute(
            select(func.count()).select_from(Contract).where(Contract.chunks_indexed == True)
        )
        indexed_contracts = indexed_result.scalar()

        with_url_result = await session.execute(
            select(func.count()).select_from(Contract).where(
                Contract.google_doc_url.isnot(None),
                Contract.google_doc_url != ""
            )
        )
        contracts_with_url = with_url_result.scalar()

        text_extracted_result = await session.execute(
            select(func.count()).select_from(Contract).where(Contract.full_text_extracted == True)
        )
        text_extracted = text_extracted_result.scalar()

        deleted_result = await session.execute(
            select(func.count()).select_from(Contract).where(Contract.is_deleted == True)
        )
        soft_deleted = deleted_result.scalar()

        auto_generated_result = await session.execute(
            select(func.count()).select_from(Contract).where(
                Contract.contract_number.like("AUTO_ROW_%")
            )
        )
        auto_generated = auto_generated_result.scalar()

        print("\n📄 CONTRACTS")
        print_stat("Total contracts", total_contracts)
        print_stat("Indexed (chunks_indexed=true)", indexed_contracts, f"({indexed_contracts/total_contracts*100:.1f}%)" if total_contracts > 0 else "")
        print_stat("With document URL", contracts_with_url, f"({contracts_with_url/total_contracts*100:.1f}%)" if total_contracts > 0 else "")
        print_stat("Text extracted", text_extracted, f"({text_extracted/total_contracts*100:.1f}%)" if total_contracts > 0 else "")
        print_stat("Auto-generated contract numbers", auto_generated)
        print_stat("Soft-deleted", soft_deleted)

        # Indexing logs
        recent_logs = await IndexingLogRepository.get_recent_logs(session, limit=5)

        print("\n📋 RECENT INDEXING LOGS")
        if recent_logs:
            for log in recent_logs[:3]:
                status_emoji = "✅" if log.status == "completed" else "❌" if log.status == "failed" else "🔄"
                print(f"  {status_emoji} {log.started_at.strftime('%Y-%m-%d %H:%M:%S')} | "
                      f"{log.status:<10} | Rows: {log.processed_rows or 0}/{log.total_rows or 0}")
        else:
            print("  No indexing logs found")

        # Detailed information
        if detailed:
            print("\n🔍 DETAILED BREAKDOWN")

            # Organizations without contracts
            print("\n  Organizations without contracts (top 10):")
            for org in all_orgs:
                contracts = await ContractRepository.get_contracts_by_organization(session, org.id)
                if not contracts:
                    print(f"    - {org.canonical_name}")
                    if len([o for o in all_orgs if not await ContractRepository.get_contracts_by_organization(session, o.id)]) > 10:
                        break

            # Contracts without URLs
            contracts_no_url_result = await session.execute(
                select(Contract).where(
                    Contract.google_doc_url.is_(None) | (Contract.google_doc_url == "")
                ).limit(10)
            )
            contracts_no_url = list(contracts_no_url_result.scalars().all())

            if contracts_no_url:
                print("\n  Contracts without document URL (sample):")
                for contract in contracts_no_url[:5]:
                    org = await OrganizationRepository.get_organization_by_id(session, contract.organization_id)
                    print(f"    - {contract.contract_number} | {org.canonical_name if org else 'N/A'}")


async def get_qdrant_stats():
    """Get Qdrant vector database statistics."""
    print_header("🔍 QDRANT VECTOR DATABASE")

    try:
        from src.vector_store.client import get_qdrant_client
        from src.vector_store.collections import ORGANIZATIONS_COLLECTION, CONTRACT_CHUNKS_COLLECTION

        client = get_qdrant_client()

        # Organizations collection
        org_count = client.count(ORGANIZATIONS_COLLECTION).count
        print_stat("Organizations indexed", org_count)

        # Contract chunks collection
        chunk_count = client.count(CONTRACT_CHUNKS_COLLECTION).count
        print_stat("Contract chunks indexed", chunk_count)

        # Collection info
        org_info = client.get_collection(ORGANIZATIONS_COLLECTION)
        chunks_info = client.get_collection(CONTRACT_CHUNKS_COLLECTION)

        print(f"\n  Collection details:")
        print(f"    Organizations: {org_info.vectors_count} vectors, {org_info.points_count} points")
        print(f"    Chunks: {chunks_info.vectors_count} vectors, {chunks_info.points_count} points")

    except Exception as e:
        print(f"  ⚠️  Could not access Qdrant: {e}")
        print(f"  (This is normal if using system Python instead of venv)")


async def get_file_stats():
    """Get file system statistics."""
    print_header("💾 FILE SYSTEM")

    # Database file
    db_path = Path(settings.DATABASE_PATH)
    if db_path.exists():
        db_size = db_path.stat().st_size
        print_stat("SQLite database size", f"{db_size / (1024*1024):.2f}", "MB")
    else:
        print_stat("SQLite database", "NOT FOUND")

    # Qdrant storage
    qdrant_path = settings.get_qdrant_storage_path()
    if qdrant_path.exists():
        total_size = sum(f.stat().st_size for f in qdrant_path.rglob('*') if f.is_file())
        print_stat("Qdrant storage size", f"{total_size / (1024*1024):.2f}", "MB")
    else:
        print_stat("Qdrant storage", "NOT FOUND")


async def main(detailed: bool = False):
    """Main entry point."""
    print("\n" + "=" * 70)
    print("  📊 CONTRACT RAG DATABASE STATISTICS")
    print("=" * 70)
    print(f"\n  Database: {settings.DATABASE_PATH}")
    print(f"  Qdrant:   {settings.QDRANT_STORAGE_PATH}")

    await get_database_stats(detailed=detailed)
    await get_qdrant_stats()
    await get_file_stats()

    print("\n" + "=" * 70)
    print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Check database statistics",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument(
        "-d", "--detailed",
        action="store_true",
        help="Show detailed breakdown"
    )

    args = parser.parse_args()

    asyncio.run(main(detailed=args.detailed))
