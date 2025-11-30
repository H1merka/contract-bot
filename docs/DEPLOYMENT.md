# Руководство по развертыванию

## Обзор

Это руководство описывает процесс развертывания Contract RAG Telegram Bot с поддержкой webhook сервера для автоматической реиндексации.

## Требования

### Системные требования

- **ОС**: Ubuntu 20.04+ / Debian 11+ / любой Linux с systemd
- **Python**: 3.10 или выше
- **RAM**: минимум 2GB, рекомендуется 4GB+
- **Диск**: минимум 5GB свободного места
- **CPU**: 2+ ядра рекомендуется

### Внешние сервисы

- Google Cloud Platform аккаунт с Gemini API
- Telegram Bot Token от [@BotFather](https://t.me/botfather)
- Google Sheets с данными организаций
- (Опционально) Google Docs с договорами

### Сетевые требования

- Исходящий HTTPS доступ к:
  - `generativelanguage.googleapis.com` (Gemini API)
  - `api.telegram.org` (Telegram Bot API)
  - `sheets.googleapis.com` (Google Sheets API)
- Входящий доступ (для webhook):
  - Порт 8080 (или настраиваемый) для webhook endpoints

## Методы развертывания

### 1. Локальное развертывание (для разработки)

#### Шаг 1: Клонирование репозитория

```bash
git clone https://github.com/your-org/contract-rag-bot.git
cd contract-rag-bot
```

#### Шаг 2: Создание виртуального окружения

```bash
python3.11 -m venv venv
source venv/bin/activate  # Linux/macOS
# или
venv\Scripts\activate  # Windows
```

#### Шаг 3: Установка зависимостей

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

#### Шаг 4: Настройка переменных окружения

Создайте файл `.env`:

```bash
# Telegram
TELEGRAM_BOT_TOKEN=your_bot_token_from_botfather

# Google Gemini API
GEMINI_API_KEY=your_gemini_api_key

# Google Service Account (путь к JSON файлу)
GOOGLE_SERVICE_ACCOUNT_PATH=./service_account.json

# Google Sheets
SPREADSHEET_ID=your_spreadsheet_id

# Database
DATABASE_URL=sqlite+aiosqlite:///./data/contracts.db

# Vector Store
QDRANT_PATH=./data/qdrant

# Webhooks
ENABLE_WEBHOOKS=true
WEBHOOK_PORT=8080
DEBOUNCE_SECONDS=60

# Logging
LOG_LEVEL=INFO
```

#### Шаг 5: Получение Service Account credentials

1. Перейдите в [Google Cloud Console](https://console.cloud.google.com/)
2. Создайте новый проект или выберите существующий
3. Включите Google Sheets API и Google Drive API
4. Создайте Service Account:
   - IAM & Admin → Service Accounts → Create Service Account
   - Скачайте JSON ключ
   - Сохраните как `service_account.json` в корне проекта
5. Предоставьте Service Account email доступ к вашему Google Sheets:
   - Откройте таблицу
   - Share → добавьте service account email с правами Viewer

#### Шаг 6: Создание директорий

```bash
mkdir -p data/qdrant
chmod 755 data
```

#### Шаг 7: Запуск бота

```bash
python -m src.main
```

Вы должны увидеть:
```
INFO: Starting Contract RAG Telegram Bot...
INFO: Database initialized at ./data/contracts.db
INFO: Qdrant vector store initialized at ./data/qdrant
INFO: Webhook server started on port 8080
INFO: Bot started successfully. Press Ctrl+C to stop.
```

#### Шаг 8: Настройка ngrok (для тестирования webhooks локально)

```bash
# Установить ngrok
brew install ngrok  # macOS
# или скачать с https://ngrok.com/download

# Запустить туннель
ngrok http 8080
```

Используйте ngrok URL (например, `https://abc123.ngrok.io`) в Google Apps Script для webhook URL.

### 2. Развертывание на VPS (Ubuntu)

#### Шаг 1: Подключение к серверу

```bash
ssh user@your-server-ip
```

#### Шаг 2: Обновление системы

```bash
sudo apt update
sudo apt upgrade -y
```

#### Шаг 3: Установка Python 3.11

```bash
sudo apt install -y software-properties-common
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3.11-dev
```

#### Шаг 4: Установка дополнительных зависимостей

```bash
sudo apt install -y git curl build-essential libssl-dev libffi-dev
```

#### Шаг 5: Создание пользователя для бота

```bash
sudo useradd -m -s /bin/bash botuser
sudo usermod -aG sudo botuser  # Опционально
sudo su - botuser
```

#### Шаг 6: Клонирование проекта

```bash
cd /opt
sudo mkdir contract-rag-bot
sudo chown botuser:botuser contract-rag-bot
cd contract-rag-bot

git clone https://github.com/your-org/contract-rag-bot.git .
```

#### Шаг 7: Настройка виртуального окружения

```bash
python3.11 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

#### Шаг 8: Конфигурация .env

```bash
nano .env
# Вставьте конфигурацию из примера выше
```

#### Шаг 9: Копирование service_account.json

```bash
# На локальной машине
scp service_account.json botuser@your-server-ip:/opt/contract-rag-bot/

# Или создайте напрямую на сервере
nano service_account.json
# Вставьте содержимое JSON
```

#### Шаг 10: Создание директорий

```bash
mkdir -p data/qdrant
chmod 755 data
```

#### Шаг 11: Настройка systemd service

Создайте `/etc/systemd/system/contract-rag-bot.service`:

```bash
sudo nano /etc/systemd/system/contract-rag-bot.service
```

Содержимое:

```ini
[Unit]
Description=Contract RAG Telegram Bot with Webhook Server
After=network.target

[Service]
Type=simple
User=botuser
Group=botuser
WorkingDirectory=/opt/contract-rag-bot
Environment="PATH=/opt/contract-rag-bot/venv/bin"
ExecStart=/opt/contract-rag-bot/venv/bin/python -m src.main

# Перезапуск при падении
Restart=on-failure
RestartSec=10
StartLimitInterval=200
StartLimitBurst=5

# Логирование
StandardOutput=journal
StandardError=journal
SyslogIdentifier=contract-rag-bot

# Лимиты ресурсов
MemoryMax=2G
CPUQuota=200%

[Install]
WantedBy=multi-user.target
```

#### Шаг 12: Запуск сервиса

```bash
# Перезагрузить systemd
sudo systemctl daemon-reload

# Включить автозапуск
sudo systemctl enable contract-rag-bot

# Запустить сервис
sudo systemctl start contract-rag-bot

# Проверить статус
sudo systemctl status contract-rag-bot

# Просмотр логов
sudo journalctl -u contract-rag-bot -f
```

#### Шаг 13: Настройка firewall

```bash
# UFW
sudo ufw allow 8080/tcp
sudo ufw allow 22/tcp  # SSH
sudo ufw enable

# Проверить статус
sudo ufw status
```

#### Шаг 14: (Опционально) Настройка Nginx reverse proxy

```bash
sudo apt install -y nginx

sudo nano /etc/nginx/sites-available/contract-rag-bot
```

Содержимое:

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location /webhook {
        proxy_pass http://localhost:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }

    # Health check endpoint
    location /webhook/health {
        proxy_pass http://localhost:8080;
    }
}
```

Активация конфигурации:

```bash
sudo ln -s /etc/nginx/sites-available/contract-rag-bot /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

#### Шаг 15: (Опционально) SSL сертификат с Let's Encrypt

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

### 3. Развертывание с Docker

#### Шаг 1: Создание Dockerfile

Создайте `Dockerfile` в корне проекта:

```dockerfile
FROM python:3.11-slim

# Установка системных зависимостей
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Создание рабочей директории
WORKDIR /app

# Копирование requirements
COPY requirements.txt .

# Установка Python зависимостей
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Копирование исходного кода
COPY src/ ./src/
COPY .env .env
COPY service_account.json service_account.json

# Создание директорий для данных
RUN mkdir -p data/qdrant

# Expose webhook port
EXPOSE 8080

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8080/webhook/health || exit 1

# Запуск приложения
CMD ["python", "-m", "src.main"]
```

#### Шаг 2: Создание .dockerignore

```
.git
.gitignore
__pycache__
*.pyc
*.pyo
*.pyd
.pytest_cache
.coverage
htmlcov/
venv/
.env.example
README.md
docs/
tests/
data/contracts.db*
data/qdrant/*
```

#### Шаг 3: Сборка образа

```bash
docker build -t contract-rag-bot:latest .
```

#### Шаг 4: Запуск контейнера

```bash
docker run -d \
  --name contract-rag-bot \
  -p 8080:8080 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/.env:/app/.env \
  -v $(pwd)/service_account.json:/app/service_account.json \
  --restart unless-stopped \
  contract-rag-bot:latest
```

#### Шаг 5: Просмотр логов

```bash
docker logs -f contract-rag-bot
```

#### Шаг 6: Docker Compose (рекомендуется)

Создайте `docker-compose.yml`:

```yaml
version: '3.8'

services:
  bot:
    build: .
    container_name: contract-rag-bot
    ports:
      - "8080:8080"
    volumes:
      - ./data:/app/data
      - ./.env:/app/.env:ro
      - ./service_account.json:/app/service_account.json:ro
    environment:
      - ENABLE_WEBHOOKS=true
      - WEBHOOK_PORT=8080
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8080/webhook/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
```

Запуск:

```bash
docker-compose up -d

# Просмотр логов
docker-compose logs -f

# Остановка
docker-compose down

# Перезапуск
docker-compose restart
```

## Настройка автоматической реиндексации

### Google Apps Script для Google Sheets

См. подробную инструкцию в [WEBHOOKS.md](./WEBHOOKS.md#настройка-google-apps-script).

Основные шаги:
1. Откройте Google Sheets
2. Extensions → Apps Script
3. Вставьте webhook код
4. Замените `WEBHOOK_URL` на URL вашего сервера
5. Запустите функцию `setupTrigger()`
6. Предоставьте необходимые разрешения

## Мониторинг и логирование

### Просмотр логов

#### Systemd service

```bash
# Просмотр всех логов
sudo journalctl -u contract-rag-bot

# Последние 100 строк
sudo journalctl -u contract-rag-bot -n 100

# Режим реального времени
sudo journalctl -u contract-rag-bot -f

# Логи за сегодня
sudo journalctl -u contract-rag-bot --since today

# Логи за последний час
sudo journalctl -u contract-rag-bot --since "1 hour ago"
```

#### Docker

```bash
# Просмотр логов
docker logs contract-rag-bot

# Последние 100 строк
docker logs --tail 100 contract-rag-bot

# Режим реального времени
docker logs -f contract-rag-bot
```

### Health checks

```bash
# Проверка webhook сервера
curl http://localhost:8080/webhook/health

# Ожидаемый ответ:
# {"status":"healthy","service":"contract-rag-bot-webhook","port":8080}

# Проверка pending events
curl http://localhost:8080/webhook/status
```

### Настройка мониторинга (будущая версия)

#### Prometheus + Grafana

Добавьте метрики в `src/webhooks/server.py`:

```python
from prometheus_client import Counter, Gauge, generate_latest

webhooks_total = Counter('webhooks_received_total', 'Total webhooks received')
pending_events = Gauge('pending_debounced_events', 'Pending debounced events')
```

#### Uptime monitoring

Используйте сервисы типа:
- [UptimeRobot](https://uptimerobot.com/)
- [Pingdom](https://www.pingdom.com/)
- [Healthchecks.io](https://healthchecks.io/)

Настройте проверку endpoint:
```
URL: http://your-server:8080/webhook/health
Interval: 5 minutes
Expected response: 200 OK
```

## Резервное копирование

### База данных SQLite

```bash
# Создание backup
sqlite3 data/contracts.db ".backup data/contracts_backup_$(date +%Y%m%d).db"

# Автоматический backup (cron)
crontab -e

# Добавить строку (backup каждый день в 3:00)
0 3 * * * sqlite3 /opt/contract-rag-bot/data/contracts.db ".backup /opt/contract-rag-bot/backups/contracts_$(date +\%Y\%m\%d).db"
```

### Qdrant vector store

```bash
# Создание backup директории
cp -r data/qdrant data/qdrant_backup_$(date +%Y%m%d)

# Или tar архив
tar -czf backups/qdrant_backup_$(date +%Y%m%d).tar.gz data/qdrant/
```

### Скрипт полного backup

Создайте `scripts/backup.sh`:

```bash
#!/bin/bash

BACKUP_DIR="/opt/contract-rag-bot/backups"
DATE=$(date +%Y%m%d_%H%M%S)

mkdir -p $BACKUP_DIR

# Database backup
sqlite3 /opt/contract-rag-bot/data/contracts.db ".backup $BACKUP_DIR/contracts_$DATE.db"

# Qdrant backup
tar -czf $BACKUP_DIR/qdrant_$DATE.tar.gz -C /opt/contract-rag-bot/data qdrant/

# Удалить backup старше 7 дней
find $BACKUP_DIR -name "*.db" -mtime +7 -delete
find $BACKUP_DIR -name "*.tar.gz" -mtime +7 -delete

echo "Backup completed: $DATE"
```

Сделайте исполняемым:
```bash
chmod +x scripts/backup.sh
```

Добавьте в cron:
```bash
0 2 * * * /opt/contract-rag-bot/scripts/backup.sh >> /opt/contract-rag-bot/logs/backup.log 2>&1
```

## Обновление приложения

### Systemd service

```bash
# Остановить сервис
sudo systemctl stop contract-rag-bot

# Перейти в директорию проекта
cd /opt/contract-rag-bot

# Создать backup
./scripts/backup.sh

# Получить обновления
git pull origin main

# Обновить зависимости
source venv/bin/activate
pip install --upgrade -r requirements.txt

# Запустить сервис
sudo systemctl start contract-rag-bot

# Проверить статус
sudo systemctl status contract-rag-bot
```

### Docker

```bash
# Остановить контейнер
docker-compose down

# Создать backup
docker exec contract-rag-bot python -m scripts.backup

# Получить обновления
git pull origin main

# Пересобрать образ
docker-compose build

# Запустить
docker-compose up -d

# Проверить логи
docker-compose logs -f
```

## Troubleshooting

### Проблема: Бот не отвечает

**Диагностика:**
```bash
# Проверить статус сервиса
sudo systemctl status contract-rag-bot

# Проверить логи
sudo journalctl -u contract-rag-bot -n 50
```

**Решения:**
1. Проверить `TELEGRAM_BOT_TOKEN` в .env
2. Проверить сетевое соединение
3. Перезапустить сервис: `sudo systemctl restart contract-rag-bot`

### Проблема: Webhook не получает события

**Диагностика:**
```bash
# Проверить что сервер слушает
netstat -tlnp | grep 8080

# Проверить firewall
sudo ufw status

# Проверить health endpoint
curl http://localhost:8080/webhook/health
```

**Решения:**
1. Убедиться что `ENABLE_WEBHOOKS=true`
2. Проверить firewall правила
3. Проверить URL в Google Apps Script
4. Проверить логи webhook обработчика

### Проблема: Rate limit ошибки

**Симптомы:**
```
WARNING: Rate limit hit (attempt 3/5), retrying...
```

**Решения:**
1. Проверить квоты API в Google Cloud Console
2. Уменьшить частоту запросов
3. Увеличить `DEBOUNCE_SECONDS` для реже запускаемой реиндексации

### Проблема: Высокое использование памяти

**Диагностика:**
```bash
# Проверить использование памяти
docker stats contract-rag-bot
# или
ps aux | grep python
```

**Решения:**
1. Увеличить RAM сервера
2. Уменьшить размер чанков в `src/indexing/chunker.py`
3. Настроить лимиты в systemd service:
   ```ini
   MemoryMax=2G
   MemoryHigh=1.5G
   ```

## Security Best Practices

### ✅ Обязательно

1. **Никогда не коммитить секреты в Git**
   ```bash
   # Проверить .gitignore
   cat .gitignore | grep -E "\.env|service_account\.json"
   ```

2. **Ограничить права доступа**
   ```bash
   chmod 600 .env
   chmod 600 service_account.json
   chmod 755 data/
   ```

3. **Использовать firewall**
   ```bash
   # Разрешить только необходимые порты
   sudo ufw allow 22/tcp   # SSH
   sudo ufw allow 80/tcp   # HTTP (если nginx)
   sudo ufw allow 443/tcp  # HTTPS (если nginx)
   sudo ufw allow 8080/tcp # Webhook (или через nginx)
   sudo ufw enable
   ```

4. **Регулярные обновления**
   ```bash
   sudo apt update && sudo apt upgrade -y
   pip install --upgrade -r requirements.txt
   ```

5. **Использовать HTTPS для webhooks**
   - Настроить SSL сертификат через Let's Encrypt
   - Использовать nginx reverse proxy

### ❌ Не делать

1. Не хранить API ключи в коде
2. Не запускать от root пользователя
3. Не открывать все порты в firewall
4. Не игнорировать предупреждения безопасности
5. Не использовать слабые пароли для сервера

## Дополнительные ресурсы

- [Документация Gemini API](https://ai.google.dev/docs)
- [Telegram Bot API](https://core.telegram.org/bots/api)
- [Qdrant Documentation](https://qdrant.tech/documentation/)
- [Docker Documentation](https://docs.docker.com/)
- [Nginx Documentation](https://nginx.org/en/docs/)

## Поддержка

При возникновении проблем:
1. Проверьте логи приложения
2. Проверьте документацию в `docs/`
3. Создайте issue в GitHub репозитории
4. Свяжитесь с командой разработки
