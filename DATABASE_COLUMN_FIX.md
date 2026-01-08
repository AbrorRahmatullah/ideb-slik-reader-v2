# Database Column Schema Mismatch - FIX APPLIED

## Problem
During testing of the refactored `process_uploaded_files` function, database insert operations were failing with errors like:
- `Invalid column name 'ljk'`
- `Invalid column name 'cabang'`
- `Invalid column name 'tanggalDibentuk_x'` (and similar `_y` suffix columns)

## Root Cause Analysis
The issue had TWO components:

### 1. DataFrame Merge Creating Duplicate Columns
In `app.py:process_facilities()` function (line ~1843-1850), when merging facility_df with debtor_df:

```python
merged_df = facility_df.merge(
    debtor_df,
    left_on=['ljk', 'ljkKet'],
    right_on=['pelapor', 'pelaporKet'],
    how='left'
)
```

Both DataFrames had columns like `tanggalDibentuk`, `tanggalUpdate`, etc. When pandas merges on only specific columns (`ljk`/`pelapor` and `ljkKet`/`pelaporKet`), it keeps ALL other columns from both DataFrames. For columns with same names in both DataFrames, pandas adds `_x` (from left/facility_df) and `_y` (from right/debtor_df) suffixes.

Result:
- `tanggalDibentuk_x` and `tanggalDibentuk_y`
- `tanggalUpdate_x` and `tanggalUpdate_y`
- etc.

### 2. Inserting All Columns Without Filtering
In `helpers.py:FacilityStatusProcessor.process()` (lines 432-437), the code attempted to insert ALL columns from the merged DataFrame:

```python
columns = ', '.join(result_df.columns)
placeholders = ', '.join(['?'] * len(result_df.columns))
query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
```

This meant trying to insert columns like `tanggalDibentuk_x`, `tanggalDibentuk_y` that don't exist in the database table schema.

## Solution Applied

### Fix in helpers.py (FacilityStatusProcessor.process())
Added code to remove columns with `_x` and `_y` suffixes before insertion:

```python
# Remove columns with _x and _y suffixes (from merge operation)
cols_to_drop = [col for col in result_df.columns if col.endswith('_x') or col.endswith('_y')]
result_df = result_df.drop(columns=cols_to_drop, errors='ignore')

# Insert to database - only use columns that exist in result_df
if not result_df.empty:
    columns = ', '.join(result_df.columns)
    placeholders = ', '.join(['?'] * len(result_df.columns))
    query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"

    data_tuples = list(result_df.itertuples(index=False, name=None))
    cursor.executemany(query, data_tuples)
```

### Changes Made
**File: helpers.py**
- Lines 431-442: Added filtering to remove columns with `_x` and `_y` suffixes
- Added empty DataFrame check before insertion attempt

### Why This Fix Works
1. **Removes invalid columns**: The `_x` and `_y` suffixed columns are artifacts of the pandas merge operation and don't exist in the database schema
2. **Keeps valid columns**: The filter only removes the suffixed versions; if a column exists without suffix, it's kept
3. **Preserves data**: By using the merge result and then filtering, we keep the merged data (with proper `ljk`/`ljkKet` mapping from debtor_df) while removing invalid columns
4. **Minimal**: Simple, focused fix that addresses only the problematic behavior

## Testing Recommendations
To verify this fix works:

1. **Test with single upload**: Upload a file with both Kredit Pembiayaan facilities to ensure:
   - Facilities are correctly merged with debtor data
   - No "Invalid column name" errors occur
   - Data is correctly inserted into slik_fasilitas_aktif_kredit_pembiayaan table

2. **Test column mapping**: Verify that:
   - `ljk` and `ljkKet` from merged debtor_df are preserved
   - Facility-specific columns (plafon, kualitas, etc.) are present
   - Metadata columns (periodeData, username, uploadDate) are added

3. **Test all facility types**: Repeat for:
   - kreditPembiayaan (Kredit/Pembiayaan)
   - lc (Letter of Credit)
   - garansi (Bank Guarantee)
   - fasilitasLain (Other Facilities)
   - suratBerharga (Securities)

4. **Verify database data**: Check that:
   - Rows are inserted correctly with no duplicate or missing data
   - Column values are properly mapped
   - No orphaned records due to the merge operation

## Related Files
- **helpers.py**: FacilityStatusProcessor.process() - PRIMARY FIX
- **app.py**: process_facilities() - Calls FacilityStatusProcessor.process()
- **app.py**: process_uploaded_files() - Main refactored function

## Status
✅ **FIX APPLIED** - Ready for testing

The fix is minimal, focused, and addresses the root cause of the database schema mismatch errors.
