# Testing Guide for Refactored process_uploaded_files

## Overview
This guide helps verify that the refactored `process_uploaded_files` function works correctly with the database column schema mismatch fix applied.

## Pre-Testing Checklist
- [ ] All imports in app.py are correct (helpers.py is imported)
- [ ] helpers.py exists and is properly formatted
- [ ] Database schema is up to date
- [ ] Test data files are available (JSON files matching SLIK format)

## Test Scenarios

### Test 1: Basic Import Check
**Objective**: Verify that the refactored code imports without errors

**Steps**:
1. Open Python terminal/REPL
2. Run: `from app import process_uploaded_files, FileValidator, DebtorDataExtractor, FacilityDataProcessor, FacilityStatusProcessor`
3. Run: `from helpers import Config, ValidationError, EncodingError, JSONError, DataExtractionError`

**Expected Result**: No ImportError or ModuleNotFoundError

**What to check**:
- All classes from helpers.py are importable
- No circular import issues
- Config constants are accessible

---

### Test 2: Single File Upload - Individual Type
**Objective**: Test basic upload functionality with individual debtor data

**Setup**:
1. Prepare a JSON file with `individual` debtor type containing:
   - header section
   - parameterPencarian with noIdentitas
   - posisiDataTerakhir in YYYYMM format
   - dataPokokDebitur (at least 1 item)
   - fasilitas.kreditPembiayaan (at least 1 facility)

**Steps**:
1. Access `/upload-big-size` page
2. Fill in:
   - Flag: "Individual"
   - Nama File: "test_individual_001"
3. Select the JSON file
4. Click Upload
5. Monitor progress
6. Wait for completion

**Expected Result**:
- Upload completes successfully
- Progress bar reaches 100%
- No "Invalid column name" errors in logs
- Redirect to `/upload-success`

**What to check in logs**:
- No database errors
- All files validated successfully
- Data inserted into correct tables

---

### Test 3: Single File Upload - Perusahaan Type
**Objective**: Test upload functionality with business debtor data

**Setup**:
1. Prepare a JSON file with `perusahaan` debtor type containing:
   - header section
   - parameterPencarian with npwp
   - posisiDataTerakhir in YYYYMM format
   - dataPokokDebitur (at least 1 item)
   - fasilitas.kreditPembiayaan (at least 1 facility)
   - kelompokPengurusPemilik (management structure)

**Steps**:
1. Access `/upload-big-size` page
2. Fill in:
   - Flag: "Perusahaan"
   - Nama File: "test_perusahaan_001"
3. Select the JSON file
4. Click Upload
5. Wait for completion

**Expected Result**: Same as Test 2 - upload succeeds without database errors

---

### Test 4: Multi-Facility Upload
**Objective**: Verify correct handling of multiple facility types

**Setup**:
1. Prepare a JSON file with multiple facility types:
   - kreditPembiayaan (3-5 items)
   - lc (2-3 items)
   - garansi (2-3 items)
   - fasilitasLain (1-2 items)

**Steps**:
1. Upload file as Test 2/3
2. Monitor progress tracking different stages
3. Wait for completion

**Expected Result**:
- All facility types inserted correctly
- No column name errors
- Database contains rows in all slik_fasilitas_aktif_* tables

**Database Verification**:
```sql
-- Check facility insertions
SELECT COUNT(*) as 'Kredit Pembiayaan' FROM slik_fasilitas_aktif_kredit_pembiayaan WHERE namaFileUpload = 'test_perusahaan_001'
SELECT COUNT(*) as 'LC' FROM slik_fasilitas_aktif_lc WHERE namaFileUpload = 'test_perusahaan_001'
SELECT COUNT(*) as 'Garansi' FROM slik_fasilitas_aktif_garansi WHERE namaFileUpload = 'test_perusahaan_001'
SELECT COUNT(*) as 'Lainnya' FROM slik_fasilitas_aktif_lainnya WHERE namaFileUpload = 'test_perusahaan_001'
```

---

### Test 5: Column Name Validation
**Objective**: Verify that _x and _y suffixed columns are properly filtered out

**Setup**:
1. Prepare a debtor file with facilities

**Steps**:
1. Upload file
2. After completion, query database:

```sql
-- Check that no _x or _y columns exist
SELECT COLUMN_NAME
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME = 'slik_fasilitas_aktif_kredit_pembiayaan'
  AND (COLUMN_NAME LIKE '%_x' OR COLUMN_NAME LIKE '%_y')
```

**Expected Result**:
- Query returns 0 rows (no _x or _y columns in table definition)

**What to check**:
- Database schema doesn't have these columns (expected)
- Inserted data doesn't have these column values

---

### Test 6: Data Integrity After Merge
**Objective**: Verify that merged facility and debtor data is correctly inserted

**Setup**:
1. Prepare file with:
   - Debtor with ljkKet = "PT BANK ABC"
   - Facility with ljk code that matches the reporting bank

**Steps**:
1. Upload file
2. Query inserted data:

```sql
-- Check merged data
SELECT namaDebitur, ljkKet, kualitas, kualitasKet
FROM slik_fasilitas_aktif_kredit_pembiayaan
WHERE namaFileUpload = 'test_individual_001'
  AND rownum < 5  -- SQL Server: TOP 5 instead
```

**Expected Result**:
- namaDebitur is populated from merged debtor data
- ljkKet is populated correctly
- No NULL values for expected columns

---

### Test 7: Active vs Closed Facilities
**Objective**: Verify correct filtering of active vs closed facilities

**Setup**:
1. Prepare file with:
   - Facilities with kondisi codes: 00, 03 (active)
   - Facilities with kondisi codes: 01, 02 (closed)

**Steps**:
1. Upload file
2. Query both active and closed tables:

```sql
SELECT COUNT(*) as 'Active' FROM slik_fasilitas_aktif_kredit_pembiayaan WHERE namaFileUpload = 'test_perusahaan_001'
SELECT COUNT(*) as 'Closed' FROM slik_fasilitas_lunas_kredit_pembiayaan WHERE namaFileUpload = 'test_perusahaan_001'
```

**Expected Result**:
- Active row count > 0
- Closed row count >= 0 (may be empty depending on test data)
- Rows are in correct tables based on kondisi codes

---

### Test 8: Error Handling
**Objective**: Verify proper error handling for invalid inputs

**Test Case 8a: Invalid JSON**
- Upload file with malformed JSON
- Expected: Error message "Invalid JSON format"

**Test Case 8b: Missing Required Fields**
- Upload file without 'header' field
- Expected: Error message "JSON must contain 'header' field"

**Test Case 8c: Missing Debtor Identity**
- Upload file with no noIdentitas (individual) or npwp (perusahaan)
- Expected: Error message about missing identity

**Test Case 8d: Invalid File Type**
- Upload .xlsx or .pdf file
- Expected: Error message "File must have .txt extension"

---

### Test 9: Concurrent Uploads
**Objective**: Verify task handling with concurrent uploads

**Setup**:
1. Open two browser windows/tabs

**Steps**:
1. In window 1: Start upload of file A
2. In window 2 (while file A uploading): Start upload of file B
3. Monitor progress in both windows
4. Wait for both to complete

**Expected Result**:
- Both uploads complete successfully
- No data corruption or mixing
- Each task has separate progress tracking
- Database contains data from both files

---

## Database Verification Queries

### Check Inserted Data Structure
```sql
-- Verify all metadata columns present
SELECT TOP 1
    periodeData, username, namaFileUpload, uploadDate,
    namaDebitur, ljkKet, kualitas, kualitasKet
FROM slik_fasilitas_aktif_kredit_pembiayaan
ORDER BY uploadDate DESC
```

### Check for Invalid Columns
```sql
-- Verify no _x or _y columns were created
SELECT COLUMN_NAME
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME LIKE 'slik_fasilitas_aktif_%'
  AND (COLUMN_NAME LIKE '%_x' OR COLUMN_NAME LIKE '%_y')
```

### Check Summary Table
```sql
-- Verify facility summary inserted correctly
SELECT COUNT(*) as 'Summary Count'
FROM slik_summary_fasilitas_aktif
WHERE namaFileUpload = 'test_individual_001'
```

---

## Performance Testing

### Monitor Resource Usage
1. Upload a large file (>5MB)
2. Monitor:
   - CPU usage
   - Memory usage
   - Database connection usage
   - Task processing time

**Expected**:
- Reasonable resource usage
- Processing completes in reasonable time
- No resource leaks

---

## Troubleshooting

### "Invalid column name" errors still occur
**Possible causes**:
- Merge operation created more unexpected columns
- Database schema mismatch
- Column name case sensitivity issues

**Solution**:
- Check exact column names in error message
- Verify database schema matches expected columns
- Review merge operation in process_facilities()

### Task progress not updating
**Possible causes**:
- Thread synchronization issue
- Progress update function not called

**Solution**:
- Check task_progress_lock usage
- Verify update_task_progress() calls in process_facilities()

### Data not inserted
**Possible causes**:
- Empty DataFrame after filtering
- Database connection issues
- Transaction not committed

**Solution**:
- Check DataFrame contents before insertion
- Verify database connection
- Check transaction commit in process_uploaded_files()

---

## Success Criteria

✅ All tests pass
✅ No database errors
✅ No column name errors
✅ Data correctly inserted
✅ Progress tracking works
✅ Error handling works
✅ Concurrent uploads work
✅ Performance acceptable

---

## Reporting Issues

When reporting test failures, include:
1. Test number and name
2. Error message and stack trace
3. Input data (anonymized if sensitive)
4. Database state before/after
5. Log file output
6. System configuration (Python version, database version, etc.)
