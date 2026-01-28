#!/usr/bin/env python3
"""
Rollback Script - Restore to Single-Sheet Version

Restores the database and configuration to the pre-migration state
(single-sheet version).

⚠️  WARNING: This will restore from the most recent backup!

Usage:
    python scripts/rollback_to_single_sheet.py [backup_timestamp]

    If backup_timestamp is not provided, the most recent backup will be used.

Example:
    python scripts/rollback_to_single_sheet.py 20260128_143000
"""

import shutil
import sys
from pathlib import Path
from datetime import datetime
import logging

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def find_latest_backup(backup_pattern: str) -> Path:
    """
    Find the most recent backup matching the pattern.

    Args:
        backup_pattern: Glob pattern for backups

    Returns:
        Path to the latest backup or None
    """
    data_dir = Path("data")
    backups = list(data_dir.glob(backup_pattern))

    if not backups:
        return None

    # Sort by timestamp in filename
    return sorted(backups, reverse=True)[0]


def restore_database(backup_timestamp: str = None) -> bool:
    """
    Restore SQLite database from backup.

    Args:
        backup_timestamp: Specific backup timestamp (optional)

    Returns:
        True if successful
    """
    data_dir = Path("data")
    current_db = Path(settings.DATABASE_PATH)

    # Find backup
    if backup_timestamp:
        backup_path = data_dir / f"contracts_backup_{backup_timestamp}.db"
        if not backup_path.exists():
            logger.error(f"Backup not found: {backup_path}")
            return False
    else:
        backup_path = find_latest_backup("contracts_backup_*.db")
        if not backup_path:
            logger.error("No database backups found!")
            return False

    logger.info(f"Restoring database from: {backup_path}")

    # Backup current state before rollback (just in case)
    if current_db.exists():
        rollback_backup = data_dir / f"contracts_pre_rollback_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        shutil.copy2(current_db, rollback_backup)
        logger.info(f"Current database backed up to: {rollback_backup}")

    # Restore
    shutil.copy2(backup_path, current_db)
    logger.info(f"✅ Database restored successfully")

    return True


def restore_qdrant(backup_timestamp: str = None) -> bool:
    """
    Restore Qdrant vector storage from backup.

    Args:
        backup_timestamp: Specific backup timestamp (optional)

    Returns:
        True if successful
    """
    data_dir = Path("data")
    current_qdrant = Path(settings.QDRANT_STORAGE_PATH)

    # Find backup
    if backup_timestamp:
        backup_path = data_dir / f"qdrant_storage_backup_{backup_timestamp}"
        if not backup_path.exists():
            logger.error(f"Backup not found: {backup_path}")
            return False
    else:
        backup_path = find_latest_backup("qdrant_storage_backup_*")
        if not backup_path:
            logger.error("No Qdrant backups found!")
            return False

    logger.info(f"Restoring Qdrant from: {backup_path}")

    # Backup current state before rollback
    if current_qdrant.exists():
        rollback_backup = data_dir / f"qdrant_storage_pre_rollback_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        shutil.copytree(current_qdrant, rollback_backup)
        logger.info(f"Current Qdrant backed up to: {rollback_backup}")

        # Remove current
        shutil.rmtree(current_qdrant)

    # Restore
    shutil.copytree(backup_path, current_qdrant)
    logger.info(f"✅ Qdrant restored successfully")

    return True


def list_available_backups():
    """List all available backups for rollback."""
    data_dir = Path("data")

    db_backups = sorted(data_dir.glob("contracts_backup_*.db"), reverse=True)
    qdrant_backups = sorted(data_dir.glob("qdrant_storage_backup_*"), reverse=True)

    logger.info("\n" + "=" * 80)
    logger.info("📦 AVAILABLE BACKUPS")
    logger.info("=" * 80)

    if db_backups:
        logger.info("\nDatabase backups:")
        for i, backup in enumerate(db_backups[:5], 1):  # Show last 5
            size = backup.stat().st_size / 1024
            timestamp = backup.stem.split('_backup_')[1]
            logger.info(f"  {i}. {timestamp} ({size:.1f} KB)")

    if qdrant_backups:
        logger.info("\nQdrant backups:")
        for i, backup in enumerate(qdrant_backups[:5], 1):  # Show last 5
            total_size = sum(f.stat().st_size for f in backup.rglob('*') if f.is_file())
            size_mb = total_size / (1024 * 1024)
            timestamp = backup.name.split('_backup_')[1]
            logger.info(f"  {i}. {timestamp} ({size_mb:.1f} MB)")

    logger.info("=" * 80)


def main():
    """Main rollback function."""
    logger.info("=" * 80)
    logger.info("⚠️  ROLLBACK TO SINGLE-SHEET VERSION")
    logger.info("=" * 80)

    # Get backup timestamp from args if provided
    backup_timestamp = sys.argv[1] if len(sys.argv) > 1 else None

    if not backup_timestamp:
        logger.info("\nNo specific backup timestamp provided.")
        logger.info("Will use the MOST RECENT backup.")
        list_available_backups()

    # Confirmation
    logger.warning("\n⚠️  WARNING: This will restore from backup and may lose recent changes!")
    response = input("\nContinue with rollback? (yes/no): ")

    if response.lower() != 'yes':
        logger.info("Rollback cancelled.")
        sys.exit(0)

    logger.info("\n" + "=" * 80)
    logger.info("Starting rollback...")
    logger.info("=" * 80)

    # Restore database
    db_success = restore_database(backup_timestamp)

    # Restore Qdrant
    qdrant_success = restore_qdrant(backup_timestamp)

    if db_success and qdrant_success:
        logger.info("\n" + "=" * 80)
        logger.info("✅ ROLLBACK COMPLETED SUCCESSFULLY")
        logger.info("=" * 80)
        logger.info("\nNext steps:")
        logger.info("1. Restart the bot service")
        logger.info("2. Verify data integrity with /debug command")
        logger.info("3. Check bot functionality")
    else:
        logger.error("\n❌ ROLLBACK FAILED - Check logs above")
        sys.exit(1)


if __name__ == "__main__":
    main()
