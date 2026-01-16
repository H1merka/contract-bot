"""
Tests for soft delete functionality.
"""

import pytest
from datetime import datetime

from src.database.repository import OrganizationRepository, ContractRepository


class TestSoftDelete:
    """Tests for soft delete functionality."""

    @pytest.mark.asyncio
    async def test_contract_created_not_deleted(self, test_db_session, sample_organization_data, sample_contract_data):
        """Test that newly created contract is not marked as deleted."""
        # Arrange
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=sample_organization_data["canonical_name"]
        )

        # Act
        contract = await ContractRepository.create_contract(
            test_db_session,
            org.id,
            sample_contract_data
        )

        # Assert
        assert contract.is_deleted is False
        assert contract.deleted_at is None

    @pytest.mark.asyncio
    async def test_mark_contract_deleted_sets_fields(self, test_db_session, sample_organization_data, sample_contract_data):
        """Test that mark_contract_deleted sets both is_deleted and deleted_at."""
        # Arrange
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=sample_organization_data["canonical_name"]
        )

        contract = await ContractRepository.create_contract(
            test_db_session,
            org.id,
            sample_contract_data
        )

        # Capture time before deletion
        before_deletion = datetime.utcnow()

        # Act
        result = await ContractRepository.mark_contract_deleted(
            test_db_session,
            contract.id
        )

        # Re-fetch contract
        deleted_contract = await ContractRepository.get_by_id(
            test_db_session,
            contract.id
        )

        # Assert
        assert result is True
        assert deleted_contract.is_deleted is True
        assert deleted_contract.deleted_at is not None
        assert deleted_contract.deleted_at >= before_deletion

    @pytest.mark.asyncio
    async def test_mark_nonexistent_contract_deleted(self, test_db_session):
        """Test marking non-existent contract as deleted."""
        # Act
        result = await ContractRepository.mark_contract_deleted(
            test_db_session,
            contract_id=99999  # Non-existent ID
        )

        # Assert
        assert result is False

    @pytest.mark.asyncio
    async def test_get_deleted_contracts_empty(self, test_db_session):
        """Test getting deleted contracts when none exist."""
        # Act
        deleted = await ContractRepository.get_deleted_contracts(test_db_session)

        # Assert
        assert deleted == []

    @pytest.mark.asyncio
    async def test_get_deleted_contracts_returns_only_deleted(
        self,
        test_db_session,
        sample_organization_data,
        sample_contract_data
    ):
        """Test that get_deleted_contracts returns only soft-deleted contracts."""
        # Arrange
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=sample_organization_data["canonical_name"]
        )

        # Create 3 contracts
        c1_data = sample_contract_data.copy()
        c1_data["contract_number"] = "ДП-001"
        c2_data = sample_contract_data.copy()
        c2_data["contract_number"] = "ДП-002"
        c3_data = sample_contract_data.copy()
        c3_data["contract_number"] = "ДП-003"

        c1 = await ContractRepository.create_contract(test_db_session, org.id, c1_data)
        c2 = await ContractRepository.create_contract(test_db_session, org.id, c2_data)
        c3 = await ContractRepository.create_contract(test_db_session, org.id, c3_data)

        # Mark only c1 and c3 as deleted
        await ContractRepository.mark_contract_deleted(test_db_session, c1.id)
        await ContractRepository.mark_contract_deleted(test_db_session, c3.id)

        # Act
        deleted_contracts = await ContractRepository.get_deleted_contracts(test_db_session)

        # Assert
        assert len(deleted_contracts) == 2
        deleted_ids = [c.id for c in deleted_contracts]
        assert c1.id in deleted_ids
        assert c3.id in deleted_ids
        assert c2.id not in deleted_ids

        # Verify all returned contracts have is_deleted=True
        assert all(c.is_deleted is True for c in deleted_contracts)
        assert all(c.deleted_at is not None for c in deleted_contracts)

    @pytest.mark.asyncio
    async def test_deleted_contract_still_exists_in_db(
        self,
        test_db_session,
        sample_organization_data,
        sample_contract_data
    ):
        """Test that soft-deleted contract is not physically removed from DB."""
        # Arrange
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=sample_organization_data["canonical_name"]
        )

        contract = await ContractRepository.create_contract(
            test_db_session,
            org.id,
            sample_contract_data
        )

        # Act - soft delete
        await ContractRepository.mark_contract_deleted(test_db_session, contract.id)

        # Try to retrieve
        still_exists = await ContractRepository.get_by_id(test_db_session, contract.id)

        # Assert - should still exist in DB, just marked as deleted
        assert still_exists is not None
        assert still_exists.id == contract.id
        assert still_exists.is_deleted is True

    @pytest.mark.asyncio
    async def test_physical_delete_removes_contract(
        self,
        test_db_session,
        sample_organization_data,
        sample_contract_data
    ):
        """Test that physical delete actually removes contract from DB."""
        # Arrange
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=sample_organization_data["canonical_name"]
        )

        contract = await ContractRepository.create_contract(
            test_db_session,
            org.id,
            sample_contract_data
        )

        contract_id = contract.id

        # Act - physical delete
        await ContractRepository.delete_contract(test_db_session, contract_id)

        # Try to retrieve
        deleted = await ContractRepository.get_by_id(test_db_session, contract_id)

        # Assert - should not exist
        assert deleted is None

    @pytest.mark.asyncio
    async def test_soft_delete_then_physical_delete_workflow(
        self,
        test_db_session,
        sample_organization_data,
        sample_contract_data
    ):
        """Test complete soft delete → physical delete workflow."""
        # Arrange
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=sample_organization_data["canonical_name"]
        )

        contract = await ContractRepository.create_contract(
            test_db_session,
            org.id,
            sample_contract_data
        )

        contract_id = contract.id

        # Step 1: Soft delete
        await ContractRepository.mark_contract_deleted(test_db_session, contract_id)

        # Verify soft deleted
        soft_deleted = await ContractRepository.get_by_id(test_db_session, contract_id)
        assert soft_deleted.is_deleted is True

        # Step 2: Get all soft-deleted contracts
        deleted_contracts = await ContractRepository.get_deleted_contracts(test_db_session)
        assert len(deleted_contracts) == 1
        assert deleted_contracts[0].id == contract_id

        # Step 3: Physical delete
        await ContractRepository.delete_contract(test_db_session, contract_id)

        # Verify physically deleted
        physically_deleted = await ContractRepository.get_by_id(test_db_session, contract_id)
        assert physically_deleted is None

        # Verify no longer in soft-deleted list
        deleted_contracts_after = await ContractRepository.get_deleted_contracts(test_db_session)
        assert len(deleted_contracts_after) == 0

    @pytest.mark.asyncio
    async def test_multiple_deletions_same_contract(
        self,
        test_db_session,
        sample_organization_data,
        sample_contract_data
    ):
        """Test marking same contract as deleted multiple times."""
        # Arrange
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=sample_organization_data["canonical_name"]
        )

        contract = await ContractRepository.create_contract(
            test_db_session,
            org.id,
            sample_contract_data
        )

        # Act - mark as deleted twice
        result1 = await ContractRepository.mark_contract_deleted(test_db_session, contract.id)

        # Get first deletion time
        first_deletion = await ContractRepository.get_by_id(test_db_session, contract.id)
        first_deleted_at = first_deletion.deleted_at

        # Small delay
        import asyncio
        await asyncio.sleep(0.1)

        result2 = await ContractRepository.mark_contract_deleted(test_db_session, contract.id)

        # Get second deletion time
        second_deletion = await ContractRepository.get_by_id(test_db_session, contract.id)
        second_deleted_at = second_deletion.deleted_at

        # Assert
        assert result1 is True
        assert result2 is True
        # deleted_at should be updated
        assert second_deleted_at >= first_deleted_at

    @pytest.mark.asyncio
    async def test_get_by_organization_includes_deleted(
        self,
        test_db_session,
        sample_organization_data,
        sample_contract_data
    ):
        """Test that get_by_organization includes soft-deleted contracts."""
        # Arrange
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=sample_organization_data["canonical_name"]
        )

        c1_data = sample_contract_data.copy()
        c1_data["contract_number"] = "ДП-001"
        c2_data = sample_contract_data.copy()
        c2_data["contract_number"] = "ДП-002"

        c1 = await ContractRepository.create_contract(test_db_session, org.id, c1_data)
        c2 = await ContractRepository.create_contract(test_db_session, org.id, c2_data)

        # Mark c1 as deleted
        await ContractRepository.mark_contract_deleted(test_db_session, c1.id)

        # Act
        all_contracts = await ContractRepository.get_by_organization(test_db_session, org.id)

        # Assert - should include both (soft-deleted still in DB)
        assert len(all_contracts) == 2

        # But one should be marked as deleted
        deleted_count = sum(1 for c in all_contracts if c.is_deleted)
        assert deleted_count == 1
