# Contract RAG Telegram Bot

Production-ready Telegram bot for querying contract information using Retrieval-Augmented Generation (RAG) with Google Gemini and Qdrant vector database.

## Features

- **Semantic Organization Search**: Find organizations by name with fuzzy matching and transliteration
- **Contract Question Answering**: Ask natural language questions about contracts
- **RAG Pipeline**: Retrieve relevant contract chunks and generate accurate answers
- **Automatic Indexing**: Load contracts from Google Sheets and extract full text from Google Docs
- **Embedded Vector Database**: Qdrant runs locally, no separate server required
- **Multi-language Support**: Handles both Cyrillic and Latin organization names

## Architecture

### Technology Stack

| Component | Technology |
|-----------|------------|
| Telegram Bot | python-telegram-bot (v20+, async) |
| RAG Framework | LangChain |
| Vector Database | **Qdrant (embedded mode)** |
| Relational DB | SQLite + aiosqlite |
| LLM | gemini-2.5-flash-lite |
| Embeddings | gemini-embedding-001 (768 dims) |
| Data Sources | Google Sheets API + Google Docs API |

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

4. **Add Google Service Account file**

```bash
# Place your service_account.json in project root
cp /path/to/your/service_account.json ./
```

5. **Test connections**

```bash
python scripts/test_connection.py
```

6. **Run the bot**

```bash
python -m src.main
```

7. **Initial indexing**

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

Admin users (configured in `ADMIN_USER_IDS`):

- `/reindex` - Reindex all contracts from Google Sheets
- `/reset` - **⚠️ DANGER**: Delete all data and reset database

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
│   │   │   ├── start.py       # /start, /help commands
│   │   │   ├── organization.py # Organization search
│   │   │   ├── question.py    # Question answering
│   │   │   └── admin.py       # Admin commands
│   │   ├── states.py          # Conversation states
│   │   └── keyboards.py       # Inline keyboards
│   │
│   ├── database/              # SQLite database layer
│   │   ├── models.py         # SQLAlchemy models
│   │   ├── connection.py     # DB connection manager
│   │   └── repository.py     # CRUD operations
│   │
│   ├── vector_store/         # Qdrant vector database
│   │   ├── client.py         # Embedded Qdrant client
│   │   ├── collections.py    # Collection schemas
│   │   └── search.py         # Semantic search
│   │
│   ├── rag/                  # RAG pipeline
│   │   ├── embeddings.py     # Gemini embeddings wrapper
│   │   ├── llm.py           # Gemini LLM wrapper
│   │   ├── prompts.py       # System prompts
│   │   └── chain.py         # RAG chain assembly
│   │
│   ├── indexing/            # Document indexing
│   │   ├── chunker.py       # Smart legal doc chunker
│   │   ├── alias_generator.py # Organization aliases
│   │   └── pipeline.py      # Indexing orchestrator
│   │
│   ├── google_api/          # Google APIs integration
│   │   ├── auth.py          # Service account auth
│   │   ├── sheets.py        # Sheets API wrapper
│   │   └── docs.py          # Docs API wrapper
│   │
│   ├── utils/               # Utilities
│   │   ├── logging.py       # Logging setup
│   │   ├── text_processing.py
│   │   └── transliteration.py
│   │
│   ├── config.py            # Configuration
│   └── main.py              # Application entry point
│
├── data/                    # Local data storage
│   ├── qdrant_storage/      # Vector database (auto-created)
│   └── contracts.db         # SQLite database (auto-created)
│
├── scripts/                 # Utility scripts
│   └── test_connection.py   # Test API connections
│
├── requirements.txt         # Python dependencies
├── .env.example            # Environment template
└── README.md               # This file
```

## Database Schema

### SQLite Tables

- **organizations** - Organization master data
- **organization_aliases** - Search aliases (transliterations, variations)
- **contracts** - Contract metadata and full text
- **indexing_logs** - Reindexing operation logs

### Qdrant Collections

- **organizations** (768-dim vectors)
  - Semantic search for organization names

- **contract_chunks** (768-dim vectors)
  - RAG retrieval with organization filtering

## Configuration

### Environment Variables

See `.env.example` for full configuration options.

Key settings:
- `CHUNK_SIZE` - Document chunk size (default: 800)
- `CHUNK_OVERLAP` - Chunk overlap (default: 150)
- `GEMINI_TEMPERATURE` - LLM temperature (default: 0.3)

### Google Sheets Format

Expected columns:
1. Тип документа (Document Type)
2. Номер договора (Contract Number) *required*
3. Дата договора (Contract Date)
4. Организация (Organization) *required*
5. Номер основного договора (Parent Contract)
6. ...and more (see `src/google_api/sheets.py`)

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

## Development

### Adding New Features

1. **New bot command**: Add handler in `src/bot/handlers/`
2. **New data field**: Update models in `src/database/models.py`
3. **Custom chunking**: Modify `src/indexing/chunker.py`
4. **Different LLM**: Replace implementation in `src/rag/llm.py`

### Testing

```bash
# Test Google API connections
python scripts/test_connection.py

# Test single organization indexing
python -c "
import asyncio
from src.indexing.pipeline import run_full_indexing
asyncio.run(run_full_indexing())
"
```

## Security

- **Never commit** `.env` or `service_account.json` files
- Store API keys in environment variables only
- Restrict admin commands to trusted user IDs
- Use service account with minimal required permissions

## License

Proprietary - Internal Use Only

## Support

For issues or questions, contact the development team.

---

**Version**: 1.0.0
**Last Updated**: 2025-11-30
**Python**: 3.12+
