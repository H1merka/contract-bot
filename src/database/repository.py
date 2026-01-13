"""
Database Repository Layer

Provides high-level CRUD operations for database entities.
"""

import logging
from datetime import datetime
from typing import List, Optional

from sqlalchemy import select, update, delete, or_, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.database.models import Organization, OrganizationAlias, Contract, IndexingLog

logger = logging.getLogger(__name__)


class OrganizationRepository:
    """Repository for Organization and OrganizationAlias operations."""

    @staticmethod
    async def create_organization(
        session: AsyncSession,
        canonical_name: str,
        responsible_person: Optional[str] = None
    ) -> Organization:
        """
        Create new organization.

        Args:
            session: Database session
            canonical_name: Organization's canonical name
            responsible_person: Optional responsible person name

        Returns:
            Created Organization instance
        """
        org = Organization(
            canonical_name=canonical_name,
            responsible_person=responsible_person
        )
        session.add(org)
        await session.commit()
        await session.refresh(org)
        logger.info(f"Created organization: {canonical_name} (ID: {org.id})")
        return org

    @staticmethod
    async def get_organization_by_id(
        session: AsyncSession,
        organization_id: int,
        load_aliases: bool = False,
        load_contracts: bool = False
    ) -> Optional[Organization]:
        """
        Get organization by ID.

        Args:
            session: Database session
            organization_id: Organization ID
            load_aliases: Whether to eagerly load aliases
            load_contracts: Whether to eagerly load contracts

        Returns:
            Organization instance or None
        """
        query = select(Organization).where(Organization.id == organization_id)

        if load_aliases:
            query = query.options(selectinload(Organization.aliases))
        if load_contracts:
            query = query.options(selectinload(Organization.contracts))

        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_organization_by_name(
        session: AsyncSession,
        canonical_name: str
    ) -> Optional[Organization]:
        """Get organization by canonical name."""
        query = select(Organization).where(Organization.canonical_name == canonical_name)
        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def add_aliases(
        session: AsyncSession,
        organization_id: int,
        aliases: List[tuple[str, str]],
        source: str = "auto"
    ) -> None:
        """
        Add aliases to organization.

        Args:
            session: Database session
            organization_id: Organization ID
            aliases: List of (alias, normalized_alias) tuples
            source: Alias source (auto, manual, learned)
        """
        for alias, normalized in aliases:
            alias_obj = OrganizationAlias(
                organization_id=organization_id,
                alias=alias,
                alias_normalized=normalized,
                source=source
            )
            session.add(alias_obj)

        await session.commit()
        logger.debug(f"Added {len(aliases)} aliases to organization {organization_id}")

    @staticmethod
    async def search_by_alias(
        session: AsyncSession,
        query: str,
        limit: int = 10
    ) -> List[Organization]:
        """
        Search organizations by alias (case-insensitive, fuzzy).

        Args:
            session: Database session
            query: Search query
            limit: Maximum results

        Returns:
            List of matching organizations
        """
        normalized_query = query.lower().strip()

        # Search in both alias and alias_normalized fields
        stmt = (
            select(Organization)
            .join(OrganizationAlias)
            .where(
                or_(
                    OrganizationAlias.alias_normalized.contains(normalized_query),
                    OrganizationAlias.alias.ilike(f"%{query}%")
                )
            )
            .distinct()
            .limit(limit)
        )

        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_all_organizations(
        session: AsyncSession,
        load_aliases: bool = False
    ) -> List[Organization]:
        """Get all organizations."""
        query = select(Organization).order_by(Organization.canonical_name)

        if load_aliases:
            query = query.options(selectinload(Organization.aliases))

        result = await session.execute(query)
        return list(result.scalars().all())


class ContractRepository:
    """Repository for Contract operations."""

    @staticmethod
    async def create_contract(
        session: AsyncSession,
        organization_id: int,
        contract_number: str,
        **kwargs
    ) -> Contract:
        """
        Create new contract.

        Args:
            session: Database session
            organization_id: Organization ID
            contract_number: Contract number
            **kwargs: Additional contract fields

        Returns:
            Created Contract instance
        """
        contract = Contract(
            organization_id=organization_id,
            contract_number=contract_number,
            **kwargs
        )
        session.add(contract)
        await session.commit()
        await session.refresh(contract)
        logger.info(f"Created contract: {contract_number} (ID: {contract.id})")
        return contract

    @staticmethod
    async def get_contracts_by_organization(
        session: AsyncSession,
        organization_id: int
    ) -> List[Contract]:
        """Get all contracts for an organization."""
        query = (
            select(Contract)
            .where(Contract.organization_id == organization_id)
            .order_by(Contract.contract_date.desc())
        )
        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_contract_by_number(
        session: AsyncSession,
        contract_number: str
    ) -> Optional[Contract]:
        """Get contract by number."""
        query = select(Contract).where(Contract.contract_number == contract_number)
        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def update_contract_text(
        session: AsyncSession,
        contract_id: int,
        full_text: str
    ) -> None:
        """Update contract full text and mark as extracted."""
        stmt = (
            update(Contract)
            .where(Contract.id == contract_id)
            .values(
                full_text=full_text,
                full_text_extracted=True,
                updated_at=datetime.utcnow()
            )
        )
        await session.execute(stmt)
        await session.commit()
        logger.debug(f"Updated full text for contract {contract_id}")

    @staticmethod
    async def mark_contract_indexed(
        session: AsyncSession,
        contract_id: int
    ) -> None:
        """Mark contract as indexed."""
        stmt = (
            update(Contract)
            .where(Contract.id == contract_id)
            .values(
                chunks_indexed=True,
                last_indexed_at=datetime.utcnow()
            )
        )
        await session.execute(stmt)
        await session.commit()

    @staticmethod
    async def get_unindexed_contracts(session: AsyncSession) -> List[Contract]:
        """Get contracts that haven't been indexed yet."""
        query = select(Contract).where(Contract.chunks_indexed == False)
        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def delete_all_contracts(session: AsyncSession) -> int:
        """Delete all contracts. Returns number of deleted contracts."""
        stmt = delete(Contract)
        result = await session.execute(stmt)
        await session.commit()
        deleted_count = result.rowcount
        logger.warning(f"Deleted {deleted_count} contracts")
        return deleted_count

    @staticmethod
    async def get_contract_by_row(
        session: AsyncSession,
        row_number: int
    ) -> Optional[Contract]:
        """
        Get contract by spreadsheet row number.

        Args:
            session: Database session
            row_number: Row number in Google Sheets (1-indexed)

        Returns:
            Contract instance or None
        """
        query = select(Contract).where(Contract.spreadsheet_row_id == row_number)
        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def search_by_document_url(
        session: AsyncSession,
        document_id: str
    ) -> List[Contract]:
        """
        Find all contracts that reference a specific Google Doc/Drive file.

        Args:
            session: Database session
            document_id: Google Doc/Drive file ID

        Returns:
            List of contracts with this document
        """
        # Search in google_doc_url field
        query = select(Contract).where(
            Contract.google_doc_url.contains(document_id)
        )
        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def delete_contract(
        session: AsyncSession,
        contract_id: int
    ) -> bool:
        """
        Delete a specific contract.

        Args:
            session: Database session
            contract_id: Contract ID to delete

        Returns:
            True if deleted, False if not found
        """
        stmt = delete(Contract).where(Contract.id == contract_id)
        result = await session.execute(stmt)
        await session.commit()

        if result.rowcount > 0:
            logger.info(f"Deleted contract ID {contract_id}")
            return True
        else:
            logger.warning(f"Contract ID {contract_id} not found for deletion")
            return False

    @staticmethod
    async def get_all_contracts_with_row_ids(
        session: AsyncSession
    ) -> List[tuple[int, Optional[int], str]]:
        """
        Get all contracts with their spreadsheet row IDs and contract numbers.

        Returns:
            List of tuples (contract_id, spreadsheet_row_id, contract_number)
        """
        query = select(
            Contract.id,
            Contract.spreadsheet_row_id,
            Contract.contract_number
        ).where(Contract.spreadsheet_row_id.is_not(None))

        result = await session.execute(query)
        return list(result.all())


class IndexingLogRepository:
    """Repository for IndexingLog operations."""

    @staticmethod
    async def create_log(
        session: AsyncSession,
        trigger: str = "manual"
    ) -> IndexingLog:
        """Create new indexing log entry."""
        log = IndexingLog(
            status="running",
            trigger=trigger
        )
        session.add(log)
        await session.commit()
        await session.refresh(log)
        logger.info(f"Started indexing log {log.id}")
        return log

    @staticmethod
    async def update_log(
        session: AsyncSession,
        log_id: int,
        status: str,
        total_rows: Optional[int] = None,
        processed_rows: Optional[int] = None,
        errors: Optional[str] = None
    ) -> None:
        """Update indexing log."""
        values = {"status": status}

        if total_rows is not None:
            values["total_rows"] = total_rows
        if processed_rows is not None:
            values["processed_rows"] = processed_rows
        if errors is not None:
            values["errors"] = errors
        if status in ["completed", "failed"]:
            values["completed_at"] = datetime.utcnow()

        stmt = update(IndexingLog).where(IndexingLog.id == log_id).values(**values)
        await session.execute(stmt)
        await session.commit()

    @staticmethod
    async def get_recent_logs(
        session: AsyncSession,
        limit: int = 10
    ) -> List[IndexingLog]:
        """Get recent indexing logs."""
        query = (
            select(IndexingLog)
            .order_by(IndexingLog.started_at.desc())
            .limit(limit)
        )
        result = await session.execute(query)
        return list(result.scalars().all())
