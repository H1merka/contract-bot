#!/usr/bin/env python3
"""
System diagnostics script.

Checks all components of the RAG system for proper configuration and operation.

Usage:
    python tests/scripts/diagnose_system.py
    python tests/scripts/diagnose_system.py --check database
    python tests/scripts/diagnose_system.py --fix
"""

import asyncio
import argparse
import sys
from pathlib import Path
import os

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.config import settings
from src.database.connection import get_session
from src.database.repository import OrganizationRepository, ContractRepository
from src.vector_store.client import get_qdrant_client
from src.vector_store.collections import (
    ORGANIZATIONS_COLLECTION,
    CONTRACT_CHUNKS_COLLECTION
)


def print_header(text: str):
    """Print formatted header."""
    print("\n" + "=" * 60)
    print(text)
    print("=" * 60)


def print_check(name: str, status: bool, details: str = ""):
    """Print check result."""
    symbol = "✅" if status else "❌"
    print(f"{symbol} {name}")
    if details:
        print(f"   {details}")


async def check_environment():
    """Check environment configuration."""
    print_header("CHECKING: Environment Configuration")

    checks = []

    # Required environment variables
    required_vars = [
        ("TELEGRAM_BOT_TOKEN", settings.TELEGRAM_BOT_TOKEN),
        ("GOOGLE_API_KEY", settings.GOOGLE_API_KEY),
        ("GOOGLE_SPREADSHEET_ID", settings.GOOGLE_SPREADSHEET_ID),
    ]

    for var_name, var_value in required_vars:
        has_value = bool(var_value and var_value != "")
        print_check(
            f"{var_name}",
            has_value,
            "Set" if has_value else "Missing or empty"
        )
        checks.append(has_value)

    # Service account file
    sa_file = Path(settings.GOOGLE_SERVICE_ACCOUNT_FILE)
    sa_exists = sa_file.exists()
    print_check(
        "Service Account File",
        sa_exists,
        f"{sa_file}" if sa_exists else f"Not found: {sa_file}"
    )
    checks.append(sa_exists)

    # Optional but recommended
    print_check(
        "Admin User IDs",
        len(settings.ADMIN_USER_IDS) > 0,
        f"{len(settings.ADMIN_USER_IDS)} configured" if settings.ADMIN_USER_IDS else "Not configured"
    )

    print_check(
        "Webhooks",
        True,
        f"{'Enabled' if settings.ENABLE_WEBHOOKS else 'Disabled'}"
    )

    print_check(
        "Incremental Indexing",
        True,
        f"{'Enabled' if settings.ENABLE_INCREMENTAL_INDEXING else 'Disabled'}"
    )

    return all(checks)


async def check_database():
    """Check database connectivity and contents."""
    print_header("CHECKING: SQLite Database")

    checks = []

    # Database file exists
    db_path = Path(settings.DATABASE_PATH)
    db_exists = db_path.exists()
    print_check(
        "Database File",
        db_exists,
        f"{db_path} ({db_path.stat().st_size // 1024}KB)" if db_exists else f"Not found: {db_path}"
    )
    checks.append(db_exists)

    if not db_exists:
        return False

    try:
        # Database connection
        async for session in get_session():
            # Count organizations
            orgs = await OrganizationRepository.get_all(session)
            org_count = len(orgs)
            print_check(
                "Organizations",
                org_count > 0,
                f"{org_count} organizations"
            )
            checks.append(org_count > 0)

            # Count contracts
            contracts = await ContractRepository.get_all(session)
            contract_count = len(contracts)
            print_check(
                "Contracts",
                contract_count > 0,
                f"{contract_count} contracts"
            )
            checks.append(contract_count > 0)

            # Check soft-deleted
            deleted = await ContractRepository.get_deleted_contracts(session)
            deleted_count = len(deleted)
            print_check(
                "Soft-Deleted Contracts",
                True,
                f"{deleted_count} marked for deletion"
            )

            break

    except Exception as e:
        print_check("Database Connection", False, f"Error: {e}")
        return False

    return all(checks)


async def check_vector_store():
    """Check Qdrant vector store."""
    print_header("CHECKING: Qdrant Vector Store")

    checks = []

    # Storage path
    storage_path = settings.get_qdrant_storage_path()
    storage_exists = storage_path.exists()
    print_check(
        "Storage Path",
        storage_exists,
        f"{storage_path}" if storage_exists else f"Not found: {storage_path}"
    )
    checks.append(storage_exists)

    try:
        # Qdrant client
        client = get_qdrant_client()
        print_check("Qdrant Client", True, "Initialized")

        # Collections
        collections = client.get_collections()
        collection_names = [c.name for c in collections.collections]

        # Organizations collection
        has_orgs = ORGANIZATIONS_COLLECTION in collection_names
        if has_orgs:
            org_count = client.count(ORGANIZATIONS_COLLECTION).count
            print_check(
                f"Collection: {ORGANIZATIONS_COLLECTION}",
                org_count > 0,
                f"{org_count} vectors"
            )
            checks.append(org_count > 0)
        else:
            print_check(f"Collection: {ORGANIZATIONS_COLLECTION}", False, "Not found")
            checks.append(False)

        # Contract chunks collection
        has_chunks = CONTRACT_CHUNKS_COLLECTION in collection_names
        if has_chunks:
            chunk_count = client.count(CONTRACT_CHUNKS_COLLECTION).count
            print_check(
                f"Collection: {CONTRACT_CHUNKS_COLLECTION}",
                chunk_count > 0,
                f"{chunk_count} vectors"
            )
            checks.append(chunk_count > 0)
        else:
            print_check(f"Collection: {CONTRACT_CHUNKS_COLLECTION}", False, "Not found")
            checks.append(False)

    except Exception as e:
        print_check("Qdrant Operations", False, f"Error: {e}")
        return False

    return all(checks)


async def check_google_apis():
    """Check Google APIs connectivity."""
    print_header("CHECKING: Google APIs")

    checks = []

    try:
        from src.google_api.sheets import GoogleSheetsClient
        from src.google_api.auth import get_google_credentials

        # Credentials
        try:
            creds = get_google_credentials()
            print_check("Service Account Credentials", True, "Valid")
            checks.append(True)
        except Exception as e:
            print_check("Service Account Credentials", False, f"Error: {e}")
            return False

        # Sheets API
        try:
            sheets_client = GoogleSheetsClient()
            rows = await sheets_client.fetch_all_rows()
            print_check(
                "Google Sheets API",
                len(rows) > 0,
                f"Fetched {len(rows)} rows"
            )
            checks.append(len(rows) > 0)
        except Exception as e:
            print_check("Google Sheets API", False, f"Error: {e}")
            checks.append(False)

    except Exception as e:
        print_check("Google APIs", False, f"Import error: {e}")
        return False

    return all(checks)


async def check_gemini_api():
    """Check Gemini API connectivity."""
    print_header("CHECKING: Gemini API")

    checks = []

    try:
        from src.rag.embeddings import get_gemini_embeddings
        from src.rag.llm import get_gemini_llm

        # Embeddings
        try:
            embeddings = get_gemini_embeddings()
            test_vector = await embeddings.embed_query("тест")
            print_check(
                "Gemini Embeddings API",
                len(test_vector) == 3072,
                f"Dimension: {len(test_vector)}"
            )
            checks.append(len(test_vector) == 3072)
        except Exception as e:
            print_check("Gemini Embeddings API", False, f"Error: {e}")
            checks.append(False)

        # LLM
        try:
            llm = get_gemini_llm()
            response = await llm.ainvoke("Привет! Ответь одним словом.")
            print_check(
                "Gemini LLM API",
                len(response) > 0,
                f"Response length: {len(response)} chars"
            )
            checks.append(len(response) > 0)
        except Exception as e:
            print_check("Gemini LLM API", False, f"Error: {e}")
            checks.append(False)

    except Exception as e:
        print_check("Gemini API", False, f"Import error: {e}")
        return False

    return all(checks)


async def check_webhooks():
    """Check webhook server."""
    print_header("CHECKING: Webhook Server")

    if not settings.ENABLE_WEBHOOKS:
        print_check("Webhooks", True, "Disabled in configuration")
        return True

    try:
        import requests

        url = f"http://localhost:{settings.WEBHOOK_PORT}/webhook/health"
        response = requests.get(url, timeout=2)

        if response.status_code == 200:
            print_check("Webhook Server", True, f"Running on port {settings.WEBHOOK_PORT}")
            return True
        else:
            print_check("Webhook Server", False, f"Unexpected status: {response.status_code}")
            return False

    except requests.exceptions.ConnectionError:
        print_check("Webhook Server", False, "Not running or not accessible")
        return False
    except Exception as e:
        print_check("Webhook Server", False, f"Error: {e}")
        return False


async def run_full_diagnostics():
    """Run all diagnostic checks."""
    print_header("SYSTEM DIAGNOSTICS")
    print(f"Project: Contract RAG Bot")
    print(f"Python: {sys.version.split()[0]}")
    print(f"Working directory: {os.getcwd()}")

    results = {}

    results['environment'] = await check_environment()
    results['database'] = await check_database()
    results['vector_store'] = await check_vector_store()
    results['google_apis'] = await check_google_apis()
    results['gemini_api'] = await check_gemini_api()
    results['webhooks'] = await check_webhooks()

    # Summary
    print_header("SUMMARY")

    total = len(results)
    passed = sum(1 for v in results.values() if v)

    for component, status in results.items():
        print_check(component.replace('_', ' ').title(), status)

    print(f"\nOverall: {passed}/{total} components OK")

    if passed == total:
        print("\n✅ All systems operational")
        return True
    else:
        print("\n⚠️  Some components need attention")
        return False


async def run_specific_check(check_name: str):
    """Run specific diagnostic check."""
    checks = {
        'environment': check_environment,
        'database': check_database,
        'vector_store': check_vector_store,
        'google_apis': check_google_apis,
        'gemini_api': check_gemini_api,
        'webhooks': check_webhooks
    }

    if check_name not in checks:
        print(f"❌ Unknown check: {check_name}")
        print(f"Available checks: {', '.join(checks.keys())}")
        return False

    return await checks[check_name]()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="System diagnostics",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument(
        "--check",
        type=str,
        choices=[
            'environment', 'database', 'vector_store',
            'google_apis', 'gemini_api', 'webhooks'
        ],
        metavar="COMPONENT",
        help="Check specific component only"
    )

    args = parser.parse_args()

    # Run diagnostics
    if args.check:
        success = asyncio.run(run_specific_check(args.check))
    else:
        success = asyncio.run(run_full_diagnostics())

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
