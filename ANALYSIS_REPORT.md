# Code Analysis Report: process_uploaded_files Function

## Executive Summary
The `process_uploaded_files` function in `app.py` (lines 1563-3173) is a critical data processing function that:
- Processes uploaded JSON files containing credit/debt information
- Handles both 'individual' and 'perusahaan' (company) data types
- Inserts processed data into multiple database tables
- Manages file validation and error handling

**Current State:**
- **Total Lines:** ~1610 lines
- **Complexity:** HIGH (175 nested if statements, 43 loops)
- **Database Operations:** 30+ insert operations
- **Data Types Handled:** 2 (individual, perusahaan)
- **Database Tables:** 15+ tables

---

## Current Issues & Weaknesses

### 1. **Function Size & Complexity (CRITICAL)**
- **Problem:** Single function with 1610+ lines handling multiple responsibilities
- **Impact:** Hard to test, maintain, debug, and understand
- **Severity:** CRITICAL
- **Example:** Lines 1939-2180 process individual data, lines 2036-2190 process perusahaan data - both are nearly identical

### 2. **Code Duplication (HIGH)**
- **Problem:** Same logic repeated for:
  - Individual vs. Perusahaan data processing
  - Kredit Pembiayaan, LC, Garansi, Fasilitas processing
  - Active vs. Closed facility processing
- **Occurrences:** ~20+ duplicated code blocks
- **Impact:** Maintenance nightmare - bug fixes need to be applied in multiple places

### 3. **Unclear Variable Naming (MEDIUM)**
- **Problem:** Variables like `uploaded_data_4`, `uploaded_data_6-11`, `json_fKreditPembiayan`, `active_facility_1`, etc.
- **Impact:** Unclear purpose and relationship between variables
- **Example:** What's the difference between `uploaded_data_4`, `uploaded_data_6`, etc.?

### 4. **Deeply Nested Logic (HIGH)**
- **Problem:** Up to 8+ levels of nesting (try → for → if → if → if → for → if)
- **Pattern:**
  ```python
  try:
    conn = get_db_connection()
    for idx, uploaded_file in enumerate(uploaded_files):
      if filename validation:
        if json parsing:
          if 'individual' in data:
            if json_individual:
              for item in json_dpdebitur:
                if condition:
                  # nested logic here
  ```
- **Impact:** Difficulty understanding control flow, high cyclomatic complexity

### 5. **Mixed Concerns (MEDIUM)**
- **Problems:** Single function handles:
  1. File validation
  2. File parsing (UTF-8/UTF-16 encoding)
  3. JSON decoding
  4. Data transformation (DataFrame operations)
  5. Database operations (inserts)
  6. Error handling and logging
  7. Progress tracking
- **Impact:** Each concern is hard to test independently

### 6. **Limited Error Handling (MEDIUM)**
- **Problem:** Generic exception handling with limited context
- **Current:** `except Exception as e: return error_dict`
- **Issue:** Can't distinguish between:
  - File encoding errors
  - Invalid JSON
  - Database constraint violations
  - Data validation errors

### 7. **Magic Numbers & Strings (LOW-MEDIUM)**
- **Problem:** Hardcoded values scattered throughout:
  - Column names: `['agunan', 'penjamin']`
  - Facility condition codes: `['00', '03', '13', '16']`
  - Various enums and mappings
- **Impact:** Hard to update, non-reusable

### 8. **Repetitive Data Processing Patterns (HIGH)**
- **Problem:** Same DataFrame processing repeated for multiple data types:
  ```python
  df = pd.DataFrame(json_data).fillna('')
  df.drop(columns=[...], inplace=True)
  df = clean_data_for_sql(df)
  df['periodeData'] = json_posisiDataTerakhir
  df['username'] = username
  # ... more columns
  ```
- **Occurrences:** ~10+ times

---

## Recommended Refactoring Strategy

### **Phase 1: Extract Helper Functions** (Extract Concerns)

#### 1.1 File Processing
```python
def validate_uploaded_file(uploaded_file):
    """Validate file extension and MIME type"""

def decode_file_content(file_content):
    """Try multiple encodings to decode file"""

def parse_json_content(content):
    """Parse and validate JSON content"""
```

#### 1.2 Data Extraction & Transformation
```python
def extract_json_sections(data):
    """Extract header, individual/perusahaan, facilities from JSON"""
    return {
        'header': data.get('header'),
        'entity': data.get('individual') or data.get('perusahaan'),
        'facilities': extract_facilities(data)
    }

def extract_facilities(data):
    """Extract all facility types from entity"""
    return {
        'kreditPembiayaan': [...],
        'lc': [...],
        'garansi': [...],
        'fasilitasLain': [...]
    }

def add_metadata_columns(df, **metadata):
    """Add periodeData, username, etc. to DataFrame"""

def clean_dataframe_for_db(df, columns_to_remove=None):
    """Clean, deduplicate, and prepare DataFrame for insertion"""
```

#### 1.3 Database Operations
```python
def insert_entity_data(cur, entity_type, entity_data, extra_columns):
    """Insert individual or perusahaan data"""

def insert_facility_data(cur, facility_type, facility_data, extra_columns):
    """Insert facility data (Kredit, LC, Garansi, etc.)"""

def insert_active_facility_summary(cur, facility_data, nomor_laporan, extra_columns):
    """Insert facility summary for active facilities"""
```

#### 1.4 Data Processing Pipelines
```python
def process_individual_data(cur, data, extra_columns):
    """Process individual debtor data"""

def process_perusahaan_data(cur, data, extra_columns):
    """Process company debtor data"""

def process_facility_set(cur, facility_data, facility_type, extra_columns):
    """Process all facilities of a type (Kredit, LC, Garansi)"""
```

### **Phase 2: Create Data Transfer Objects (DTOs)**

```python
class FileUploadMetadata:
    """Metadata for uploaded file"""
    periode_data: str
    username: str
    nama_file: str
    upload_date: str
    nomor_laporan: str

class DebtorEntity:
    """Unified debtor data (individual or perusahaan)"""
    header: dict
    entity_data: dict
    facilities: dict  # Contains all facility types

class ProcessingResult:
    """Result of processing a single file"""
    success: bool
    errors: list
    tables_modified: int
    nomor_laporan: str
```

### **Phase 3: Simplify Main Function**

**Before (1610 lines):**
```python
def process_uploaded_files(task_id, files, uploaded_files, user_info, uploaded_at):
    # ... 100+ lines of variable initialization
    try:
        conn = get_db_connection()
        for idx, uploaded_file in enumerate(uploaded_files):
            # ... 50+ lines of validation
            if json_parse:
                # ... 200+ lines of data extraction
                if individual:
                    # ... 150+ lines of processing
                elif perusahaan:
                    # ... 150+ lines of processing
            # ... error handling
    except Exception as e:
        # ... generic error handling
```

**After (refactored):**
```python
def process_uploaded_files(task_id, files, uploaded_files, user_info, uploaded_at):
    """Process multiple uploaded files and insert into database"""

    metadata = FileUploadMetadata(
        periode_data=json_posisiDataTerakhir,
        username=user_info['username'],
        nama_file=user_info['nama_file'],
        upload_date=current_datetime,
        nomor_laporan=None
    )

    try:
        conn = get_db_connection()
        results = []

        for idx, uploaded_file in enumerate(uploaded_files, start=1):
            result = process_single_file(
                conn=conn,
                task_id=task_id,
                uploaded_file=uploaded_file,
                total_files=len(uploaded_files),
                metadata=metadata,
                index=idx
            )
            results.append(result)

            if not result.success:
                return error_response(result.errors[0])

        conn.commit()
        return format_success_response(results)

    except Exception as e:
        handle_processing_error(task_id, e)
```

### **Phase 4: Configuration & Constants**

**Create config module or class:**
```python
FACILITY_TYPES = {
    'kreditPembiayaan': {
        'table': 'slik_fasilitas_kredit_pembiayaan',
        'active_table': 'slik_fasilitas_aktif_kredit_pembiayaan',
        'summary_table': 'slik_summary_fasilitas_aktif'
    },
    'lc': {
        'table': 'slik_fasilitas_lc',
        'active_table': 'slik_fasilitas_aktif_lc'
    },
    # ... etc
}

FACILITY_CONDITIONS = {
    'active': ['00', '03', '13', '16'],
    'closed': ['01', '02', '04', '05', '06', '07', '08', '09', '12', '17']
}

COLUMNS_TO_REMOVE = ['agunan', 'penjamin']
SUPPORTED_ENCODINGS = ['utf-8', 'utf-16', 'latin-1', 'ascii']
```

---

## Benefits of Refactoring

| Aspect | Current | After |
|--------|---------|-------|
| **Lines per function** | 1610 | 50-100 |
| **Cyclomatic Complexity** | 175+ | <20 each |
| **Code Duplication** | ~20 blocks | <3 blocks |
| **Test Coverage** | Difficult | Easy |
| **Maintainability** | Low | High |
| **Bug Fix Impact** | High (affects multiple places) | Low (isolated) |
| **Readability** | Poor | Excellent |
| **Reusability** | Low | High |

---

## Implementation Plan

### Step 1: Create Helper Functions (No changes to output/behavior)
- Extract validation functions
- Extract parsing functions
- Extract database operations

### Step 2: Create DTOs & Constants (No changes to output/behavior)
- Define data structures
- Move magic strings to constants
- Update imports

### Step 3: Refactor Main Function (No changes to output/behavior)
- Rewrite main logic using helpers
- Simplify control flow
- Improve error messages

### Step 4: Testing & Validation
- Verify input/output remains identical
- Test error scenarios
- Test with different data types

---

## Estimated Effort

- **Phase 1 (Helpers):** 2-3 hours
- **Phase 2 (DTOs):** 1 hour
- **Phase 3 (Main):** 2-3 hours
- **Phase 4 (Testing):** 2 hours
- **Total:** 7-9 hours

---

## Risk Assessment

- **Risk Level:** LOW (input/output remains identical)
- **Breaking Changes:** NONE (same function signature)
- **Testing Required:** Integration tests
- **Rollback Difficulty:** Easy (can revert to git)

---

## Next Steps

1. Review this analysis
2. Approve refactoring approach
3. Proceed with Phase 1-4 implementation
4. Validate with existing test cases

