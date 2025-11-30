# Руководство по тестированию

## Обзор

Проект включает comprehensive test suite с unit и integration тестами для всех основных компонентов.

## Установка зависимостей

```bash
# Установить все зависимости включая тестовые
pip install -r requirements.txt

# Тестовые зависимости:
# - pytest>=7.0.0
# - pytest-asyncio>=0.21.0
# - pytest-aiohttp>=1.0.0
# - pytest-cov>=4.0.0
# - faker>=20.0.0
```

## Структура тестов

```
tests/
├── conftest.py              # Общие fixtures для всех тестов
├── test_database.py         # Тесты database layer (Repository, CRUD)
├── test_webhook_server.py   # Тесты webhook HTTP server
├── test_debouncer.py        # Тесты event debouncer
├── test_alias_generator.py  # Тесты генерации алиасов организаций
├── test_chunker.py          # Тесты разбиения документов на чанки
└── test_rate_limiter.py     # Тесты rate limiting и exponential backoff
```

## Запуск тестов

### Все тесты

```bash
# Запустить все тесты
pytest

# С подробным выводом
pytest -v

# С выводом print statements
pytest -v -s

# Остановиться на первой ошибке
pytest -x

# Запустить конкретное количество тестов параллельно
pytest -n 4  # требует pytest-xdist
```

### Конкретные test suites

```bash
# Database тесты
pytest tests/test_database.py -v

# Webhook тесты
pytest tests/test_webhook_server.py -v

# Debouncer тесты
pytest tests/test_debouncer.py -v

# Rate limiter тесты
pytest tests/test_rate_limiter.py -v

# Alias generator тесты
pytest tests/test_alias_generator.py -v

# Chunker тесты
pytest tests/test_chunker.py -v
```

### Конкретные тесты

```bash
# Запустить один тест по имени
pytest tests/test_database.py::test_create_organization -v

# Запустить тесты по pattern
pytest -k "alias" -v  # Все тесты содержащие "alias"
pytest -k "webhook or debouncer" -v  # Webhook ИЛИ debouncer тесты
```

### Маркеры

```bash
# Только async тесты
pytest -m asyncio -v

# Исключить медленные тесты (если помечены @pytest.mark.slow)
pytest -m "not slow" -v
```

## Code Coverage

### Генерация отчета о покрытии

```bash
# Базовый coverage report
pytest --cov=src

# Coverage с HTML отчетом
pytest --cov=src --cov-report=html

# Открыть HTML отчет
open htmlcov/index.html  # macOS
xdg-open htmlcov/index.html  # Linux

# Coverage для конкретного модуля
pytest --cov=src/webhooks tests/test_webhook_server.py tests/test_debouncer.py

# Coverage с упущенными строками
pytest --cov=src --cov-report=term-missing
```

### Минимальный coverage threshold

```bash
# Провалить тесты если coverage < 80%
pytest --cov=src --cov-fail-under=80
```

### Конфигурация coverage (.coveragerc)

Создайте файл `.coveragerc`:

```ini
[run]
source = src
omit =
    */tests/*
    */venv/*
    */__pycache__/*
    */site-packages/*

[report]
exclude_lines =
    pragma: no cover
    def __repr__
    raise AssertionError
    raise NotImplementedError
    if __name__ == .__main__.:
    if TYPE_CHECKING:
    @abstractmethod
```

## Fixtures

### Основные fixtures (conftest.py)

#### test_db
```python
@pytest.fixture
async def test_db():
    """Создает временную test database."""
    # Используется SQLite in-memory
    # Автоматически очищается после каждого теста
```

**Использование:**
```python
@pytest.mark.asyncio
async def test_something(test_db):
    result = await OrganizationRepository.create_organization(
        test_db, canonical_name="Test Org"
    )
    assert result.id is not None
```

#### sample_organization
```python
@pytest.fixture
def sample_organization():
    """Возвращает тестовые данные организации."""
    return {
        "canonical_name": "ООО Тестовая Компания",
        "responsible_person": "Иванов И.И."
    }
```

#### sample_contract
```python
@pytest.fixture
def sample_contract():
    """Возвращает тестовые данные контракта."""
    return {
        "contract_number": "TEST-2024-001",
        "document_type": "SERVICE_CONTRACT",
        "amount": 1500000.00
    }
```

#### sample_doc_text
```python
@pytest.fixture
def sample_doc_text():
    """Возвращает пример текста юридического документа."""
    # Реалистичный текст договора для тестирования chunker
```

#### sample_webhook_event
```python
@pytest.fixture
def sample_webhook_event():
    """Возвращает пример webhook события."""
    return {
        "event_type": "spreadsheet_update",
        "resource_id": "test_spreadsheet_123",
        "metadata": {...}
    }
```

### Использование aiohttp fixtures

Для webhook server тестов:

```python
@pytest.mark.asyncio
async def test_webhook_endpoint(aiohttp_client):
    """aiohttp_client предоставляется pytest-aiohttp."""
    server = WebhookServer()
    client = await aiohttp_client(server.app)

    response = await client.post("/webhook", json=data)
    assert response.status == 200
```

## Описание test suites

### test_database.py

Тестирует database layer (SQLAlchemy models и repositories).

**10 тестов:**
- ✅ `test_create_organization` - создание организации
- ✅ `test_get_organization_by_id` - поиск по ID
- ✅ `test_get_organization_by_name` - поиск по canonical name
- ✅ `test_add_aliases` - добавление алиасов
- ✅ `test_create_contract` - создание контракта
- ✅ `test_get_contracts_by_organization` - получение всех контрактов организации
- ✅ `test_update_contract_text` - обновление full_text контракта
- ✅ `test_mark_contract_indexed` - маркировка контракта как индексированного
- ✅ `test_get_unindexed_contracts` - получение неиндексированных контрактов

**Запуск:**
```bash
pytest tests/test_database.py -v
```

**Пример теста:**
```python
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
```

### test_webhook_server.py

Тестирует HTTP webhook server (aiohttp).

**8 тестов:**
- ✅ `test_webhook_server_initialization` - инициализация сервера
- ✅ `test_webhook_health_endpoint` - GET /webhook/health
- ✅ `test_webhook_status_endpoint` - GET /webhook/status
- ✅ `test_webhook_post_valid_event` - POST с валидным событием
- ✅ `test_webhook_post_invalid_json` - POST с невалидным JSON
- ✅ `test_webhook_post_missing_fields` - POST без обязательных полей
- ✅ `test_webhook_post_unknown_event_type` - POST с неизвестным типом
- ✅ `test_webhook_multiple_events_same_resource` - множественные события (debouncing)

**Запуск:**
```bash
pytest tests/test_webhook_server.py -v
```

**Пример теста:**
```python
@pytest.mark.asyncio
async def test_webhook_post_valid_event(aiohttp_client, sample_webhook_event):
    """Test POST webhook with valid event."""
    server = WebhookServer()
    client = await aiohttp_client(server.app)

    response = await client.post("/webhook", json=sample_webhook_event)

    assert response.status == 200
    data = await response.json()
    assert data["status"] == "success"
```

### test_debouncer.py

Тестирует event debouncer для группировки событий.

**8 тестов:**
- ✅ `test_debouncer_initialization` - инициализация
- ✅ `test_debouncer_single_event` - одно событие
- ✅ `test_debouncer_multiple_events_same_resource` - множественные события (сброс таймера)
- ✅ `test_debouncer_multiple_resources` - разные ресурсы одновременно
- ✅ `test_debouncer_cancel_event` - отмена события
- ✅ `test_debouncer_get_pending_events` - получение списка pending
- ✅ `test_debouncer_event_count` - подсчет количества событий
- ✅ `test_debouncer_callback_exception` - обработка исключений в callback

**Запуск:**
```bash
pytest tests/test_debouncer.py -v
```

**Пример теста:**
```python
@pytest.mark.asyncio
async def test_debouncer_multiple_events_same_resource():
    """Test that multiple events for same resource reset timer."""
    debouncer = EventDebouncer(debounce_seconds=1)
    callback_count = 0

    async def test_callback(resource_id, metadata):
        nonlocal callback_count
        callback_count += 1

    # First event
    await debouncer.schedule_event(...)
    await asyncio.sleep(0.5)

    # Second event (resets timer!)
    await debouncer.schedule_event(...)
    await asyncio.sleep(1.2)

    # Callback called only once
    assert callback_count == 1
```

### test_rate_limiter.py

Тестирует rate limiting с exponential backoff.

**6 тестов:**
- ✅ `test_rate_limiter_initialization` - инициализация
- ✅ `test_execute_with_retry_success` - успешное выполнение
- ✅ `test_exponential_backoff` - экспоненциальная задержка
- ✅ `test_rate_limit_detection` - обнаружение 429 ошибок
- ✅ `test_max_retries_exceeded` - превышение max_retries
- ✅ `test_non_rate_limit_error` - немедленный проброс других ошибок

**Запуск:**
```bash
pytest tests/test_rate_limiter.py -v
```

**Пример теста:**
```python
@pytest.mark.asyncio
async def test_exponential_backoff():
    """Test exponential backoff calculation."""
    limiter = GeminiRateLimiter(requests_per_minute=60, base_delay=1.0)

    # Simulate rate limit errors
    attempt = 0
    async def failing_func():
        nonlocal attempt
        attempt += 1
        if attempt < 3:
            raise Exception("429 Too Many Requests")
        return "success"

    result = await limiter.execute_with_retry(failing_func)
    assert result == "success"
    assert attempt == 3
```

### test_alias_generator.py

Тестирует генерацию алиасов для организаций.

**10 тестов:**
- ✅ `test_alias_generator_basic` - базовая генерация
- ✅ `test_alias_generator_original_name` - оригинальное имя включено
- ✅ `test_alias_generator_without_legal_form` - без "ООО", "ПАО" и т.д.
- ✅ `test_alias_generator_transliteration` - транслитерация кириллицы
- ✅ `test_alias_generator_abbreviation` - аббревиатуры ("ткк")
- ✅ `test_alias_generator_normalized` - нормализация (lowercase, без спецсимволов)
- ✅ `test_alias_generator_no_spaces` - вариант без пробелов
- ✅ `test_alias_generator_individual_words` - отдельные значимые слова
- ✅ `test_alias_generator_strip_legal_form` - удаление юр. форм
- ✅ `test_alias_generator_min_length_filter` - фильтрация коротких алиасов
- ✅ `test_alias_generator_cyrillic` - работа с кириллицей

**Запуск:**
```bash
pytest tests/test_alias_generator.py -v
```

**Пример теста:**
```python
def test_alias_generator_transliteration():
    """Test transliteration."""
    generator = AliasGenerator()
    aliases = generator.generate_aliases("ООО Страйкпланет")

    alias_texts = [a[0].lower() for a in aliases]

    # Should have Latin transliteration
    assert any("strikeplanet" in a or "strayplanet" in a for a in alias_texts)
```

### test_chunker.py

Тестирует разбиение документов на чанки.

**9 тестов:**
- ✅ `test_chunker_initialization` - инициализация с defaults
- ✅ `test_chunker_custom_parameters` - кастомные параметры
- ✅ `test_chunk_document_basic` - базовое разбиение
- ✅ `test_chunk_document_section_detection` - определение разделов
- ✅ `test_chunk_document_min_size` - фильтрация слишком коротких
- ✅ `test_chunk_document_empty` - пустой документ
- ✅ `test_extract_section_hint` - извлечение section hints
- ✅ `test_chunk_large_section` - разбиение больших секций
- ✅ `test_chunk_indices` - последовательность индексов

**Запуск:**
```bash
pytest tests/test_chunker.py -v
```

**Пример теста:**
```python
def test_chunk_document_section_detection(sample_doc_text):
    """Test that sections are properly detected."""
    chunker = LegalDocumentChunker()
    chunks = chunker.chunk_document(sample_doc_text, "TEST-001")

    section_hints = [c.get("section_hint") for c in chunks if c.get("section_hint")]
    assert len(section_hints) > 0

    # Should detect "1. ПРЕДМЕТ ДОГОВОРА", "2. УСЛОВИЯ ОПЛАТЫ", etc.
    assert any("ПРЕДМЕТ" in str(hint) for hint in section_hints)
```

## Continuous Integration (CI)

### GitHub Actions

Создайте `.github/workflows/tests.yml`:

```yaml
name: Tests

on:
  push:
    branches: [ main, develop ]
  pull_request:
    branches: [ main, develop ]

jobs:
  test:
    runs-on: ubuntu-latest

    strategy:
      matrix:
        python-version: ['3.10', '3.11']

    steps:
    - uses: actions/checkout@v3

    - name: Set up Python ${{ matrix.python-version }}
      uses: actions/setup-python@v4
      with:
        python-version: ${{ matrix.python-version }}

    - name: Install dependencies
      run: |
        python -m pip install --upgrade pip
        pip install -r requirements.txt

    - name: Run tests with coverage
      run: |
        pytest --cov=src --cov-report=xml --cov-report=term

    - name: Upload coverage to Codecov
      uses: codecov/codecov-action@v3
      with:
        file: ./coverage.xml
        fail_ci_if_error: true
```

### GitLab CI

Создайте `.gitlab-ci.yml`:

```yaml
image: python:3.11

stages:
  - test

test:
  stage: test
  before_script:
    - pip install -r requirements.txt
  script:
    - pytest --cov=src --cov-report=term --cov-report=html
  coverage: '/TOTAL.*\s+(\d+%)$/'
  artifacts:
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage.xml
    paths:
      - htmlcov/
```

## Debugging тестов

### Использование pdb

```python
def test_something():
    import pdb; pdb.set_trace()  # Точка останова
    result = function_to_test()
    assert result == expected
```

Запуск:
```bash
pytest -s tests/test_file.py::test_something
```

### Использование pytest --pdb

```bash
# Автоматически открыть debugger при ошибке
pytest --pdb

# Открыть debugger при первой ошибке
pytest -x --pdb
```

### Логирование в тестах

```python
import logging

def test_with_logging(caplog):
    """caplog - встроенный pytest fixture."""
    with caplog.at_level(logging.INFO):
        function_that_logs()

    assert "Expected log message" in caplog.text
```

## Best Practices

### ✅ Рекомендуется

1. **Изолированные тесты**
   ```python
   # Каждый тест должен работать независимо
   @pytest.mark.asyncio
   async def test_isolated(test_db):  # Свежая БД для каждого теста
       ...
   ```

2. **Описательные имена**
   ```python
   # Хорошо
   def test_create_organization_with_valid_data():
       ...

   # Плохо
   def test_1():
       ...
   ```

3. **Arrange-Act-Assert pattern**
   ```python
   def test_something():
       # Arrange - подготовка
       data = {"key": "value"}

       # Act - действие
       result = process(data)

       # Assert - проверка
       assert result == expected
   ```

4. **Использовать fixtures для общих данных**
   ```python
   @pytest.fixture
   def common_test_data():
       return {...}

   def test_a(common_test_data):
       ...

   def test_b(common_test_data):
       ...
   ```

### ❌ Не рекомендуется

1. **Тесты зависящие друг от друга**
   ```python
   # ПЛОХО
   def test_step_1():
       global result
       result = create_something()

   def test_step_2():  # Зависит от test_step_1!
       assert result.is_valid()
   ```

2. **Множественные assertions без контекста**
   ```python
   # ПЛОХО
   def test_many_things():
       assert a == 1
       assert b == 2
       assert c == 3  # Какой именно упал?

   # ХОРОШО
   def test_many_things():
       assert a == 1, "Value 'a' should be 1"
       assert b == 2, "Value 'b' should be 2"
       assert c == 3, "Value 'c' should be 3"
   ```

3. **Тестирование implementation details**
   ```python
   # ПЛОХО - тестирует внутреннюю реализацию
   def test_internal_method():
       obj = MyClass()
       assert obj._internal_counter == 0

   # ХОРОШО - тестирует публичный API
   def test_public_behavior():
       obj = MyClass()
       assert obj.get_count() == 0
   ```

## Статистика покрытия

Целевые значения coverage:

| Модуль | Текущий Coverage | Цель |
|--------|------------------|------|
| src/webhooks/ | ~95% | 90%+ |
| src/utils/rate_limiter.py | ~90% | 85%+ |
| src/indexing/ | ~80% | 80%+ |
| src/database/ | ~85% | 85%+ |
| **Общий** | **~85%** | **80%+** |

## Полезные команды

```bash
# Запустить только быстрые тесты
pytest -m "not slow"

# Показать самые медленные 10 тестов
pytest --durations=10

# Запустить тесты параллельно (требует pytest-xdist)
pytest -n auto

# Генерировать JUnit XML отчет (для CI)
pytest --junitxml=junit.xml

# Запустить с профилированием
pytest --profile

# Показать все доступные fixtures
pytest --fixtures

# Показать все доступные markers
pytest --markers

# Dry run (собрать тесты без выполнения)
pytest --collect-only
```

## Добавление новых тестов

### Шаблон unit теста

```python
"""
Tests for YourModule
"""

import pytest
from src.your_module import YourClass


def test_your_function_basic():
    """Test basic functionality."""
    result = your_function(input_data)
    assert result == expected


@pytest.mark.asyncio
async def test_your_async_function():
    """Test async functionality."""
    result = await your_async_function()
    assert result is not None


@pytest.fixture
def your_test_fixture():
    """Fixture for your tests."""
    return {"test": "data"}


def test_with_fixture(your_test_fixture):
    """Test using custom fixture."""
    assert your_test_fixture["test"] == "data"
```

### Шаблон integration теста

```python
"""
Integration tests for YourFeature
"""

import pytest


@pytest.mark.asyncio
async def test_full_workflow(test_db):
    """Test complete workflow."""
    # Create
    entity = await create_entity(test_db, data)
    assert entity.id is not None

    # Read
    retrieved = await get_entity(test_db, entity.id)
    assert retrieved.id == entity.id

    # Update
    updated = await update_entity(test_db, entity.id, new_data)
    assert updated.field == new_data["field"]

    # Delete
    deleted = await delete_entity(test_db, entity.id)
    assert deleted is True
```

## Дополнительные ресурсы

- [pytest документация](https://docs.pytest.org/)
- [pytest-asyncio](https://pytest-asyncio.readthedocs.io/)
- [pytest-aiohttp](https://pytest-aiohttp.readthedocs.io/)
- [pytest-cov](https://pytest-cov.readthedocs.io/)
- Исходный код тестов: `tests/`
- Fixtures: `tests/conftest.py`
