# Tests - Тестирование системы

## Структура

```
tests/
├── autotests/           # Автоматические тесты (pytest)
│   ├── conftest.py      # Fixtures и конфигурация
│   ├── test_database.py
│   ├── test_chunker.py
│   ├── test_rate_limiter.py
│   ├── test_transliteration.py
│   └── test_soft_delete.py
│
└── scripts/             # Ручные тесты
    ├── test_indexing.py
    ├── test_search.py
    ├── test_rag.py
    ├── test_webhooks.py
    └── diagnose_system.py
```

## Автоматические тесты (autotests/)

### Запуск

```bash
# Установить pytest
pip install pytest pytest-asyncio pytest-cov

# Запустить все тесты
pytest tests/autotests/ -v

# С покрытием кода
pytest tests/autotests/ --cov=src --cov-report=html

# Конкретный файл
pytest tests/autotests/test_database.py -v

# Один тест
pytest tests/autotests/test_database.py::TestOrganizationRepository::test_create_organization
```

### Доступные тесты

- **test_database.py** - Тесты БД и репозиториев (организации, контракты, алиасы)
- **test_chunker.py** - Тесты чанкинга документов
- **test_rate_limiter.py** - Тесты rate limiting для Gemini API
- **test_transliteration.py** - Тесты транслитерации
- **test_soft_delete.py** - Тесты функциональности мягкого удаления

### Фикстуры (conftest.py)

- `test_db_session` - Временная тестовая БД
- `test_qdrant_storage` - Временное хранилище Qdrant
- `sample_contract_text` - Пример текста договора
- `sample_organization_data` - Пример данных организации
- `sample_contract_data` - Пример данных договора
- `mock_gemini_api` - Mock для Gemini API

## Ручные тесты (scripts/)

### test_indexing.py

Тестирование индексации.

```bash
# Полная индексация
python tests/scripts/test_indexing.py --full

# Инкрементальная (по строкам)
python tests/scripts/test_indexing.py --rows A5:K10

# Тест производительности
python tests/scripts/test_indexing.py --performance

# С подробным выводом
python tests/scripts/test_indexing.py --full --verbose
```

### test_search.py

Тестирование поиска.

```bash
# Поиск организации
python tests/scripts/test_search.py --org "Страйкпланет"

# Поиск по контрактам
python tests/scripts/test_search.py --contract "условия оплаты" --org-id 1

# Полный workflow
python tests/scripts/test_search.py --workflow "Страйкпланет" "условия оплаты"

# Больше результатов
python tests/scripts/test_search.py --org "Страйкпланет" --top 20
```

### test_rag.py

Тестирование RAG ответов.

```bash
# Один вопрос
python tests/scripts/test_rag.py --org-id 1 --question "Какие условия оплаты?"

# С классификацией интента
python tests/scripts/test_rag.py --org-id 1 --question "Срок действия?" --enable-intent

# Несколько вопросов
python tests/scripts/test_rag.py --org-id 1 --multiple-questions

# Тест только интентов
python tests/scripts/test_rag.py --test-intent
```

### test_webhooks.py

Тестирование webhook сервера.

```bash
# Health check
python tests/scripts/test_webhooks.py --health

# Статус
python tests/scripts/test_webhooks.py --status

# Отправить тестовый webhook
python tests/scripts/test_webhooks.py --send spreadsheet_update

# С custom token
python tests/scripts/test_webhooks.py --send spreadsheet_update --token "your_token"

# Custom URL
python tests/scripts/test_webhooks.py --health --url http://example.com:8080
```

### diagnose_system.py

Полная диагностика системы.

```bash
# Проверить все компоненты
python tests/scripts/diagnose_system.py

# Проверить конкретный компонент
python tests/scripts/diagnose_system.py --check database
python tests/scripts/diagnose_system.py --check vector_store
python tests/scripts/diagnose_system.py --check google_apis
python tests/scripts/diagnose_system.py --check gemini_api
```

## Типичные сценарии

### 1. Проверка после развертывания

```bash
# Полная диагностика
python tests/scripts/diagnose_system.py

# Если все OK, тест индексации
python tests/scripts/test_indexing.py --full --verbose
```

### 2. Тестирование новой фичи

```bash
# Автотесты
pytest tests/autotests/ -v

# Ручная проверка
python tests/scripts/test_search.py --workflow "Test" "query"
```

### 3. Отладка проблемы

```bash
# Диагностика конкретного компонента
python tests/scripts/diagnose_system.py --check database

# Подробное тестирование
python tests/scripts/test_indexing.py --rows A5:K5 --verbose
```

### 4. Перед релизом

```bash
# Автотесты с покрытием
pytest tests/autotests/ --cov=src --cov-report=html

# Полная диагностика
python tests/scripts/diagnose_system.py

# Функциональные тесты
python tests/scripts/test_indexing.py --full
python tests/scripts/test_search.py --workflow "Org" "question"
python tests/scripts/test_rag.py --org-id 1 --multiple-questions
```

## Маркеры pytest

```bash
# Быстрые тесты (без медленных)
pytest tests/autotests/ -m "not slow"

# Только интеграционные
pytest tests/autotests/ -m integration

# Без тестов требующих API
pytest tests/autotests/ -m "not requires_api"
```

## Coverage отчеты

```bash
# Генерация HTML отчета
pytest tests/autotests/ --cov=src --cov-report=html

# Открыть отчет
xdg-open htmlcov/index.html  # Linux
open htmlcov/index.html      # macOS

# Terminal отчет
pytest tests/autotests/ --cov=src --cov-report=term-missing
```

## CI/CD Integration

### GitHub Actions пример

```yaml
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
      run: pytest tests/autotests/ --cov=src --cov-report=xml

    - name: Upload coverage
      uses: codecov/codecov-action@v2
```

## Troubleshooting

### Тесты не запускаются

```bash
# Проверить установку pytest
pip install pytest pytest-asyncio

# Проверить PYTHONPATH
export PYTHONPATH=/opt/contract-rag-bot:$PYTHONPATH
```

### Ошибки подключения к БД

```bash
# Удалить тестовые БД
rm -f /tmp/test_*.db

# Проверить права
ls -la data/
```

### Qdrant ошибки

```bash
# Удалить тестовое хранилище
rm -rf /tmp/test_qdrant_*

# Проверить основное хранилище
ls -la data/qdrant_storage/
```

### Gemini API ошибки

```bash
# Проверить API key
echo $GOOGLE_API_KEY

# Или в .env
cat .env | grep GOOGLE_API_KEY

# Использовать mock для тестов
pytest tests/autotests/ --mock-api
```

## Best Practices

1. **Всегда запускать тесты перед коммитом**
   ```bash
   pytest tests/autotests/ -x  # Остановка на первой ошибке
   ```

2. **Использовать verbose для отладки**
   ```bash
   pytest tests/autotests/ -v -s  # Показывать print-ы
   ```

3. **Проверять покрытие**
   ```bash
   pytest tests/autotests/ --cov=src --cov-report=term-missing
   ```

4. **Изолировать тесты**
   - Каждый тест должен быть независимым
   - Использовать fixtures для setup/teardown
   - Не полагаться на порядок выполнения

5. **Mock внешние API**
   - Использовать mock_gemini_api fixture
   - Не делать реальные запросы в автотестах
   - Только в ручных тестах

## Документация

См. также:
- [TESTING.md](../docs/TESTING.md) - Полное руководство по тестированию
- [API.md](../docs/API.md) - API документация
- [DEPLOYMENT.md](../docs/DEPLOYMENT.md) - Развертывание

## Контакты

При проблемах с тестами:
1. Проверить логи: `pytest tests/autotests/ -v -s`
2. Запустить диагностику: `python tests/scripts/diagnose_system.py`
3. См. troubleshooting выше
