"""
Pytest Configuration and Fixtures

Shared test fixtures for all test modules.
"""

import pytest
import asyncio
from pathlib import Path
import tempfile
import shutil

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from src.database.models import Base
from src.config import settings


# Configure asyncio event loop for tests
@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def test_db():
    """
    Create temporary test database.

    Yields:
        AsyncSession: Database session for testing
    """
    # Create temporary directory for test database
    temp_dir = tempfile.mkdtemp()
    db_path = Path(temp_dir) / "test.db"

    # Create async engine
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        echo=False
    )

    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Create session factory
    async_session = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False
    )

    # Provide session
    async with async_session() as session:
        yield session

    # Cleanup
    await engine.dispose()
    shutil.rmtree(temp_dir)


@pytest.fixture
def sample_organization():
    """Sample organization data for testing."""
    return {
        "canonical_name": "ООО Тестовая Компания",
        "responsible_person": "Иванов И.И."
    }


@pytest.fixture
def sample_contract():
    """Sample contract data for testing."""
    return {
        "contract_number": "123/2024",
        "document_type": "Договор",
        "contract_date": None,
        "organization_name": "ООО Тестовая Компания",
        "service_type": "Консультационные услуги",
        "status": "Действующий",
        "amount": 100000.0
    }


@pytest.fixture
def sample_doc_text():
    """Sample legal document text for testing."""
    return """
1. ПРЕДМЕТ ДОГОВОРА

1.1. Исполнитель обязуется оказать Заказчику консультационные услуги,
а Заказчик обязуется принять и оплатить эти услуги.

2. УСЛОВИЯ ОПЛАТЫ

2.1. Стоимость услуг составляет 100 000 (сто тысяч) рублей.

2.2. Оплата производится ежемесячно в течение 5 банковских дней
с момента предоставления акта выполненных работ.

3. СРОК ДЕЙСТВИЯ

3.1. Договор вступает в силу с момента подписания и действует до 31.12.2024.
"""


@pytest.fixture
def sample_webhook_event():
    """Sample webhook event for testing."""
    return {
        "event_type": "spreadsheet_update",
        "resource_id": "test_spreadsheet_123",
        "metadata": {
            "user": "test@example.com",
            "timestamp": "2024-01-01T12:00:00Z",
            "sheet_name": "Contracts"
        }
    }
