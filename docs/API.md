# API и Архитектура системы

## Содержание

- [Архитектура](#архитектура)
- [Компоненты системы](#компоненты-системы)
- [Потоки данных](#потоки-данных)
- [API Reference](#api-reference)
- [Модели данных](#модели-данных)

## Архитектура

### High-Level Overview

```
┌─────────────────────────────────────────────────────────────┐
│                     Telegram Bot                            │
│               (python-telegram-bot)                         │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ↓
┌─────────────────────────────────────────────────────────────┐
│                   Bot Handlers                              │
│  ┌───────────┐ ┌──────────────┐ ┌──────────────────────┐   │
│  │  /start   │ │ Organization │ │   Question & RAG     │   │
│  │  /help    │ │    Search    │ │  Answer Generation   │   │
│  │  /cancel  │ └──────────────┘ └──────────────────────┘   │
│  └───────────┘                                              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │           Admin Commands                              │  │
│  │  /reindex  /reset  /debug                             │  │
│  └───────────────────────────────────────────────────────┘  │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ↓
┌─────────────────────────────────────────────────────────────┐
│                    RAG Pipeline                             │
│  ┌──────────────┐    ┌─────────────┐    ┌──────────────┐   │
│  │  Embeddings  │───▶│ Vector      │───▶│     LLM      │   │
│  │  (Gemini)    │    │ Search      │    │  (Gemini)    │   │
│  └──────────────┘    │ (Qdrant)    │    └──────────────┘   │
│                      └─────────────┘                        │
└──────────────────────┬──────────────────────────────────────┘
                       │
        ┌──────────────┼──────────────┐
        ↓              ↓               ↓
┌──────────────┐ ┌──────────┐  ┌─────────────┐
│   SQLite DB  │ │  Qdrant  │  │ Google APIs │
│  (metadata)  │ │ (vectors)│  │ (Sheets/Docs│
└──────────────┘ └──────────┘  └─────────────┘
```

### Technology Stack

| Слой | Технология |
|------|-----------|
| Bot Framework | python-telegram-bot v20+ (async) |
| RAG | LangChain |
| Vector DB | Qdrant (embedded) |
| Relational DB | SQLite + SQLAlchemy + aiosqlite |
| LLM | Gemini 2.5 Flash Lite |
| Embeddings | Gemini Embedding 001 (3072 dims) |
| APIs | Google Sheets API, Google Docs API |
| Webhook Server | aiohttp |

## Компоненты системы

### 1. Bot Layer (`src/bot/`)

#### Handlers

**start.py** - Базовые команды
```python
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE)
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE)
async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE)
```

**organization.py** - Поиск организаций
```python
async def organization_search(update: Update, context: ContextTypes.DEFAULT_TYPE)
async def organization_selected(update: Update, context: ContextTypes.DEFAULT_TYPE)
```

**question.py** - Обработка вопросов и RAG
```python
async def question_handler(update: Update, context: ContextTypes.DEFAULT_TYPE)
```

**admin.py** - Админ команды
```python
async def reindex_command(update: Update, context: ContextTypes.DEFAULT_TYPE)
async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE)
async def debug_command(update: Update, context: ContextTypes.DEFAULT_TYPE)
```

#### States

```python
class BotState(str, Enum):
    WAITING_ORGANIZATION = "waiting_organization"
    WAITING_QUESTION = "waiting_question"
    IDLE = "idle"
```

### 2. Database Layer (`src/database/`)

#### Models (`models.py`)

**Organization** - Организации
```python
class Organization(Base):
    id: int
    canonical_name: str
    responsible_person: str | None
    created_at: datetime
    updated_at: datetime | None
```

**OrganizationAlias** - Алиасы для поиска
```python
class OrganizationAlias(Base):
    id: int
    organization_id: int
    alias: str
    alias_normalized: str
    source: str  # auto, manual, learned
```

**Contract** - Договоры
```python
class Contract(Base):
    id: int
    organization_id: int
    contract_number: str
    contract_date: datetime | None
    full_text: str | None
    is_deleted: bool  # Soft delete flag
    deleted_at: datetime | None
    spreadsheet_row_id: int | None
```

#### Repository (`repository.py`)

**OrganizationRepository**
```python
@staticmethod
async def create_organization(session, name: str) -> Organization
async def find_by_name(session, name: str) -> Organization | None
async def get_all(session) -> List[Organization]
```

**ContractRepository**
```python
@staticmethod
async def create_contract(session, org_id: int, data: dict) -> Contract
async def update_contract(session, contract_id: int, data: dict)
async def get_by_organization(session, org_id: int) -> List[Contract]
async def mark_contract_deleted(session, contract_id: int) -> bool
async def get_deleted_contracts(session) -> List[Contract]
```

### 3. Vector Store (`src/vector_store/`)

#### Collections (`collections.py`)

```python
ORGANIZATIONS_COLLECTION = "organizations"
CONTRACT_CHUNKS_COLLECTION = "contract_chunks"

EMBEDDING_DIMENSION = 3072  # gemini-embedding-001
```

#### Search (`search.py`)

```python
async def search_organizations(
    query: str,
    limit: int = 10
) -> List[Dict]

async def search_contract_chunks(
    query: str,
    organization_id: int,
    limit: int = 5
) -> List[Dict]

async def index_organization(org: Organization)
async def index_contract_chunks(contract: Contract, chunks: List[Dict])
async def mark_chunks_deleted(contract_id: int, is_deleted: bool = True)
async def delete_chunks_by_contract(contract_id: int)
```

### 4. RAG Pipeline (`src/rag/`)

#### Embeddings (`embeddings.py`)

```python
class GeminiEmbeddings:
    async def embed_query(self, text: str) -> List[float]
    async def embed_documents(self, texts: List[str]) -> List[List[float]]
```

#### LLM (`llm.py`)

```python
class GeminiLLM:
    async def ainvoke(self, prompt: str) -> str
    async def classify_intent(self, question: str) -> str
```

#### Chain (`chain.py`)

```python
async def run_rag_chain(
    question: str,
    organization_id: int,
    enable_intent: bool = True
) -> Dict[str, Any]
```

### 5. Indexing (`src/indexing/`)

#### Pipeline (`pipeline.py`)

```python
async def run_full_indexing() -> Dict[str, Any]
```

**Этапы:**
1. Fetch data from Google Sheets
2. Create/update organizations
3. Process contracts
4. Extract full text from Google Docs/PDFs
5. Chunk documents
6. Index in Qdrant
7. Cleanup soft-deleted contracts

#### Incremental (`incremental.py`)

```python
async def index_contracts_by_rows(
    range_notation: str  # e.g., "A5:K10"
) -> Dict[str, Any]

async def delete_contracts_by_rows(
    row_numbers: List[int]
) -> Dict[str, Any]
```

#### Chunker (`chunker.py`)

```python
class LegalDocumentChunker:
    def chunk_document(
        self,
        text: str,
        contract_number: str
    ) -> List[Dict]

    @staticmethod
    def create_metadata_chunk(
        contract_number: str,
        metadata_fields: Dict[str, any]
    ) -> Dict
```

### 6. Google APIs (`src/google_api/`)

#### Sheets (`sheets.py`)

```python
class GoogleSheetsClient:
    async def fetch_all_rows() -> List[Dict]
    async def fetch_rows_by_range(range_notation: str) -> List[Dict]
```

#### Docs (`docs.py`)

```python
class GoogleDocsClient:
    async def extract_text(doc_url: str) -> str | None
```

Поддерживает:
- Google Docs
- PDF файлы (через PyPDF2)

### 7. Webhooks (`src/webhooks/`)

#### Server (`server.py`)

```python
class WebhookServer:
    async def start()
    async def stop()
    async def handle_webhook(request) -> Response
```

**Endpoints:**
- `POST /webhook` - прием событий
- `GET /webhook/health` - health check
- `GET /webhook/status` - статус pending событий

#### Handlers (`handlers.py`)

```python
async def process_webhook_event(event_data: dict) -> Dict[str, Any]
```

**Event types:**
- `spreadsheet_update` - изменение Google Sheets
- `document_update` - изменение Google Docs

#### Debouncer (`debouncer.py`)

```python
class EventDebouncer:
    async def add_event(event_data: dict)
    async def get_pending_events() -> List[dict]
    async def process_due_events()
```

### 8. Utils (`src/utils/`)

#### Rate Limiter (`rate_limiter.py`)

```python
class GeminiRateLimiter:
    async def execute_with_retry(
        func: Callable,
        *args, **kwargs
    ) -> Any

def get_embedding_limiter() -> GeminiRateLimiter
def get_llm_limiter() -> GeminiRateLimiter
```

**Limits:**
- Embeddings: 2900 req/min
- LLM: 950 req/min

#### Transliteration (`transliteration.py`)

```python
def transliterate_cyrillic_to_latin(text: str) -> str
def transliterate_latin_to_cyrillic(text: str) -> str
```

## Потоки данных

### Flow 1: User Question → RAG Answer

```
1. User sends message: "Какие условия оплаты?"

2. organization.py checks context → organization selected

3. question.py invokes RAG chain:
   ↓
4. classify_intent() → "payment_terms"
   ↓
5. embed_query() → [3072-dim vector]
   ↓
6. search_contract_chunks(org_id, vector) → top 5 chunks
   ↓
7. build prompt with chunks + question
   ↓
8. LLM generates answer
   ↓
9. Send to user
```

### Flow 2: Webhook → Incremental Indexing

```
1. User edits row 5 in Google Sheets

2. Apps Script onChange trigger

3. POST /webhook with:
   {
     "event_type": "spreadsheet_update",
     "metadata": {"range": "A5:K5"}
   }

4. Debouncer adds event (60s window)

5. After 60s, process_webhook_event():
   ↓
6. index_contracts_by_rows("A5:K5")
   ↓
7. Fetch row data from Sheets
   ↓
8. Update contract in DB
   ↓
9. Extract full text (if doc_url changed)
   ↓
10. Chunk document
   ↓
11. Delete old chunks from Qdrant
   ↓
12. Index new chunks
   ↓
13. Done - contract updated
```

### Flow 3: Organization Search

```
1. User types: "Страйкпланет"

2. search_organizations("Страйкпланет")
   ↓
3. Generate aliases:
   - "страйкпланет"
   - "strayeplanet"
   - "ООО Страйкпланет"
   ↓
4. embed_query() → vector
   ↓
5. Qdrant semantic search
   ↓
6. Top results with similarity scores
   ↓
7. Show inline keyboard with organizations
   ↓
8. User selects → save org_id to context
```

## API Reference

### Public Functions

#### Indexing

```python
# Full reindex
from src.indexing.pipeline import run_full_indexing
result = await run_full_indexing()
# Returns: {"status": "success", "indexed_count": 123, ...}

# Incremental
from src.indexing.incremental import index_contracts_by_rows
result = await index_contracts_by_rows("A5:K10")
# Returns: {"status": "success", "updated_count": 6, ...}
```

#### Search

```python
# Search organizations
from src.vector_store.search import search_organizations
results = await search_organizations("Страйкпланет", limit=10)
# Returns: [{"org_id": 1, "name": "...", "score": 0.95}, ...]

# Search contract chunks
from src.vector_store.search import search_contract_chunks
chunks = await search_contract_chunks(
    query="условия оплаты",
    organization_id=1,
    limit=5
)
# Returns: [{"text": "...", "contract_number": "...", "score": 0.87}, ...]
```

#### RAG

```python
# Run RAG chain
from src.rag.chain import run_rag_chain
result = await run_rag_chain(
    question="Какие условия оплаты?",
    organization_id=1,
    enable_intent=True
)
# Returns: {
#   "answer": "Согласно п. 3.1...",
#   "intent": "payment_terms",
#   "chunks_used": [...]
# }
```

#### Database

```python
# Get organization
from src.database.repository import OrganizationRepository
async for session in get_session():
    org = await OrganizationRepository.find_by_name(session, "ООО Тест")

# Get contracts
from src.database.repository import ContractRepository
async for session in get_session():
    contracts = await ContractRepository.get_by_organization(session, org_id=1)
```

## Модели данных

### Vector Payloads

#### Organization Vector

```json
{
  "org_id": 1,
  "canonical_name": "ООО Страйкпланет",
  "alias": "страйкпланет",
  "alias_source": "auto"
}
```

#### Contract Chunk Vector

```json
{
  "contract_id": 123,
  "contract_number": "ДП-2025-001",
  "organization_id": 1,
  "organization_name": "ООО Страйкпланет",
  "chunk_index": 0,
  "section_hint": "3. УСЛОВИЯ ОПЛАТЫ",
  "is_deleted": false
}
```

### Webhook Event

```json
{
  "event_type": "spreadsheet_update",
  "resource_id": "1a2b3c4d5e...",
  "operation": "UPDATE",
  "metadata": {
    "sheet_name": "Contract Registry 2025",
    "range": "A5:K10",
    "row": 5,
    "num_rows": 6,
    "timestamp": "2026-01-13T12:00:00Z"
  }
}
```

## Configuration

См. `src/config.py` для всех настроек.

Основные:
```python
TELEGRAM_BOT_TOKEN: str
GOOGLE_API_KEY: str
GEMINI_LLM_MODEL: str = "gemini-2.5-flash-lite"
GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
CHUNK_SIZE: int = 800
CHUNK_OVERLAP: int = 150
ENABLE_WEBHOOKS: bool = False
ENABLE_INCREMENTAL_INDEXING: bool = True
ENABLE_INTENT_CLASSIFICATION: bool = True
```

## Performance

### Benchmarks

| Операция | Время (10 contracts) | Время (100 contracts) |
|----------|---------------------|-----------------------|
| Full reindex | 45s | 300s |
| Incremental (5 rows) | 10s | 10s |
| Organization search | 200ms | 200ms |
| RAG answer | 2-5s | 2-5s |

### Optimization Tips

1. **Use incremental indexing** for < 50 rows
2. **Enable intent classification** to save 50-65% tokens
3. **Adjust chunk size** based on document complexity
4. **Monitor rate limits** (2900 req/min for embeddings)

## Security

- ✅ Service account с минимальными правами
- ✅ ADMIN_USER_IDS для защиты admin команд
- ✅ WEBHOOK_SECRET_TOKEN для защиты webhook
- ✅ Все секреты в .env
- ✅ .gitignore для service_account.json

## Мониторинг

Все компоненты логируют в Python logging:

```python
import logging
logger = logging.getLogger(__name__)
```

Просмотр логов:
```bash
sudo journalctl -u contract-rag-bot -f
```

## Расширение системы

### Добавление нового поля в Contract

1. Обновить `src/database/models.py`
2. Создать миграцию (или пересоздать БД)
3. Обновить `src/google_api/sheets.py` для парсинга
4. Обновить `src/indexing/chunker.py` если нужно включить в chunks
5. Тестировать

### Добавление нового бота-команды

1. Создать handler в `src/bot/handlers/`
2. Зарегистрировать в `src/main.py`
3. Добавить в `/help` описание
4. Тестировать

### Интеграция с другим LLM

1. Создать wrapper в `src/rag/llm.py`
2. Обновить `get_gemini_llm()` или создать новый getter
3. Обновить `src/config.py` для настроек
4. Тестировать

## Дополнительно

См. также:
- [DEPLOYMENT.md](./DEPLOYMENT.md) - развертывание
- [TESTING.md](./TESTING.md) - тестирование
- [WEBHOOKS.md](./WEBHOOKS.md) - настройка webhooks
