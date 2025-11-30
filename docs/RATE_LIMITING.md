# Rate Limiting для Gemini API

## Обзор

Проект использует интеллектуальную систему ограничения скорости запросов (rate limiting) с экспоненциальной задержкой (exponential backoff) для работы с Gemini API.

## Лимиты API

### Embedding модели
| Модель | Запросов/мин | Токенов/мин | Запросов/день |
|--------|--------------|-------------|---------------|
| gemini-embedding-001 | 3,000 | 1,000,000 | Безлимит |

### Текстовые модели
| Модель | Запросов/мин | Токенов/мин | Запросов/день |
|--------|--------------|-------------|---------------|
| gemini-2.5-flash-lite | 1,000 | 1,000,000 | Безлимит |
| gemini-2.5-flash | 250 | 250,000 | 2,500 |
| gemini-2.5-pro | 50 | 500,000 | 2,500 |

## Архитектура

### Класс GeminiRateLimiter

Основной класс для управления лимитами находится в `src/utils/rate_limiter.py`.

```python
class GeminiRateLimiter:
    """
    Rate limiter с экспоненциальной задержкой для Gemini API.

    Параметры:
    - requests_per_minute: максимум запросов в минуту
    - max_retries: максимум попыток повтора (по умолчанию 5)
    - base_delay: базовая задержка в секундах (по умолчанию 1.0)
    """
```

### Два предконфигурированных лимитера

#### 1. Embedding Limiter
```python
from src.utils.rate_limiter import get_embedding_limiter

limiter = get_embedding_limiter()
# Лимит: 2900 запросов/мин (запас от 3000)
# Макс. повторов: 5
```

#### 2. LLM Limiter
```python
from src.utils.rate_limiter import get_llm_limiter

limiter = get_llm_limiter()
# Лимит: 950 запросов/мин (запас от 1000)
# Макс. повторов: 5
```

## Использование

### Автоматическое применение (уже настроено)

Rate limiting автоматически применяется в:
- `src/rag/embeddings.py` - для векторных представлений
- `src/rag/llm.py` - для генерации ответов

### Ручное применение

#### Вариант 1: Метод execute_with_retry

```python
from src.utils.rate_limiter import get_embedding_limiter

async def embed_texts(texts: List[str]):
    limiter = get_embedding_limiter()

    async def _embed():
        # Ваш код обращения к API
        return await client.embed_content(...)

    return await limiter.execute_with_retry(_embed)
```

#### Вариант 2: Декоратор with_rate_limit

```python
from src.utils.rate_limiter import with_rate_limit, get_embedding_limiter

@with_rate_limit(get_embedding_limiter())
async def embed_single_text(text: str):
    # Функция автоматически получит rate limiting
    return await client.embed_content(text=text)
```

## Логика повторов

### Экспоненциальная задержка

При ошибке rate limit задержка вычисляется как:

```
delay = base_delay * (2 ^ attempt) + random_jitter
```

Пример для base_delay=1.0:
- Попытка 1: ~1 сек
- Попытка 2: ~2 сек
- Попытка 3: ~4 сек
- Попытка 4: ~8 сек
- Попытка 5: ~16 сек

### Обнаружение ошибок rate limit

Автоматически определяются следующие ошибки:
- HTTP 429 (Too Many Requests)
- "rate limit" в сообщении ошибки
- "quota" в сообщении ошибки
- "too many requests" в сообщении ошибки

### Обработка других ошибок

Ошибки, не связанные с rate limiting, пробрасываются немедленно без повторов.

## Логирование

### Успешные запросы
```
DEBUG: Request executed successfully after wait
```

### Rate limit hit
```
WARNING: Rate limit hit (attempt 2/5), retrying in 2.15s: 429 Too Many Requests
```

### Превышение лимита повторов
```
ERROR: Max retries (5) exceeded: 429 Too Many Requests
-> Выбрасывается RateLimitError
```

## Мониторинг

### Проверка статистики (в разработке)

```python
limiter = get_embedding_limiter()

# Получить статистику
stats = await limiter.get_stats()
print(f"Requests in last minute: {stats['requests_last_minute']}")
print(f"Total requests: {stats['total_requests']}")
print(f"Failed requests: {stats['failed_requests']}")
```

## Настройка

### Изменение параметров

Для изменения параметров отредактируйте `src/utils/rate_limiter.py`:

```python
def get_embedding_limiter() -> GeminiRateLimiter:
    """Лимитер для embedding запросов."""
    return GeminiRateLimiter(
        requests_per_minute=2900,  # Изменить здесь
        max_retries=5,             # Или здесь
        base_delay=1.0
    )
```

### Переменные окружения (будущая версия)

```bash
# .env
GEMINI_EMBEDDING_RPM=2900
GEMINI_LLM_RPM=950
GEMINI_MAX_RETRIES=5
GEMINI_BASE_DELAY=1.0
```

## Best Practices

### ✅ Рекомендуется

1. **Использовать предконфигурированные лимитеры**
   ```python
   limiter = get_embedding_limiter()  # Не создавать новые экземпляры
   ```

2. **Логировать ошибки**
   ```python
   try:
       result = await limiter.execute_with_retry(func)
   except RateLimitError as e:
       logger.error(f"Rate limit exceeded: {e}")
   ```

3. **Группировать запросы**
   ```python
   # Вместо множества одиночных запросов
   results = await asyncio.gather(*[
       limiter.execute_with_retry(embed_single, text)
       for text in texts
   ])
   ```

### ❌ Не рекомендуется

1. **Создавать множество лимитеров**
   ```python
   # ПЛОХО: создает отдельный счетчик для каждого вызова
   def bad_function():
       limiter = GeminiRateLimiter(...)  # Новый каждый раз!
   ```

2. **Игнорировать RateLimitError**
   ```python
   # ПЛОХО: может привести к потере данных
   try:
       await limiter.execute_with_retry(func)
   except RateLimitError:
       pass  # Не делать так!
   ```

3. **Использовать слишком агрессивные лимиты**
   ```python
   # ПЛОХО: превышает официальный лимит API
   limiter = GeminiRateLimiter(requests_per_minute=5000)  # Gemini дает 3000!
   ```

## Тестирование

Запуск тестов rate limiter:

```bash
pytest tests/test_rate_limiter.py -v
```

Тесты покрывают:
- ✅ Базовое выполнение с задержкой
- ✅ Экспоненциальную задержку
- ✅ Обнаружение rate limit ошибок
- ✅ Превышение максимума повторов
- ✅ Немедленный проброс не-rate-limit ошибок
- ✅ Корректное вычисление задержки

## Troubleshooting

### Проблема: Слишком много повторов

**Симптомы:**
```
WARNING: Rate limit hit (attempt 5/5)...
ERROR: Max retries exceeded
```

**Решения:**
1. Увеличить `max_retries` в лимитере
2. Уменьшить `requests_per_minute`
3. Добавить задержку между батчами запросов
4. Проверить квоты API в Google Cloud Console

### Проблема: Медленная индексация

**Симптомы:**
- Индексация занимает очень много времени
- Частые сообщения "retrying in X seconds"

**Решения:**
1. Проверить текущий RPM лимит (возможно, слишком консервативный)
2. Использовать batch embedding вместо одиночных запросов
3. Рассмотреть параллельную обработку с несколькими API ключами

### Проблема: RateLimitError несмотря на лимиты

**Возможные причины:**
1. Другой процесс использует тот же API ключ
2. Дневной лимит запросов исчерпан (для non-embedding моделей)
3. Проблемы на стороне Google API

**Диагностика:**
```python
import logging
logging.basicConfig(level=logging.DEBUG)
# Включить DEBUG логирование для детальной информации
```

## Дополнительные ресурсы

- [Google Gemini API Rate Limits](https://ai.google.dev/gemini-api/docs/rate-limits)
- [Exponential Backoff Best Practices](https://cloud.google.com/apis/design/errors#error_retries)
- Исходный код: `src/utils/rate_limiter.py`
- Тесты: `tests/test_rate_limiter.py`
