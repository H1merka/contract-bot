"""
Pytest configuration and fixtures for automated tests.
"""

import pytest
import pytest_asyncio
import asyncio
from pathlib import Path
import tempfile
import shutil

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from src.database.models import Base


@pytest_asyncio.fixture
async def test_db_session():
    """
    Create temporary test database session.

    Creates a new SQLite database for each test, ensuring isolation.
    """
    # Create temporary database
    temp_db = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
    temp_db_path = temp_db.name
    temp_db.close()

    # Create engine and session
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{temp_db_path}",
        echo=False
    )

    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Create and yield session
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session

    # Cleanup
    await engine.dispose()
    Path(temp_db_path).unlink(missing_ok=True)


@pytest.fixture
def test_qdrant_storage():
    """
    Create temporary Qdrant storage directory.

    Returns path to temporary directory, cleaned up after test.
    """
    temp_dir = tempfile.mkdtemp(prefix="test_qdrant_")
    yield temp_dir
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def sample_contract_text():
    """Sample legal contract text for testing."""
    return """
1. ПРЕДМЕТ ДОГОВОРА

1.1. Исполнитель обязуется оказать Заказчику услуги по организации и проведению
спортивно-развлекательных мероприятий (далее - Услуги), а Заказчик обязуется
принять и оплатить эти услуги.

1.2. Перечень конкретных услуг определяется в Приложении №1 к настоящему Договору.

2. СТОИМОСТЬ И ПОРЯДОК РАСЧЕТОВ

2.1. Стоимость услуг по настоящему Договору составляет 150 000 (Сто пятьдесят тысяч)
рублей 00 копеек, в том числе НДС 20%.

2.2. Оплата производится Заказчиком в течение 5 (пяти) банковских дней с момента
подписания Акта выполненных работ.

3. СРОК ДЕЙСТВИЯ ДОГОВОРА

3.1. Настоящий Договор вступает в силу с момента его подписания и действует
до 31 декабря 2025 года.

3.2. Договор может быть продлен по соглашению Сторон.
"""


@pytest.fixture
def sample_organization_data():
    """Sample organization data."""
    return {
        "canonical_name": "ООО Страйкпланет",
        "responsible_person": "Иванов И.И."
    }


@pytest.fixture
def sample_contract_data():
    """Sample contract data from Google Sheets."""
    from datetime import datetime
    return {
        "document_type": "Договор",
        "contract_number": "ДП-2025-001",
        "contract_date": datetime(2025, 1, 1),
        "service_type": "Спортивно-развлекательные услуги",
        "status": "Действует",
        "carrier": "ЭДО",
        "amount": 150000.00,
        "validity_period": "до 31.12.2025",
        "prolongation": "Да",
        "spreadsheet_row_id": 5
    }


@pytest.fixture
def mock_gemini_api(monkeypatch):
    """
    Mock Gemini API calls to avoid hitting rate limits in tests.
    """
    async def mock_embed_query(self, text: str):
        # Return fake 3072-dim vector
        return [0.1] * 3072

    async def mock_embed_documents(self, texts: list):
        return [[0.1] * 3072 for _ in texts]

    async def mock_llm_invoke(self, prompt: str):
        return "Mock LLM response for testing"

    # Apply mocks
    from src.rag import embeddings, llm
    monkeypatch.setattr(embeddings.GeminiEmbeddings, "embed_query", mock_embed_query)
    monkeypatch.setattr(embeddings.GeminiEmbeddings, "embed_documents", mock_embed_documents)
    monkeypatch.setattr(llm.GeminiLLM, "ainvoke", mock_llm_invoke)


# Pytest markers
def pytest_configure(config):
    """Configure custom markers."""
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )
    config.addinivalue_line(
        "markers", "requires_api: marks tests that require real API credentials"
    )
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests"
    )
