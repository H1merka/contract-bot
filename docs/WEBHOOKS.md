# Webhook Server для автоматической реиндексации

## Обзор

Webhook сервер позволяет автоматически переиндексировать данные при изменении Google Sheets или Google Docs без необходимости ручного запуска процесса индексации.

## Архитектура

### Компоненты

```
┌─────────────────┐
│ Google Sheets/  │
│ Google Docs     │
└────────┬────────┘
         │ onChange event
         ↓
┌─────────────────┐
│ Apps Script     │ (отправляет webhook)
└────────┬────────┘
         │ HTTP POST
         ↓
┌─────────────────┐
│ Webhook Server  │ (aiohttp, порт 8080)
│ /webhook        │
└────────┬────────┘
         │
         ↓
┌─────────────────┐
│ EventDebouncer  │ (группирует события за 60 сек)
└────────┬────────┘
         │ после debounce
         ↓
┌─────────────────┐
│ Reindex Handler │ (запускает переиндексацию)
└─────────────────┘
```

### Файлы проекта

- `src/webhooks/server.py` - HTTP сервер на aiohttp
- `src/webhooks/handlers.py` - обработчики событий и логика реиндексации
- `src/webhooks/debouncer.py` - дебаунсер для группировки событий
- `src/webhooks/__init__.py` - публичный API модуля

## Конфигурация

### Переменные окружения (.env)

```bash
# Включить/выключить webhook сервер
ENABLE_WEBHOOKS=true

# Порт для webhook сервера (по умолчанию 8080)
WEBHOOK_PORT=8080

# Время debounce в секундах (по умолчанию 60)
DEBOUNCE_SECONDS=60

# 🔒 БЕЗОПАСНОСТЬ: Секретный токен для аутентификации webhook (ОБЯЗАТЕЛЬНО в production!)
# Генерация: openssl rand -hex 32
# Google Apps Script должен отправлять: Authorization: Bearer <ваш_токен>
WEBHOOK_SECRET_TOKEN=your_secret_token_here

# ID таблицы Google Sheets с организациями
SPREADSHEET_ID=your_spreadsheet_id_here
```

### Настройка в src/config.py

Конфигурация уже интегрирована в `Settings`:

```python
class Settings(BaseSettings):
    # ... другие настройки ...

    # Webhook settings
    ENABLE_WEBHOOKS: bool = True
    WEBHOOK_PORT: int = 8080
    DEBOUNCE_SECONDS: int = 60
```

## Установка и запуск

### 1. Включить webhook сервер

В файле `.env`:
```bash
ENABLE_WEBHOOKS=true
WEBHOOK_PORT=8080
```

### 2. Запустить приложение

```bash
python -m src.main
```

Вы должны увидеть в логах:
```
INFO: Webhook server started on port 8080
INFO: Webhook server running on http://0.0.0.0:8080
```

### 3. Проверить работоспособность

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

## Настройка Google Apps Script

### Создание триггера onChange

1. Откройте Google Sheets с данными организаций
2. Перейдите в **Extensions → Apps Script**
3. Вставьте следующий код:

```javascript
/**
 * Webhook URL вашего сервера
 * ВАЖНО: Замените на ваш реальный URL
 */
const WEBHOOK_URL = 'http://your-server-ip:8080/webhook';

/**
 * 🔒 Секретный токен для аутентификации
 * ВАЖНО: Должен совпадать с WEBHOOK_SECRET_TOKEN в .env на сервере
 * Генерируйте на сервере: openssl rand -hex 32
 */
const WEBHOOK_SECRET_TOKEN = 'your_secret_token_here';

/**
 * Функция, вызываемая при изменении таблицы
 */
function onSpreadsheetEdit(e) {
  const spreadsheet = SpreadsheetApp.getActiveSpreadsheet();
  const spreadsheetId = spreadsheet.getId();
  const sheetName = e.range.getSheet().getName();

  // Формируем payload для webhook
  const payload = {
    event_type: 'spreadsheet_update',
    resource_id: spreadsheetId,
    metadata: {
      sheet_name: sheetName,
      edited_range: e.range.getA1Notation(),
      timestamp: new Date().toISOString()
    }
  };

  // Отправляем webhook с аутентификацией
  try {
    const options = {
      method: 'post',
      contentType: 'application/json',
      headers: {
        'Authorization': 'Bearer ' + WEBHOOK_SECRET_TOKEN
      },
      payload: JSON.stringify(payload),
      muteHttpExceptions: true
    };

    const response = UrlFetchApp.fetch(WEBHOOK_URL, options);
    const responseCode = response.getResponseCode();

    if (responseCode === 401) {
      Logger.log('❌ Webhook authentication failed - check WEBHOOK_SECRET_TOKEN');
    } else if (responseCode === 200) {
      Logger.log('✅ Webhook sent successfully: ' + response.getContentText());
    } else {
      Logger.log('⚠️ Webhook sent with code ' + responseCode + ': ' + response.getContentText());
    }
  } catch (error) {
    Logger.log('❌ Webhook error: ' + error);
  }
}

/**
 * Установка триггера (запустите эту функцию один раз вручную)
 */
function setupTrigger() {
  // Удаляем старые триггеры для этой функции
  const triggers = ScriptApp.getProjectTriggers();
  triggers.forEach(trigger => {
    if (trigger.getHandlerFunction() === 'onSpreadsheetEdit') {
      ScriptApp.deleteTrigger(trigger);
    }
  });

  // Создаем новый триггер onChange
  ScriptApp.newTrigger('onSpreadsheetEdit')
    .forSpreadsheet(SpreadsheetApp.getActive())
    .onChange()
    .create();

  Logger.log('Trigger installed successfully');
}
```

4. **Важно:** Замените `WEBHOOK_URL` на реальный адрес вашего сервера
5. Запустите функцию `setupTrigger()` вручную для установки триггера
6. Предоставьте необходимые разрешения при запросе

### Для Google Docs

Аналогичный код для отслеживания изменений в документах:

```javascript
const WEBHOOK_URL = 'http://your-server-ip:8080/webhook';
const WEBHOOK_SECRET_TOKEN = 'your_secret_token_here';

function onDocumentEdit(e) {
  const doc = DocumentApp.getActiveDocument();
  const docId = doc.getId();

  const payload = {
    event_type: 'document_update',
    resource_id: docId,
    metadata: {
      doc_name: doc.getName(),
      timestamp: new Date().toISOString()
    }
  };

  try {
    const options = {
      method: 'post',
      contentType: 'application/json',
      headers: {
        'Authorization': 'Bearer ' + WEBHOOK_SECRET_TOKEN
      },
      payload: JSON.stringify(payload),
      muteHttpExceptions: true
    };

    const response = UrlFetchApp.fetch(WEBHOOK_URL, options);
    if (response.getResponseCode() === 401) {
      Logger.log('❌ Authentication failed');
    }
  } catch (error) {
    Logger.log('❌ Webhook error: ' + error);
  }
}
```

## 🔒 Безопасность

### Аутентификация Bearer Token

**⚠️ КРИТИЧНО:** Webhook-сервер открыт в интернете и может получать несанкционированные запросы. **ОБЯЗАТЕЛЬНО** используйте аутентификацию в production!

#### Настройка аутентификации

1. **Сгенерируйте секретный токен:**
```bash
openssl rand -hex 32
# Пример вывода: a7f3c8e9d2b4f1a6c5e8d9b2a4f6c8e1d3b5a7c9e2f4a6c8e1d3b5a7c9e2f4a6
```

2. **Добавьте в `.env` на сервере:**
```bash
WEBHOOK_SECRET_TOKEN=a7f3c8e9d2b4f1a6c5e8d9b2a4f6c8e1d3b5a7c9e2f4a6c8e1d3b5a7c9e2f4a6
```

3. **Добавьте в Google Apps Script:**
```javascript
const WEBHOOK_SECRET_TOKEN = 'a7f3c8e9d2b4f1a6c5e8d9b2a4f6c8e1d3b5a7c9e2f4a6c8e1d3b5a7c9e2f4a6';
```

4. **Перезапустите бот для применения изменений:**
```bash
sudo systemctl restart contract-rag-bot
```

#### Как работает аутентификация

- Google Apps Script отправляет заголовок: `Authorization: Bearer <token>`
- Webhook-сервер проверяет токен перед обработкой запроса
- Если токен неверный → возвращается ответ `401 Unauthorized`
- Если токен отсутствует в `.env` → аутентификация отключена (НЕ РЕКОМЕНДУЕТСЯ!)

#### Проверка защиты

**Без токена (должно вернуть 401):**
```bash
curl -X POST http://your-server:8080/webhook \
  -H "Content-Type: application/json" \
  -d '{"event_type": "test"}'

# Ответ: {"status": "error", "message": "Unauthorized"}
```

**С правильным токеном (должно работать):**
```bash
curl -X POST http://your-server:8080/webhook \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your_secret_token_here" \
  -d '{"event_type": "spreadsheet_update", "resource_id": "test"}'

# Ответ: {"status": "success", ...}
```

### Дополнительные меры безопасности

#### 1. Ограничение доступа по IP (Firewall)

Разрешить webhook только с IP-адресов Google:
```bash
# UFW example
sudo ufw allow from 64.18.0.0/20 to any port 8080 proto tcp
sudo ufw allow from 64.233.160.0/19 to any port 8080 proto tcp
sudo ufw allow from 66.102.0.0/20 to any port 8080 proto tcp
sudo ufw allow from 66.249.80.0/20 to any port 8080 proto tcp
# ... другие диапазоны Google
```

#### 2. HTTPS с SSL сертификатом

Используйте nginx reverse proxy с Let's Encrypt:
```nginx
server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    location /webhook {
        proxy_pass http://localhost:8080;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

#### 3. Rate Limiting

Nginx rate limiting для защиты от DDoS:
```nginx
limit_req_zone $binary_remote_addr zone=webhook_limit:10m rate=10r/m;

location /webhook {
    limit_req zone=webhook_limit burst=5;
    proxy_pass http://localhost:8080;
}
```

## API Endpoints

### POST /webhook

Принимает webhook события от Google Apps Script.

**Заголовки (если аутентификация включена):**
```
Authorization: Bearer <ваш_секретный_токен>
Content-Type: application/json
```

**Request:**
```json
{
  "event_type": "spreadsheet_update",
  "resource_id": "1ABC123...",
  "metadata": {
    "sheet_name": "Организации",
    "edited_range": "A2:C5",
    "timestamp": "2024-01-15T10:30:00Z"
  }
}
```

**Response (успех):**
```json
{
  "status": "success",
  "resource_id": "1ABC123...",
  "event_type": "spreadsheet_update",
  "debounced": true,
  "pending_count": 1
}
```

**Response (ошибка):**
```json
{
  "status": "error",
  "message": "Invalid JSON in request",
  "resource_id": null,
  "event_type": null
}
```

### GET /webhook/health

Проверка работоспособности сервера.

**Response:**
```json
{
  "status": "healthy",
  "service": "contract-rag-bot-webhook",
  "port": 8080
}
```

### GET /webhook/status

Просмотр текущих ожидающих событий (debounced).

**Response:**
```json
{
  "pending_events_count": 2,
  "pending_events": [
    {
      "resource_id": "1ABC123...",
      "event_type": "spreadsheet_update",
      "count": 5,
      "time_remaining": 45.3
    },
    {
      "resource_id": "2DEF456...",
      "event_type": "document_update",
      "count": 2,
      "time_remaining": 12.8
    }
  ],
  "debounce_seconds": 60
}
```

## Event Debouncer

### Зачем нужен debouncer?

При редактировании таблицы пользователь может внести много изменений за короткое время:
- Исправить опечатку → триггер
- Добавить строку → триггер
- Изменить формат → триггер
- И так далее...

Без дебаунсера каждое изменение запускало бы полную переиндексацию (тяжелая операция).

### Как работает debouncer?

```
Время →

0s:   Edit 1 → Создан таймер на 60с
10s:  Edit 2 → Таймер сброшен на 60с (count=2)
25s:  Edit 3 → Таймер сброшен на 60с (count=3)
40s:  Edit 4 → Таймер сброшен на 60с (count=4)
100s: Прошло 60с с последнего изменения → РЕИНДЕКСАЦИЯ ОДИН РАЗ
```

### Конфигурация debouncer

```python
from src.webhooks.debouncer import EventDebouncer

# Создать debouncer с 60-секундным окном
debouncer = EventDebouncer(debounce_seconds=60)

# Запланировать событие
await debouncer.schedule_event(
    resource_id="spreadsheet_123",
    event_type="spreadsheet_update",
    callback=my_reindex_function,
    metadata={"sheet": "Организации"}
)
```

### Методы debouncer

#### schedule_event()

Запланировать или обновить событие.

```python
await debouncer.schedule_event(
    resource_id: str,           # Уникальный ID ресурса
    event_type: str,            # Тип события
    callback: Callable,         # Функция для вызова
    metadata: Optional[Dict]    # Дополнительные данные
)
```

#### cancel_event()

Отменить ожидающее событие.

```python
cancelled = await debouncer.cancel_event("spreadsheet_123")
# Returns: True если событие было отменено, False если не найдено
```

#### get_pending_count()

Получить количество ожидающих событий.

```python
count = await debouncer.get_pending_count()
```

#### get_pending_events()

Получить список всех ожидающих событий.

```python
events = await debouncer.get_pending_events()
# Returns: List[Dict] с информацией о каждом событии
```

## Обработчики событий

### handle_spreadsheet_update()

Обрабатывает обновление Google Sheets.

```python
from src.webhooks.handlers import handle_spreadsheet_update

await handle_spreadsheet_update(
    resource_id="1ABC123...",
    metadata={"sheet_name": "Организации"}
)
```

**Что делает:**
1. Логирует информацию об изменении
2. Запускает полную переиндексацию через `IndexingOrchestrator`
3. Обновляет векторную базу данных

### handle_document_update()

Обрабатывает обновление Google Docs (заглушка для будущей реализации).

```python
await handle_document_update(
    resource_id="2DEF456...",
    metadata={"doc_name": "Договор.docx"}
)
```

### process_webhook_event()

Главный обработчик, маршрутизирует события к нужным обработчикам.

```python
result = await process_webhook_event({
    "event_type": "spreadsheet_update",
    "resource_id": "1ABC123...",
    "metadata": {...}
})
```

## Логирование

### Успешная обработка webhook

```
INFO: Received webhook event: spreadsheet_update for resource 1ABC123...
INFO: Event debounced for resource 1ABC123... (count: 1)
INFO: Event callback executed for resource 1ABC123... after debounce
INFO: Starting full reindex for spreadsheet 1ABC123...
INFO: Reindexing completed successfully
```

### Debounce таймер сброшен

```
INFO: Received webhook event: spreadsheet_update for resource 1ABC123...
INFO: Event debounced for resource 1ABC123... (count: 3)
# Таймер сброшен, ожидание продолжается
```

### Ошибки

```
ERROR: Error processing webhook event: Invalid JSON in request
ERROR: Unknown event type: invalid_type
ERROR: Error in event callback: [детали ошибки]
```

## Развертывание

### Локальная разработка

```bash
# 1. Установить зависимости
pip install -r requirements.txt

# 2. Настроить .env
ENABLE_WEBHOOKS=true
WEBHOOK_PORT=8080

# 3. Запустить
python -m src.main

# 4. Использовать ngrok для публичного URL
ngrok http 8080
# Используйте ngrok URL в Google Apps Script
```

### Production сервер

#### Docker

```dockerfile
# Dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8080
CMD ["python", "-m", "src.main"]
```

#### Docker Compose

```yaml
version: '3.8'

services:
  bot:
    build: .
    ports:
      - "8080:8080"  # Webhook port
    environment:
      - ENABLE_WEBHOOKS=true
      - WEBHOOK_PORT=8080
      - DEBOUNCE_SECONDS=60
    env_file:
      - .env
    volumes:
      - ./data:/app/data
    restart: unless-stopped
```

#### Systemd service

```ini
[Unit]
Description=Contract RAG Bot with Webhooks
After=network.target

[Service]
Type=simple
User=botuser
WorkingDirectory=/opt/contract-rag-bot
Environment="ENABLE_WEBHOOKS=true"
Environment="WEBHOOK_PORT=8080"
ExecStart=/usr/bin/python3 -m src.main
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

### Firewall настройки

Открыть порт 8080:

```bash
# UFW
sudo ufw allow 8080/tcp

# iptables
sudo iptables -A INPUT -p tcp --dport 8080 -j ACCEPT
```

### Nginx reverse proxy

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location /webhook {
        proxy_pass http://localhost:8080;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

## Тестирование

### Запуск тестов

```bash
# Все тесты webhook системы
pytest tests/test_webhook_server.py tests/test_debouncer.py -v

# Только debouncer
pytest tests/test_debouncer.py -v

# Только webhook server
pytest tests/test_webhook_server.py -v

# С покрытием кода
pytest tests/test_webhook_server.py --cov=src/webhooks --cov-report=html
```

### Ручное тестирование

#### Отправка тестового webhook

```bash
curl -X POST http://localhost:8080/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "event_type": "spreadsheet_update",
    "resource_id": "test_spreadsheet_123",
    "metadata": {
      "sheet_name": "Организации",
      "edited_range": "A2:C5"
    }
  }'
```

#### Проверка статуса

```bash
curl http://localhost:8080/webhook/status | jq
```

#### Health check

```bash
curl http://localhost:8080/webhook/health | jq
```

## Troubleshooting

### Проблема: Webhook сервер не запускается

**Симптомы:**
```
ERROR: Failed to start webhook server
```

**Решения:**
1. Проверить, что порт 8080 не занят:
   ```bash
   sudo lsof -i :8080
   ```
2. Проверить `ENABLE_WEBHOOKS=true` в .env
3. Проверить логи на ошибки импорта модулей

### Проблема: Google Apps Script не может отправить webhook

**Симптомы:**
- Триггер срабатывает, но webhook не приходит
- В Apps Script логах ошибки сети

**Решения:**
1. Проверить URL в Apps Script (должен быть публично доступен)
2. Использовать ngrok для локальной разработки
3. Проверить firewall правила
4. Убедиться, что сервер запущен и отвечает на health check

### Проблема: Слишком частая переиндексация

**Симптомы:**
- Реиндексация запускается при каждом изменении
- Высокая нагрузка на сервер

**Решения:**
1. Увеличить `DEBOUNCE_SECONDS` в .env:
   ```bash
   DEBOUNCE_SECONDS=120  # 2 минуты
   ```
2. Проверить, что debouncer работает корректно:
   ```bash
   curl http://localhost:8080/webhook/status
   ```

### Проблема: Events застревают в pending

**Симптомы:**
- `/webhook/status` показывает события с большим time_remaining
- Callback не вызывается

**Решения:**
1. Проверить логи на ошибки в callback функции
2. Отменить зависшие события вручную:
   ```python
   from src.webhooks import get_debouncer
   debouncer = get_debouncer()
   await debouncer.cancel_event("resource_id")
   ```
3. Перезапустить приложение

## Мониторинг

### Метрики для отслеживания

```python
# В будущей версии
from src.webhooks import get_webhook_server, get_debouncer

server = get_webhook_server()
debouncer = get_debouncer()

metrics = {
    "total_webhooks_received": server.total_requests,
    "successful_webhooks": server.successful_requests,
    "failed_webhooks": server.failed_requests,
    "pending_debounced_events": await debouncer.get_pending_count(),
    "total_reindexes_triggered": server.total_reindexes
}
```

### Prometheus интеграция (будущая версия)

```python
from prometheus_client import Counter, Gauge

webhooks_received = Counter('webhooks_received_total', 'Total webhooks received')
pending_events = Gauge('pending_debounced_events', 'Pending debounced events')
```

## Best Practices

### ✅ Рекомендуется

1. **Использовать адекватное время debounce**
   - Для активно редактируемых таблиц: 60-120 секунд
   - Для редко меняющихся: 30 секунд

2. **Мониторить pending события**
   ```bash
   # Добавить в cron для алертов
   */5 * * * * curl -s http://localhost:8080/webhook/status | jq '.pending_events_count'
   ```

3. **Логировать все webhook события**
   - Уже реализовано в `handlers.py`

4. **🔒 ОБЯЗАТЕЛЬНО использовать аутентификацию в production**
   ```bash
   # В .env:
   WEBHOOK_SECRET_TOKEN=your_generated_token_here
   ```

5. **Использовать HTTPS в production**
   - Настроить SSL сертификат
   - Использовать nginx/traefik reverse proxy

6. **Ограничить доступ по IP (опционально)**
   - Настроить firewall для разрешения только IP Google

### ❌ Не рекомендуется

1. **Отключать debouncer**
   ```python
   # ПЛОХО: каждое изменение запускает полную переиндексацию
   debouncer = EventDebouncer(debounce_seconds=0)
   ```

2. **Игнорировать ошибки callback**
   - Debouncer логирует ошибки, но нужен мониторинг

3. **⚠️ ОПАСНО: Публичный доступ без аутентификации**
   ```bash
   # НИКОГДА НЕ ДЕЛАЙТЕ ТАК В PRODUCTION:
   WEBHOOK_SECRET_TOKEN=  # пустой токен = отключенная аутентификация
   ```
   **Риски:** любой может отправить фейковые webhook и запустить переиндексацию, что может привести к:
   - DoS атакам (истощение ресурсов)
   - Порче данных (если злоумышленник найдет способ)
   - Утечке информации о структуре данных

## Дополнительные ресурсы

- [Google Apps Script Triggers](https://developers.google.com/apps-script/guides/triggers)
- [aiohttp Documentation](https://docs.aiohttp.org/)
- Исходный код: `src/webhooks/`
- Тесты: `tests/test_webhook_server.py`, `tests/test_debouncer.py`
