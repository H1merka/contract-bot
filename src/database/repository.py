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

from src.database.models import Organization, OrganizationAlias, Contract, IndexingLog, SheetMetadata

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
    async def find_by_name(
        session: AsyncSession,
        canonical_name: str
    ) -> Optional[Organization]:
        """Alias for get_organization_by_name (for backward compatibility with tests)."""
        return await OrganizationRepository.get_organization_by_name(session, canonical_name)

    @staticmethod
    async def get_all(
        session: AsyncSession,
        load_aliases: bool = False
    ) -> List[Organization]:
        """Alias for get_all_organizations (for backward compatibility with tests)."""
        return await OrganizationRepository.get_all_organizations(session, load_aliases)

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

    @staticmethod
    async def has_active_contracts(
        session: AsyncSession,
        organization_id: int
    ) -> bool:
        """
        Check if organization has any active contracts.

        Active contracts are those with is_deleted=False or is_deleted=NULL.

        Args:
            session: Database session
            organization_id: Organization ID

        Returns:
            True if organization has at least one active contract
        """
        query = (
            select(func.count(Contract.id))
            .where(
                Contract.organization_id == organization_id,
                or_(
                    Contract.is_deleted == False,
                    Contract.is_deleted.is_(None)
                )
            )
        )

        result = await session.execute(query)
        count = result.scalar()

        return count > 0


class ContractRepository:
    """Repository for Contract operations."""

    @staticmethod
    async def create_contract(
        session: AsyncSession,
        organization_id: int,
        contract_data_or_number=None,
        contract_data=None,  # Support named parameter
        **kwargs
    ) -> Contract:
        """
        Create new contract.

        Supports three call styles:
        1. create_contract(session, org_id, contract_number, **kwargs) - new style
        2. create_contract(session, org_id, contract_data_dict) - old style (positional)
        3. create_contract(session, organization_id=org_id, contract_data=dict) - old style (named)

        Args:
            session: Database session
            organization_id: Organization ID
            contract_data_or_number: Either contract number (str) or contract data dict
            contract_data: Contract data dict (for named parameter style)
            **kwargs: Additional contract fields (when using new style)

        Returns:
            Created Contract instance
        """
        # Handle named parameter 'contract_data='
        if contract_data is not None:
            data = contract_data.copy()  # Don't modify original
            contract_number = data.pop("contract_number", f"AUTO_{organization_id}")
            # Also remove organization_id if present (avoid duplicate)
            data.pop("organization_id", None)
            contract = Contract(
                organization_id=organization_id,
                contract_number=contract_number,
                **data
            )
        # Handle backward compatibility with old API (dict as third positional param)
        elif isinstance(contract_data_or_number, dict):
            data = contract_data_or_number.copy()  # Don't modify original
            contract_number = data.pop("contract_number", f"AUTO_{organization_id}")
            # Also remove organization_id if present (avoid duplicate)
            data.pop("organization_id", None)
            contract = Contract(
                organization_id=organization_id,
                contract_number=contract_number,
                **data
            )
        else:
            # New style: contract_number as string
            contract_number = contract_data_or_number or f"AUTO_{organization_id}"

            # ✅ FIX: Remove contract_number and organization_id from kwargs to avoid "multiple values" error
            # If these are passed both as positional AND in kwargs, we get duplicate parameter
            clean_kwargs = {k: v for k, v in kwargs.items() if k not in ['contract_number', 'organization_id']}

            contract = Contract(
                organization_id=organization_id,
                contract_number=contract_number,
                **clean_kwargs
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
    async def get_by_organization(
        session: AsyncSession,
        organization_id: int
    ) -> List[Contract]:
        """Alias for get_contracts_by_organization (for backward compatibility with tests)."""
        return await ContractRepository.get_contracts_by_organization(session, organization_id)

    @staticmethod
    async def get_contract_by_number(
        session: AsyncSession,
        contract_number: str
    ) -> Optional[Contract]:
        """
        Get contract by number (WITHOUT organization filter).

        ⚠️ WARNING: This can return wrong contract if multiple organizations
        have the same contract number! Use get_contract_by_number_and_org() instead.
        """
        query = select(Contract).where(Contract.contract_number == contract_number)
        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_contract_by_number_and_org(
        session: AsyncSession,
        contract_number: str,
        organization_id: int
    ) -> Optional[Contract]:
        """
        Get contract by number AND organization (RECOMMENDED).

        This correctly handles cases where multiple organizations
        have contracts with the same number.

        Args:
            session: Database session
            contract_number: Contract number
            organization_id: Organization ID

        Returns:
            Contract instance or None
        """
        query = select(Contract).where(
            Contract.contract_number == contract_number,
            Contract.organization_id == organization_id
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_id(
        session: AsyncSession,
        contract_id: int
    ) -> Optional[Contract]:
        """
        Get contract by ID.

        Args:
            session: Database session
            contract_id: Contract ID

        Returns:
            Contract instance or None
        """
        query = select(Contract).where(Contract.id == contract_id)
        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def update_contract(
        session: AsyncSession,
        contract_id: int,
        update_data=None,  # Support dict as third positional param
        **kwargs
    ) -> Contract:
        """
        Update existing contract with new data from Google Sheets.

        Resets full_text_extracted and chunks_indexed flags to force re-indexing.
        This ensures updated contracts are re-processed completely.

        Supports two call styles:
        1. update_contract(session, contract_id, **kwargs) - new style
        2. update_contract(session, contract_id, update_data_dict) - old style

        Args:
            session: Database session
            contract_id: Contract ID to update
            update_data: Dict with fields to update (for backward compatibility)
            **kwargs: Fields to update (organization_id, contract_number, amount, etc.)

        Returns:
            Updated Contract instance
        """
        # Handle backward compatibility with dict as third param
        if update_data is not None:
            updates = update_data.copy()
        else:
            updates = kwargs

        # Always reset indexing flags to force re-processing
        updates['full_text_extracted'] = False
        updates['chunks_indexed'] = False
        updates['last_indexed_at'] = None
        updates['updated_at'] = datetime.utcnow()

        stmt = (
            update(Contract)
            .where(Contract.id == contract_id)
            .values(**updates)
        )
        await session.execute(stmt)
        await session.commit()

        # Fetch and return updated contract
        result = await session.execute(
            select(Contract).where(Contract.id == contract_id)
        )
        contract = result.scalar_one()

        logger.info(f"Updated contract ID {contract_id}: {contract.contract_number}")
        return contract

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
    async def mark_contract_deleted(
        session: AsyncSession,
        contract_id: int
    ) -> bool:
        """
        Mark contract as soft-deleted (does not physically delete).

        This sets is_deleted=True and deleted_at timestamp.
        Contract will be filtered from search results until full reindex physically deletes it.

        Args:
            session: Database session
            contract_id: Contract ID to mark as deleted

        Returns:
            True if marked, False if contract not found
        """
        # Get contract to log details
        contract_query = select(Contract).where(Contract.id == contract_id)
        result = await session.execute(contract_query)
        contract = result.scalar_one_or_none()

        if not contract:
            logger.warning(f"Contract ID {contract_id} not found for soft delete")
            return False

        # Mark as deleted
        stmt = (
            update(Contract)
            .where(Contract.id == contract_id)
            .values(
                is_deleted=True,
                deleted_at=datetime.utcnow()
            )
        )
        await session.execute(stmt)
        await session.commit()

        logger.info(
            f"Soft-deleted contract: {contract.contract_number} (ID: {contract_id}). "
            f"Will be physically deleted on next full reindex."
        )
        return True

    @staticmethod
    async def get_deleted_contracts(session: AsyncSession) -> List[Contract]:
        """Get all soft-deleted contracts for cleanup."""
        query = select(Contract).where(Contract.is_deleted == True)
        result = await session.execute(query)
        return list(result.scalars().all())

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
        row_number: int,
        sheet_name: Optional[str] = None
    ) -> Optional[Contract]:
        """
        Get contract by spreadsheet row number.

        Args:
            session: Database session
            row_number: Row number in Google Sheets (1-indexed)
            sheet_name: Sheet name (optional, for multi-sheet support)

        Returns:
            Contract instance or None
        """
        query = select(Contract).where(Contract.spreadsheet_row_id == row_number)

        # Multi-sheet support: filter by sheet_name if provided
        if sheet_name:
            query = query.where(Contract.source_sheet_name == sheet_name)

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

    @staticmethod
    async def get_sheets_for_organization(
        session: AsyncSession,
        organization_id: int
    ) -> List[dict]:
        """
        Get all sheets where organization has contracts.

        Args:
            session: Database session
            organization_id: Organization ID

        Returns:
            List of dicts: [{"sheet_name": "...", "count": N}, ...]
            Sorted by count descending.
        """
        query = (
            select(
                Contract.source_sheet_name,
                func.count(Contract.id).label('count')
            )
            .where(
                Contract.organization_id == organization_id,
                or_(
                    Contract.is_deleted == False,
                    Contract.is_deleted.is_(None)
                ),
                Contract.source_sheet_name.isnot(None)
            )
            .group_by(Contract.source_sheet_name)
            .order_by(func.count(Contract.id).desc())
        )

        result = await session.execute(query)
        return [
            {"sheet_name": row.source_sheet_name, "count": row.count}
            for row in result.all()
        ]

    @staticmethod
    async def get_contracts_by_sheet(
        session: AsyncSession,
        sheet_name: str
    ) -> List[Contract]:
        """
        Get all contracts for a specific sheet.

        Args:
            session: Database session
            sheet_name: Sheet name

        Returns:
            List of Contract objects
        """
        query = select(Contract).where(
            Contract.source_sheet_name == sheet_name
        )
        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def count_active_contracts_by_org(
        session: AsyncSession,
        organization_id: int
    ) -> int:
        """
        Count active (non-deleted) contracts for an organization.

        Args:
            session: Database session
            organization_id: Organization ID

        Returns:
            Count of active contracts
        """
        query = select(func.count(Contract.id)).where(
            Contract.organization_id == organization_id,
            or_(
                Contract.is_deleted == False,
                Contract.is_deleted.is_(None)
            )
        )
        result = await session.execute(query)
        return result.scalar() or 0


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


class SheetMetadataRepository:
    """Repository for SheetMetadata operations."""

    @staticmethod
    async def create_or_update_metadata(
        session: AsyncSession,
        sheet_name: str,
        sheet_type: str,
        schema_version: str,
        column_count: int,
        detected_headers: str,
        field_mapping: str,
        indexed_count: int = 0,
        is_enabled: bool = True
    ) -> SheetMetadata:
        """
        Create or update sheet metadata.

        Args:
            session: Database session
            sheet_name: Name of the sheet
            sheet_type: Type of sheet (standard_contract, nda, custom, etc.)
            schema_version: Schema version string
            column_count: Number of columns
            detected_headers: JSON string of column headers
            field_mapping: JSON string of field mappings
            indexed_count: Number of indexed records
            is_enabled: Whether sheet is enabled

        Returns:
            SheetMetadata instance (created or updated)
        """
        # Check if metadata already exists
        query = select(SheetMetadata).where(SheetMetadata.sheet_name == sheet_name)
        result = await session.execute(query)
        existing = result.scalar_one_or_none()

        if existing:
            # Update existing metadata
            stmt = (
                update(SheetMetadata)
                .where(SheetMetadata.sheet_name == sheet_name)
                .values(
                    sheet_type=sheet_type,
                    schema_version=schema_version,
                    column_count=column_count,
                    detected_headers=detected_headers,
                    field_mapping=field_mapping,
                    indexed_count=indexed_count,
                    last_indexed_at=datetime.utcnow(),
                    is_enabled=is_enabled,
                    updated_at=datetime.utcnow()
                )
            )
            await session.execute(stmt)
            await session.commit()

            # Refresh and return
            await session.refresh(existing)
            logger.info(f"Updated metadata for sheet '{sheet_name}'")
            return existing
        else:
            # Create new metadata
            metadata = SheetMetadata(
                sheet_name=sheet_name,
                sheet_type=sheet_type,
                schema_version=schema_version,
                column_count=column_count,
                detected_headers=detected_headers,
                field_mapping=field_mapping,
                indexed_count=indexed_count,
                last_indexed_at=datetime.utcnow(),
                is_enabled=is_enabled
            )
            session.add(metadata)
            await session.commit()
            await session.refresh(metadata)
            logger.info(f"Created metadata for sheet '{sheet_name}'")
            return metadata

    @staticmethod
    async def get_metadata_by_name(
        session: AsyncSession,
        sheet_name: str
    ) -> Optional[SheetMetadata]:
        """
        Get sheet metadata by name.

        Args:
            session: Database session
            sheet_name: Name of the sheet

        Returns:
            SheetMetadata instance or None
        """
        query = select(SheetMetadata).where(SheetMetadata.sheet_name == sheet_name)
        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_all_metadata(
        session: AsyncSession,
        enabled_only: bool = False
    ) -> List[SheetMetadata]:
        """
        Get all sheet metadata.

        Args:
            session: Database session
            enabled_only: If True, return only enabled sheets

        Returns:
            List of SheetMetadata instances
        """
        query = select(SheetMetadata).order_by(SheetMetadata.sheet_name)

        if enabled_only:
            query = query.where(SheetMetadata.is_enabled == True)

        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_enabled_sheets(
        session: AsyncSession
    ) -> List[SheetMetadata]:
        """
        Get all enabled sheets.

        Returns:
            List of enabled SheetMetadata instances
        """
        return await SheetMetadataRepository.get_all_metadata(session, enabled_only=True)

    @staticmethod
    async def update_indexed_count(
        session: AsyncSession,
        sheet_name: str,
        indexed_count: int
    ) -> bool:
        """
        Update the indexed count for a sheet.

        Args:
            session: Database session
            sheet_name: Name of the sheet
            indexed_count: New indexed count

        Returns:
            True if updated, False if sheet not found
        """
        stmt = (
            update(SheetMetadata)
            .where(SheetMetadata.sheet_name == sheet_name)
            .values(
                indexed_count=indexed_count,
                last_indexed_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
        )
        result = await session.execute(stmt)
        await session.commit()

        if result.rowcount > 0:
            logger.debug(f"Updated indexed count for '{sheet_name}': {indexed_count}")
            return True
        else:
            logger.warning(f"Sheet metadata not found for '{sheet_name}'")
            return False

    @staticmethod
    async def enable_sheet(
        session: AsyncSession,
        sheet_name: str
    ) -> bool:
        """
        Enable a sheet.

        Args:
            session: Database session
            sheet_name: Name of the sheet

        Returns:
            True if enabled, False if sheet not found
        """
        stmt = (
            update(SheetMetadata)
            .where(SheetMetadata.sheet_name == sheet_name)
            .values(is_enabled=True, updated_at=datetime.utcnow())
        )
        result = await session.execute(stmt)
        await session.commit()

        if result.rowcount > 0:
            logger.info(f"Enabled sheet '{sheet_name}'")
            return True
        else:
            logger.warning(f"Sheet metadata not found for '{sheet_name}'")
            return False

    @staticmethod
    async def disable_sheet(
        session: AsyncSession,
        sheet_name: str
    ) -> bool:
        """
        Disable a sheet.

        Args:
            session: Database session
            sheet_name: Name of the sheet

        Returns:
            True if disabled, False if sheet not found
        """
        stmt = (
            update(SheetMetadata)
            .where(SheetMetadata.sheet_name == sheet_name)
            .values(is_enabled=False, updated_at=datetime.utcnow())
        )
        result = await session.execute(stmt)
        await session.commit()

        if result.rowcount > 0:
            logger.info(f"Disabled sheet '{sheet_name}'")
            return True
        else:
            logger.warning(f"Sheet metadata not found for '{sheet_name}'")
            return False

    @staticmethod
    async def delete_metadata(
        session: AsyncSession,
        sheet_name: str
    ) -> bool:
        """
        Delete sheet metadata.

        Args:
            session: Database session
            sheet_name: Name of the sheet

        Returns:
            True if deleted, False if not found
        """
        stmt = delete(SheetMetadata).where(SheetMetadata.sheet_name == sheet_name)
        result = await session.execute(stmt)
        await session.commit()

        if result.rowcount > 0:
            logger.info(f"Deleted metadata for sheet '{sheet_name}'")
            return True
        else:
            logger.warning(f"Sheet metadata not found for '{sheet_name}'")
            return False
