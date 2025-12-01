# Решение проблемы "User location is not supported for the API use"

## Проблема

При использовании Gemini API возникает ошибка:
```
400 FAILED_PRECONDITION. User location is not supported for the API use.
```

## Причина

Ошибка **НЕ связана с IP-адресом**, с которого идут запросы. Даже при использовании VPN из разрешенной зоны, Google проверяет **метаданные проекта Google Cloud**:

1. **Billing Account location** - где зарегистрирован платежный аккаунт
2. **Project owner account** - откуда был создан проект
3. **Organization location** - если проект привязан к организации

Если хотя бы один из этих параметров указывает на ограниченный регион (Россия, Беларусь и др.), API будет заблокирован независимо от VPN.

## Диагностика выполнена

```bash
# Запустите диагностический скрипт:
source venv/bin/activate
python scripts/diagnose_gemini.py
```

Результаты показали:
- ✅ VPN работает (IP: 92.51.37.22, Германия)
- ✅ DNS и сеть в порядке
- ❌ Проект Google Cloud имеет региональные ограничения

## Решения

### Решение 1: Создать новый проект Google Cloud (РЕКОМЕНДУЕТСЯ)

#### Требования:
- Новый Google аккаунт из разрешенной зоны
- Платежная карта из разрешенной зоны
- VPN из разрешенной зоны (на время создания проекта)

#### Шаги:

1. **Подготовка аккаунта**

   Используйте Google аккаунт, который:
   - Создан в разрешенной зоне (США, Европа, и т.д.)
   - Никогда не был привязан к российским проектам/биллингу
   - Имеет номер телефона из разрешенной зоны (опционально, но желательно)

2. **Включите VPN**

   ```bash
   # Проверьте текущий IP
   curl https://ipinfo.io/json

   # Должно показать страну из разрешенной зоны (US, DE, etc.)
   ```

3. **Создайте новый проект**

   - Откройте: https://console.cloud.google.com
   - **НЕ ЗАКРЫВАЙТЕ VPN!**
   - Create New Project → "gemini-api-project"

4. **Настройте Billing Account**

   **КРИТИЧЕСКИ ВАЖНО:**
   ```
   1. Billing → Create Billing Account
   2. Country: Выберите НЕ Россию (например, США, Германия)
   3. Payment method: Карта из той же страны
   4. Address: Адрес из разрешенной зоны
   ```

   **Проверка:**
   - Billing → Account management
   - Country должна быть из разрешенной зоны

5. **Включите Generative Language API**

   ```
   1. APIs & Services → Library
   2. Найдите: "Generative Language API"
   3. Enable
   ```

6. **Создайте API Key**

   ```
   1. APIs & Services → Credentials
   2. Create Credentials → API Key
   3. НЕ УСТАНАВЛИВАЙТЕ ограничений по IP/домену!
   4. (Опционально) Ограничьте только API: Generative Language API
   ```

7. **Протестируйте новый ключ**

   ```bash
   # Обновите .env
   GOOGLE_API_KEY=ваш_новый_ключ

   # Запустите тест
   python scripts/diagnose_gemini.py
   ```

   Должно вывести: ✓ All checks passed!

### Решение 2: Проверить ограничения API ключа

Если у вас уже есть проект из разрешенной зоны, но ключ не работает:

1. **Откройте Google Cloud Console**
   ```
   https://console.cloud.google.com/apis/credentials
   ```

2. **Найдите ваш API Key**
   - Нажмите на название ключа

3. **Проверьте ограничения:**

   **Application restrictions:**
   - ✅ Должно быть: "None"
   - ❌ Если есть ограничения по IP/HTTP referrer - уберите их

   **API restrictions:**
   - ✅ Должно быть: "Restrict key" → "Generative Language API"
   - ❌ Если выбрано "Don't restrict key" - тоже работает

4. **Если есть ограничения - создайте новый ключ:**
   - Create Credentials → API Key
   - БЕЗ ограничений по IP/домену

### Решение 3: Сменить Billing Account

Если проект создан давно и привязан к российскому Billing Account:

1. **Создайте новый Billing Account:**
   ```
   Billing → Create Billing Account
   - Country: США / Германия / и т.д. (НЕ Россия)
   - Карта из той же страны
   ```

2. **Привяжите проект к новому аккаунту:**
   ```
   Billing → Account management
   → Projects → Link a project
   → Выберите ваш проект
   ```

3. **Создайте новый API Key** (ВАЖНО!)
   - Старые ключи могут остаться заблокированными
   - Создайте новый ключ после смены Billing Account

### Решение 4: Использовать HTTP Proxy (временное)

Если нужно срочное решение на время создания нового проекта:

```python
# См. scripts/test_with_proxy.py

import aiohttp

PROXY_URL = "http://your-proxy:port"

async with aiohttp.ClientSession() as session:
    async with session.post(
        gemini_api_url,
        json=payload,
        proxy=PROXY_URL  # Все запросы через прокси
    ) as response:
        ...
```

**Недостатки:**
- Нестабильно
- Требует платный прокси-сервис
- Может быть заблокировано Google

### Решение 5: Альтернативные embedding модели

Если Gemini недоступен, используйте альтернативы:

#### OpenAI Embeddings

```bash
pip install openai langchain-openai
```

```python
# src/rag/embeddings.py
from langchain_openai import OpenAIEmbeddings

def get_embeddings():
    return OpenAIEmbeddings(
        model="text-embedding-3-small",  # 1536 dims
        openai_api_key=settings.OPENAI_API_KEY
    )
```

#### Cohere Embeddings

```bash
pip install cohere langchain-cohere
```

```python
from langchain_cohere import CohereEmbeddings

def get_embeddings():
    return CohereEmbeddings(
        model="embed-multilingual-v3.0",
        cohere_api_key=settings.COHERE_API_KEY
    )
```

#### HuggingFace (локально, бесплатно)

```bash
pip install sentence-transformers
```

```python
from langchain_community.embeddings import HuggingFaceEmbeddings

def get_embeddings():
    return HuggingFaceEmbeddings(
        model_name="intfloat/multilingual-e5-large",  # Поддержка русского
        model_kwargs={'device': 'cpu'}
    )
```

**Изменения в коде:**
- Обновите `VECTOR_DIMENSION` в `src/vector_store/collections.py`
- Gemini: 3072 → OpenAI: 1536 → Cohere: 1024
- Пересоздайте Qdrant коллекции

## Проверка решения

После применения любого из решений запустите:

```bash
# Полная диагностика
python scripts/diagnose_gemini.py

# Тест подключения
python scripts/test_connection.py

# Если все работает:
# ✓ All checks passed!
# ✓ Google Sheets API works!
# ✓ Gemini API works! Embedding dimension: 3072
```

## Часто задаваемые вопросы

### Q: Я использую VPN, почему все равно ошибка?

**A:** Google проверяет НЕ IP-адрес запроса, а **метаданные проекта Google Cloud**:
- Где зарегистрирован Billing Account
- Откуда был создан проект
- К какой организации привязан проект

VPN защищает ваши запросы, но не меняет историю проекта.

### Q: У меня проект из другой зоны, почему не работает?

**A:** Возможные причины:
1. Billing Account все еще российский
2. API Key имеет ограничения
3. Проект был ПЕРЕНЕСЕН из России (история сохраняется)

**Решение:** Создайте НОВЫЙ проект с чистой историей.

### Q: Можно ли использовать российский Service Account?

**A:** ДА! Service Account используется ТОЛЬКО для Google Sheets/Docs API, у которых нет региональных ограничений.

Только Gemini API имеет ограничения по регионам.

### Q: Нужно ли мне постоянно держать VPN включенным?

**A:** Зависит от решения:
- **Если создали новый проект из разрешенной зоны** → VPN НЕ нужен
- **Если используете прокси** → Да, нужен
- **Для создания проекта** → Да, включите VPN

После создания правильного проекта VPN для работы API НЕ требуется.

## Рекомендации

✅ **ЛУЧШЕЕ РЕШЕНИЕ:**
1. Создайте новый Google аккаунт (через VPN)
2. Создайте новый проект Google Cloud (через VPN)
3. Настройте Billing из разрешенной зоны
4. Получите новый Gemini API Key
5. VPN можно отключить - API будет работать

⚠️ **НЕ РЕКОМЕНДУЕТСЯ:**
- Использовать прокси постоянно (нестабильно)
- Пытаться "исправить" старый российский проект
- Использовать VPN без смены Billing Account

## Дополнительная информация

- Официальная документация: https://ai.google.dev/gemini-api/docs/available-regions
- Список поддерживаемых регионов: https://ai.google.dev/gemini-api/docs/available-regions#available_regions
- Google Cloud Billing: https://cloud.google.com/billing/docs/how-to/modify-project

## Поддержка

Если после применения всех решений проблема сохраняется:
1. Запустите `python scripts/diagnose_gemini.py`
2. Сохраните вывод
3. Проверьте Billing Account в Google Cloud Console
4. Убедитесь, что используете НОВЫЙ проект, а не старый
