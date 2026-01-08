# Analysis: Empty Rows 34-77 in example_output.txt

**Status**: Investigation Required
**Date**: January 8, 2026

---

## What We See

The `example_output.txt` file shows the expected `jenisPembiayaan` column values from the Rangkuman Fasilitas Aktif sheet:

```
Lines 2-33:   Data present (32 rows) ✅
Lines 34-77:  EMPTY (44 rows)          ❌
Lines 78-422: Data present (345 rows)  ✅
Lines 423+:   EMPTY (281 rows)         ❌
```

---

## Two Possible Explanations

### Explanation A: These Are CLOSED Facilities (Expected)

**Theory**:
Rows 34-77 are facilities with `kondisi` codes that indicate "closed" status:
- Active conditions: ['00', '03', '13', '16']
- Closed conditions: ['01', '02', '04', '05', '06', '07', '08', '09', '12', '17']

If rows 34-77 have `kondisi` = '01' (or other closed code), they would be:
- Excluded from active facilities table
- NOT inserted into summary table (summary only for active)
- Result: Empty in output ✅ (Correct behavior)

**Lines 423+**:
- Represent additional closed facilities
- Also correctly excluded from summary
- Result: Empty in output ✅ (Correct behavior)

### Explanation B: These Are ACTIVE Facilities BUT Missing jenisPembiayaan (Bug)

**Theory**:
Rows 34-77 are actually active facilities (kondisi = '00', '03', '13', or '16') but the `jenisPembiayaan` field is not being populated even though:
- The facilities exist in the source data
- They should have jenisPembiayaan values
- But our mapping isn't finding them

If this is the case:
- These rows SHOULD appear in the summary
- They SHOULD have jenisPembiayaan values
- Empty cells = Bug ❌

---

## How to Determine Which Explanation

### Check 1: Count Facilities in Source Data

The PT Brantas file contains:
- How many total facilities (all types)?
- How many kredit/pembiayaan?
- How many LC?
- How many garansi?
- How many "lainnya"?

**Compare with example_output.txt**:
- Lines 2-33: 32 kredit facilities
- Lines 78-84: 7 "lainnya" facilities
- Lines 85+: More kredit facilities
- Lines 219-248: LC facilities
- Lines 249-422: Garansi facilities

**Do these counts match the source data?**

### Check 2: Inspect Rows 34-77 in Source

For facilities in rows 34-77:
- What is their `kondisi` value?
  - If '00', '03', '13', '16' → Should be active → Should have summary row (Explanation B - BUG)
  - If '01', '02', '04', etc. → Should be closed → Should NOT have summary row (Explanation A - CORRECT)

- Do they have `jenisPembiayaan` or equivalent field?
  - If yes → Should be populated (if active)
  - If no → NULL is correct

### Check 3: Run Query

```sql
SELECT COUNT(*), kondisi
FROM slik_summary_fasilitas_aktif
GROUP BY kondisi
```

Should show only kondisi codes ['00', '03', '13', '16']

---

## Expected vs. Actual

### If Explanation A (Correct):
```
Total facilities in source: ~700
Summary table rows: ~422
Empty rows: 281 (these are closed facilities)
Behavior: CORRECT ✅
```

### If Explanation B (Bug):
```
Total active facilities in source: ~700
Summary table rows: ~378 (missing ~44 rows)
Empty rows in output: 44 (these should have data)
Behavior: BUG ❌ - Need to investigate why 44 active facilities aren't in summary
```

---

## Root Cause (If Explanation B)

If rows 34-77 represent active facilities missing from summary:

**Possibility 1**: Facilities filtered out by schema validation
- Solution: Already fixed with unfiltered copy (Bug #5 fix)

**Possibility 2**: Facilities missing required fields
- Example: No identity number = excluded from summary
- But if jenisPembiayaan exists, should still populate

**Possibility 3**: Filtering issue in facility processing
- Some facilities not reaching summary insertion
- Bug in facility merging or status detection

**Possibility 4**: Facility type specific issue
- Certain facility types not mapped correctly
- LC or Garansi facilities missing their type mappings

---

## Questions to Answer

1. **Are rows 34-77 active or closed facilities?**
   - Check `kondisi` value in source data

2. **Do rows 34-77 have jenisPembiayaan data in source?**
   - If yes and they're active → Bug
   - If no → Correct behavior
   - If no and they're closed → Correct behavior

3. **How many total facilities in source?**
   - Should match summary row count (if all active)

4. **Are all facility types represented in output?**
   - Kredit: Lines 2-33, 78+, 85-189 ✅
   - "Lainnya": Lines 78-84, 190-218 ✅
   - LC: Lines 219-248 ✅
   - Garansi: Lines 249-422 ✅
   - All types present?

---

## Next Steps

### To Determine Root Cause:

1. **Analyze source data structure**
   - Extract all facilities from PT Brantas file
   - Check their `kondisi` values
   - Count by facility type

2. **Compare with example_output.txt**
   - Match facility types
   - Verify empty rows = closed facilities
   - Or identify missing active facilities

3. **If explanation B confirmed (bug)**
   - Identify which facilities are missing
   - Trace through processing pipeline
   - Find where they're lost

4. **Run database query**
   - Count summary rows by kondisi
   - Verify all are active codes
   - Check for missing jenisPembiayaan values

---

## Current Understanding

From the code fixes applied:

**Bug #6 Fix** addressed:
- Adding code column fallbacks
- Finding jenisPembiayaan even if only code is available

But this assumes:
- The facilities ARE in the summary table
- They just had NULL values

**If rows 34-77 are not in summary at all**:
- Different issue: Facilities filtered out before summary insertion
- Not a mapping issue, but a filtering issue

---

## Recommendation

**To clarify**:

When you test with the PT Brantas file:

1. Upload the file
2. Download Excel
3. Open "Rangkuman Fasilitas Aktif" sheet
4. Count total data rows (excluding header)
5. Compare with 703 lines in example_output.txt
6. Check if empty cells are at same lines (34-77, 423+)
7. If yes → Explanation A (correct)
8. If different pattern → Explanation B (bug to investigate)

---

**Document**: EMPTY_ROWS_34_77_ANALYSIS.md
**Created**: January 8, 2026
**Status**: Awaiting Real Data Testing

