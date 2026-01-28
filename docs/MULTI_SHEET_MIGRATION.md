# Multi-Sheet Migration Guide

**Version:** 2.0
**Date:** January 2026
**Status:** Production Ready

---

## 📋 Overview

This guide covers migrating from single-sheet to multi-sheet support, enabling the bot to index and search across all 22 sheets in your Google Sheets workbook.

### What's New in Multi-Sheet

✅ **Index multiple sheets simultaneously** (up to 22 sheets)
✅ **Auto-detect sheet structures** (standard contracts, NDA, custom formats)
✅ **Per-sheet configuration** (enable/disable individual sheets)
✅ **Incremental indexing per sheet** (via webhooks)
✅ **Source tracking** (know which sheet a contract came from)
✅ **Scalable to 3,500+ contracts** (from 228 currently)

---

## 🚀 Quick Start

### Prerequisites

- Existing bot installation with single-sheet configuration
- Admin access to Telegram bot
- Backup of current data (automated by migration script)

### Migration Steps

#### 1. **Backup Current System** (Automated)

```bash
cd /opt/contract-rag-bot
python scripts/backup_database.py
```

This creates:
- `data/contracts_backup_YYYYMMDD_HHMMSS.db`
- `data/qdrant_storage_backup_YYYYMMDD_HHMMSS/`

#### 2. **Run Migration Script**

```bash
python scripts/migrate_to_multi_sheet.py
```

**What it does:**
- Creates automatic backup
- Adds 4 new fields to `contracts` table
- Creates `sheet_metadata` table
- Updates existing contracts with source sheet info
- Verifies migration integrity

**Expected output:**
```
STEP 1: Adding new fields to contracts table
✅ Successfully added all new fields

STEP 2: Creating sheet_metadata table
✅ Successfully created sheet_metadata table

STEP 3: Updating existing contracts
✅ Updated 228 existing contracts

STEP 4: Creating metadata for default sheet
✅ Created metadata for 'Contract Registry 2025'

STEP 5: Verifying migration
✅ Migration verification passed

✅ MIGRATION COMPLETED SUCCESSFULLY
```

#### 3. **Restart Bot Service**

```bash
sudo systemctl restart contract-rag-bot
```

#### 4. **Verify Migration**

In Telegram, send: `/debug`

Expected output should include:
```
✅ Database: contracts table with source_sheet_name field
✅ Sheet metadata: 22 sheets detected
✅ Enabled sheets: 8
```

---

## 📊 Sheet Configuration

### Default Configuration

After migration, **8 main registries** are enabled by default:

✅ **Enabled Sheets:**
- Contract Registry 2025, 2024, 2023, 2022
- Internal Registry 2025, 2024, 2023, 2022

⚪ **Disabled Sheets** (enable as needed):
- NDA
- Service Memos
- Internal Contracts Registry
- Agency Contracts Registry
- Supplier Contracts Registry
- Client-specific sheets (Client A, Client B, etc.)
- Archive sheets

### Configuration Location

Sheets are configured in `src/config.py`:

```python
GOOGLE_SHEETS_CONFIG = {
    "Contract Registry 2025": {
        "sheet_type": "standard_contract",
        "enabled": True,              # ← Enable/disable
        "priority": 1,                # ← Search priority (1=highest)
        "incremental_indexing": True  # ← Webhook support
    },
    # ... more sheets
}
```

---

## 🎛️ Managing Sheets

### Telegram Bot Commands

#### List All Sheets

```
/list_sheets
```

Shows all sheets grouped by status (enabled/disabled).

#### Enable a Sheet

```
/enable_sheet "NDA"
```

Enables the NDA sheet for indexing.

#### Disable a Sheet

```
/disable_sheet "Реестр 2019-2021"
```

Disables the archive sheet (data remains, but won't update).

#### Sheet Information

```
/sheet_info "Contract Registry 2025"
```

Shows detailed information about a specific sheet.

#### Sheet Statistics

```
/sheet_stats
```

Shows statistics for all sheets (total, enabled, disabled, by type).

#### Reindex All Enabled Sheets

```
/reindex
```

Reindexes all sheets that are currently enabled.

---

## 🔧 Configuration Options

### Environment Variables (.env)

```bash
# Auto-discover new sheets in the workbook
AUTO_DISCOVER_SHEETS=true

# Auto-index newly discovered sheets (NOT RECOMMENDED)
AUTO_INDEX_NEW_SHEETS=false

# Sheet types to index (filter by type)
SHEET_TYPES_TO_INDEX=standard_contract,nda,client_specific
```

### Incremental Indexing Per Sheet

Configured in `GOOGLE_SHEETS_CONFIG`:

```python
"Contract Registry 2025": {
    "incremental_indexing": True  # ← Enables webhook updates for this sheet
}
```

When enabled:
- Webhooks will trigger reindexing only for this specific sheet
- Only changed rows are reindexed (faster)
- Requires Google Apps Script webhook setup

---

## 📈 Performance & Scalability

### Indexing Time

| Sheets | Contracts | Time (with throttling) |
|--------|-----------|------------------------|
| 1 (current) | 228 | ~1.5 min |
| 8 (main registries) | ~2,100 | ~14 min |
| **22 (all sheets)** | **~3,550** | **~22 min** |

### Memory Usage

| Component | Current | After Migration |
|-----------|---------|-----------------|
| SQLite DB | ~500 KB | ~9 MB |
| Qdrant vectors | ~14 MB | ~200 MB |
| **Total disk** | **~15 MB** | **~210 MB** |
| **RAM (peak)** | **~200 MB** | **~200 MB** ✅ |

⚠️ **Note:** RAM stays constant thanks to sequential processing!

### Rate Limits Protection

Built-in safeguards:
- ✅ Pause 2 seconds every 100 embeddings
- ✅ Sequential processing (one sheet at a time)
- ✅ Memory monitoring and throttling
- ✅ Gemini API: 3,000 req/min (well within limits)

---

## 🔄 Rollback Procedure

If you need to revert to single-sheet:

```bash
python scripts/rollback_to_single_sheet.py
```

**Options:**
```bash
# Use most recent backup
python scripts/rollback_to_single_sheet.py

# Use specific backup timestamp
python scripts/rollback_to_single_sheet.py 20260128_143000
```

**What rollback does:**
- Restores database from backup
- Restores Qdrant storage from backup
- Preserves current state as `pre_rollback` backup

---

## 🛠️ Troubleshooting

### Issue: Migration fails at Step X

**Solution:**
1. Check error message in console
2. Run rollback: `python scripts/rollback_to_single_sheet.py`
3. Report issue with full error log

### Issue: Sheet not appearing in /list_sheets

**Cause:** Sheet not in `GOOGLE_SHEETS_CONFIG`

**Solution:** Add to `src/config.py`:
```python
"Your Sheet Name": {
    "sheet_type": "custom",
    "enabled": False,
    "priority": 3,
    "incremental_indexing": False
}
```

### Issue: /enable_sheet doesn't index data

**Cause:** Indexing is manual after enabling

**Solution:** Run `/reindex` to start indexing enabled sheets

### Issue: Out of memory during indexing

**Cause:** Too many sheets enabled at once

**Solution:**
1. Enable sheets gradually (8 at a time)
2. Monitor with: `free -h`
3. System will auto-throttle if memory > 80%

---

## 📚 Additional Documentation

- **User Guide:** `docs/MULTI_SHEET_USER_GUIDE.md`
- **Developer Guide:** `docs/MULTI_SHEET_DEVELOPER.md`
- **API Reference:** `docs/API_REFERENCE.md`
- **Webhook Setup:** `docs/WEBHOOK_SETUP_MULTI_SHEET.md`

---

## ✅ Post-Migration Checklist

- [ ] Migration completed successfully (`✅ MIGRATION COMPLETED`)
- [ ] Bot restarted
- [ ] `/debug` shows new fields
- [ ] `/list_sheets` shows all 22 sheets
- [ ] 8 main registries are enabled
- [ ] `/reindex` completes successfully
- [ ] Search works across multiple sheets
- [ ] Backup saved and verified

---

## 🆘 Support

If you encounter issues:

1. **Check logs:**
   ```bash
   sudo journalctl -u contract-rag-bot -f
   ```

2. **Verify database:**
   ```bash
   sqlite3 data/contracts.db "SELECT COUNT(*) FROM sheet_metadata;"
   ```

3. **Rollback if needed:**
   ```bash
   python scripts/rollback_to_single_sheet.py
   ```

---

**Migration prepared by:** Claude Code (Sonnet 4.5)
**Version:** 2.0 Multi-Sheet
**Date:** January 28, 2026
