# Contract RAG Telegram Bot

Production-ready Telegram bot for querying contract information using Retrieval-Augmented Generation (RAG) with Google Gemini and Qdrant vector database.

## Features

- **Semantic Organization Search**: Find organizations by name with fuzzy matching and transliteration
- **Contract Question Answering**: Ask natural language questions about contracts
- **RAG Pipeline**: Retrieve relevant contract chunks and generate accurate answers
- **Automatic Indexing**: Load contracts from Google Sheets and extract full text from Google Docs/PDFs
- **Embedded Vector Database**: Qdrant runs locally, no separate server required
- **Multi-language Support**: Handles both Cyrillic and Latin organization names
- **🆕 Rate Limiting**: Intelligent exponential backoff for Gemini API to prevent quota exhaustion
- **🆕 Webhook Server**: Automatic reindexing when Google Sheets/Docs are updated
- **🆕 Event Debouncer**: Groups rapid changes to prevent excessive reindexing
- **🆕 Incremental Indexing**: Index only changed rows instead of full reindex for better performance
- **🆕 PDF Support**: Extract and index text from PDF contract documents
- **🆕 Memory Optimization**: Efficient handling of large documents and batch processing
- **🆕 Improved System Prompt**: Version 2.0 with better RAG accuracy and structured responses
- **🆕 Auto-Generated Contract Numbers**: Automatic identification for contracts without numbers
- **🆕 Soft Delete**: Smart deletion that filters contracts from search without modifying Google Sheets
- **🆕 Prompt Optimization ("Matryoshka")**: 50-65% token savings through intent-based multi-stage prompting
- **🆕 Multi-Sheet Support**: Index 22+ Google Sheets simultaneously with dynamic schema detection
- **🆕 Runtime Administrator System**: Self-service admin onboarding via `/make_me_admin` command
- **🆕 Universal Processor**: Parse ANY sheet structure automatically without predefined schemas
- **🆕 Auto-Discovery**: Automatically detect and index new sheets added to the workbook
- **🆕 Schema Change Detection**: Auto-reindex when columns are added/removed

## Architecture

### Technology Stack

| Component | Technology |
|-----------|------------|
| Telegram Bot | python-telegram-bot (v20+, async) |
| RAG Framework | LangChain |
| Vector Database | **Qdrant (embedded or server mode)** |
| Relational DB | SQLite + aiosqlite |
| LLM | gemini-2.5-flash-lite |
| Embeddings | gemini-embedding-001 (3072 dims) |
| Data Sources | Google Sheets API + Google Docs API |
| Webhook Server | aiohttp (port 8080) |

### Key Features

- **No Docker Required**: Qdrant runs embedded in the Python process
- **Single Process**: All services run in one application
- **Async-First**: Built with asyncio for optimal performance
- **Production-Ready**: Proper error handling, logging, and admin controls

## Installation

### Prerequisites

- Python 3.12+
- Google Cloud Project with enabled APIs:
  - Google Sheets API
  - Google Docs API
  - Google Drive API
- Service Account JSON file
- Gemini API key
- Telegram Bot token

### Setup Steps

1. **Clone and setup environment**

```bash
cd /opt/contract-rag-bot
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or: venv\Scripts\activate  # Windows
```

2. **Install dependencies**

```bash
pip install -r requirements.txt
```

3. **Configure environment**

```bash
cp .env.example .env
# Edit .env with your credentials
```

Required environment variables:
- `TELEGRAM_BOT_TOKEN` - From @BotFather
- `GOOGLE_API_KEY` - Gemini API key
- `GOOGLE_SPREADSHEET_ID` - Your contract registry spreadsheet
- `GOOGLE_SERVICE_ACCOUNT_FILE` - Path to service account JSON

Optional webhook settings:
- `ENABLE_WEBHOOKS` - Enable webhook server (default: true)
- `WEBHOOK_PORT` - Webhook server port (default: 8080)
- `WEBHOOK_DEBOUNCE_SECONDS` - Event debounce window (default: 60)
- `WEBHOOK_SECRET_TOKEN` - Authentication token for webhook requests

Optional incremental indexing settings:
- `ENABLE_INCREMENTAL_INDEXING` - Use incremental indexing for webhooks (default: true)
- `INCREMENTAL_MAX_ROWS` - Max rows for incremental mode, fallback to full if exceeded (default: 50)

4. **Add Google Service Account file**

```bash
# Place your service_account.json in project root
cp /path/to/your/service_account.json ./
```

5. **Run the bot**

```bash
python -m src.main
```

6. **Initial indexing**

Open Telegram, find your bot, and run:
```
/start
/reindex
```

## Usage

### User Commands

- `/start` - Start conversation with bot
- `/help` - Show help message
- `/org` - Select different organization
- `/cancel` - Cancel current conversation

### Admin Commands

Admin users (configured in `ADMIN_USER_IDS` or via runtime):

**General Admin:**
- `/make_me_admin` - Grant yourself administrator privileges (self-service)
- `/reindex` - Reindex all enabled contracts from Google Sheets
- `/reset` - **⚠️ DANGER**: Delete all data and reset database

**Multi-Sheet Management:**
- `/list_sheets` - Show all available sheets with status
- `/enable_sheet <name>` - Enable sheet for indexing
- `/disable_sheet <name>` - Disable sheet from indexing
- `/sheet_info <name>` - Detailed information about specific sheet

### Example Conversation

```
User: Страйкпланет

Bot: Найдено организаций: 1
     [Click: ООО "Страйкпланет" [0.95]]

User: Какие условия оплаты?

Bot: Согласно п. 3.1 Договора №123 от 01.01.2024,
     оплата производится ежемесячно в течение 5
     банковских дней с момента предоставления акта.
```

## Project Structure

```
project-agent/
├── src/
│   ├── bot/                    # Telegram bot handlers
│   │   ├── handlers/
│   │   │   ├── start.py       # /start, /help commands (enhanced with roles)
│   │   │   ├── organization.py # Organization search
│   │   │   ├── question.py    # Question answering
│   │   │   ├── admin.py       # Admin commands (/reindex, /make_me_admin)
│   │   │   └── sheet_admin.py # 🆕 Multi-sheet management commands
│   │   ├── states.py          # Conversation states
│   │   └── keyboards.py       # Inline keyboards
│   │
│   ├── database/              # SQLite database layer
│   │   ├── models.py         # SQLAlchemy models (+ SheetMetadata)
│   │   ├── connection.py     # DB connection manager
│   │   ├── repository.py     # CRUD operations (+ SheetMetadataRepository)
│   │   └── admin_manager.py  # 🆕 Runtime admin management
│   │
│   ├── vector_store/         # Qdrant vector database
│   │   ├── client.py         # Embedded Qdrant client
│   │   ├── collections.py    # Collection schemas
│   │   └── search.py         # Semantic search
│   │
│   ├── rag/                  # RAG pipeline
│   │   ├── embeddings.py     # Gemini embeddings wrapper
│   │   ├── llm.py           # Gemini LLM wrapper
│   │   ├── prompts.py       # System prompts (Version 2.0)
│   │   └── chain.py         # RAG chain assembly
│   │
│   ├── indexing/            # Document indexing
│   │   ├── chunker.py       # Smart legal doc chunker
│   │   ├── alias_generator.py # Organization aliases
│   │   ├── pipeline.py      # Indexing orchestrator
│   │   ├── incremental.py   # Incremental indexing
│   │   └── multi_sheet_indexer.py # 🆕 Multi-sheet orchestration
│   │
│   ├── schema_registry/     # 🆕 Dynamic schema management
│   │   ├── registry.py      # Schema storage and persistence
│   │   ├── schema_detector.py # Auto-detection of sheet types
│   │   └── field_mapper.py  # Field name normalization
│   │
│   ├── sheet_processing/    # 🆕 Dynamic sheet processors
│   │   ├── base_processor.py     # Abstract base class
│   │   ├── standard_processor.py # Standard contract sheets
│   │   ├── nda_processor.py      # NDA sheets
│   │   ├── custom_processor.py   # Unknown/custom structures
│   │   ├── universal_processor.py # 🆕 ANY structure (default)
│   │   └── processor_factory.py  # Factory pattern
│   │
│   ├── google_api/          # Google APIs integration
│   │   ├── auth.py          # Service account auth
│   │   ├── sheets.py        # Sheets API wrapper
│   │   └── docs.py          # Docs API wrapper (with PDF support)
│   │
│   ├── webhooks/            # 🆕 Webhook server
│   │   ├── server.py        # aiohttp HTTP server
│   │   ├── handlers.py      # Webhook event handlers
│   │   └── debouncer.py     # Event debouncer
│   │
│   ├── utils/               # Utilities
│   │   ├── rate_limiter.py  # 🆕 Gemini API rate limiting
│   │   ├── logging.py       # Logging setup
│   │   ├── text_processing.py
│   │   └── transliteration.py
│   │
│   ├── config.py            # Configuration
│   └── main.py              # Application entry point
│
├── data/                    # Local data storage
│   ├── qdrant_storage/      # Vector database (auto-created)
│   ├── contracts.db         # SQLite database (auto-created)
│   └── runtime_admins.json  # 🆕 Runtime administrators (auto-created)
│
├── tests/                   # Test suite
│   ├── autotests/           # Automated test scripts
│   └── scripts/             # Manual testing utilities
│
├── docs/                    # Documentation
│   ├── DEPLOYMENT.md        # Deployment guide
│   ├── WEBHOOKS.md          # Webhook setup guide
│   ├── TESTING.md           # Testing guide
│   ├── API.md               # API documentation
│   ├── MIGRATION_SOFT_DELETE.md # Soft delete migration
│   └── CHANGELOG_INDEXING_FIX.md # Indexing fixes changelog
│
├── scripts/                 # Utility scripts
│   ├── apps_script.gs      # 🆕 Google Apps Script for webhooks
│   ├── backup_database.py  # Database backup
│   └── migrate_to_multi_sheet.py # Migration script
│
├── deployment/              # Deployment configurations
│   └── contract-rag-bot.service # systemd service file
│
├── requirements.txt         # Python dependencies
├── .env.example            # Environment template
├── CLAUDE.md               # Development guide for Claude Code
└── README.md               # This file
```

## Database Schema

### SQLite Tables

- **organizations** - Organization master data
- **organization_aliases** - Search aliases (transliterations, variations)
- **contracts** - Contract metadata and full text
- **indexing_logs** - Reindexing operation logs

### Qdrant Collections

- **organizations** (3072-dim vectors)
  - Semantic search for organization names

- **contract_chunks** (3072-dim vectors)
  - RAG retrieval with organization filtering

## Configuration

### Environment Variables

See `.env.example` for full configuration options.

Key settings:
- `CHUNK_SIZE` - Document chunk size (default: 800)
- `CHUNK_OVERLAP` - Chunk overlap (default: 150)
- `GEMINI_TEMPERATURE` - LLM temperature (default: 0.3)
- `ENABLE_INCREMENTAL_INDEXING` - Use incremental indexing (default: true)
- `INCREMENTAL_MAX_ROWS` - Max rows for incremental mode (default: 50)

### Google Sheets Format

**Universal Parser**: The system now supports **ANY** sheet structure automatically. No predefined columns required.

Common recognized columns (auto-detected):
- Организация / Клиент / Контрагент / Юр. лицо → `organization_name`
- Номер / № / Номер договора → `contract_number`
- Дата / Дата договора → `contract_date`
- Ссылка / Скан / Исходный файл → `document_link`
- Почта / Email → `email`
- ...and many more (see `src/schema_registry/field_mapper.py`)

**Reference tables** (without organization): For sheets like "Email Contacts" or "Projects & Legal Entities", the system creates a "[Справочник] SheetName" organization and indexes all data for RAG access.

**New sheets**: Automatically discovered and indexed when added to the workbook (requires Apps Script setup).

## API Rate Limits

### Gemini API

| Model | Requests/min | Tokens/min |
|-------|--------------|------------|
| gemini-embedding-001 | 3,000 | 1,000,000 |
| gemini-2.5-flash-lite | 1,000 | 1,000,000 |

The system handles rate limiting automatically with exponential backoff.

## Troubleshooting

### Common Issues

1. **"Service account file not found"**
   - Ensure `service_account.json` is in project root
   - Check `GOOGLE_SERVICE_ACCOUNT_FILE` in `.env`

2. **"Failed to fetch sheet data"**
   - Verify service account has access to spreadsheet
   - Check spreadsheet ID in `.env`

3. **"Gemini API failed"**
   - Verify API key is correct
   - Check you haven't exceeded rate limits

4. **"Organization not found"**
   - Run `/reindex` to index contracts
   - Check organization name spelling

### Logs

Logs are output to console. To save to file:

```python
# In src/main.py, modify setup_logging call:
setup_logging(log_level="INFO", log_file="./data/bot.log")
```

## Automatic Reindexing with Webhooks

The bot can automatically reindex contracts when Google Sheets or Google Docs are updated. With **incremental indexing**, only changed rows are reindexed instead of the entire sheet, providing massive performance improvements.

### Quick Setup

1. **Enable webhooks and incremental indexing** in `.env`:
```bash
ENABLE_WEBHOOKS=true
WEBHOOK_PORT=8080
WEBHOOK_DEBOUNCE_SECONDS=60
ENABLE_INCREMENTAL_INDEXING=true
INCREMENTAL_MAX_ROWS=50
```

2. **Configure Google Apps Script** (see [WEBHOOKS.md](docs/WEBHOOKS.md) for details):
```javascript
const WEBHOOK_URL = 'http://your-server:8080/webhook';

function onSpreadsheetEdit(e) {
  const payload = {
    event_type: 'spreadsheet_update',
    resource_id: SpreadsheetApp.getActiveSpreadsheet().getId(),
    metadata: { sheet_name: e.range.getSheet().getName() }
  };

  UrlFetchApp.fetch(WEBHOOK_URL, {
    method: 'post',
    contentType: 'application/json',
    payload: JSON.stringify(payload)
  });
}
```

3. **Check webhook status**:
```bash
curl http://localhost:8080/webhook/health
curl http://localhost:8080/webhook/status
```

For complete setup instructions, see [docs/WEBHOOKS.md](docs/WEBHOOKS.md).

## Testing

### Manual Testing

The project includes manual testing utilities in `tests/autotests/` and `tests/scripts/`:

```bash
# Test full indexing pipeline
python -m src.main  # Start the bot
# Then use /reindex command in Telegram

# Test incremental indexing
python -c "
import asyncio
from src.indexing.incremental import index_contracts_by_rows
asyncio.run(index_contracts_by_rows('A5:K5'))
"

# Test webhook endpoint
curl http://localhost:8080/webhook/health
curl http://localhost:8080/webhook/status
```

For detailed testing guide, see [docs/TESTING.md](docs/TESTING.md).

## Development

### Adding New Features

1. **New bot command**: Add handler in `src/bot/handlers/`
2. **New data field**: Update models in `src/database/models.py`
3. **Custom chunking**: Modify `src/indexing/chunker.py`
4. **Different LLM**: Replace implementation in `src/rag/llm.py`

### API Connection Testing

```bash
# Test full indexing
python -c "
import asyncio
from src.indexing.pipeline import run_full_indexing
asyncio.run(run_full_indexing())
"

# Test incremental indexing
python -c "
import asyncio
from src.indexing.incremental import index_contracts_by_rows
asyncio.run(index_contracts_by_rows('A5:K5'))
"
```

## Documentation

Comprehensive guides are available in the `docs/` directory:

- **[DEPLOYMENT.md](docs/DEPLOYMENT.md)** - Local, VPS, and Docker deployment guides
- **[WEBHOOKS.md](docs/WEBHOOKS.md)** - Webhook server setup, Google Apps Script integration, smart deletion detection
- **[TESTING.md](docs/TESTING.md)** - Running tests, coverage reports, writing new tests
- **[API.md](docs/API.md)** - API documentation and usage examples
- **[MIGRATION_SOFT_DELETE.md](docs/MIGRATION_SOFT_DELETE.md)** - Soft delete migration guide
- **[CHANGELOG_INDEXING_FIX.md](docs/CHANGELOG_INDEXING_FIX.md)** - Indexing fixes and improvements

## Security

- **Never commit** `.env` or `service_account.json` files
- Store API keys in environment variables only
- Restrict admin commands to trusted user IDs
- Use service account with minimal required permissions
- Configure firewall rules for webhook port (8080)

## License

Proprietary - Internal Use Only

## Support

For issues or questions, contact the development team.

---

**Version**: 2.1.0
**Last Updated**: 2026-01-29
**Python**: 3.12+

## What's New in v2.1.0 (Universal Parser)

- ✅ **Universal Processor** - Parse ANY sheet structure without predefined schemas
- ✅ **Auto-Discovery** - Automatically detect and index new sheets added to the workbook
- ✅ **Schema Change Detection** - Auto-reindex when columns are added/removed
- ✅ **Reference Table Support** - Index sheets without organization column (emails, legal entities)
- ✅ **Enhanced Field Mapping** - Extended aliases for better column recognition
- ✅ **Improved Apps Script** - Full webhook support for all change types (rows, columns, sheets)
- ✅ **Simplified Configuration** - Removed priority, all sheets use universal processor
- ✅ **Searchable Text** - All data indexed for RAG regardless of structure

## What's New in v2.0.1

- ✅ **Runtime Administrator System** - Self-service admin onboarding via `/make_me_admin` command
- ✅ **Persistent Admin Storage** - Runtime admins stored in `data/runtime_admins.json`, persist across restarts
- ✅ **Dual Admin System** - Static admins (from `.env`) + Runtime admins (from JSON) with identical permissions
- ✅ **Enhanced /help Command** - Role-based command visibility (users see basic commands, admins see all)
- ✅ **Improved Welcome Message** - Better onboarding with categorized commands and clear instructions

## What's New in v2.0.0 (Multi-Sheet Support)

- ✅ **Multi-Sheet Indexing** - Support for 22+ Google Sheets simultaneously
- ✅ **Dynamic Schema Detection** - Auto-detect sheet structures (standard contracts, NDA, custom formats)
- ✅ **Sheet Management Commands** - `/list_sheets`, `/enable_sheet`, `/disable_sheet`, `/sheet_info`
- ✅ **Schema Registry System** - Persistent schema storage with auto-detection and field mapping
- ✅ **Dynamic Sheet Processors** - Factory pattern for processing different sheet types
- ✅ **Source Attribution** - Search results show which sheet each contract came from
- ✅ **Scalability** - Increased capacity from 228 → 3,550+ contracts (14.5x)
- ✅ **Sequential Processing** - Memory-safe processing (one sheet at a time, constant ~200MB)

## Previous Updates (v1.2.0)

- ✅ **Incremental Indexing** - Index only changed rows instead of full reindex (massive performance boost)
- ✅ **PDF Support** - Extract and index text from PDF contract documents
- ✅ **Memory Optimization** - Efficient handling of large documents and batch processing
- ✅ **Improved System Prompt (v2.0)** - Better RAG accuracy, structured responses, 35% shorter
- ✅ **Auto-Generated Contract Numbers** - Automatic identification for contracts without numbers
- ✅ **Metadata-Only Chunks** - RAG answers possible even without document links
- ✅ **Flexible Mandatory Fields** - Only organization name required for indexing

## Previous Updates (v1.1.0)

- ✅ Rate limiting with exponential backoff for Gemini API
- ✅ Webhook server for automatic reindexing on Google Sheets/Docs changes
- ✅ Event debouncer to prevent excessive reindexing during rapid edits
- ✅ Comprehensive test suite with 50+ tests (85%+ coverage)
- ✅ Detailed documentation for all new features
- ✅ Production-ready deployment guides (systemd, Docker, VPS)
