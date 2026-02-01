# Webhooks - Автоматическая переиндексация

## Содержание

- [Обзор](#обзор)
- [Архитектура](#архитектура)
- [Настройка](#настройка)
- [Google Apps Script](#google-apps-script)
- [Типы событий](#типы-событий)
- [Debouncer](#debouncer)
- [Безопасность](#безопасность)
- [Мониторинг](#мониторинг)
- [Troubleshooting](#troubleshooting)

## Обзор

Webhook сервер автоматически переиндексирует контракты при изменениях в Google Sheets или Google Docs.

### Преимущества

✅ Автоматическая синхронизация с Google Sheets
✅ Инкрементальная индексация (только измененные строки)
✅ Debouncing для группировки изменений
✅ Soft delete для удаленных строк
✅ Аутентификация с Bearer token
✅ **🆕 Авто-обнаружение новых листов**
✅ **🆕 Обнаружение изменений структуры (столбцы)**
✅ **🆕 Универсальный парсер для любой структуры**

## Архитектура

```
┌─────────────────┐
│  Google Sheets  │
│  Google Docs    │
└────────┬────────┘
         │ onChange
         ↓
┌─────────────────┐
│  Apps Script    │
│  Trigger        │
└────────┬────────┘
         │ HTTP POST
         ↓
┌─────────────────┐
│ Webhook Server  │  :8080
│  (aiohttp)      │
└────────┬────────┘
         │
         ↓
┌─────────────────┐
│   Debouncer     │  60s window
│  (group events) │
└────────┬────────┘
         │
         ↓
┌─────────────────┐
│ Event Handler   │
│  - spreadsheet  │
│  - document     │
└────────┬────────┘
         │
         ↓
┌─────────────────┐
│   Indexing      │
│  incremental/   │
│  full reindex   │
└─────────────────┘
```

## Настройка

### 1. Включить webhooks

В `.env`:
```env
ENABLE_WEBHOOKS=true
WEBHOOK_PORT=8080
WEBHOOK_DEBOUNCE_SECONDS=60
WEBHOOK_SECRET_TOKEN=your_secret_token_here
```

### 2. Настроить firewall

```bash
# Разрешить порт 8080
sudo ufw allow 8080/tcp

# Или ограничить доступ
sudo ufw allow from YOUR_SERVER_IP to any port 8080 proto tcp
```

### 3. Проверить работу

```bash
# Health check
curl http://localhost:8080/webhook/health

# Статус
curl http://localhost:8080/webhook/status
```

## Google Apps Script

### Установка триггера

1. Откройте Google Sheets
2. Расширения → Apps Script
3. Вставьте код из `scripts/apps_script.gs`
4. Обновите константы `WEBHOOK_URL` и `WEBHOOK_SECRET`
5. Запустите функцию `setupTriggers()` один раз
6. Разрешите доступ при запросе

### Новый скрипт (v2.1.0)

**Файл:** `scripts/apps_script.gs`

**Возможности:**
- ✅ Отслеживание редактирования ячеек (onEditTrigger)
- ✅ Структурные изменения: строки, столбцы, листы (onChangeTrigger)
- ✅ Меню "RAG Bot" для ручных операций
- ✅ Дебаунсинг на стороне клиента
- ✅ Функция trackDeletion() для точного трекинга удалений

### Базовый вариант (только для справки):

```javascript
/**
 * Webhook для Contract RAG Bot
 * Отправляет уведомления о изменениях в таблице
 */

// ========== НАСТРОЙКИ ==========
const WEBHOOK_URL = 'http://YOUR_SERVER_IP:8080/webhook';
const WEBHOOK_SECRET_TOKEN = 'your_secret_token_here';  // Из .env

/**
 * Триггер onChange для Google Sheets
 */
function onSpreadsheetEdit(e) {
  try {
    const sheet = e.source.getActiveSheet();
    const range = e.range;

    // Игнорировать изменения не в целевом листе
    const TARGET_SHEET = 'Contract Registry 2025';
    if (sheet.getName() !== TARGET_SHEET) {
      Logger.log(`Ignoring edit in sheet: ${sheet.getName()}`);
      return;
    }

    // Определить тип операции
    const operation = detectOperation(e);

    // Подготовить payload
    const payload = {
      event_type: 'spreadsheet_update',
      resource_id: e.source.getId(),
      operation: operation,
      metadata: {
        sheet_name: sheet.getName(),
        range: range.getA1Notation(),
        row: range.getRow(),
        column: range.getColumn(),
        num_rows: range.getNumRows(),
        num_columns: range.getNumColumns(),
        timestamp: new Date().toISOString()
      }
    };

    Logger.log('Sending webhook: ' + JSON.stringify(payload));

    // Отправить webhook
    sendWebhook(payload);

  } catch (error) {
    Logger.log('Error in onSpreadsheetEdit: ' + error);
  }
}

/**
 * Определить тип операции (INSERT/UPDATE/DELETE)
 */
function detectOperation(e) {
  // Apps Script не различает INSERT/UPDATE/DELETE надежно
  // Всегда отправляем UPDATE, бэкенд сам определит что делать
  return 'UPDATE';
}

/**
 * Отправить HTTP POST запрос
 */
function sendWebhook(payload) {
  const options = {
    method: 'post',
    contentType: 'application/json',
    headers: {
      'Authorization': 'Bearer ' + WEBHOOK_SECRET_TOKEN
    },
    payload: JSON.stringify(payload),
    muteHttpExceptions: true
  };

  try {
    const response = UrlFetchApp.fetch(WEBHOOK_URL, options);
    const responseCode = response.getResponseCode();
    const responseText = response.getContentText();

    if (responseCode === 200) {
      Logger.log('Webhook sent successfully: ' + responseText);
    } else {
      Logger.log('Webhook failed: ' + responseCode + ' - ' + responseText);
    }
  } catch (error) {
    Logger.log('Failed to send webhook: ' + error);
  }
}

/**
 * Тестовая функция для проверки webhook
 */
function testWebhook() {
  const testPayload = {
    event_type: 'spreadsheet_update',
    resource_id: SpreadsheetApp.getActiveSpreadsheet().getId(),
    operation: 'UPDATE',
    metadata: {
      sheet_name: 'Contract Registry 2025',
      range: 'A5:K5',
      row: 5,
      column: 1,
      num_rows: 1,
      num_columns: 11,
      timestamp: new Date().toISOString(),
      test: true
    }
  };

  sendWebhook(testPayload);
  Logger.log('Test webhook sent');
}
```

### Код для Google Docs

```javascript
/**
 * Триггер onChange для Google Docs
 */
function onDocumentEdit(e) {
  try {
    const doc = DocumentApp.getActiveDocument();

    const payload = {
      event_type: 'document_update',
      resource_id: doc.getId(),
      metadata: {
        document_name: doc.getName(),
        timestamp: new Date().toISOString()
      }
    };

    Logger.log('Sending document webhook: ' + JSON.stringify(payload));
    sendWebhook(payload);

  } catch (error) {
    Logger.log('Error in onDocumentEdit: ' + error);
  }
}
```

## Типы событий

### spreadsheet_update (row_edit)

Изменение Google Sheets (добавление, обновление строк):

```json
{
  "event_type": "spreadsheet_update",
  "resource_id": "1a2b3c...",
  "metadata": {
    "sheet_name": "Contract Registry 2025",
    "edited_range": "A5:K10",
    "change_type": "row_edit"
  }
}
```

**Обработка:**
- Инкрементальная индексация измененных строк с **UniversalProcessor**
- Если строк > INCREMENTAL_MAX_ROWS → full reindex листа
- Авто-обнаружение неизвестных листов

### 🆕 sheet_added (новый лист)

Добавление нового листа в книгу:

```json
{
  "event_type": "spreadsheet_update",
  "resource_id": "1a2b3c...",
  "metadata": {
    "sheet_name": "Новый реестр 2026",
    "change_type": "sheet_added"
  }
}
```

**Обработка:**
- Автоматическое добавление в конфигурацию (enabled: true)
- Немедленная индексация нового листа
- Использование UniversalProcessor для любой структуры

### 🆕 column_added / column_deleted (изменение структуры)

Добавление или удаление столбцов:

```json
{
  "event_type": "spreadsheet_update",
  "resource_id": "1a2b3c...",
  "metadata": {
    "sheet_name": "Contract Registry 2025",
    "change_type": "column_added"
  }
}
```

**Обработка:**
- Сравнение текущих заголовков с сохранёнными
- Автоматическая переиндексация листа при изменении схемы
- Обновление метаданных листа

### row_deleted (удаление строк)

Удаление строк из Google Sheets:

```json
{
  "event_type": "spreadsheet_update",
  "resource_id": "1a2b3c...",
  "metadata": {
    "sheet_name": "Contract Registry 2025",
    "deleted_rows": [5, 6, 7],
    "change_type": "row_deleted"
  }
}
```

**Обработка:**
- Soft delete контрактов (is_deleted = true)
- Исключение из результатов поиска
- Физическое удаление при следующем full reindex

### document_update

Изменение Google Docs:

```json
{
  "event_type": "document_update",
  "resource_id": "1x2y3z...",
  "metadata": {
    "document_name": "Договор №123.docx"
  }
}
```

**Обработка:**
- Найти все контракты с этим document_id
- Переиндексировать их

## Debouncer

### Как работает

```
t=0s   Edit 1 (A5)   → Начало окна
t=10s  Edit 2 (A6)   → Добавить в окно
t=30s  Edit 3 (A7)   → Добавить в окно
t=60s  → Окно закрыто → Обработать все вместе (A5:A7)
```

### Преимущества

- Группирует быстрые изменения
- Уменьшает количество API запросов
- Предотвращает race conditions

### Настройка

```env
# Время ожидания перед обработкой
WEBHOOK_DEBOUNCE_SECONDS=60

# Меньше = быстрее, но больше запросов
# Больше = медленнее, но эффективнее группировка
```

## Операции INSERT/UPDATE/DELETE

### INSERT (новая строка)

**Workflow:**
1. Apps Script отправляет `operation: UPDATE` для новой строки
2. Webhook handler вызывает incremental indexing
3. `index_contracts_by_rows()` проверяет есть ли contract с этим row_id
4. Если НЕТ → создает новый contract (INSERT)
5. Индексирует в Qdrant

**Результат:** Новый контракт доступен в поиске

### UPDATE (изменение строки)

**Workflow:**
1. Apps Script отправляет `operation: UPDATE`
2. Webhook handler вызывает incremental indexing
3. `index_contracts_by_rows()` находит существующий contract
4. Обновляет метаданные в БД
5. Переиндексирует чанки в Qdrant

**Результат:** Обновленные данные в RAG

### DELETE (удаление строки)

**Workflow (Smart Apps Script V2):**
```
┌──────────────────────────────────────────────────────────┐
│  Пользователь удаляет строку из Google Sheets            │
└───────────────────────┬──────────────────────────────────┘
                        │
                        ↓
┌──────────────────────────────────────────────────────────┐
│  onChange триггер срабатывает (EDIT или REMOVE_ROW)      │
└───────────────────────┬──────────────────────────────────┘
                        │
                        ↓
┌──────────────────────────────────────────────────────────┐
│  Smart script сравнивает snapshot (по уникальным ID)     │
│  и обнаруживает удаленные организации                    │
└───────────────────────┬──────────────────────────────────┘
                        │
                        ↓
┌──────────────────────────────────────────────────────────┐
│  Webhook отправляет deleted_rows в metadata              │
└───────────────────────┬──────────────────────────────────┘
                        │
                        ↓
┌──────────────────────────────────────────────────────────┐
│  delete_contracts_by_rows() помечает как is_deleted=True │
└───────────────────────┬──────────────────────────────────┘
                        │
                        ↓
┌──────────────────────────────────────────────────────────┐
│  Векторный поиск фильтрует is_deleted = True             │
│  → Договор исключен из ответов RAG                       │
└───────────────────────┬──────────────────────────────────┘
                        │
                        ↓ (при следующем full reindex)
┌──────────────────────────────────────────────────────────┐
│  Физическое удаление из БД и Qdrant                      │
└──────────────────────────────────────────────────────────┘
```

**Особенности V2:**
- ✅ Удаление обнаруживается **автоматически** через snapshot сравнение
- ✅ Работает для EDIT и REMOVE_ROW событий
- ✅ Использует уникальные ID (название организации) для точного определения
- ✅ Soft delete для безопасности
- ✅ Физическое удаление при следующем full reindex

**Важно:**
- Используйте `google_apps_script_smart_v2_fixed.js`
- Snapshot должен быть инициализирован через `initializeSnapshot()`
- Подробности см. в `WEBHOOK_DELETION_FIX.md`

## Безопасность

### Authentication

В `.env`:
```env
WEBHOOK_SECRET_TOKEN=generate_random_strong_token_here
```

В Apps Script:
```javascript
const WEBHOOK_SECRET_TOKEN = 'same_token_as_in_env';
```

### Проверка запросов

```python
# src/webhooks/server.py
auth_header = request.headers.get("Authorization", "")
expected_token = f"Bearer {settings.WEBHOOK_SECRET_TOKEN}"

if auth_header != expected_token:
    return 401 Unauthorized
```

### Best Practices

- ✅ Используйте сильный случайный token (32+ символов)
- ✅ Ограничьте доступ к порту через firewall
- ✅ Используйте HTTPS в продакшене (через nginx proxy)
- ✅ Мониторьте несанкционированные запросы

## Мониторинг

### Health Check

```bash
curl http://localhost:8080/webhook/health
```

Ответ:
```json
{
  "status": "healthy",
  "service": "contract-rag-bot-webhook",
  "port": 8080
}
```

### Status

```bash
curl http://localhost:8080/webhook/status
```

Ответ:
```json
{
  "status": "ok",
  "pending_events_count": 3,
  "pending_events": [
    {
      "event_type": "spreadsheet_update",
      "scheduled_at": "2026-01-13T12:05:00Z"
    }
  ],
  "debounce_seconds": 60
}
```

### Логи

```bash
# Все webhook события
sudo journalctl -u contract-rag-bot | grep -i webhook

# В реальном времени
sudo journalctl -u contract-rag-bot -f | grep -i webhook
```

## Troubleshooting

### Webhook не срабатывает

**Проверка 1: Сервер запущен?**
```bash
curl http://localhost:8080/webhook/health
```

**Проверка 2: Триггер настроен?**
- Apps Script → Триггеры → Должен быть `onSpreadsheetEdit`

**Проверка 3: Firewall?**
```bash
sudo ufw status | grep 8080
```

**Проверка 4: Логи Apps Script**
- Apps Script → Выполнения → Смотреть ошибки

### Ошибка 401 Unauthorized

```bash
# Проверить token в .env
cat .env | grep WEBHOOK_SECRET_TOKEN

# Сравнить с Apps Script
# Должны совпадать!
```

### События не обрабатываются

**Проверить debouncer:**
```bash
curl http://localhost:8080/webhook/status
```

Если `pending_events_count > 0`, события ожидают обработки.

**Принудительно обработать:**
```bash
# Подождите истечения debounce_seconds
# Или перезапустите бот (обработает при старте)
sudo systemctl restart contract-rag-bot
```

### Высокая нагрузка от webhooks

**Проблема:** Слишком частые запросы

**Решение:** Увеличить debounce
```env
WEBHOOK_DEBOUNCE_SECONDS=120  # 2 минуты
```

## Производительность

### Incremental vs Full Reindex

| Сценарий | Время (10 rows) | Время (100 rows) |
|----------|-----------------|------------------|
| Incremental (5 rows) | 10s | 10s |
| Full reindex | 45s | 300s |

### Рекомендации

```env
# Использовать incremental для < 50 строк
ENABLE_INCREMENTAL_INDEXING=true
INCREMENTAL_MAX_ROWS=50

# Если изменений много → будет full reindex
```

## Примеры использования

### Тестовый webhook

```bash
curl -X POST http://localhost:8080/webhook \
  -H "Authorization: Bearer your_secret_token" \
  -H "Content-Type: application/json" \
  -d '{
    "event_type": "spreadsheet_update",
    "resource_id": "test_id",
    "operation": "UPDATE",
    "metadata": {
      "sheet_name": "Contract Registry 2025",
      "range": "A5:K5",
      "row": 5
    }
  }'
```

### Массовое обновление

При импорте большого количества строк:

1. Временно отключить webhooks:
```env
ENABLE_WEBHOOKS=false
```

2. Выполнить импорт в Google Sheets

3. Включить webhooks:
```env
ENABLE_WEBHOOKS=true
```

4. Запустить `/reindex` вручную

## FAQ

**Q: Как быстро срабатывает webhook?**
A: Trigger Apps Script ~1-5 секунд + debounce window (60s по умолчанию)

**Q: Можно ли уменьшить debounce?**
A: Да, но будет больше API запросов. Минимум рекомендуется 10s.

**Q: Работает ли без WEBHOOK_SECRET_TOKEN?**
A: Да, но НЕ рекомендуется для продакшена.

**Q: Можно ли использовать несколько таблиц?**
A: Да, настройте триггеры для каждой таблицы с разными resource_id.

**Q: Что если webhook упал во время обработки?**
A: При перезапуске бота pending события будут обработаны.
