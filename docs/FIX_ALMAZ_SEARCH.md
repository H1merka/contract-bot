# Fix: ПАО Алмаз Not Appearing in Search Results

**Date:** 2026-01-16
**Status:** ✅ Fixed and Verified
**Issue:** Organization "ПАО Алмаз" was created and indexed but didn't appear in bot search results

---

## Problem Summary

User added organization "ПАО Алмаз" to row 230 of the spreadsheet. The organization was successfully created and indexed in Qdrant, but did NOT appear in bot search results.

---

## Root Cause Analysis

### Investigation Steps

1. **Checked Logs** - Organization created at 13:11:12, indexed in Qdrant successfully
2. **Checked Database** - Organization exists (ID: 115) with correct aliases
3. **Checked Qdrant** - Organization indexed with proper embedding
4. **Tested Direct Search** - Vector search works, "ПАО Алмаз" found with score 0.9673
5. **Analyzed Bot Code** - Found bot filters organizations by `has_active_contracts()`
6. **Checked Contract** - Contract exists BUT `is_deleted=1` (row 230, ID: 229)

### Root Cause

**Row Reuse Bug**: Spreadsheet row 230 was previously used for "Горчица", which was deleted. When row 230 was reused for "ПАО Алмаз":

1. The existing contract (ID 229) was **updated** with new data
2. BUT the `is_deleted` and `deleted_at` flags were **NOT reset**
3. Bot filters out organizations without active contracts
4. Since contract had `is_deleted=1`, it appeared as if organization had no active contracts
5. Organization was filtered out from search results

**Database State Before Fix:**
```sql
SELECT id, contract_number, organization_id, is_deleted, deleted_at
FROM contracts WHERE id = 229;

-- Result:
-- 229|AUTO_ROW_230|115|1|2026-01-16 10:09:47.576771
```

---

## Solution Implemented

### 1. Code Fix in `src/indexing/pipeline.py` (Lines 614-616)

Added reset of deletion flags when updating existing contracts:

```python
update_data = {
    "organization_id": org.id,
    "contract_number": contract_number,
    # ... other fields ...
    # ✅ FIX: Reset is_deleted flag when updating (row reuse case)
    "is_deleted": False,
    "deleted_at": None
}
```

**Impact**: This ensures that whenever a spreadsheet row is reused (not just row 230), the deletion flags are properly cleared during contract update.

### 2. Manual Fix for Existing Data

**Script:** `fix_almaz_contract.py`

1. **Reset database flags** for contract 229:
   ```python
   await ContractRepository.update_contract(
       session,
       contract_id=229,
       is_deleted=False,
       deleted_at=None
   )
   ```

2. **Update Qdrant chunks** to mark as not deleted:
   ```python
   await mark_chunks_deleted(contract_id=229, is_deleted=False)
   ```

---

## Verification

### Database State After Fix

```sql
SELECT id, contract_number, is_deleted, deleted_at, full_text_extracted, chunks_indexed
FROM contracts WHERE id = 229;

-- Result:
-- 229|AUTO_ROW_230|0|NULL|0|0
```

✅ `is_deleted` = 0 (False)
✅ `deleted_at` = NULL
✅ Indexing flags reset for proper reindexing

### Qdrant Chunks After Fix

```json
{
  "point_id": "a03e2179-c8cb-48af-9370-97ec91bbcd47",
  "contract_id": 229,
  "organization_id": 115,
  "is_deleted": false  // ✅ Properly reset
}
```

### Search Test Results

**Test Script:** `test_almaz_search_with_filter.py`

```
Query: 'ПАО Алмаз'

Raw search results: 5 organizations found
  1. ПАО Алмаз (score: 0.9673, id: 115)  ⭐

Applying bot's active contract filter...
  ПАО Алмаз (ID: 115): ✅ PASSED (has active contracts)

Final results AFTER filtering: 5 organizations
⭐ 1. ПАО Алмаз (score: 0.9673, id: 115)

✅ SUCCESS! ПАО Алмаз (ID: 115) APPEARS in filtered results!
```

---

## Files Modified

### Production Code

- **`/opt/contract-rag-bot/src/indexing/pipeline.py`** (lines 614-616)
  - Added `is_deleted: False` and `deleted_at: None` to `update_data` when updating contracts
  - Prevents row reuse bug from happening in the future

### Diagnostic Scripts Created

- **`check_almaz_qdrant.py`** - Verify organization indexing and test searches
- **`fix_almaz_contract.py`** - Manual fix for contract 229
- **`update_contract_229_chunks.py`** - Update Qdrant chunks
- **`check_contract_229_chunks.py`** - Verify Qdrant chunk state
- **`test_almaz_search_with_filter.py`** - Test search with bot's filtering logic

---

## Timeline

| Time | Event |
|------|-------|
| 13:09:27 | Webhook received for row 230 change |
| 13:11:12 | Organization "ПАО Алмаз" created and indexed |
| 13:11:35 - 13:13:22 | User searches but organization not found |
| 13:15:00 | Investigation started |
| 13:18:00 | Root cause identified (is_deleted flag) |
| 13:20:00 | Code fix applied to pipeline.py |
| 13:21:22 | Service restarted |
| 13:23:00 | Manual fix applied to contract 229 |
| 13:24:00 | Qdrant chunks updated |
| 13:25:00 | **Fix verified - search working!** |

---

## Row 230 History

Row 230 has been reused multiple times:

1. **"Кетчуп"** (deleted)
2. **"Горчица"** (deleted at 10:09:47) ← `is_deleted=1` flag set
3. **"ПАО Алмаз"** (current) ← Bug: flag NOT reset during update

This demonstrates the systematic nature of the bug - any reused row would have the same issue.

---

## Prevention

### Code Change
The fix in `pipeline.py` ensures that:
- When a row is reused (contract updated), deletion flags are ALWAYS reset
- This applies to ALL rows, not just row 230
- No manual intervention needed for future row reuses

### Monitoring
To detect similar issues in the future:

```bash
# Check for contracts marked as deleted but with recent updates
sqlite3 ./data/contracts.db "
SELECT id, contract_number, organization_id, is_deleted, updated_at
FROM contracts
WHERE is_deleted = 1
  AND updated_at > datetime('now', '-1 day')
ORDER BY updated_at DESC;"
```

---

## Related Issues

This fix addresses the same pattern as:
- **INCREMENTAL_INDEXING.md** - Initial incremental indexing implementation
- **FIX_ORGANIZATION_INDEXING.md** - Auto-indexing missing organizations

All three involved handling edge cases in the update vs create logic.

---

## Conclusion

✅ **Issue Resolved**
✅ **Code Fix Applied** (prevents future occurrences)
✅ **Existing Data Fixed** (contract 229 restored)
✅ **Verification Passed** (search works correctly)
✅ **Service Running** (no downtime)

**ПАО Алмаз now appears as #1 in search results with score 0.9673.**

---

## Commands for Reference

### Check Contract State
```bash
sqlite3 ./data/contracts.db "SELECT * FROM contracts WHERE id = 229;"
```

### Verify Search Works
```bash
source venv/bin/activate && python3 test_almaz_search_with_filter.py
```

### Check Service Status
```bash
sudo systemctl status contract-rag-bot.service
```

### View Recent Logs
```bash
journalctl -u contract-rag-bot.service --since "1 hour ago" | tail -50
```
