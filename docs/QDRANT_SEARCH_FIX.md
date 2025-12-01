# Qdrant Search Fix Documentation

## Проблема

При попытке поиска организаций и вопросов о контрактах возникали следующие ошибки:

### Симптом 1: Поиск организаций не работал
```
ERROR | src.vector_store.search | Organization search failed: 'QdrantClient' object has no attribute 'search'
```

Пользователи видели сообщение:
```
Организация «ООО БИТТЕХ» не найдена.
```

### Симптом 2: RAG не находил информацию в контрактах
```
По организации «ООО БИТТЕХ» не найдено релевантной информации в договорах.
```

Хотя индексация проходила успешно (223 контракта, 3915 чанков, включая 63 чанка для БИТТЕХ).

## Корневая причина

Ошибка возникала из-за использования **устаревшего API метода** в Qdrant Client embedded режиме:

1. **Метод `.search()` не существует** в embedded режиме Qdrant Client 1.7+
2. Правильный метод: **`.query_points()`**
3. Функции `search_organization()` и `search_contract_chunks()` использовали неправильный метод
4. Это приводило к `AttributeError` и возврату пустых результатов `[]`

## Решение

### 1. ✅ ИСПРАВЛЕНО: Заменен метод `.search()` на `.query_points()`

**Файл:** `src/vector_store/search.py`

**Изменения в функции `search_organization()`:**
```python
# ❌ СТАРЫЙ КОД (НЕ РАБОТАЕТ):
results = client.search(
    collection_name=ORGANIZATIONS_COLLECTION,
    query_vector=query_vector,
    limit=top_k,
    score_threshold=score_threshold
)

for hit in results:
    matches.append({...})

# ✅ НОВЫЙ КОД (РАБОТАЕТ):
results = client.query_points(
    collection_name=ORGANIZATIONS_COLLECTION,
    query=query_vector,  # query_vector → query
    limit=top_k,
    score_threshold=score_threshold
)

for hit in results.points:  # results → results.points
    matches.append({...})
```

**Изменения в функции `search_contract_chunks()`:**
```python
# ❌ СТАРЫЙ КОД:
results = client.search(
    collection_name=CONTRACT_CHUNKS_COLLECTION,
    query_vector=query_vector,
    query_filter=organization_filter,
    limit=top_k,
    score_threshold=score_threshold
)

# ✅ НОВЫЙ КОД:
results = client.query_points(
    collection_name=CONTRACT_CHUNKS_COLLECTION,
    query=query_vector,  # query_vector → query
    query_filter=organization_filter,  # Остается как есть
    limit=top_k,
    score_threshold=score_threshold
)

# И обновлена обработка результатов:
for hit in results.points:  # results → results.points
```

### 2. Добавлен SQL fallback в `src/bot/handlers/organization.py`

**Изменения:**
- При ошибке vector search автоматически используется SQL поиск через `OrganizationRepository.search_by_alias()`
- Пользователь всегда получает результаты, даже если Qdrant не работает
- Добавлено логирование источника результатов (vector/SQL)

**Логика:**
1. Попытка vector search через Qdrant
2. При ошибке/отсутствии результатов → SQL fallback
3. Результаты конвертируются в единый формат
4. Пользователь видит результаты независимо от источника

### 3. Улучшено логирование индексации в `src/indexing/pipeline.py`

**Добавлено:**
- Счётчик созданных организаций (`organizations_created`)
- Счётчик проиндексированных организаций в Qdrant (`organizations_indexed`)
- Детальный вывод в логах:
  ```
  🏢 Organizations: 99 created, 99 indexed in Qdrant
  📄 Contracts: 223/223
  📝 Texts extracted: 217 (failed: 3)
  🔍 Indexed: 99 contracts with 3915 chunks
  ```

### 4. Добавлены debug инструменты в `src/vector_store/client.py`

**Новые функции:**
- `get_all_collections_info()` - информация обо всех коллекциях
- `debug_qdrant_client()` - полная диагностика Qdrant client

**Новая admin команда:** `/debug`

Показывает:
- Тип Qdrant client
- Доступные методы (search, upsert, delete, etc.)
- Статус всех коллекций
- Количество points и vectors в каждой коллекции

## Тестирование

### Тестовый скрипт

Обновлен скрипт `scripts/test_qdrant_search.py` для проверки исправлений:

```bash
python scripts/test_qdrant_search.py
```

**Результаты тестирования (после исправлений):**
```
✅ query_points method available
✅ Found 5 BITTECH results:
   1. ООО БИТТЕХ (ID: 11, score: 0.915)
   2. ООО Client C (ID: 8, score: 0.661)
   3. ООО Техноплюс (ID: 25, score: 0.654)
   ...
```

### Тест RAG поиска чанков

**Вопрос:** "Какие условия оплаты?"
**Организация:** БИТТЕХ (ID: 11)

**Результат:**
```
✅ Found 5 relevant chunks:
1. Contract: 25-04-DEV-DP, Score: 0.748
   "Порядок расчетов указывается Календарном плане..."
2. Contract: 25-04-DEV-DP, Score: 0.739
   "СТОИМОСТЬ РАБОТ, ПОРЯДОК РАСЧЕТОВ..."
...
```

Проверяет:
1. ✅ Инициализацию Qdrant client
2. ✅ Доступность метода `query_points`
3. ✅ Статус коллекций
4. ✅ Поиск организаций через vector search
5. ✅ Поиск чанков контрактов с фильтрацией
6. ✅ RAG pipeline полностью работает

### Через Telegram бота

**Для админов:**
```
/debug - показать статус Qdrant и коллекций
/reindex - переиндексация с улучшенным логированием
```

**Для пользователей:**
```
Поиск организации теперь работает через SQL fallback
даже если vector search недоступен
```

## Использование

### После перезапуска бота

1. **Проверить статус Qdrant:**
   ```
   /debug
   ```

   Должно показать:
   - ✅ search method available
   - Organizations collection с N points
   - Contract_chunks collection с N points

2. **Переиндексировать если нужно:**
   ```
   /reindex
   ```

   В логах будет видно:
   ```
   🏢 Organizations: X created, Y indexed in Qdrant
   ```

3. **Тестовый поиск:**
   ```
   ООО Фридом
   ```

   Должен найти организацию через:
   - Vector search (если Qdrant работает)
   - SQL fallback (если Qdrant не работает)

## Преимущества

1. **Надёжность:** Бот работает даже при проблемах с Qdrant
2. **Диагностика:** Команда `/debug` для быстрой проверки
3. **Прозрачность:** Детальные логи индексации
4. **Отказоустойчивость:** Автоматический SQL fallback

## Файлы изменены (Финальная версия - 2025-12-02)

### Основные исправления:
- ✏️ **`src/vector_store/search.py`** - заменен `.search()` на `.query_points()` в обеих функциях
  - `search_organization()`: параметр `query_vector` → `query`, результат `results` → `results.points`
  - `search_contract_chunks()`: параметр `query_vector` → `query`, результат `results` → `results.points`

### Тестирование:
- ✏️ **`scripts/test_qdrant_search.py`** - обновлен для тестирования `query_points`

### Предыдущие улучшения (сохранены):
- ✏️ `src/bot/handlers/organization.py` - SQL fallback (на случай проблем с Qdrant)
- ✏️ `src/indexing/pipeline.py` - улучшенное логирование индексации
- ✏️ `src/vector_store/client.py` - debug функции
- ✏️ `src/bot/handlers/admin.py` - команда `/debug`
- ✏️ `src/main.py` - регистрация команды `/debug`
- ✏️ `README.md` - документация команды `/debug`
- 📝 `docs/QDRANT_SEARCH_FIX.md` - эта документация

## Ключевые различия API

### Qdrant Client 1.7+ (Embedded Mode)

| Старый API (не работает) | Новый API (работает) |
|---------------------------|----------------------|
| `client.search()` | `client.query_points()` |
| `query_vector=...` | `query=...` |
| `for hit in results:` | `for hit in results.points:` |
| ❌ AttributeError | ✅ Работает |

### Методы доступные в embedded режиме:

**Доступны (✅):**
- `query_points()` - основной метод поиска
- `query()` - упрощенный поиск
- `scroll()` - итерация по всем точкам
- `upsert()` - добавление/обновление
- `delete()` - удаление
- `get_collection()` - информация о коллекции
- `get_collections()` - список коллекций

**НЕ доступны (❌):**
- `search()` - старый метод
- `search_points()` - старый метод

## Контакты

Для вопросов по этому fix:
- Проверьте логи при запуске бота
- Используйте `/debug` для диагностики
- Запустите `scripts/test_qdrant_search.py`

## Результаты после исправления

### ✅ Что теперь работает:

1. **Поиск организаций через vector search**
   - Запрос "БИТТЕХ" находит ООО БИТТЕХ с score 0.915
   - SQL fallback больше не нужен (но оставлен для надежности)

2. **RAG ответы на вопросы о контрактах**
   - Вопрос: "Какие условия оплаты?"
   - Результат: 5 релевантных чанков из контракта 25-04-DEV-DP
   - Scores: 0.748, 0.739, 0.719, 0.696, 0.686

3. **Полный workflow в Telegram боте:**
   - Пользователь вводит "БИТТЕХ" → находит организацию
   - Пользователь задает вопрос → получает ответ из контракта
   - Никаких ошибок "не найдено релевантной информации"

### 📊 Проверка работы бота

**До исправления:**
```
❌ Организация «ООО БИТТЕХ» не найдена
❌ По организации не найдено релевантной информации
```

**После исправления:**
```
✅ Найдено организаций: 1
   [Click: ООО БИТТЕХ]

✅ Согласно п. X договора, оплата производится...
   (ответ из контракта 25-04-DEV-DP)
```

---

**Версия:** 2.0 (Final Fix)
**Дата:** 2025-12-02
**Статус:** ✅ Исправлено и полностью протестировано
**Проблема:** `.search()` не существует в embedded Qdrant
**Решение:** Использовать `.query_points()` вместо `.search()`
