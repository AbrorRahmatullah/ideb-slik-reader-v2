# SLIK Reader - Refactoring Implementation Guide

## Overview

This document guides you through implementing the refactored modular architecture for the SLIK Reader application. The original `app.py` (3693 lines) has been split into organized, reusable modules.

## Current Status: Phase 1 Complete ✅

The following modules have been created and are ready for use:

### ✅ Completed Modules

1. **`utils/validators.py`** (160+ lines)
   - PasswordValidator class
   - EmailValidator class
   - FileValidator class
   - InputValidator class
   - Status: Ready for integration

2. **`utils/file_operations.py`** (190+ lines)
   - FileManager class with methods for:
     - File upload and storage
     - ZIP creation
     - Directory management
     - File cleanup
   - Status: Ready for integration

3. **`services/task_manager.py`** (380+ lines)
   - TaskRegistry: Thread-safe task tracking
   - ProgressTracker: Progress management
   - TaskManager: Central task management system
   - Status: Ready for integration

4. **`config/app_config.py`** (140+ lines)
   - Config base class with shared settings
   - DevelopmentConfig for dev environment
   - ProductionConfig for production
   - TestingConfig for testing
   - Facility type configuration
   - Status: Ready for integration

5. **`routes/auth.py`** (120+ lines)
   - Login route (GET/POST)
   - Logout route
   - Session management
   - Status: Ready for integration

6. **`app_refactored.py`** (150 lines)
   - Minimal application factory
   - Blueprint registration
   - Error handlers
   - Status: Ready for testing

## Next Steps: Phase 2 - Extract Remaining Routes

### Create Upload Routes (`routes/upload.py`)

Extract from `app.py` lines 2202-2423:

```python
# routes/upload.py
from flask import Blueprint, request, session, render_template, jsonify, redirect, url_for, flash

upload_bp = Blueprint('upload', __name__, url_prefix='/upload')

@upload_bp.route('/big-size', methods=['GET', 'POST'])
def upload_big_size_file():
    # Implementation from app.py lines 2203-2423
    pass

@upload_bp.route('-check-filename', methods=['POST'])
def check_filename():
    # Implementation from app.py lines 824-843
    pass
```

**Key functions to extract:**
- `upload_big_size_file()` - Main upload handler
- `check_filename()` - Filename availability check
- `generate_unique_task_id()` - Task ID generation
- `is_task_active()` - Task status checking

### Create Download Routes (`routes/download.py`)

Extract from `app.py` lines 2737-2807:

```python
# routes/download.py
from flask import Blueprint, request, session, jsonify, send_file
from utils.file_operations import FileManager

download_bp = Blueprint('download', __name__, url_prefix='/download')

@download_bp.route('/big-size', methods=['GET'])
def download_big_size():
    # Implementation from app.py lines 2738-2783
    pass

@download_bp.route('/upload', methods=['GET'])
def download_upload_zip():
    # Implementation from app.py lines 918-987
    pass
```

**Key functions to extract:**
- `download_big_size()` - Export to Excel
- `download_upload_zip()` - Download as ZIP
- `export_to_excel()` - Excel generation

### Create User Management Routes (`routes/user_management.py`)

Extract from `app.py` lines 1014-1403:

```python
# routes/user_management.py
from flask import Blueprint, request, session, jsonify, render_template
from utils.validators import PasswordValidator, EmailValidator

user_bp = Blueprint('user', __name__, url_prefix='/user')

@user_bp.route('/management', methods=['GET'])
def user_management():
    # Implementation from app.py lines 1015-1027
    pass

@user_bp.route('/api/users', methods=['GET'])
def get_users():
    # Implementation from app.py lines 1029-1063
    pass

# ... more user management routes
```

**Key functions to extract:**
- `user_management()` - User management page
- `get_users()` - List all users
- `create_user()` - Create new user
- `update_user()` - Update user
- `delete_user()` - Delete user
- `change_password()` - Change password
- `reset_password_user()` - Reset password

### Create API/Report Routes (`routes/api.py`)

Extract from `app.py` lines 2425+:

```python
# routes/api.py
from flask import Blueprint, request, jsonify
from config.database import get_db_connection

api_bp = Blueprint('api', __name__, url_prefix='/api')

@api_bp.route('/upload-data', methods=['GET'])
def upload_data():
    # Implementation from app.py lines 2425-2735
    pass

@api_bp.route('/progress-status/<task_id>', methods=['GET'])
def get_progress_status(task_id):
    # Implementation from app.py lines 1896-2001
    pass

# ... more API routes
```

**Key functions to extract:**
- `api_upload_data()` - Upload list with progress
- `get_progress_status()` - Task progress tracking
- `api_fasilitas_debitur_page()` - Facility debtor data
- `api_data_kualitas_terburuk_page()` - Worst quality data
- `api_data_debitur_aktif_page()` - Active debtor data
- Various download endpoints

## Phase 3: Create Service Layer

### Create Upload Service (`services/upload_service.py`)

Move business logic for file processing:

```python
# services/upload_service.py
class UploadService:
    def process_file(self, file_obj, user_info, task_manager):
        """Process uploaded file"""
        pass

    def validate_files(self, files):
        """Validate files before processing"""
        pass

    def insert_to_database(self, data, metadata):
        """Insert processed data into database"""
        pass
```

### Create Export Service (`services/export_service.py`)

Move business logic for Excel export:

```python
# services/export_service.py
class ExportService:
    def export_to_excel(self, period_data, username, filename, upload_date):
        """Generate Excel file from database"""
        pass

    def export_to_csv(self, data):
        """Generate CSV file"""
        pass
```

### Create Report Service (`services/report_service.py`)

Move business logic for reports:

```python
# services/report_service.py
class ReportService:
    def get_fasilitas_debitur(self, periode, page, page_size):
        """Get facility debtor report"""
        pass

    def get_kualitas_terburuk(self, periode, page, page_size):
        """Get worst quality report"""
        pass

    def get_debitur_aktif(self, periode, page, page_size):
        """Get active debtor report"""
        pass
```

## Phase 4: Integration Steps

### Step 1: Update Imports in `app_refactored.py`

Once routes are created, update the app factory:

```python
from routes.auth import auth_bp
from routes.upload import upload_bp
from routes.download import download_bp
from routes.user_management import user_bp
from routes.api import api_bp

app.register_blueprint(auth_bp)
app.register_blueprint(upload_bp)
app.register_blueprint(download_bp)
app.register_blueprint(user_bp)
app.register_blueprint(api_bp)
```

### Step 2: Update Worker Thread Initialization

Move worker initialization to service layer:

```python
# In app_refactored.py
@app.before_first_request
def initialize_workers():
    from services.workers import start_worker_threads
    start_worker_threads(app, app.task_manager, num_workers=4)
```

### Step 3: Create Database Session Management

```python
# utils/database.py
class DatabaseConnection:
    def __init__(self, app_config):
        self.config = app_config

    def get_connection(self):
        """Get database connection"""
        from config.database import get_db_connection
        return get_db_connection()

    def close_connection(self, conn):
        """Close database connection"""
        if conn:
            conn.close()
```

## File Structure After Complete Refactoring

```
ideb-slik-reader-v2/
├── app_refactored.py              # Main entry point (150 lines)
├── config/
│   ├── __init__.py
│   ├── database.py                # Database configuration
│   └── app_config.py              # Application configuration (NEW)
├── routes/                        # Flask blueprints (NEW)
│   ├── __init__.py
│   ├── auth.py                    # Authentication (NEW)
│   ├── upload.py                  # File upload (TODO)
│   ├── download.py                # File download (TODO)
│   ├── user_management.py         # User management (TODO)
│   └── api.py                     # API endpoints (TODO)
├── services/                      # Business logic (NEW)
│   ├── __init__.py
│   ├── task_manager.py            # Task management (NEW)
│   ├── upload_service.py          # Upload processing (TODO)
│   ├── export_service.py          # Excel export (TODO)
│   ├── report_service.py          # Report generation (TODO)
│   └── workers.py                 # Background workers (TODO)
├── utils/                         # Utilities (NEW)
│   ├── __init__.py
│   ├── validators.py              # Input validation (NEW)
│   ├── file_operations.py         # File handling (NEW)
│   ├── database.py                # Database utilities (TODO)
│   └── exceptions.py              # Custom exceptions (TODO)
├── helpers.py                     # Existing helpers (keep as is)
├── templates/                     # HTML templates (unchanged)
├── static/                        # Static files (unchanged)
└── tests/                         # Unit tests (TODO)
```

## Current Code Size vs After Refactoring

| Component | Lines | Status |
|-----------|-------|--------|
| Original app.py | 3693 | Monolithic |
| New app_refactored.py | 150 | ✅ Done |
| validators.py | 160 | ✅ Done |
| file_operations.py | 190 | ✅ Done |
| task_manager.py | 380 | ✅ Done |
| app_config.py | 140 | ✅ Done |
| auth.py | 120 | ✅ Done |
| upload.py (estimated) | 250 | TODO |
| download.py (estimated) | 200 | TODO |
| user_management.py (estimated) | 300 | TODO |
| api.py (estimated) | 600 | TODO |
| Total structured code | ~2900 | Target |

## Benefits Achieved

### ✅ Already Realized
1. **Modular validators** - Reusable in any route
2. **File operations** - Centralized, testable file handling
3. **Task management** - Thread-safe task tracking
4. **Configuration management** - Environment-specific settings
5. **Minimal app.py** - Clean entry point

### 🎯 Will Be Achieved
1. **Separation of concerns** - Each route/service has single responsibility
2. **Testability** - Services can be unit tested independently
3. **Maintainability** - Easy to locate and modify features
4. **Scalability** - Easy to add new routes/services
5. **Reusability** - Services usable across multiple routes

## Quick Start - Using New Structure

### Option 1: Gradual Migration
1. Keep using old `app.py`
2. Create new routes incrementally
3. Test new routes alongside old ones
4. When all routes done, switch to `app_refactored.py`

### Option 2: Complete Refactoring
1. Continue refactoring all routes
2. Create all services
3. Complete all unit tests
4. Switch completely to new structure

## Testing New Modules

### Test Validators
```python
from utils.validators import PasswordValidator, EmailValidator

# Test password
is_valid, msg = PasswordValidator.validate("Abc@1234567")
print(f"Valid: {is_valid}, Message: {msg}")

# Test email
is_valid = EmailValidator.validate("user@example.com")
print(f"Valid: {is_valid}")
```

### Test File Operations
```python
from utils.file_operations import FileManager

# Create manager
manager = FileManager()

# Create upload folder
upload_path = manager.create_upload_folder("test_upload")
print(f"Upload folder: {upload_path}")

# Save file
saved_path = manager.save_file_to_local(b"test content", "test.txt", upload_path)
print(f"Saved: {saved_path}")
```

### Test Task Manager
```python
from services.task_manager import TaskManager

# Create manager
tm = TaskManager()

# Create task
task_id = "user_123456_test_file.txt"
tm.create_task(task_id, "user", "test_file.txt")

# Update progress
tm.progress.update_progress(task_id, 50, 'processing', 'Processing...')

# Get progress
progress = tm.progress.get_progress(task_id)
print(f"Progress: {progress}")
```

## Next Action Items

1. **Week 1**: Create remaining routes (upload.py, download.py, user_management.py)
2. **Week 2**: Create service layer (upload_service.py, export_service.py, report_service.py)
3. **Week 3**: Integration and testing
4. **Week 4**: Complete migration, remove old app.py

## Support

For questions or issues during refactoring:
1. Check existing module docstrings
2. Review type hints for parameter expectations
3. Test modules individually before integration
4. Keep original app.py as reference while extracting code

---

**Last Updated**: January 8, 2025
**Status**: Phase 1 Complete - Phase 2 Ready to Begin
**Next Step**: Create routes/upload.py
