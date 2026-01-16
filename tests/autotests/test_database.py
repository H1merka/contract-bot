"""
Tests for database models and repository.
"""

import pytest
from datetime import datetime

from src.database.models import Organization, OrganizationAlias, Contract
from src.database.repository import (
    OrganizationRepository,
    ContractRepository
)


class TestOrganizationRepository:
    """Tests for OrganizationRepository."""

    @pytest.mark.asyncio
    async def test_create_organization(self, test_db_session, sample_organization_data):
        """Test creating an organization."""
        # Arrange
        name = sample_organization_data["canonical_name"]
        responsible = sample_organization_data["responsible_person"]

        # Act
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=name,
            responsible_person=responsible
        )

        # Assert
        assert org.id is not None
        assert org.canonical_name == name
        assert org.responsible_person == responsible
        assert org.created_at is not None

    @pytest.mark.asyncio
    async def test_find_by_name_existing(self, test_db_session, sample_organization_data):
        """Test finding existing organization by name."""
        # Arrange
        name = sample_organization_data["canonical_name"]
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=name
        )

        # Act
        found = await OrganizationRepository.find_by_name(
            test_db_session,
            name
        )

        # Assert
        assert found is not None
        assert found.id == org.id
        assert found.canonical_name == name

    @pytest.mark.asyncio
    async def test_find_by_name_not_found(self, test_db_session):
        """Test finding non-existent organization."""
        # Act
        found = await OrganizationRepository.find_by_name(
            test_db_session,
            "Несуществующая организация"
        )

        # Assert
        assert found is None

    @pytest.mark.asyncio
    async def test_get_all_organizations(self, test_db_session):
        """Test getting all organizations."""
        # Arrange
        await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name="ООО Первая"
        )
        await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name="ООО Вторая"
        )

        # Act
        all_orgs = await OrganizationRepository.get_all(test_db_session)

        # Assert
        assert len(all_orgs) == 2
        names = [org.canonical_name for org in all_orgs]
        assert "ООО Первая" in names
        assert "ООО Вторая" in names


class TestContractRepository:
    """Tests for ContractRepository."""

    @pytest.mark.asyncio
    async def test_create_contract(self, test_db_session, sample_organization_data, sample_contract_data):
        """Test creating a contract."""
        # Arrange
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=sample_organization_data["canonical_name"]
        )

        # Act
        contract = await ContractRepository.create_contract(
            test_db_session,
            organization_id=org.id,
            contract_data=sample_contract_data
        )

        # Assert
        assert contract.id is not None
        assert contract.organization_id == org.id
        assert contract.contract_number == sample_contract_data["contract_number"]
        assert contract.amount == sample_contract_data["amount"]
        assert contract.spreadsheet_row_id == sample_contract_data["spreadsheet_row_id"]
        assert contract.is_deleted is False
        assert contract.deleted_at is None

    @pytest.mark.asyncio
    async def test_get_by_organization(self, test_db_session, sample_organization_data, sample_contract_data):
        """Test getting contracts by organization."""
        # Arrange
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=sample_organization_data["canonical_name"]
        )

        contract1_data = sample_contract_data.copy()
        contract1_data["contract_number"] = "ДП-001"

        contract2_data = sample_contract_data.copy()
        contract2_data["contract_number"] = "ДП-002"

        await ContractRepository.create_contract(test_db_session, org.id, contract1_data)
        await ContractRepository.create_contract(test_db_session, org.id, contract2_data)

        # Act
        contracts = await ContractRepository.get_by_organization(
            test_db_session,
            org.id
        )

        # Assert
        assert len(contracts) == 2
        numbers = [c.contract_number for c in contracts]
        assert "ДП-001" in numbers
        assert "ДП-002" in numbers

    @pytest.mark.asyncio
    async def test_get_contract_by_row(self, test_db_session, sample_organization_data, sample_contract_data):
        """Test getting contract by spreadsheet row ID."""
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

        # Act
        found = await ContractRepository.get_contract_by_row(
            test_db_session,
            sample_contract_data["spreadsheet_row_id"]
        )

        # Assert
        assert found is not None
        assert found.id == contract.id
        assert found.spreadsheet_row_id == sample_contract_data["spreadsheet_row_id"]

    @pytest.mark.asyncio
    async def test_update_contract(self, test_db_session, sample_organization_data, sample_contract_data):
        """Test updating contract."""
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

        # Act
        updated_data = {"amount": 200000.00, "status": "Завершен"}
        await ContractRepository.update_contract(
            test_db_session,
            contract.id,
            updated_data
        )

        # Re-fetch
        updated_contract = await ContractRepository.get_by_id(
            test_db_session,
            contract.id
        )

        # Assert
        assert updated_contract.amount == 200000.00
        assert updated_contract.status == "Завершен"

    @pytest.mark.asyncio
    async def test_mark_contract_deleted(self, test_db_session, sample_organization_data, sample_contract_data):
        """Test soft-deleting a contract."""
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

        # Act
        result = await ContractRepository.mark_contract_deleted(
            test_db_session,
            contract.id
        )

        # Re-fetch
        deleted_contract = await ContractRepository.get_by_id(
            test_db_session,
            contract.id
        )

        # Assert
        assert result is True
        assert deleted_contract.is_deleted is True
        assert deleted_contract.deleted_at is not None

    @pytest.mark.asyncio
    async def test_get_deleted_contracts(self, test_db_session, sample_organization_data, sample_contract_data):
        """Test getting all soft-deleted contracts."""
        # Arrange
        org = await OrganizationRepository.create_organization(
            test_db_session,
            canonical_name=sample_organization_data["canonical_name"]
        )

        contract1_data = sample_contract_data.copy()
        contract1_data["contract_number"] = "ДП-001"
        contract2_data = sample_contract_data.copy()
        contract2_data["contract_number"] = "ДП-002"
        contract3_data = sample_contract_data.copy()
        contract3_data["contract_number"] = "ДП-003"

        c1 = await ContractRepository.create_contract(test_db_session, org.id, contract1_data)
        c2 = await ContractRepository.create_contract(test_db_session, org.id, contract2_data)
        c3 = await ContractRepository.create_contract(test_db_session, org.id, contract3_data)

        # Mark two as deleted
        await ContractRepository.mark_contract_deleted(test_db_session, c1.id)
        await ContractRepository.mark_contract_deleted(test_db_session, c3.id)

        # Act
        deleted = await ContractRepository.get_deleted_contracts(test_db_session)

        # Assert
        assert len(deleted) == 2
        deleted_ids = [c.id for c in deleted]
        assert c1.id in deleted_ids
        assert c3.id in deleted_ids
        assert c2.id not in deleted_ids

    @pytest.mark.asyncio
    async def test_delete_contract(self, test_db_session, sample_organization_data, sample_contract_data):
        """Test physical deletion of contract."""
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

        # Act
        await ContractRepository.delete_contract(test_db_session, contract.id)

        # Try to fetch
        deleted = await ContractRepository.get_by_id(test_db_session, contract.id)

        # Assert
        assert deleted is None
