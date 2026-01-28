#!/usr/bin/env python3
"""
Database Migration Script - Single-Sheet to Multi-Sheet

Migrates the database from single-sheet to multi-sheet support:
1. Creates automatic backup before migration
2. Adds new fields to contracts table
3. Creates sheet_metadata table
4. Updates existing contracts with default source sheet

⚠️  IMPORTANT: This script will modify the database!
⚠️  A backup will be created automatically before migration.

Usage:
    python scripts/migrate_to_multi_sheet.py

The migration can be rolled back using scripts/rollback_to_single_sheet.py
"""

import sys
import asyncio
from pathlib import Path
from datetime import datetime
import logging

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy import text
from src.database.connection import engine, init_database
from src.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def create_backup():
    """Create automatic backup before migration."""
    from scripts.backup_database import backup_database, backup_qdrant_storage

    logger.info("Creating automatic backup before migration...")

    db_backup = backup_database()
    qdrant_backup = backup_qdrant_storage()

    if not db_backup and not qdrant_backup:
        logger.error("❌ Failed to create backup! Aborting migration.")
        return False

    logger.info("✅ Backup created successfully")
    return True


async def check_migration_needed():
    """Check if migration is needed or already applied."""
    logger.info("Checking if migration is needed...")

    try:
        async with engine.begin() as conn:
            # Check if source_sheet_name column exists
            result = await conn.execute(text(
                "SELECT COUNT(*) FROM pragma_table_info('contracts') "
                "WHERE name='source_sheet_name'"
            ))
            count = result.scalar()

            if count > 0:
                logger.warning("⚠️  Migration already applied (source_sheet_name column exists)")
                return False

        logger.info("✅ Migration needed")
        return True

    except Exception as e:
        logger.error(f"Error checking migration status: {e}")
        return False


async def add_contract_fields():
    """Add new fields to contracts table."""
    logger.info("\n" + "="*80)
    logger.info("STEP 1: Adding new fields to contracts table")
    logger.info("="*80)

    try:
        async with engine.begin() as conn:
            # Add source_sheet_name (required, default to main sheet)
            logger.info("Adding source_sheet_name column...")
            await conn.execute(text(
                f"""
                ALTER TABLE contracts
                ADD COLUMN source_sheet_name TEXT NOT NULL
                DEFAULT '{settings.GOOGLE_SHEET_NAME}'
                """
            ))

            # Add source_sheet_type (optional)
            logger.info("Adding source_sheet_type column...")
            await conn.execute(text(
                """
                ALTER TABLE contracts
                ADD COLUMN source_sheet_type TEXT
                """
            ))

            # Add schema_version (optional)
            logger.info("Adding schema_version column...")
            await conn.execute(text(
                """
                ALTER TABLE contracts
                ADD COLUMN schema_version TEXT
                """
            ))

            # Add raw_data_json for custom sheets (optional)
            logger.info("Adding raw_data_json column...")
            await conn.execute(text(
                """
                ALTER TABLE contracts
                ADD COLUMN raw_data_json TEXT
                """
            ))

        logger.info("✅ Successfully added all new fields to contracts table")
        return True

    except Exception as e:
        logger.error(f"❌ Failed to add contract fields: {e}")
        return False


async def create_sheet_metadata_table():
    """Create sheet_metadata table."""
    logger.info("\n" + "="*80)
    logger.info("STEP 2: Creating sheet_metadata table")
    logger.info("="*80)

    try:
        async with engine.begin() as conn:
            await conn.execute(text(
                """
                CREATE TABLE IF NOT EXISTS sheet_metadata (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sheet_name TEXT NOT NULL UNIQUE,
                    sheet_type TEXT NOT NULL,
                    schema_version TEXT,
                    column_count INTEGER,
                    detected_headers TEXT,
                    field_mapping TEXT,
                    is_enabled BOOLEAN NOT NULL DEFAULT 1,
                    indexed_count INTEGER DEFAULT 0,
                    last_indexed_at DATETIME,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME
                )
                """
            ))

            # Create index on sheet_name
            await conn.execute(text(
                """
                CREATE INDEX IF NOT EXISTS idx_sheet_metadata_name
                ON sheet_metadata(sheet_name)
                """
            ))

            # Create index on is_enabled
            await conn.execute(text(
                """
                CREATE INDEX IF NOT EXISTS idx_sheet_metadata_enabled
                ON sheet_metadata(is_enabled)
                """
            ))

        logger.info("✅ Successfully created sheet_metadata table")
        return True

    except Exception as e:
        logger.error(f"❌ Failed to create sheet_metadata table: {e}")
        return False


async def update_existing_contracts():
    """Update existing contracts with default source information."""
    logger.info("\n" + "="*80)
    logger.info("STEP 3: Updating existing contracts")
    logger.info("="*80)

    try:
        async with engine.begin() as conn:
            # Count existing contracts
            result = await conn.execute(text("SELECT COUNT(*) FROM contracts"))
            total_contracts = result.scalar()

            logger.info(f"Found {total_contracts} existing contracts to update...")

            # Update source_sheet_type for existing contracts
            await conn.execute(text(
                """
                UPDATE contracts
                SET source_sheet_type = 'standard_contract'
                WHERE source_sheet_type IS NULL
                """
            ))

            # Update schema_version for existing contracts
            await conn.execute(text(
                """
                UPDATE contracts
                SET schema_version = '1.0'
                WHERE schema_version IS NULL
                """
            ))

        logger.info(f"✅ Updated {total_contracts} existing contracts")
        return True

    except Exception as e:
        logger.error(f"❌ Failed to update existing contracts: {e}")
        return False


async def create_default_sheet_metadata():
    """Create metadata entry for the default sheet."""
    logger.info("\n" + "="*80)
    logger.info("STEP 4: Creating metadata for default sheet")
    logger.info("="*80)

    try:
        async with engine.begin() as conn:
            # Insert metadata for default sheet
            await conn.execute(text(
                f"""
                INSERT INTO sheet_metadata (
                    sheet_name,
                    sheet_type,
                    schema_version,
                    column_count,
                    is_enabled,
                    created_at
                )
                VALUES (
                    '{settings.GOOGLE_SHEET_NAME}',
                    'standard_contract',
                    '1.0',
                    19,
                    1,
                    datetime('now')
                )
                ON CONFLICT(sheet_name) DO NOTHING
                """
            ))

        logger.info(f"✅ Created metadata for sheet '{settings.GOOGLE_SHEET_NAME}'")
        return True

    except Exception as e:
        logger.error(f"❌ Failed to create sheet metadata: {e}")
        return False


async def verify_migration():
    """Verify that migration completed successfully."""
    logger.info("\n" + "="*80)
    logger.info("STEP 5: Verifying migration")
    logger.info("="*80)

    try:
        async with engine.begin() as conn:
            # Check contracts table structure
            result = await conn.execute(text(
                "SELECT COUNT(*) FROM pragma_table_info('contracts') "
                "WHERE name IN ('source_sheet_name', 'source_sheet_type', "
                "'schema_version', 'raw_data_json')"
            ))
            new_fields_count = result.scalar()

            if new_fields_count != 4:
                logger.error(f"❌ Expected 4 new fields, found {new_fields_count}")
                return False

            # Check sheet_metadata table exists
            result = await conn.execute(text(
                "SELECT COUNT(*) FROM sqlite_master "
                "WHERE type='table' AND name='sheet_metadata'"
            ))
            table_exists = result.scalar()

            if not table_exists:
                logger.error("❌ sheet_metadata table not found")
                return False

            # Check sheet_metadata has data
            result = await conn.execute(text(
                "SELECT COUNT(*) FROM sheet_metadata"
            ))
            metadata_count = result.scalar()

            logger.info(f"✅ Migration verification passed:")
            logger.info(f"   - 4 new fields added to contracts table")
            logger.info(f"   - sheet_metadata table created")
            logger.info(f"   - {metadata_count} sheet metadata entries")

        return True

    except Exception as e:
        logger.error(f"❌ Migration verification failed: {e}")
        return False


async def main():
    """Main migration function."""
    logger.info("="*80)
    logger.info("DATABASE MIGRATION: Single-Sheet → Multi-Sheet")
    logger.info("="*80)
    logger.info("")

    # Check if migration needed
    if not await check_migration_needed():
        logger.warning("\n⚠️  Migration appears to be already applied.")
        response = input("Continue anyway? (yes/no): ")
        if response.lower() != 'yes':
            logger.info("Migration cancelled.")
            sys.exit(0)

    # Create backup
    logger.info("\n" + "="*80)
    logger.info("STEP 0: Creating backup")
    logger.info("="*80)

    if not await create_backup():
        logger.error("\n❌ MIGRATION ABORTED - Backup failed")
        sys.exit(1)

    # Initialize database connection
    await init_database()

    # Run migration steps
    steps = [
        ("Add contract fields", add_contract_fields),
        ("Create sheet_metadata table", create_sheet_metadata_table),
        ("Update existing contracts", update_existing_contracts),
        ("Create default sheet metadata", create_default_sheet_metadata),
        ("Verify migration", verify_migration),
    ]

    for step_name, step_func in steps:
        success = await step_func()
        if not success:
            logger.error(f"\n❌ MIGRATION FAILED at step: {step_name}")
            logger.error("\nYou can rollback using: python scripts/rollback_to_single_sheet.py")
            sys.exit(1)

    # Success
    logger.info("\n" + "="*80)
    logger.info("✅ MIGRATION COMPLETED SUCCESSFULLY")
    logger.info("="*80)
    logger.info("\nNext steps:")
    logger.info("1. Restart the bot service")
    logger.info("2. Verify with /debug command")
    logger.info("3. Enable additional sheets with /enable_sheet command")
    logger.info("\nYour data has been preserved and can be rolled back if needed.")


if __name__ == "__main__":
    asyncio.run(main())
