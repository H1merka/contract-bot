# Исправление маппинга колонок Google Sheets

## Проблема (решена 2025-12-01)

При индексации договоров возникала ошибка:
```
WARNING | Could not extract document ID from: р.31 500
ERROR   | Invalid document URL: р.31 500
```

**Причина:** Маппинг колонок в коде не соответствовал реальной структуре таблицы Google Sheets.

## Реальная структура таблицы

| Колонка | Название | Описание |
|---------|----------|----------|
| 0 | Название организации | organization_name |
| 1 | Ответственный | responsible_person |
| 2 | Тип документа | document_type |
| 3 | Номер | contract_number |
| 4 | Дата | contract_date |
| 5 | Доп. Согл. к какому договору | parent_contract_number |
| 6 | Тип услуги | service_type |
| 7 | Статус документа | status |
| 8 | Носитель | carrier |
| 9 | сумма (руб) | amount |
| **10** | **Ссылка на документ** | **google_doc_url** ⚠️ |
| 11 | Срок действия | validity_period |
| 12 | Пролонгация | prolongation |
| 13 | Папка/Источник | folder_source |
| 14 | СКАН | scan_url |
| 15 | Дата подписания | signing_date |
| 16 | Коментарии | comments |
| 17 | Проект | project |
| 18 | Перенос сроков конечной даты | (не используется) |

## Что было исправлено

### 1. Диагностический скрипт

Создан `scripts/diagnose_sheets_structure.py`:
- Выводит структуру таблицы с индексами
- Сравнивает ожидаемую и реальную структуру
- Помогает выявить несоответствия

**Запуск:**
```bash
source venv/bin/activate
python scripts/diagnose_sheets_structure.py
```

### 2. Исправление маппинга (src/google_api/sheets.py)

**Было:**
```python
"google_doc_url": get_cell(9, "").strip() or None,  # НЕПРАВИЛЬНО
```

**Стало:**
```python
"google_doc_url": get_cell(10, "").strip() or None,  # ПРАВИЛЬНО
```

**Все изменения:**
- organization_name: 3 → **0**
- responsible_person: 17 → **1**
- document_type: 0 → **2**
- contract_number: 1 → **3**
- contract_date: 2 → **4**
- google_doc_url: 9 → **10** ← **КРИТИЧНО!**
- (и все остальные колонки сдвинуты соответственно)

### 3. Валидация структуры таблицы

Добавлена функция `validate_sheet_structure()`:
- Проверяет критические колонки (0, 3, 10)
- Выводит предупреждение при несоответствии
- Помогает выявить изменения в структуре

### 4. Улучшенное логирование

Теперь при индексации выводится:
```
✅ Indexing completed in 3.5s:
   📄 Contracts: 217/217
   📝 Texts extracted: 180 (failed: 37)
   🔍 Indexed: 180 contracts with 1523 chunks
   ⚠️  Errors: 0
```

**Новая информация:**
- Сколько текстов извлечено из Google Docs
- Сколько не удалось извлечь
- Сколько контрактов проиндексировано
- Общее количество чанков

## Инструкция по переиндексации

После исправления необходимо переиндексировать все данные:

### Шаг 1: Запустить бота (если не запущен)

```bash
cd /opt/contract-rag-bot
source venv/bin/activate
python -m src.main
```

### Шаг 2: Переиндексировать данные

В Telegram боте выполните команды:

1. **Очистить старые данные** (опционально, но рекомендуется):
   ```
   /reset
   ```
   Подтвердите очистку кнопкой "✅ Да, очистить всё"

2. **Запустить индексацию:**
   ```
   /reindex
   ```

### Шаг 3: Проверить результат

В логах должно быть:
```
✅ Indexing completed in X.Xs:
   📄 Contracts: XXX/XXX
   📝 Texts extracted: XXX (failed: YYY)
   🔍 Indexed: XXX contracts with ZZZZ chunks
```

**Ожидаемый результат:**
- ❌ **НЕ должно** быть ошибок вида: `Invalid document URL: р.31 500`
- ✅ **Должны** извлекаться тексты из Google Docs
- ✅ **Должны** создаваться чанки для векторного поиска

### Шаг 4: Проверить работу RAG

Протестируйте бота:
```
1. Введите название организации: "Посейдон"
2. Выберите организацию из списка
3. Задайте вопрос: "Какие условия оплаты?"
```

**Ожидаемый результат:**
- Бот находит организацию ✅
- Бот отвечает на вопрос с указанием источника ✅
- В ответе есть ссылка на пункт договора ✅

## Что делать если проблема повторится

### 1. Проверить структуру таблицы

```bash
python scripts/diagnose_sheets_structure.py
```

Сравните вывод с ожидаемой структурой выше.

### 2. Обновить маппинг

Если структура таблицы изменилась:
1. Обновите индексы в `src/google_api/sheets.py:132-150`
2. Обновите валидацию в `src/google_api/sheets.py:176-180`
3. Запустите `/reindex`

### 3. Проверить логи

При индексации смотрите на:
- Количество извлеченных текстов (должно быть > 0)
- Количество проиндексированных чанков (должно быть > 0)
- Наличие ошибок "Invalid document URL"

## Полезные команды

```bash
# Диагностика структуры таблицы
python scripts/diagnose_sheets_structure.py

# Запуск бота
python -m src.main

# Запуск тестов
pytest tests/test_chunker.py -v
pytest tests/test_alias_generator.py -v
```

## Изменения в коде

**Файлы изменены:**
- `src/google_api/sheets.py` - исправлен маппинг колонок + добавлена валидация
- `src/indexing/pipeline.py` - улучшено логирование статистики
- `scripts/diagnose_sheets_structure.py` - новый диагностический скрипт

**Коммит:**
```bash
git add src/google_api/sheets.py src/indexing/pipeline.py scripts/
git commit -m "fix: correct Google Sheets column mapping

- Fix google_doc_url column index (9 → 10)
- Update all column indices to match actual table structure
- Add sheet structure validation
- Improve indexing logging with detailed statistics
- Add diagnostic script for structure analysis

Fixes issue where amounts were parsed as document URLs,
preventing text extraction from Google Docs.
"
```

## Дополнительная информация

- **Дата исправления:** 2025-12-01
- **Версия:** 1.1.1
- **Affected components:** Google Sheets parser, indexing pipeline
- **Breaking changes:** None (backward compatible)

---

**Статус:** ✅ Исправлено
**Тестирование:** Требуется переиндексация для проверки
