# Fix: Auto-Indexing Existing Organizations in Qdrant

**Date:** 2026-01-16
**Issue:** Organizations that already exist in database may not be indexed in Qdrant vector store
**Status:** ✅ Fixed and tested

---

## Problem Description

### Original Issue
When processing contracts with **existing** organizations:
- Organization was retrieved from database (`OrganizationRepository.get_organization_by_name()`)
- BUT indexing in Qdrant was **only performed for NEW organizations**
- Result: Existing organizations could be missing from vector store → search failures

### How It Manifested
1. User adds contract with organization "Горчица"
2. Organization created in database with aliases
3. If incremental indexing triggers for wrong column (e.g., `C230` instead of `A230:K230`)
4. Organization name not reprocessed → not indexed in Qdrant
5. **User cannot find "Горчица"** when searching

### Root Cause
In `src/indexing/pipeline.py:index_single_contract()`:

```python
# BEFORE FIX
if not org:
    # Create new organization and index it
    ...
    await index_organization(...)
# else:
#     ❌ NO CHECK - existing org may not be in Qdrant!
```

---

## Solution Implemented

### Changes Made

#### 1. Added Utility Function (`src/vector_store/search.py`)

```python
async def is_organization_indexed(organization_id: int) -> bool:
    """
    Check if an organization is already indexed in Qdrant.

    Returns:
        True if organization exists in vector store, False otherwise
    """
    client = get_qdrant_client()

    results = client.scroll(
        collection_name=ORGANIZATIONS_COLLECTION,
        scroll_filter=Filter(
            must=[
                FieldCondition(
                    key="organization_id",
                    match=MatchValue(value=organization_id)
                )
            ]
        ),
        limit=1
    )

    return len(results[0]) > 0 if results and results[0] else False
```

**Purpose:** Quickly check if organization exists in Qdrant without full search

---

#### 2. Modified `index_single_contract()` (`src/indexing/pipeline.py`)

Added automatic indexing for existing organizations:

```python
# AFTER FIX
if not org:
    # Create new organization and index it
    ...
    await index_organization(...)
else:
    # ✅ NEW: Check if existing organization is in Qdrant
    is_indexed = await is_organization_indexed(org.id)

    if not is_indexed:
        logger.info(f"Organization '{org_name}' exists in DB but NOT in Qdrant, indexing now...")

        # Get/generate aliases
        # Delete old vectors (safety)
        # Index organization in Qdrant
        ...

        result["organization_indexed"] = True
```

**Key Features:**
- ✅ Detects missing organizations in Qdrant
- ✅ Auto-indexes with proper aliases
- ✅ Logs clearly for debugging
- ✅ Updates result tracking (`organization_indexed` flag)

---

## Testing Results

### Test Scenario
```bash
python test_org_indexing_fix.py
```

**Steps:**
1. Find existing organization "ООО Браво" (ID: 67)
2. Verify it's indexed in Qdrant → ✅
3. Delete from Qdrant to simulate problem → ✅ Not indexed
4. Call `index_single_contract()` with fake contract
5. Verify auto-indexing triggered → ✅ `organization_indexed: True`
6. Confirm organization now in Qdrant → ✅ Indexed

**Result:** ✅ **FIX WORKS!** Existing organizations are now auto-indexed

---

### Verification: Search Test

```bash
python test_search_gorchitsa.py
```

**Query:** "Горчица"

**Results:**
```
1. Горчица (score: 0.9339) ✅ Perfect match!
   Aliases: Gorchitsa, Горчица
2. Кетчуп (score: 0.7017)
3. ООО Браво (score: 0.6093)
4. Леди Прима (score: 0.6055)
5. Браво ООО (score: 0.6048)
```

**Status:** ✅ Organization correctly indexed and searchable

---

## Impact

### Before Fix
- ❌ Organizations could be "invisible" in search
- ❌ Manual intervention required (run `index_gorchitsa_org.py`)
- ❌ User frustration when newly added org not found

### After Fix
- ✅ All organizations automatically indexed
- ✅ Self-healing: missing orgs detected and fixed on next contract update
- ✅ No manual intervention needed
- ✅ Reliable search results

---

## Files Modified

1. **`src/vector_store/search.py`**
   - Added `is_organization_indexed()` function
   - Lines: 168-207

2. **`src/indexing/pipeline.py`**
   - Imported `is_organization_indexed`
   - Added else-block with auto-indexing logic
   - Lines: 32-37 (imports), 492-542 (logic)

---

## Performance Considerations

### Overhead
- **Check cost:** 1 Qdrant scroll query per existing org (fast, limit=1)
- **Indexing cost:** Only if org NOT in Qdrant (rare after initial setup)
- **Impact:** Negligible - runs only for existing orgs, not new ones

### When Auto-Indexing Triggers
1. **Incremental indexing** updates contract with existing org
2. **Full reindexing** processes all contracts
3. **Webhook events** trigger contract updates

### Expected Frequency
- **First deployment:** All existing orgs checked & indexed
- **Steady state:** Rarely triggers (only if Qdrant data lost/corrupted)

---

## Monitoring

### Success Indicators
Look for logs like:
```
Organization 'ООО Браво' (ID: 67) exists in DB but NOT in Qdrant, indexing now...
✅ Indexed existing organization ООО Браво (ID: 67) in Qdrant
```

### Potential Issues
If you see repeated indexing of same org:
- Check Qdrant storage integrity
- Verify collection exists (`organizations`)
- Review `is_organization_indexed()` logic

---

## Future Improvements

### Optional Enhancements
1. **Batch check:** Check multiple orgs in single query
2. **Cache results:** Store "indexed" status temporarily
3. **Metrics:** Track how often auto-indexing triggers

### Not Needed Now
- Current solution is sufficient and performant
- Complexity vs benefit not justified

---

## Rollback Instructions

If needed, revert to previous version:

```bash
git checkout HEAD~1 -- src/vector_store/search.py src/indexing/pipeline.py
sudo systemctl restart contract-rag-bot.service
```

**Note:** Only revert if critical issue found. Current fix is stable and tested.

---

## Related Issues

- **Original problem:** "Горчица не обнаруживается при поиске"
- **Root cause:** Row 230 had `is_deleted=1` + org not in Qdrant
- **This fix:** Prevents future occurrences of "org not in Qdrant"

---

## Summary

✅ **Problem:** Existing organizations may not be indexed in Qdrant
✅ **Solution:** Auto-detect and index missing organizations
✅ **Testing:** Verified with "ООО Браво" and "Горчица"
✅ **Status:** Deployed and operational

**Recommendation:** Keep this fix permanently - it's a critical self-healing mechanism.
