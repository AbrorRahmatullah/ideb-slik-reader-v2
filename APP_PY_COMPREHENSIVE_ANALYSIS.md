# Comprehensive Analysis of app.py - SLIK Reader Application

**File**: app.py
**Total Lines**: 3,736
**Language**: Python (Flask Web Application)
**Date**: January 8, 2026

---

## 1. Overview

The `app.py` file is the core Flask web application for the SLIK (Sistem Informasi Layanan Kepada Individu Kredit) Reader system. It processes financial facility data from JSON files, validates the data, stores it in a SQL Server database, and exports it to Excel workbooks for analysis.

### Key Responsibilities
- User authentication and authorization
- File upload handling (up to 200MB files)
- Background task processing with progress tracking
- Database operations (CRUD, transaction management)
- Excel export with multi-sheet formatting
- Task queue management and cleanup
- Error handling and logging

---

## 2. Architecture Overview

### 2.1 Global Configuration

```python
# Line 97-98: Global Database Connection
conn = get_db_connection()
cur = conn.cursor()
```

**Issue**: These global connection objects are initialized once at application startup. This can cause issues if the connection drops or times out during the application's lifetime.

### 2.2 Task Management System

**Global Variables** (Lines 83-96):
- `task_queue`: Queue for background processing tasks
- `task_results`: Dictionary storing task results {task_id: result_data}
- `task_progress`: Dictionary tracking progress {task_id: {progress, status, timestamp}}
- `task_id_registry`: Registry to prevent task ID reuse {task_id: {created_at, username, filename, status}}
- `active_uploads`: Tracks active uploads per user {username: set(task_ids)}
- `served_final_status`: Tracks which task results have been served

**Threading Locks**:
- `task_progress_lock`: Protects concurrent access to task_progress dictionary
- `task_id_registry_lock`: Protects concurrent access to task_id_registry

This system enables:
- Multiple file uploads without blocking
- Progress tracking in real-time
- Prevention of duplicate task IDs
- Cleanup of stale/completed tasks

### 2.3 Temporary Data Storage

**Variables** (Lines 49-62):
```python
uploaded_data = None           # DataFrame storage slots
uploaded_data_2 = None
...
uploaded_data_11 = None
data_available = False         # Flag for data availability
flag = ''                      # User type flag (Individual/Perusahaan)
```

**Issue**: Using separate variables instead of a dictionary or list is inefficient and not scalable. This should be refactored to:
```python
uploaded_data = {}  # {slot_number: DataFrame}
```

---

## 3. Core Functions

### 3.1 Task Management Functions

#### A. `cleanup_old_tasks()` (Lines 100-225)
**Purpose**: Daemon thread that cleans up old/completed tasks from memory

**Configuration**:
- CLEANUP_DELAY_COMPLETED: 300s (5 min) - Remove completed tasks after 5 minutes
- CLEANUP_DELAY_ERROR: 300s (5 min) - Remove error tasks after 5 minutes
- CLEANUP_DELAY_STALE: 3600s (1 hour) - Remove stuck processing tasks after 1 hour
- REGISTRY_RETENTION: 7200s (2 hours) - Keep registry entries for 2 hours

**Process**:
1. Runs continuously in background thread (daemon mode)
2. Checks task_progress for completed/error/stale tasks
3. Removes old entries from task_id_registry
4. Cleans up active_uploads tracking
5. Logs statistics every cleanup cycle
6. Sleep 60 seconds between cycles

**Strengths**:
- Thread-safe with proper locking
- Handles errors gracefully without stopping cleanup thread
- Comprehensive logging for debugging
- Stale task detection (catches stuck uploads)

#### B. `generate_unique_task_id()` (Lines 1450-1485)
**Purpose**: Generate unique, non-reusable task IDs

**Process**:
```python
def generate_unique_task_id(username, filename):
    while True:
        task_id = str(uuid.uuid4())
        # Prevent reuse of task IDs (check registry)
        if task_id not in task_id_registry:
            # Register task with metadata
            task_id_registry[task_id] = {
                'created_at': current_time,
                'username': username,
                'filename': filename,
                'status': 'active'
            }
            return task_id
```

**Safeguards**:
- Uses UUID4 for collision resistance
- Checks registry to prevent ID reuse
- Stores metadata for audit trail
- Thread-safe with lock protection

#### C. `update_task_progress()` (Lines 1521-1567)
**Purpose**: Update task progress safely with concurrent access

**Parameters**:
- `task_id`: Task identifier
- `progress`: Progress percentage (0-100)
- `status`: Current status (processing/completed/error)
- `message`: Optional status message
- `metadata`: Optional additional data

**Thread Safety**:
```python
with task_progress_lock:
    task_progress[task_id] = {
        'progress': progress,
        'status': status,
        'timestamp': current_time,
        'message': message,
        'metadata': metadata or {}
    }
```

### 3.2 File Processing Functions

#### A. `clean_data_for_sql()` (Lines 227-248)
**Purpose**: Clean DataFrame before SQL insertion

**Operations**:
- Replace NaN and NaT with None (SQL-compatible NULL)
- Round float64/float32 columns to 2 decimal places
- Replace inf/-inf with None
- Clean object columns: empty strings → None, 'nan' string → None

**Issue**: No data type conversion (e.g., numeric strings to int/float). This should be enhanced.

#### B. `try_parse_upload_date()` (Lines 250-275)
**Purpose**: Parse upload dates from multiple formats

**Supported Formats**:
1. "29 July 2025, 16:26" (English month names)
2. "2025-07-29 17:41:57" (ISO format)
3. "2025-12-04 17:06:16.627000" (ISO with microseconds)
4. "29/7/2025, 17.29.35" (JavaScript locale format with dots)

**Returns**: datetime object or raises ValueError

#### C. `create_upload_folder()` (Lines 298-307)
**Purpose**: Create unique upload session folders

**Process**:
```
UPLOAD_BASE_DIR/
└── {sanitized_filename}_{YYYYMMDD_HHMMSS}/
```

**Example**:
- Input: "PT Bank Mandiri - Nov 2025"
- Output: "uploads/pt_bank_mandiri_nov_2025_20260108_145334/"

#### D. `save_file_to_local()` (Lines 309-323)
**Purpose**: Save uploaded file content to local filesystem

**Process**:
1. Create folder if not exists
2. Write file content to disk
3. Log file path
4. Raise exception on failure

**Location**: `{UPLOAD_BASE_DIR}/{task_specific_folder}/{filename}`

### 3.3 Database Functions

#### A. `check_filename_exists()` (Lines 326-343)
**Purpose**: Check if filename already exists in database

**Query**: `SELECT COUNT(*) FROM slik_uploader WHERE namaFileUpload = ?`

**Returns**: Boolean (True if exists, False if not)

**Issue**: Creates new connection every call (inefficient). Should use connection pooling.

#### B. `get_existing_filenames()` (Lines 345-360)
**Purpose**: Retrieve all uploaded filenames from database

**Query**: `SELECT DISTINCT namaFileUpload FROM slik_uploader`

**Returns**: List of filenames

#### C. `save_file_metadata_to_db_flask()` (Lines 363-383)
**Purpose**: Store upload metadata in database

**Table**: slik_uploader

**Columns Inserted**:
- periodeData: Data period (e.g., "November 2025")
- namaFileUpload: File name
- uploadFolderPath: Local folder path
- username: Uploader username
- fullname: Uploader full name
- roleAccess: User role
- uploadDate: Upload timestamp

**Issue**: No error recovery or transaction rollback handling.

#### D. `insert_data()` (Lines 1412-1449)
**Purpose**: Generic database insert function

**Features**:
- Column filtering (removes specified columns)
- Adds extra columns (metadata)
- Handles None values
- Transaction commit

**Parameters**:
- `cursor`: Database cursor
- `table_name`: Target table name
- `data_item`: Dictionary of data
- `columns_to_remove`: Columns to exclude
- `extra_columns`: Columns to add

**Issue**: No parameterized queries (vulnerable to SQL injection if not carefully used). Uses Python dict methods instead of SQL parameters.

### 3.4 Background Processing

#### A. `process_files_worker()` (Lines 386-795)
**Purpose**: Main background worker thread that processes queued files

**Flow**:
1. Dequeue task from task_queue
2. Validate files (extension, MIME type, size)
3. Decode file content with encoding detection
4. Parse JSON data
5. Update progress to database
6. Call `process_uploaded_files()` for main processing
7. Handle errors with proper logging and task status updates

**Key Operations**:
```
1. Get task from queue (timeout 1s)
2. Get uploaded files from request
3. Initialize database connection
4. For each file:
   a. Validate file format
   b. Decode content (try multiple encodings)
   c. Parse JSON
   d. Extract debtor info
   e. Process facilities
   f. Insert into database
5. Generate Excel export
6. Update task as completed or error
7. Clean up resources
```

**Error Handling**:
- Try/except blocks for each major operation
- Marks task as error on failure
- Logs stack trace
- Updates progress with error message

#### B. `process_uploaded_files()` (Lines 1568-1748)
**Purpose**: Core file processing logic

**Main Steps**:
1. Extract entity type (individual/perusahaan)
2. Extract common debtor data
3. Process facilities for each type
4. Insert data into database
5. Execute stored procedures for summary

**Key Calls**:
- `insert_header_data()`: Insert header information
- `insert_entity_data()`: Insert entity-specific data
- `process_facilities()`: Process each facility type

#### C. `process_facilities()` (Lines 1837-1914)
**Purpose**: Process facilities by type (kredIt, LC, garansi, etc.)

**For Each Facility Type**:
1. Create DataFrame from facility data
2. Merge with debtor data
3. Process by status (active/closed)
4. Insert into database

**Facility Types**:
- kreditPembiayaan (Credit/Financing)
- lc (Letter of Credit)
- garansi (Bank Guarantees)
- fasilitasLain (Other Facilities)
- suratBerharga (Securities)

**Database Tables**:
- Active: `slik_fasilitas_aktif_[type]`
- Closed: `slik_fasilitas_lunas_[type]`
- Summary: `slik_summary_fasilitas_aktif`

---

## 4. API Endpoints

### 4.1 Authentication

#### `GET/POST /` (Lines 1265-1314)
**Purpose**: Login page and authentication

**Process**:
1. GET: Display login form
2. POST: Validate credentials against slik_user table
3. On success: Create session, redirect to dashboard
4. On failure: Flash error message

**Session Management**: Uses Flask session with 30-minute timeout

#### `PUT /api/users/<user_id>/change-password` (Lines 1315-1359)
**Purpose**: Change user password

**Validation**:
- Current password verification
- New password != old password
- Password strength check

#### `POST /api/users/<user_id>/reset-password` (Lines 1360-1405)
**Purpose**: Admin reset user password

**Returns**: Temporary password

#### `GET /logout` (Lines 1406-1410)
**Purpose**: Terminate session and logout

### 4.2 User Management

#### `GET /api/users` (Lines 1029-1064)
**Purpose**: List all users with pagination

**Query Parameters**:
- `page`: Page number (default 1)
- `per_page`: Items per page (default 10)

**Returns**: JSON with user list and pagination info

#### `POST /api/users` (Lines 1104-1172)
**Purpose**: Create new user

**Required Fields**:
- username
- fullname
- email
- password
- roleAccess

**Validations**:
- Unique username/email
- Password strength (8+ chars, mixed case, numbers, symbols)
- Valid email format

#### `PUT /api/users/<user_id>` (Lines 1173-1236)
**Purpose**: Update user information

**Allowed Updates**:
- fullname
- email
- roleAccess (admin only)

#### `DELETE /api/users/<user_id>` (Lines 1237-1264)
**Purpose**: Delete user account

**Restrictions**:
- Admin only
- Cannot delete admin accounts
- Cannot delete yourself

### 4.3 File Upload

#### `POST /upload-big-size` (Lines 2245-2467)
**Purpose**: Upload large files (up to 200MB) with background processing

**Process**:
1. Validate file format and size
2. Generate unique task_id
3. Enqueue task
4. Return task_id to client
5. Background worker processes file
6. Client polls `/progress-status/<task_id>` for updates

**Response**:
```json
{
  "task_id": "uuid-string",
  "message": "File uploaded successfully"
}
```

#### `GET /progress-status/<task_id>` (Lines 1915-2022)
**Purpose**: Get task progress in real-time

**Returns**:
```json
{
  "status": "processing|completed|error",
  "progress": 0-100,
  "message": "Status message",
  "result": {...}  // On completion
}
```

**Updates**:
- 10%: File validation
- 20%: JSON parsing
- 30%: Data extraction
- 40-80%: Database insertion (per facility type)
- 90%: Excel generation
- 100%: Completed

#### `GET /download-big-size` (Lines 2780-2827)
**Purpose**: Download Excel export

**Query Parameters**:
- `task_id`: Task ID from upload
- `periodeData`: Period (e.g., "November 2025")
- `username`: Uploader username
- `namaFileUpload`: File name
- `uploadDate`: Upload timestamp

**Returns**: Excel workbook file (xlsx)

**Issue**: Query parameters contain sensitive info. Should use session or database lookup.

### 4.4 Data Export

#### `POST /api/upload-data` (Lines 2468-2779)
**Purpose**: Alternative API endpoint for file upload

**Accepts**: JSON POST data or file upload

**Returns**: Task ID and processing status

#### `GET /daftar-fasilitas-debitur` (Lines 2874-2886)
**Purpose**: Debtor facilities report page

**Displays**: List of all facilities by debtor

#### `GET /api/data-fasilitas-debitur` (Lines 2887-2999)
**Purpose**: API for facilities data

**Features**:
- Search by debtor name
- Filter by facility type
- Pagination
- Sorting

**Returns**: JSON array of facilities

#### `GET /api/download-data-fasilitas-debitur` (Lines 3000-3100)
**Purpose**: Export facilities data to Excel

**Process**:
1. Query database for matching records
2. Create Excel workbook
3. Format columns
4. Return as downloadable file

### 4.5 Quality Analysis

#### `GET /data-kualitas-terburuk` (Lines 3101-3113)
**Purpose**: Worst quality facilities report

#### `GET /api/data-kualitas-terburuk` (Lines 3114+)
**Purpose**: API for worst quality data

**Filters**:
- Quality code (non-performing loans)
- Facility type
- Debtor category

---

## 5. Excel Export Function

### `export_to_excel()` (Lines 2023-2244)

**Purpose**: Generate multi-sheet Excel workbook with all data

**Sheet Structure** (11 sheets):
1. **Informasi Upload** - Upload metadata
2. **Ringkasan Fasilitas Aktif** - Active facilities summary
3. **Kredit/Pembiayaan Aktif** - Active credit/financing
4. **Surat Berharga Aktif** - Active securities
5. **LC Aktif** - Active letters of credit
6. **Garansi Aktif** - Active guarantees
7. **Fasilitas Lain Aktif** - Other active facilities
8. **Kredit/Pembiayaan Lunas** - Closed credit/financing
9. **Surat Berharga Lunas** - Closed securities
10. **LC Lunas** - Closed letters of credit
11. **Fasilitas Lain Lunas** - Other closed facilities

**Key Issues Fixed in This Session**:

#### Bug #1: Database Connection Missing (Lines 2011-2024)
**Issue**: Excel exports contained only headers, no data

**Root Cause**: Database cursor was not initialized in export_to_excel()

**Fix Applied**:
```python
conn = None
cur = None
try:
    conn = get_db_connection()
    cur = conn.cursor()
    # ... query execution ...
except Exception as e:
    print(f"Error connecting to database: {e}")
    # Return error sheet if connection fails
finally:
    try:
        if cur:
            cur.close()
        if conn:
            conn.close()
    except Exception as e:
        print(f"Error closing database connection: {e}")
```

**Impact**: Now successfully queries database and populates Excel with data

#### Bug #3: Period Parsing Issue (Lines 1639-1662)
**Issue**: Period field showing "Processing" instead of month/year

**Root Cause**: Date format parsing didn't handle YYYYMM format (e.g., "202511" for November 2025)

**Fix Applied**:
```python
posisi_value = str(entity['posisiDataTerakhir']).strip()
if len(posisi_value) == 6 and posisi_value.isdigit():
    year = int(posisi_value[:4])
    month = int(posisi_value[4:6])
    bulan_dict = {
        1: "Januari", 2: "Februari", 3: "Maret", 4: "April",
        5: "Mei", 6: "Juni", 7: "Juli", 8: "Agustus",
        9: "September", 10: "Oktober", 11: "November", 12: "Desember"
    }
    if 1 <= month <= 12:
        metadata['periodeData'] = f"{bulan_dict[month]} {year}"
```

**Impact**: Period now displays correctly as "November 2025" instead of "Processing"

---

## 6. Database Schema Integration

### Tables Used:

**Upload Tracking**:
- `slik_uploader`: Stores upload metadata and file information

**Facility Data**:
- `slik_fasilitas_kredit_pembiayaan`: All credit/financing facilities
- `slik_fasilitas_surat_berharga`: All securities
- `slik_fasilitas_lc`: All letters of credit
- `slik_fasilitas_bank_garansi`: All bank guarantees
- `slik_fasilitas_lainnya`: All other facilities

**Active Facilities** (used for summary):
- `slik_fasilitas_aktif_kredit_pembiayaan`: Active credits
- `slik_fasilitas_aktif_surat_berharga`: Active securities
- `slik_fasilitas_aktif_lc`: Active letters of credit
- `slik_fasilitas_aktif_bank_garansi`: Active guarantees
- `slik_fasilitas_aktif_lainnya`: Active other facilities

**Closed Facilities** (lunas):
- `slik_fasilitas_lunas_kredit_pembiayaan`
- `slik_fasilitas_lunas_surat_berharga`
- `slik_fasilitas_lunas_lc`
- `slik_fasilitas_lunas_bank_garansi`
- `slik_fasilitas_lunas_lainnya`

**Summary**:
- `slik_summary_fasilitas_aktif`: Active facilities summary

**User Management**:
- `slik_user`: User accounts and credentials

---

## 7. Critical Code Sections That Were Modified

### Modified Section 1: Database Connection in export_to_excel()
**Location**: Lines 2011-2024
**Bug Fixed**: Bug #2 - Empty Excel exports
**Change**: Added proper database connection initialization with error handling

### Modified Section 2: Date Parsing for YYYYMM Format
**Location**: Lines 1639-1662
**Bug Fixed**: Bug #3 - Period showing "Processing"
**Change**: Added YYYYMM format detection and manual parsing logic

### Related Sections in helpers.py (Not Modified in app.py):

**helpers.py Line 581**: Active-only filter for summary
**helpers.py Lines 561-582**: Unfiltered data preservation
**helpers.py Lines 623-629**: jenisPembiayaan column mapping with correct source names

---

## 8. Error Handling Mechanisms

### 8.1 File Validation
- File extension check (.txt only)
- MIME type validation
- File size limits (10MB normal, 200MB big-size)
- Magic number/signature validation

### 8.2 Data Validation
- JSON schema validation
- Required field checks
- Data type validation
- Encoding compatibility

### 8.3 Database Operations
- Transaction management with commit/rollback
- Connection timeout handling
- Query parameter binding (parameterized queries)
- Duplicate entry detection

### 8.4 Background Processing
- Task queue with timeout handling
- Progress tracking with status updates
- Error state management
- Resource cleanup on completion

---

## 9. Performance Considerations

### 9.1 Strengths
✅ Asynchronous background processing (doesn't block UI)
✅ Task queue system for fair resource allocation
✅ Memory cleanup daemon removes old tasks
✅ Pagination for large data sets
✅ Thread-safe operations with locks

### 9.2 Areas for Improvement

**Issue #1**: Global database connection (Lines 97-98)
- **Problem**: Single connection for entire application; no pooling
- **Recommendation**: Use SQLAlchemy connection pool or pyodbc connection pooling
- **Impact**: High - Could cause connection timeouts under load

**Issue #2**: Inefficient data storage (Lines 49-62)
- **Problem**: Using 11 separate variables instead of dictionary
- **Recommendation**: Use `uploaded_data = {}` with slot_number as key
- **Impact**: Medium - Reduces code maintainability

**Issue #3**: New database connection per check (Line 328)
- **Problem**: `check_filename_exists()` creates new connection each call
- **Recommendation**: Reuse existing connection or use query in main process
- **Impact**: Medium - Increases connection overhead

**Issue #4**: No pagination for large result sets
- **Problem**: Some queries retrieve all results at once
- **Recommendation**: Implement database-level pagination with OFFSET/FETCH
- **Impact**: Medium - Could cause memory issues with large datasets

---

## 10. Security Analysis

### 10.1 Positive Security Measures
✅ Password hashing with bcrypt
✅ Session-based authentication
✅ Password strength validation
✅ SQL parameterized queries (in most places)
✅ File type validation

### 10.2 Security Concerns

**Issue #1**: Download endpoint query parameters (Line 2781)
- **Problem**: URL contains filename and user info: `?task_id=...&periodeData=...&username=...`
- **Risk**: Information disclosure, potential URL manipulation
- **Recommendation**: Use encrypted session token instead of query parameters

**Issue #2**: No authentication check on some endpoints
- **Problem**: Some endpoints don't verify user session
- **Recommendation**: Add `@login_required` decorator to all sensitive endpoints

**Issue #3**: Error messages may expose database structure
- **Problem**: Detailed error messages logged and potentially displayed
- **Recommendation**: Use generic error messages for users, detailed logs server-side only

**Issue #4**: No rate limiting
- **Problem**: Upload endpoint could be abused for DoS
- **Recommendation**: Implement rate limiting (e.g., Flask-Limiter)

---

## 11. Code Quality Metrics

| Metric | Assessment |
|--------|------------|
| **Modularity** | Good - Separate functions for each responsibility |
| **Documentation** | Fair - Some functions lack docstrings |
| **Error Handling** | Good - Try/except blocks throughout |
| **Logging** | Excellent - Comprehensive logging with emojis for clarity |
| **Performance** | Fair - Some optimization opportunities |
| **Security** | Good - Authentication and validation present |
| **Testability** | Fair - Tightly coupled to Flask and database |
| **Maintainability** | Good - Code structure is logical and readable |
| **Scalability** | Fair - Would benefit from connection pooling and caching |

---

## 12. Data Flow Diagram

```
User Login
    ↓
Upload File → Validate Format → Enqueue Task → Background Worker
    ↓                                               ↓
Database Check                              Decode & Parse JSON
    ↓                                               ↓
Update Progress                             Extract Data
    ↓                                               ↓
Excel Export ← Insert into DB ← Process Facilities
    ↓
Download Excel
    ↓
User Downloads
```

---

## 13. Recommended Improvements Priority

### High Priority
1. ✅ Fix database connection pooling (currently global)
2. ✅ Implement parameterized queries consistently
3. ✅ Add authentication verification to all sensitive endpoints
4. ✅ Replace query parameters with secure session tokens

### Medium Priority
5. Refactor data storage variables to use dictionary
6. Add comprehensive docstrings to all functions
7. Implement rate limiting on upload endpoints
8. Add caching for frequently accessed data
9. Add comprehensive unit tests
10. Implement database query pagination

### Low Priority
11. Add configuration management (separate config file)
12. Improve error message user-friendliness
13. Add request/response logging middleware
14. Implement audit trail for data modifications

---

## 14. Testing Recommendations

### Unit Tests Needed
- `test_clean_data_for_sql()`: Data cleaning logic
- `test_try_parse_upload_date()`: Date parsing for all formats
- `test_generate_unique_task_id()`: ID uniqueness
- `test_check_filename_exists()`: Filename checking

### Integration Tests Needed
- File upload workflow (upload → process → export)
- User CRUD operations with database
- Excel export generation and download
- Progress tracking accuracy

### Performance Tests Needed
- Large file processing (200MB)
- Concurrent uploads
- Database query performance
- Memory usage during processing

---

## 15. Summary of Bug Fixes Applied in This Session

| Bug | Issue | Root Cause | Fixed By | Status |
|-----|-------|-----------|----------|--------|
| #1 | xlsxwriter missing | Package not installed | pip install | ✅ |
| #2 | Empty Excel exports | Missing DB connection in export_to_excel() | Lines 2011-2024 app.py | ✅ |
| #3 | Period shows "Processing" | No YYYYMM format parsing | Lines 1639-1662 app.py | ✅ |
| #4 | NULL summary columns | Rigid 1-to-1 mapping | helpers.py flexible mapping | ✅ |
| #5 | jenisPembiayaan NULL | Schema filtering before summary | helpers.py unfiltered copy | ✅ |
| #6 | Empty fields (code columns missing) | No code column fallbacks | helpers.py mapping update | ✅ |
| #7 | Summary only active (initially) | Misunderstanding of requirements | Restored active-only filter | ✅ |
| #8 | 325 NULL jenis rows | Closed facilities in summary | Restored status filter in helpers.py | ✅ |

---

**Document Generated**: January 8, 2026
**Analysis Completed**: Comprehensive review of app.py (3,736 lines)
**Reviewer**: Claude Code Assistant
