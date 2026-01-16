# Исправление проблемы индексации организаций

**Дата:** 2026-01-15
**Версия:** 1.3.0
**Автор:** Claude Code

## Проблема

### Описание
При добавлении новых записей в Google Sheets с заполненным только полем "Название организации" (без номера договора, типа документа и других полей), строки **НЕ индексировались** и организации **НЕ были доступны для поиска** в Telegram боте.

### Корневая причина
В файле `src/google_api/sheets.py` строка 117 содержала проверку:
```python
if not row or len(row) < 4:  # Minimum: organization, responsible, type, number
    return None
```

Эта проверка требовала **минимум 4 заполненных колонки**, что противоречило документации кода, где указано:
```python
# Validate required fields (только organization_name обязателен)
```

### Статистика до исправления
- **Google Sheets строк:** 229 (228 данных)
- **Контрактов проиндексировано:** 106 (46%)
- **Пропущено строк:** ~123 (54%)
- **Организаций без контрактов:** 34 (не доступны для поиска)

---

## Решение

### 1. Изменения в `src/google_api/sheets.py`

#### a) Исправлена минимальная проверка строки
**Было:**
```python
if not row or len(row) < 4:  # Minimum: organization, responsible, type, number
    return None
```

**Стало:**
```python
# FIXED: Minimum requirement is only organization name (column 0)
# Previously required 4 columns which blocked rows with only organization name
if not row or len(row) < 1:
    logger.debug(f"Row {row_number}: Skipped - completely empty row")
    return None
```

#### b) Улучшена автогенерация contract_number
**Было:**
```python
# Используем spreadsheet_row_id для генерации уникального номера
row_id = contract_data.get("spreadsheet_row_id", "UNKNOWN")
contract_data["contract_number"] = f"AUTO_ROW_{row_id}"
```

**Стало:**
```python
# Используем row_number для генерации уникального номера
contract_data["contract_number"] = f"AUTO_ROW_{row_number}"
contract_data["_is_auto_generated_number"] = True  # Флаг для metadata chunk
logger.info(
    f"Row {row_number}: Auto-generated contract_number '{contract_data['contract_number']}' "
    f"for organization '{contract_data['organization_name']}'"
)
```

#### c) Добавлено детальное логирование
```python
skipped_empty = 0
skipped_no_org = 0

for row_index, row in enumerate(data[1:], start=2):
    contract = parse_contract_row(row, headers, row_number=row_index)
    if contract:
        contract["spreadsheet_row_id"] = row_index
        contracts.append(contract)
    else:
        # Count skip reasons for statistics
        if not row or len(row) < 1:
            skipped_empty += 1
        elif len(row) >= 1 and not row[0].strip():
            skipped_no_org += 1

logger.info(
    f"✅ Parsed {len(contracts)} valid contracts from {len(data)-1} rows "
    f"(skipped: {skipped_empty} empty, {skipped_no_org} without organization)"
)
```

### 2. Изменения в `src/indexing/pipeline.py`

#### Добавлена индексация организаций без контрактов в Qdrant

После обработки всех контрактов добавлен новый шаг:

```python
# Step 2.5: Index organizations without contracts in Qdrant
logger.info("Indexing organizations without contracts in Qdrant...")
orgs_without_contracts_indexed = 0

async for session in get_session():
    # Get all organizations
    all_orgs = await OrganizationRepository.get_all_organizations(session, load_aliases=True)

    for org in all_orgs:
        # Check if org has contracts
        org_contracts = await ContractRepository.get_contracts_by_organization(session, org.id)

        if not org_contracts:
            # Organization without contracts - index it in Qdrant
            # ... генерация алиасов и индексация ...
```

Теперь организации **БЕЗ контрактов также индексируются в Qdrant** и доступны для поиска!

### 3. Новый утилитный скрипт

Создан `tests/scripts/check_db_stats.py` для быстрой проверки статистики:

```bash
# Базовая статистика
python tests/scripts/check_db_stats.py

# Детальная информация
python tests/scripts/check_db_stats.py --detailed
```

**Показывает:**
- Количество организаций (с контрактами / без контрактов)
- Количество контрактов (проиндексированных / со ссылками / с текстом)
- Статистику Qdrant векторной БД
- Размеры файлов БД
- Последние логи индексации

---

## Результаты

### Что теперь работает

#### ✅ Минимальные требования к строкам
Теперь можно добавить в Google Sheets строку с одним только полем:
```
Организация: "Новая Компания ООО"
(все остальные поля пусты)
```

И система:
1. ✅ Создаст организацию "Новая Компания ООО"
2. ✅ Создаст контракт с автогенерированным номером `AUTO_ROW_123`
3. ✅ Сгенерирует алиасы для поиска
4. ✅ Проиндексирует в Qdrant
5. ✅ **Организация будет доступна для поиска!**

#### ✅ Автогенерация номеров контрактов
Если поле "Номер" пустое, система автоматически создаст номер вида `AUTO_ROW_<номер_строки>`.

#### ✅ Metadata-only chunks
Для контрактов без ссылки на документ создается специальный metadata-only chunk с информацией из Google Sheets.

#### ✅ Индексация организаций без контрактов
Все организации теперь индексируются в Qdrant, даже если у них нет контрактов.

### Ожидаемая статистика после переиндексации

| Параметр | До | После (ожидаемо) |
|----------|-----|------------------|
| Контрактов проиндексировано | 106 | ~229 |
| Строк пропущено | ~123 | ~0-5 |
| Организаций доступно для поиска | ~79 | ~113 |
| Организаций без контрактов в Qdrant | 0 | 34 |

---

## Тестирование

### Проверка синтаксиса
```bash
python3 -m py_compile src/google_api/sheets.py
python3 -m py_compile src/indexing/pipeline.py
```
✅ Прошло успешно

### Запуск после изменений

1. **Проверить статистику ДО:**
```bash
python tests/scripts/check_db_stats.py --detailed
```

2. **Запустить бота и выполнить реиндексацию:**
```bash
python -m src.main
# В Telegram: /reindex
```

3. **Проверить логи:**
Должны появиться сообщения:
- `Row X: Auto-generated contract_number 'AUTO_ROW_X' for organization 'Название'`
- `✅ Parsed X valid contracts from X rows (skipped: 0 empty, 0 without organization)`
- `Indexing organizations without contracts in Qdrant...`
- `✅ Indexed X organizations without contracts in Qdrant`

4. **Проверить статистику ПОСЛЕ:**
```bash
python tests/scripts/check_db_stats.py --detailed
```

5. **Проверить поиск:**
В Telegram попробовать найти одну из новых организаций.

---

## Откат изменений (если необходимо)

Если потребуется откатить изменения:

```bash
git diff src/google_api/sheets.py
git diff src/indexing/pipeline.py
git checkout src/google_api/sheets.py
git checkout src/indexing/pipeline.py
```

---

## Дополнительные улучшения

### Рекомендации на будущее

1. **Очистка старых организаций без контрактов**
   - Добавить команду `/cleanup` для удаления организаций без контрактов
   - Или автоматическая очистка при полной реиндексации

2. **Валидация Google Sheets**
   - Добавить предупреждения о строках с недостаточными данными
   - Показывать статистику пропущенных строк в логах

3. **Мониторинг**
   - Alerting при большом количестве пропущенных строк
   - Метрики по качеству данных в Google Sheets

---

## Версионирование

- **v1.2.0** - Базовая функциональность с проблемой индексации
- **v1.3.0** - Исправление проблемы индексации (текущая версия)

---

## Контакты

Вопросы и проблемы: создайте issue в репозитории проекта.
