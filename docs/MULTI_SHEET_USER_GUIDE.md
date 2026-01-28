# Multi-Sheet User Guide

Quick reference for managing multiple Google Sheets in the Contract RAG Bot.

---

## 🎯 Quick Commands

### View Sheets

```
/list_sheets
```
Shows all sheets with their status (enabled/disabled).

**Example output:**
```
📋 GOOGLE SHEETS CONFIGURATION

✅ Enabled (8):
  • Contract Registry 2025
    Type: standard_contract, Priority: 1
  • Internal Registry 2025
    Type: standard_contract, Priority: 1
  ...

⚪ Disabled (14):
  • NDA (type: nda)
  • Service Memos (type: service_notes)
  ...
```

---

### Enable a Sheet

```
/enable_sheet "Sheet Name"
```

**Example:**
```
/enable_sheet "NDA"
```

**Response:**
```
✅ Sheet 'NDA' has been enabled!

💡 Use /reindex to start indexing this sheet.
```

---

### Disable a Sheet

```
/disable_sheet "Sheet Name"
```

**Example:**
```
/disable_sheet "Реестр 2019-2021"
```

**Response:**
```
⚪ Sheet 'Реестр 2019-2021' has been disabled.

ℹ️ Data from this sheet will remain in the database
but the sheet will not be updated during reindexing.
```

---

### Sheet Information

```
/sheet_info "Sheet Name"
```

**Example:**
```
/sheet_info "Contract Registry 2025"
```

**Response:**
```
📄 SHEET INFORMATION

Name: Contract Registry 2025
Status: ✅ Enabled
Type: standard_contract
Priority: 1
Incremental Indexing: ✅ Yes
```

---

### Sheet Statistics

```
/sheet_stats
```

**Response:**
```
📊 SHEET STATISTICS

Total Sheets: 22
Enabled: 8
Disabled: 14

By Type:
  • standard_contract: 13
  • nda: 1
  • custom: 5
  ...
```

---

## 🔄 Indexing Workflow

### 1. Check Current Sheets

```
/list_sheets
```

### 2. Enable Desired Sheets

```
/enable_sheet "NDA"
/enable_sheet "Service Memos"
```

### 3. Reindex All Enabled Sheets

```
/reindex
```

**Expected time:**
- 8 sheets: ~14 minutes
- 22 sheets: ~22 minutes

### 4. Verify Results

```
/sheet_stats
```

---

## 📊 Default Configuration

### Enabled by Default (8 sheets):

✅ Main contract registries:
- Contract Registry 2025, 2024, 2023, 2022
- Internal Registry 2025, 2024, 2023, 2022

### Disabled by Default (14 sheets):

⚪ Special types:
- NDA
- Service Memos
- Internal Contracts Registry
- Agency Contracts Registry
- Supplier Contracts Registry

⚪ Client-specific:
- Client A 2023, 2024, 2022
- Client B
- Client C
- Client D

⚪ Archive & Reference:
- Реестр 2019-2021
- Projects & Legal Entities
- Email Contacts

---

## 🔍 Search Behavior

### Source Attribution

Search results now include the source sheet:

```
✅ Found contract:
Contract №123 from "Contract Registry 2025"
Organization: Example Ltd.
Date: 15.01.2025
```

### Priority System

Sheets have priority levels (1=highest, 4=lowest):
- **Priority 1:** Main registries (ДП, ИР 2022-2025)
- **Priority 2:** Special types (NDA, Service Memos, etc.)
- **Priority 3:** Client-specific & archive
- **Priority 4:** Reference sheets

Higher priority sheets rank better in search results.

---

## 💡 Best Practices

### When to Enable a Sheet

✅ **Enable if:**
- Sheet contains contract/agreement data
- Data structure is stable
- You need to search this data regularly

❌ **Don't enable if:**
- Sheet is actively being restructured
- Sheet contains reference data only
- Sheet is rarely needed for searches

### Staged Rollout

**Week 1:** Enable 8 main registries (default)
```
/reindex
```

**Week 2:** Add special types
```
/enable_sheet "NDA"
/enable_sheet "Service Memos"
/reindex
```

**Week 3:** Add client-specific as needed
```
/enable_sheet "Client A 2024"
/reindex
```

### Managing New Sheets

When a new sheet is added to Google Sheets workbook:

1. **Auto-discovery** detects it (if `AUTO_DISCOVER_SHEETS=true`)
2. Sheet appears in `/list_sheets` as **disabled**
3. Admin manually enables it: `/enable_sheet "New Sheet"`
4. Run `/reindex` to index data

---

## ⚠️ Important Notes

### Data Persistence

- **Disabling a sheet** does NOT delete its data from database
- Data remains searchable until next full reindex
- Re-enabling restores update functionality

### Incremental Indexing

Some sheets support incremental indexing (via webhooks):
- Only changed rows are reindexed
- Much faster than full reindex
- Requires Google Apps Script setup

**Check if enabled:**
```
/sheet_info "Sheet Name"
```

Look for: `Incremental Indexing: ✅ Yes`

### Memory & Performance

- System processes **one sheet at a time** (no OOM risk)
- Pauses 2 sec every 100 embeddings (rate limit protection)
- Total indexing time scales linearly with sheet count

---

## 🆘 Common Questions

### Q: Can I search across all sheets at once?

**A:** Yes! Search automatically queries all enabled sheets. Results show which sheet each contract came from.

### Q: How do I add a completely new sheet?

**A:**
1. Create sheet in Google Sheets workbook
2. Wait for auto-discovery (or restart bot)
3. Use `/list_sheets` to see it
4. Enable with `/enable_sheet "New Sheet Name"`
5. Run `/reindex`

### Q: What happens if I disable all sheets?

**A:** Bot will return "no results" for searches. At least one sheet should remain enabled for the bot to function.

### Q: Can I change sheet priority?

**A:** Yes, edit `src/config.py` and change the `priority` value for the sheet. Requires bot restart.

---

## 🔐 Becoming an Administrator

### Self-Service Admin Onboarding

🆕 **New in v2.0.1:** Any user can grant themselves administrator privileges using the `/make_me_admin` command.

#### How to Become an Admin

Simply send this command in Telegram:

```
/make_me_admin
```

**Response:**
```
Поздравляю, [Your Name]! 🎉

Вы успешно добавлены в список администраторов.

Теперь вам доступны команды администратора:
• /reindex - переиндексация договоров
• /list_sheets - список реестров
• /sheet_stats - статистика
• /debug - диагностика системы

Используйте /help для полного списка команд.
```

#### Administrator Types

**Static Admins (from `.env`):**
- Configured in `ADMIN_USER_IDS` environment variable
- Requires server access and bot restart to change
- Permanent and version-controlled
- Example: `ADMIN_USER_IDS=[123456789, 987654321]`

**Runtime Admins (from JSON):**
- Self-granted via `/make_me_admin` command
- Stored in `data/runtime_admins.json`
- Persists across bot restarts
- No server access or restarts needed
- Suitable for internal/trusted environments

**Both types have identical permissions** - all admin commands are available.

#### Checking Admin Status

Use `/help` to see if you have admin access:

**Regular users see:**
```
📖 Справка по командам

👤 Команды для пользователей:
/start - начать работу с ботом
/help - показать эту справку
...
```

**Admins see additional section:**
```
🔐 Команды администратора:

📊 Индексация:
/reindex - полная переиндексация
...

📋 Управление реестрами:
/list_sheets - список всех реестров
...
```

#### Security Considerations

⚠️ **Current Implementation:**
- Anyone with bot access can use `/make_me_admin`
- Suitable for **internal/trusted team environments**
- Runtime admins persist in `data/runtime_admins.json`

**For Production Environments:**
- Restrict bot access to authorized users only
- Consider adding approval workflow for admin requests
- Monitor `data/runtime_admins.json` for unauthorized changes

---

## 📞 Getting Help

**In Telegram:**
```
/help - General bot help (role-based: shows admin commands if you're admin)
/debug - System diagnostics (admin only)
```

**Check status:**
```
/sheet_stats - Overview
/list_sheets - Detailed list
```

---

**User Guide Version:** 2.0.1
**Last Updated:** January 28, 2026
