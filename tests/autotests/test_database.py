"""
Tests for Database Layer
"""

import pytest
from src.database.repository import OrganizationRepository, ContractRepository


@pytest.mark.asyncio
async def test_create_organization(test_db, sample_organization):
    """Test creating organization."""
    org = await OrganizationRepository.create_organization(
        test_db,
        canonical_name=sample_organization["canonical_name"],
        responsible_person=sample_organization["responsible_person"]
    )

    assert org.id is not None
    assert org.canonical_name == sample_organization["canonical_name"]
    assert org.responsible_person == sample_organization["responsible_person"]


@pytest.mark.asyncio
async def test_get_organization_by_id(test_db, sample_organization):
    """Test getting organization by ID."""
    # Create organization
    created_org = await OrganizationRepository.create_organization(
        test_db,
        canonical_name=sample_organization["canonical_name"]
    )

    # Get by ID
    org = await OrganizationRepository.get_organization_by_id(
        test_db,
        created_org.id
    )

    assert org is not None
    assert org.id == created_org.id
    assert org.canonical_name == sample_organization["canonical_name"]


@pytest.mark.asyncio
async def test_get_organization_by_name(test_db, sample_organization):
    """Test getting organization by canonical name."""
    # Create organization
    await OrganizationRepository.create_organization(
        test_db,
        canonical_name=sample_organization["canonical_name"]
    )

    # Get by name
    org = await OrganizationRepository.get_organization_by_name(
        test_db,
        sample_organization["canonical_name"]
    )

    assert org is not None
    assert org.canonical_name == sample_organization["canonical_name"]


@pytest.mark.asyncio
async def test_add_aliases(test_db, sample_organization):
    """Test adding aliases to organization."""
    # Create organization
    org = await OrganizationRepository.create_organization(
        test_db,
        canonical_name=sample_organization["canonical_name"]
    )

    # Add aliases
    aliases = [
        ("Тестовая Компания", "тестовая компания"),
        ("Test Company", "test company"),
        ("ТК", "тк")
    ]

    await OrganizationRepository.add_aliases(test_db, org.id, aliases)

    # Load with aliases
    org_with_aliases = await OrganizationRepository.get_organization_by_id(
        test_db,
        org.id,
        load_aliases=True
    )

    assert len(org_with_aliases.aliases) == 3
    alias_texts = [a.alias for a in org_with_aliases.aliases]
    assert "Тестовая Компания" in alias_texts


@pytest.mark.asyncio
async def test_create_contract(test_db, sample_organization, sample_contract):
    """Test creating contract."""
    # Create organization first
    org = await OrganizationRepository.create_organization(
        test_db,
        canonical_name=sample_organization["canonical_name"]
    )

    # Create contract
    contract = await ContractRepository.create_contract(
        test_db,
        organization_id=org.id,
        contract_number=sample_contract["contract_number"],
        document_type=sample_contract["document_type"],
        amount=sample_contract["amount"]
    )

    assert contract.id is not None
    assert contract.organization_id == org.id
    assert contract.contract_number == sample_contract["contract_number"]
    assert contract.amount == sample_contract["amount"]


@pytest.mark.asyncio
async def test_get_contracts_by_organization(test_db, sample_organization):
    """Test getting all contracts for organization."""
    # Create organization
    org = await OrganizationRepository.create_organization(
        test_db,
        canonical_name=sample_organization["canonical_name"]
    )

    # Create multiple contracts
    for i in range(3):
        await ContractRepository.create_contract(
            test_db,
            organization_id=org.id,
            contract_number=f"CONTRACT-{i}"
        )

    # Get contracts
    contracts = await ContractRepository.get_contracts_by_organization(
        test_db,
        org.id
    )

    assert len(contracts) == 3
    contract_numbers = [c.contract_number for c in contracts]
    assert "CONTRACT-0" in contract_numbers
    assert "CONTRACT-1" in contract_numbers
    assert "CONTRACT-2" in contract_numbers


@pytest.mark.asyncio
async def test_update_contract_text(test_db, sample_organization, sample_doc_text):
    """Test updating contract full text."""
    # Create organization and contract
    org = await OrganizationRepository.create_organization(
        test_db,
        canonical_name=sample_organization["canonical_name"]
    )

    contract = await ContractRepository.create_contract(
        test_db,
        organization_id=org.id,
        contract_number="TEST-001"
    )

    # Initially should not have text
    assert contract.full_text_extracted is False
    assert contract.full_text is None

    # Update text
    await ContractRepository.update_contract_text(
        test_db,
        contract.id,
        sample_doc_text
    )

    # Get updated contract
    updated_contract = await ContractRepository.get_contract_by_number(
        test_db,
        "TEST-001"
    )

    assert updated_contract.full_text_extracted is True
    assert updated_contract.full_text == sample_doc_text


@pytest.mark.asyncio
async def test_mark_contract_indexed(test_db, sample_organization):
    """Test marking contract as indexed."""
    # Create organization and contract
    org = await OrganizationRepository.create_organization(
        test_db,
        canonical_name=sample_organization["canonical_name"]
    )

    contract = await ContractRepository.create_contract(
        test_db,
        organization_id=org.id,
        contract_number="TEST-001"
    )

    # Initially should not be indexed
    assert contract.chunks_indexed is False
    assert contract.last_indexed_at is None

    # Mark as indexed
    await ContractRepository.mark_contract_indexed(test_db, contract.id)

    # Get updated contract
    updated_contract = await ContractRepository.get_contract_by_number(
        test_db,
        "TEST-001"
    )

    assert updated_contract.chunks_indexed is True
    assert updated_contract.last_indexed_at is not None


@pytest.mark.asyncio
async def test_get_unindexed_contracts(test_db, sample_organization):
    """Test getting unindexed contracts."""
    # Create organization
    org = await OrganizationRepository.create_organization(
        test_db,
        canonical_name=sample_organization["canonical_name"]
    )

    # Create contracts
    contract1 = await ContractRepository.create_contract(
        test_db,
        organization_id=org.id,
        contract_number="INDEXED-001"
    )

    contract2 = await ContractRepository.create_contract(
        test_db,
        organization_id=org.id,
        contract_number="UNINDEXED-001"
    )

    # Mark first as indexed
    await ContractRepository.mark_contract_indexed(test_db, contract1.id)

    # Get unindexed
    unindexed = await ContractRepository.get_unindexed_contracts(test_db)

    assert len(unindexed) == 1
    assert unindexed[0].contract_number == "UNINDEXED-001"
