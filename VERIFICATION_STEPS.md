# Verification Steps for Column Validation Fix

## Quick Overview

The fix changes how columns are validated when inserting facility data into the database.
Instead of using a hardcoded list, it now queries the database schema dynamically.

## Step 1: Check the Database Schema

Run this SQL query to see actual columns in the facility table:

```sql
SELECT COLUMN_NAME
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME = 'slik_fasilitas_kredit_pembiayaan'
  AND TABLE_SCHEMA = 'dbo'
ORDER BY COLUMN_NAME
```

This will show you exactly which columns exist. The error message listed columns like:
- ljk, cabang, bulan, tahun (these likely don't exist)

## Step 2: Verify the Code Changes

Check that these changes are in place:

### In helpers.py - Lines 13-80:
- New function: `get_table_columns(cursor, table_name: str) -> Set[str]`
- New function: `filter_columns_by_schema(df: pd.DataFrame, cursor, table_name: str) -> pd.DataFrame`
- Global cache dictionary: `_db_column_cache = {}`

### In helpers.py - Line 559:
Old code:
```python
valid_cols = [col for col in result_df.columns
              if (col in Config.VALID_FACILITY_COLUMNS and
                  not col.endswith('_x') and not col.endswith('_y'))]
result_df = result_df[valid_cols]
```

New code:
```python
result_df = filter_columns_by_schema(result_df, cursor, table_name)
```

## Step 3: Test with a File Upload

1. Prepare a valid SLIK JSON file with kreditPembiayaan facility data
2. Log into the application
3. Go to "Upload Big Size" page
4. Upload the file
5. Monitor the progress

### Expected Behavior:

✓ File should upload successfully without 42S22 errors
✓ Data should be inserted into database
✓ No "Invalid column name" errors in logs

## Step 4: Check Application Logs

Look for these patterns:

### Successful Schema Query:
```
[INFO] Schema lookup: slik_fasilitas_kredit_pembiayaan -> Found N columns
```

### Cache Hit:
```
[DEBUG] Using cached schema for slik_fasilitas_kredit_pembiayaan
```

### On Error (Graceful Fallback):
```
[WARNING] Could not query schema for [table]: [error description]
```

## Step 5: Verify Database Insertion

Run this query to confirm data was inserted:

```sql
SELECT TOP 10 *
FROM slik_fasilitas_aktif_kredit_pembiayaan
ORDER BY uploadDate DESC
```

If the upload worked, you should see recent records.

## Step 6: Compare Before and After

### Before Fix:
- Error: "Invalid column name 'ljk'"
- Upload fails
- Data not inserted

### After Fix:
- Upload completes successfully
- Data inserted with only valid columns
- No 42S22 errors

## Troubleshooting

### If You Still See 42S22 Errors:

1. **Verify code changes applied:**
   ```bash
   grep -n "filter_columns_by_schema" helpers.py
   ```
   Should show line 559 (and function definition around line 56)

2. **Check database connectivity:**
   - Can the application connect to the database?
   - Test with simple query first

3. **Verify table name:**
   - The table is: `slik_fasilitas_kredit_pembiayaan`
   - Not: `slik_fasilitas_kredit_pembiayaan_aktif` (wrong table)

4. **Check for schema issues:**
   ```sql
   SELECT COUNT(*)
   FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_NAME = 'slik_fasilitas_kredit_pembiayaan'
   ```
   Should return > 0

### If Cache Is Causing Issues:

Add this to helpers.py to clear cache (debugging only):
```python
def clear_schema_cache():
    global _db_column_cache
    _db_column_cache.clear()
```

Then call `clear_schema_cache()` before upload testing.

## What Changed

### For Developers:

The column filtering now follows this logic:

```
Input DataFrame: All columns from parsed JSON
        ↓
Query actual DB schema via INFORMATION_SCHEMA
        ↓
Filter to intersection of:
  - Columns in DataFrame
  - Columns in Database
  - Remove _x, _y suffixes
        ↓
Output DataFrame: Only columns that exist in target table
        ↓
INSERT INTO with confidence - no column mismatch errors!
```

### For Users:

No visible changes. Uploads should just work now.

## Performance Impact

- **First Upload:** Minor delay for schema query (1-2ms per table)
- **Subsequent Uploads:** Cached results, no additional delay
- **Overall:** Negligible impact

## Questions?

If the fix doesn't work:
1. Check that changes are in helpers.py (lines 13-80, line 559)
2. Verify database connection works
3. Run the SQL queries above to understand your schema
4. Check application logs for error details
