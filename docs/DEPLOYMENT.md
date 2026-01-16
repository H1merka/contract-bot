# Руководство по развертыванию

## Содержание

- [Требования](#требования)
- [Локальная разработка](#локальная-разработка)
- [Развертывание на VPS](#развертывание-на-vps)
- [Настройка systemd](#настройка-systemd)
- [Мониторинг и логи](#мониторинг-и-логи)
- [Обновление системы](#обновление-системы)

## Требования

### Системные требования

- Python 3.12+
- SQLite 3.35+
- RAM: минимум 2GB, рекомендуется 4GB
- Диск: минимум 5GB свободного места

### API и сервисы

- Google Cloud Project с включенными API:
  - Google Sheets API
  - Google Docs API
  - Google Drive API
- Service Account JSON файл
- Gemini API key
- Telegram Bot token (от @BotFather)

## Локальная разработка

### 1. Клонирование и настройка окружения

```bash
cd /opt/contract-rag-bot
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или: venv\Scripts\activate  # Windows
```

### 2. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 3. Настройка переменных окружения

```bash
cp .env.example .env
nano .env
```

Обязательные переменные:
```env
# Telegram
TELEGRAM_BOT_TOKEN=your_token_here
ADMIN_USER_IDS=[123456789]

# Google
GOOGLE_API_KEY=your_gemini_key
GOOGLE_SPREADSHEET_ID=your_spreadsheet_id
GOOGLE_SERVICE_ACCOUNT_FILE=service_account.json

# Optional: Webhooks
ENABLE_WEBHOOKS=true
WEBHOOK_PORT=8080
WEBHOOK_DEBOUNCE_SECONDS=60

# Optional: Incremental Indexing
ENABLE_INCREMENTAL_INDEXING=true
INCREMENTAL_MAX_ROWS=50
```

### 4. Добавление Service Account

```bash
# Скопируйте файл service_account.json в корень проекта
cp /path/to/your/service_account.json ./
```

### 5. Запуск

```bash
python -m src.main
```

### 6. Первая индексация

В Telegram боте:
```
/start
/reindex
```

## Развертывание на VPS

### 1. Подготовка сервера

```bash
# Обновление системы
sudo apt update && sudo apt upgrade -y

# Установка Python 3.12
sudo apt install python3.12 python3.12-venv python3-pip -y

# Создание пользователя для бота
sudo useradd -m -s /bin/bash contract-bot
sudo su - contract-bot
```

### 2. Клонирование проекта

```bash
cd ~
git clone <repository_url> project-agent
cd project-agent
```

### 3. Настройка виртуального окружения

```bash
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Конфигурация

```bash
# Создать .env файл
cp .env.example .env
nano .env

# Добавить service_account.json
nano service_account.json  # вставить содержимое
chmod 600 service_account.json
```

### 5. Создание директорий для данных

```bash
mkdir -p data/qdrant_storage
chmod 755 data
```

## Настройка systemd

### 1. Создание service файла

```bash
sudo nano /etc/systemd/system/contract-rag-bot.service
```

Содержимое:
```ini
[Unit]
Description=Contract RAG Telegram Bot
After=network.target

[Service]
Type=simple
User=contract-bot
WorkingDirectory=/home/contract-bot/project-agent
ExecStart=/home/contract-bot/project-agent/venv/bin/python -m src.main

# Environment
Environment="PYTHONUNBUFFERED=1"

# Restart policy
Restart=always
RestartSec=10

# Logging
StandardOutput=journal
StandardError=journal
SyslogIdentifier=contract-rag-bot

# Security
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/home/contract-bot/project-agent/data

[Install]
WantedBy=multi-user.target
```

### 2. Активация сервиса

```bash
# Перезагрузить конфигурацию systemd
sudo systemctl daemon-reload

# Включить автозапуск
sudo systemctl enable contract-rag-bot

# Запустить сервис
sudo systemctl start contract-rag-bot

# Проверить статус
sudo systemctl status contract-rag-bot
```

### 3. Управление сервисом

```bash
# Просмотр логов
sudo journalctl -u contract-rag-bot -f

# Просмотр последних 100 строк
sudo journalctl -u contract-rag-bot -n 100

# Остановка
sudo systemctl stop contract-rag-bot

# Перезапуск
sudo systemctl restart contract-rag-bot
```

## Мониторинг и логи

### Просмотр логов в реальном времени

```bash
sudo journalctl -u contract-rag-bot -f --since "10 minutes ago"
```

### Проверка использования ресурсов

```bash
# Использование памяти
ps aux | grep "python.*src.main"

# Размер базы данных
du -sh data/contracts.db
du -sh data/qdrant_storage/
```

### Webhook endpoints

```bash
# Health check
curl http://localhost:8080/webhook/health

# Status
curl http://localhost:8080/webhook/status
```

## Обновление системы

### Обновление кода

```bash
# Остановить бот
sudo systemctl stop contract-rag-bot

# Переключиться на пользователя contract-bot
sudo su - contract-bot
cd ~/project-agent

# Получить обновления
git pull origin master

# Обновить зависимости (если нужно)
source venv/bin/activate
pip install -r requirements.txt

# Выйти из contract-bot
exit

# Запустить бот
sudo systemctl start contract-rag-bot

# Проверить статус
sudo systemctl status contract-rag-bot
```

### Миграция базы данных

Если требуется миграция (например, для soft delete):

```bash
# Остановить бот
sudo systemctl stop contract-rag-bot

# Вариант 1: Пересоздание БД (рекомендуется)
sudo su - contract-bot
cd ~/project-agent
rm -f data/contracts.db
rm -rf data/qdrant_storage
exit

# Вариант 2: SQL миграция (сохранение данных)
sudo su - contract-bot
cd ~/project-agent
sqlite3 data/contracts.db < migration.sql
exit

# Запустить бот
sudo systemctl start contract-rag-bot

# В Telegram боте выполнить
/reindex
```

## Резервное копирование

### Создание резервной копии

```bash
#!/bin/bash
# backup.sh

BACKUP_DIR="/home/contract-bot/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
PROJECT_DIR="/home/contract-bot/project-agent"

mkdir -p "$BACKUP_DIR"

# Backup database
cp "$PROJECT_DIR/data/contracts.db" "$BACKUP_DIR/contracts_$TIMESTAMP.db"

# Backup Qdrant
tar -czf "$BACKUP_DIR/qdrant_$TIMESTAMP.tar.gz" -C "$PROJECT_DIR/data" qdrant_storage

# Backup .env
cp "$PROJECT_DIR/.env" "$BACKUP_DIR/.env_$TIMESTAMP"

# Удалить резервные копии старше 7 дней
find "$BACKUP_DIR" -type f -mtime +7 -delete

echo "Backup completed: $TIMESTAMP"
```

### Восстановление из резервной копии

```bash
# Остановить бот
sudo systemctl stop contract-rag-bot

# Восстановить БД
cp /home/contract-bot/backups/contracts_20260113_120000.db \
   /home/contract-bot/project-agent/data/contracts.db

# Восстановить Qdrant
tar -xzf /home/contract-bot/backups/qdrant_20260113_120000.tar.gz \
    -C /home/contract-bot/project-agent/data

# Запустить бот
sudo systemctl start contract-rag-bot
```

## Firewall настройки

Если используются webhooks:

```bash
# Разрешить порт 8080
sudo ufw allow 8080/tcp

# Ограничить доступ только с определенного IP
sudo ufw allow from YOUR_SERVER_IP to any port 8080 proto tcp

# Проверить статус
sudo ufw status
```

## Troubleshooting

### Бот не запускается

```bash
# Проверить логи
sudo journalctl -u contract-rag-bot -n 50

# Проверить права доступа
ls -la /home/contract-bot/project-agent/
ls -la /home/contract-bot/project-agent/data/

# Проверить .env файл
cat /home/contract-bot/project-agent/.env
```

### Ошибки Gemini API

```bash
# Проверить API key
curl -H "x-goog-api-key: YOUR_KEY" \
     "https://generativelanguage.googleapis.com/v1beta/models"

# Проверить прокси (если используется)
echo $GEMINI_PROXY_URL
```

### Проблемы с Google Sheets

```bash
# Проверить service account
cat service_account.json | jq '.client_email'

# Убедиться что service account имеет доступ к таблице
```

### Webhook не работает

```bash
# Проверить что порт открыт
netstat -tulpn | grep 8080

# Проверить логи webhook
sudo journalctl -u contract-rag-bot | grep -i webhook

# Тест health endpoint
curl http://localhost:8080/webhook/health
```

## Производительность

### Оптимизация памяти

В `.env`:
```env
CHUNK_SIZE=800  # Уменьшить для экономии памяти
INCREMENTAL_MAX_ROWS=50  # Уменьшить для больших таблиц
```

### Оптимизация скорости

```env
ENABLE_INCREMENTAL_INDEXING=true  # Включить инкрементальную индексацию
ENABLE_INTENT_CLASSIFICATION=true  # Включить оптимизацию промптов
```

## Безопасность

### Обязательные меры

- ✅ Не коммитить `.env` и `service_account.json`
- ✅ Использовать WEBHOOK_SECRET_TOKEN для защиты webhook
- ✅ Ограничить ADMIN_USER_IDS только доверенными пользователями
- ✅ Настроить firewall для webhook порта
- ✅ Регулярное обновление зависимостей
- ✅ Мониторинг логов на подозрительную активность

### Рекомендации

```bash
# Ограничить права на файлы
chmod 600 .env service_account.json
chmod 755 data/

# Использовать fail2ban для защиты от brute force
sudo apt install fail2ban
```

## Контакты

При проблемах см. логи: `sudo journalctl -u contract-rag-bot`
