# Руководство по тестированию

## Содержание

- [Типы тестов](#типы-тестов)
- [Запуск автотестов](#запуск-автотестов)
- [Ручное тестирование](#ручное-тестирование)
- [Тестирование компонентов](#тестирование-компонентов)
- [Continuous Integration](#continuous-integration)

## Типы тестов

### Автоматические тесты (`tests/autotests/`)

Полностью автоматизированные unit и integration тесты:
- `test_database.py` - БД и репозиторий
- `test_chunker.py` - чанкинг документов
- `test_rate_limiter.py` - rate limiting
- `test_transliteration.py` - транслитерация
- `test_soft_delete.py` - soft delete

### Ручные тесты (`tests/scripts/`)

Скрипты для ручного запуска и диагностики:
- `test_indexing.py` - тестирование индексации
- `test_search.py` - проверка поиска
- `test_rag.py` - проверка RAG
- `test_webhooks.py` - тестирование webhooks
- `diagnose_system.py` - диагностика системы

## Запуск автотестов

### Установка зависимостей

```bash
pip install pytest pytest-asyncio pytest-cov
```

### Запуск всех тестов

```bash
# Запуск всех тестов
pytest tests/autotests/

# С выводом покрытия
pytest tests/autotests/ --cov=src --cov-report=html

# Подробный вывод
pytest tests/autotests/ -v

# Остановка на первой ошибке
pytest tests/autotests/ -x
```

### Запуск конкретных тестов

```bash
# Один файл
pytest tests/autotests/test_database.py

# Один тест
pytest tests/autotests/test_database.py::test_create_organization

# Тесты по маркерам
pytest tests/autotests/ -m "not slow"
```

### Параметры pytest

```bash
# Показать print-ы
pytest tests/autotests/ -s

# Показать локальные переменные при ошибке
pytest tests/autotests/ -l

# Параллельный запуск (требует pytest-xdist)
pip install pytest-xdist
pytest tests/autotests/ -n auto
```

## Ручное тестирование

### 1. Тестирование индексации

```bash
cd /opt/contract-rag-bot
source venv/bin/activate

# Полная индексация
python tests/scripts/test_indexing.py --full

# Инкрементальная индексация (по строкам)
python tests/scripts/test_indexing.py --rows A5:K10

# С подробным выводом
python tests/scripts/test_indexing.py --full --verbose
```

### 2. Тестирование поиска

```bash
# Поиск организации
python tests/scripts/test_search.py --org "Страйкпланет"

# Поиск по контрактам
python tests/scripts/test_search.py --contract "условия оплаты" --org-id 1

# Показать топ-10 результатов
python tests/scripts/test_search.py --org "Страйкпланет" --top 10
```

### 3. Тестирование RAG

```bash
# Тест ответа на вопрос
python tests/scripts/test_rag.py \
  --org-id 1 \
  --question "Какие условия оплаты?"

# С классификацией интента
python tests/scripts/test_rag.py \
  --org-id 1 \
  --question "Какие условия оплаты?" \
  --enable-intent
```

### 4. Тестирование webhooks

```bash
# Отправить тестовый webhook
python tests/scripts/test_webhooks.py --event spreadsheet_update

# С аутентификацией
python tests/scripts/test_webhooks.py \
  --event spreadsheet_update \
  --token "your_secret_token"

# Проверить статус
python tests/scripts/test_webhooks.py --status
```

### 5. Диагностика системы

```bash
# Полная диагностика
python tests/scripts/diagnose_system.py

# Только определенные проверки
python tests/scripts/diagnose_system.py --check database
python tests/scripts/diagnose_system.py --check vector_store
python tests/scripts/diagnose_system.py --check api
```

## Тестирование компонентов

### База данных

```bash
# Запустить тесты БД
pytest tests/autotests/test_database.py -v

# Проверить целостность БД
sqlite3 data/contracts.db "PRAGMA integrity_check;"

# Показать статистику
sqlite3 data/contracts.db <<EOF
SELECT 'Organizations:', COUNT(*) FROM organizations;
SELECT 'Contracts:', COUNT(*) FROM contracts;
SELECT 'Aliases:', COUNT(*) FROM organization_aliases;
EOF
```

### Vector Store (Qdrant)

```bash
# Проверить коллекции
python -c "
from src.vector_store.client import get_qdrant_client
client = get_qdrant_client()
collections = client.get_collections()
print('Collections:', [c.name for c in collections.collections])
"

# Проверить количество векторов
python -c "
from src.vector_store.client import get_qdrant_client
from src.vector_store.collections import *
client = get_qdrant_client()
print('Organizations:', client.count(ORGANIZATIONS_COLLECTION).count)
print('Chunks:', client.count(CONTRACT_CHUNKS_COLLECTION).count)
"
```

### Chunker

```bash
# Запустить тесты chunker
pytest tests/autotests/test_chunker.py -v

# Протестировать чанкинг документа
python -c "
from src.indexing.chunker import LegalDocumentChunker

text = '''
1. ПРЕДМЕТ ДОГОВОРА
1.1. Исполнитель обязуется...
2. УСЛОВИЯ ОПЛАТЫ
2.1. Оплата производится...
'''

chunker = LegalDocumentChunker()
chunks = chunker.chunk_document(text, 'TEST_123')

for chunk in chunks:
    print(f'Section: {chunk[\"section_hint\"]}')
    print(f'Text: {chunk[\"text\"][:100]}...')
    print('---')
"
```

### Rate Limiter

```bash
# Запустить тесты rate limiter
pytest tests/autotests/test_rate_limiter.py -v

# Проверить работу в реальном времени
python tests/scripts/test_rate_limiter_live.py
```

### Gemini API

```bash
# Проверить доступность API
python -c "
import asyncio
from src.rag.embeddings import get_gemini_embeddings

async def test():
    embeddings = get_gemini_embeddings()
    result = await embeddings.embed_query('тест')
    print(f'Embedding dimension: {len(result)}')

asyncio.run(test())
"

# Проверить LLM
python -c "
import asyncio
from src.rag.llm import get_gemini_llm

async def test():
    llm = get_gemini_llm()
    result = await llm.ainvoke('Привет!')
    print(f'Response: {result}')

asyncio.run(test())
"
```

### Google Sheets API

```bash
# Проверить доступ к таблице
python -c "
import asyncio
from src.google_api.sheets import GoogleSheetsClient

async def test():
    client = GoogleSheetsClient()
    data = await client.fetch_all_rows()
    print(f'Rows fetched: {len(data)}')
    if data:
        print(f'First row: {data[0]}')

asyncio.run(test())
"
```

## Continuous Integration

### GitHub Actions пример

```yaml
# .github/workflows/test.yml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest

    steps:
    - uses: actions/checkout@v2

    - name: Set up Python
      uses: actions/setup-python@v2
      with:
        python-version: '3.12'

    - name: Install dependencies
      run: |
        pip install -r requirements.txt
        pip install pytest pytest-asyncio pytest-cov

    - name: Run tests
      run: pytest tests/autotests/ --cov=src
      env:
        # Mock credentials for tests
        TELEGRAM_BOT_TOKEN: test_token
        GOOGLE_API_KEY: test_key
        GOOGLE_SPREADSHEET_ID: test_id
```

## Coverage отчеты

### Генерация HTML отчета

```bash
# Запустить тесты с покрытием
pytest tests/autotests/ --cov=src --cov-report=html

# Открыть отчет
xdg-open htmlcov/index.html  # Linux
open htmlcov/index.html      # macOS
```

### Требования к покрытию

Рекомендуемые уровни покрытия:
- **Критический код** (database, vector_store): 90%+
- **Бизнес-логика** (indexing, rag): 80%+
- **Утилиты** (utils): 70%+
- **Handlers** (bot): 60%+ (сложно тестировать Telegram API)

## Тестирование производительности

### Benchmark индексации

```bash
# Измерить время индексации
time python -c "
import asyncio
from src.indexing.pipeline import run_full_indexing

asyncio.run(run_full_indexing())
"
```

### Профилирование

```bash
# Установить профилировщик
pip install py-spy

# Профилировать процесс
py-spy top -- python -m src.main

# Записать flame graph
py-spy record -o profile.svg -- python tests/scripts/test_indexing.py --full
```

### Memory profiling

```bash
# Установить memory_profiler
pip install memory_profiler

# Профилировать функцию
python -m memory_profiler tests/scripts/test_memory.py
```

## Troubleshooting тестов

### Тесты падают из-за отсутствия credentials

```bash
# Создать .env.test файл
cp .env.example .env.test

# Использовать mock credentials
export TELEGRAM_BOT_TOKEN=test_token
export GOOGLE_API_KEY=test_key
```

### Qdrant connection errors

```bash
# Убедиться что Qdrant хранилище доступно
ls -la data/qdrant_storage/

# Удалить и пересоздать
rm -rf data/qdrant_storage/
python -c "
from src.vector_store.client import get_qdrant_client
get_qdrant_client()
print('Qdrant initialized')
"
```

### SQLite locked errors

```bash
# Закрыть все подключения
pkill -f "python.*src.main"

# Удалить lock файлы
rm -f data/contracts.db-journal
```

## Best Practices

### Написание тестов

```python
import pytest
from src.database.repository import OrganizationRepository

class TestOrganizationRepository:
    """Тесты для OrganizationRepository."""

    @pytest.mark.asyncio
    async def test_create_organization(self):
        """Тест создания организации."""
        # Arrange
        org_name = "ООО Тест"

        # Act
        org = await OrganizationRepository.create_organization(
            session, org_name
        )

        # Assert
        assert org.id is not None
        assert org.canonical_name == org_name

    @pytest.mark.asyncio
    async def test_find_organization_not_found(self):
        """Тест поиска несуществующей организации."""
        # Act
        org = await OrganizationRepository.find_by_name(
            session, "Не существует"
        )

        # Assert
        assert org is None
```

### Fixtures

```python
# conftest.py
import pytest
from src.database.connection import get_session

@pytest.fixture
async def db_session():
    """Создать тестовую БД сессию."""
    async for session in get_session():
        yield session
        await session.rollback()
```

### Маркеры

```python
# Медленный тест
@pytest.mark.slow
async def test_full_indexing():
    ...

# Требует API credentials
@pytest.mark.requires_api
async def test_gemini_api():
    ...

# Запуск только быстрых тестов
pytest -m "not slow"
```

## Контрольный список перед релизом

- [ ] Все автотесты проходят
- [ ] Coverage > 80% для критического кода
- [ ] Ручные тесты выполнены
- [ ] Тест полной индексации пройден
- [ ] Тест RAG ответов пройден
- [ ] Тест webhooks пройден
- [ ] Проверена работа на тестовом окружении
- [ ] Документация обновлена
- [ ] CHANGELOG обновлен
