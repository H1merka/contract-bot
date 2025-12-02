# Исправление зависания бота в systemd

## Проблема

При запуске через systemd бот зависал при ответе на вопросы пользователей, хотя при запуске через терминал работал корректно.

## Причины

1. **Устаревший `asyncio.get_event_loop()`** - в Python 3.10+ deprecated и вызывает deadlock в systemd окружении
2. **Конфликт `nest_asyncio`** - конфликтует с event loop python-telegram-bot
3. **Отсутствие event loop политики** - приводит к проблемам с многопоточностью
4. **Относительный путь к `.env`** - в systemd рабочая директория может быть не та

## Решение

### 1. Изменения в коде (6 файлов)

#### `src/main.py`
- ✅ Добавлена явная установка event loop политики (`asyncio.DefaultEventLoopPolicy()`)
- ✅ Добавлен `os.chdir()` для установки рабочей директории
- ✅ Добавлены дополнительные логи для отладки
- ✅ Добавлен try-except для graceful shutdown

#### `src/rag/embeddings.py`
- ✅ Убран `nest_asyncio` полностью
- ✅ Sync методы переписаны через `asyncio.run()` вместо `nest_asyncio`

#### `src/google_api/sheets.py`
- ✅ Заменен `asyncio.get_event_loop()` → `asyncio.get_running_loop()`

#### `src/google_api/docs.py`
- ✅ Заменены все 4 использования `asyncio.get_event_loop()` → `asyncio.get_running_loop()`

#### `src/config.py`
- ✅ Добавлен явный абсолютный путь к `.env` файлу

### 2. Улучшенная systemd конфигурация

Файл: `contract-rag-bot.service`

**Ключевые улучшения:**
- ✅ `EnvironmentFile=/opt/contract-rag-bot/.env` - явная загрузка .env
- ✅ `TimeoutStartSec=120` - увеличенный таймаут для медленных операций
- ✅ `TimeoutStopSec=60` - больше времени на graceful shutdown
- ✅ `KillMode=mixed` - правильное завершение процессов
- ✅ `LimitNOFILE=65536` - увеличенный лимит открытых файлов

### 3. Health Check скрипт

Файл: `scripts/healthcheck.sh`

Проверяет:
- Статус systemd сервиса
- Webhook server health endpoint
- Наличие ошибок в логах
- Использование памяти
- Uptime сервиса

## Применение исправлений

### Шаг 1: Обновить systemd конфигурацию

```bash
# Скопировать новую конфигурацию
sudo cp /opt/contract-rag-bot/deployment/systemd/contract-rag-bot.service /etc/systemd/system/

# Перезагрузить systemd daemon
sudo systemctl daemon-reload

# Перезапустить сервис
sudo systemctl restart contract-rag-bot

# Проверить статус
sudo systemctl status contract-rag-bot
```

### Шаг 2: Проверить здоровье сервиса

```bash
# Запустить health check
/opt/contract-rag-bot/scripts/healthcheck.sh

# Или проверить вручную
curl http://localhost:8080/webhook/health
```

### Шаг 3: Мониторинг логов

```bash
# Последние 50 строк логов
journalctl -u contract-rag-bot -n 50 --no-pager

# Live логи (Ctrl+C для выхода)
journalctl -u contract-rag-bot -f

# Поиск ошибок
journalctl -u contract-rag-bot --since "1 hour ago" | grep -i error
```

## Проверка работоспособности

### 1. Проверить запуск

```bash
sudo systemctl status contract-rag-bot
```

Должно быть: `Active: active (running)`

### 2. Проверить логи запуска

```bash
journalctl -u contract-rag-bot -n 20 --no-pager
```

Должны быть:
- ✅ `Event loop policy: _UnixDefaultEventLoopPolicy`
- ✅ `Working directory: /opt/contract-rag-bot`
- ✅ `Application started`
- ✅ `Webhook server started`

### 3. Протестировать бота

1. Отправить боту команду `/start`
2. Ввести название организации
3. Задать вопрос о договоре

**Ожидаемое поведение:**
- ✅ Бот должен ответить без зависания
- ✅ В логах не должно быть ошибок
- ✅ Память должна оставаться стабильной

## Диагностика проблем

### Проблема: Сервис не запускается

```bash
# Проверить ошибки в логах
journalctl -u contract-rag-bot -xe

# Проверить права доступа
ls -la /opt/contract-rag-bot/.env
ls -la /opt/contract-rag-bot/service_account.json

# Проверить виртуальное окружение
/opt/contract-rag-bot/venv/bin/python --version
```

### Проблема: Бот все еще зависает

```bash
# Проверить логи во время зависания
journalctl -u contract-rag-bot -f

# Проверить использование CPU
top -p $(systemctl show -p MainPID contract-rag-bot | cut -d'=' -f2)

# Проверить strace
sudo strace -p $(systemctl show -p MainPID contract-rag-bot | cut -d'=' -f2)
```

### Проблема: Высокое использование памяти

```bash
# Проверить текущую память
systemctl status contract-rag-bot | grep Memory

# Проверить историю
journalctl -u contract-rag-bot | grep "Memory"

# При необходимости увеличить лимит в .service файле
MemoryMax=4G  # вместо 2G
```

## Откат изменений

Если возникли проблемы, можно откатить изменения:

```bash
# Остановить сервис
sudo systemctl stop contract-rag-bot

# Восстановить старую версию из git
cd /opt/contract-rag-bot
git checkout HEAD~1 -- src/

# Перезапустить
sudo systemctl start contract-rag-bot
```

## Дополнительные рекомендации

### 1. Автоматический мониторинг

Добавить в crontab:

```bash
# Проверка каждые 5 минут
*/5 * * * * /opt/contract-rag-bot/scripts/healthcheck.sh > /var/log/contract-rag-bot-health.log 2>&1
```

### 2. Alerts при ошибках

Можно настроить systemd OnFailure:

```ini
[Unit]
OnFailure=failure-notification@%n.service
```

### 3. Логирование в файл

Для более детального анализа можно добавить логирование в файл в `src/utils/logging.py`.

## Технические детали

### Event Loop Policy

```python
# До исправления (проблема):
loop = asyncio.get_event_loop()  # Deprecated, может вернуть закрытый loop

# После исправления:
loop = asyncio.get_running_loop()  # Всегда текущий running loop
```

### nest_asyncio

```python
# До исправления (проблема):
import nest_asyncio
nest_asyncio.apply()
loop.run_until_complete(...)  # Конфликт с telegram-bot loop

# После исправления:
asyncio.run(...)  # Создает новый loop
```

## Контакты

Если проблемы сохраняются:
1. Проверьте все шаги в этом документе
2. Соберите логи: `journalctl -u contract-rag-bot --since "1 hour ago" > logs.txt`
3. Свяжитесь с командой разработки

---

**Дата исправления:** 2025-12-02
**Версия:** 1.1.1
**Автор:** Claude Code AI Assistant
