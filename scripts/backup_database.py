#!/usr/bin/env python3
"""
Database Backup Script

Creates a full backup of SQLite database and Qdrant vector storage
before performing any destructive operations.

Usage:
    python scripts/backup_database.py

The script will create timestamped backups in the data/ directory.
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


def backup_database() -> Path:
    """
    Create a backup of the SQLite database.

    Returns:
        Path to the backup file
    """
    db_path = Path(settings.DATABASE_PATH)

    if not db_path.exists():
        logger.warning(f"Database not found at {db_path}")
        return None

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = db_path.parent / f"{db_path.stem}_backup_{timestamp}.db"

    logger.info(f"Creating database backup: {backup_path}")
    shutil.copy2(db_path, backup_path)

    backup_size = backup_path.stat().st_size / 1024  # KB
    logger.info(f"✅ Database backup created: {backup_path} ({backup_size:.1f} KB)")

    return backup_path


def backup_qdrant_storage() -> Path:
    """
    Create a backup of Qdrant vector storage.

    Returns:
        Path to the backup directory
    """
    qdrant_path = Path(settings.QDRANT_STORAGE_PATH)

    if not qdrant_path.exists():
        logger.warning(f"Qdrant storage not found at {qdrant_path}")
        return None

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = qdrant_path.parent / f"{qdrant_path.name}_backup_{timestamp}"

    logger.info(f"Creating Qdrant backup: {backup_path}")
    shutil.copytree(qdrant_path, backup_path)

    # Calculate total size
    total_size = sum(f.stat().st_size for f in backup_path.rglob('*') if f.is_file())
    total_size_mb = total_size / (1024 * 1024)  # MB

    logger.info(f"✅ Qdrant backup created: {backup_path} ({total_size_mb:.1f} MB)")

    return backup_path


def list_backups():
    """List all existing backups."""
    data_dir = Path("data")

    db_backups = list(data_dir.glob("contracts_backup_*.db"))
    qdrant_backups = list(data_dir.glob("qdrant_storage_backup_*"))

    if db_backups:
        logger.info("\n📦 Database backups:")
        for backup in sorted(db_backups, reverse=True):
            size = backup.stat().st_size / 1024
            timestamp = backup.stem.split('_backup_')[1]
            logger.info(f"  - {backup.name} ({size:.1f} KB) - {timestamp}")

    if qdrant_backups:
        logger.info("\n📦 Qdrant backups:")
        for backup in sorted(qdrant_backups, reverse=True):
            total_size = sum(f.stat().st_size for f in backup.rglob('*') if f.is_file())
            size_mb = total_size / (1024 * 1024)
            timestamp = backup.name.split('_backup_')[1]
            logger.info(f"  - {backup.name} ({size_mb:.1f} MB) - {timestamp}")


def main():
    """Main backup function."""
    logger.info("=" * 80)
    logger.info("🔄 STARTING DATABASE BACKUP")
    logger.info("=" * 80)

    # Create backups
    db_backup = backup_database()
    qdrant_backup = backup_qdrant_storage()

    if db_backup or qdrant_backup:
        logger.info("\n" + "=" * 80)
        logger.info("✅ BACKUP COMPLETED SUCCESSFULLY")
        logger.info("=" * 80)

        if db_backup:
            logger.info(f"Database backup: {db_backup}")
        if qdrant_backup:
            logger.info(f"Qdrant backup: {qdrant_backup}")
    else:
        logger.error("\n❌ No backups created - check if data exists")
        sys.exit(1)

    # List all backups
    logger.info("\n" + "=" * 80)
    list_backups()
    logger.info("=" * 80)


if __name__ == "__main__":
    main()
