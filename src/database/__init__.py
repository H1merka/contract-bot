"""
Database Layer

SQLite database with SQLAlchemy ORM for storing:
- Organizations and their aliases
- Contract metadata
- Indexing logs
"""

from src.database.models import Base, Organization, OrganizationAlias, Contract, IndexingLog
from src.database.connection import init_database, close_database, get_session
from src.database.repository import (
    OrganizationRepository,
    ContractRepository,
    IndexingLogRepository
)

__all__ = [
    "Base",
    "Organization",
    "OrganizationAlias",
    "Contract",
    "IndexingLog",
    "init_database",
    "close_database",
    "get_session",
    "OrganizationRepository",
    "ContractRepository",
    "IndexingLogRepository",
]
