# Refactoring Quick Reference Card

## How to Use New Modules

### Validators

```python
from utils.validators import PasswordValidator, EmailValidator, FileValidator, InputValidator

# Password validation
is_valid, message = PasswordValidator.validate("MyPass@123")
if not is_valid:
    return jsonify({'error': message}), 400

# Email validation
if not EmailValidator.validate("user@example.com"):
    return jsonify({'error': 'Invalid email'}), 400

# File validation
if not FileValidator.is_allowed_file("file.txt", "text/plain"):
    return jsonify({'error': 'Invalid file'}), 400

is_valid, msg = FileValidator.validate_size(file_size, max_size=None)
if not is_valid:
    return jsonify({'error': msg}), 400

# Input validation
is_valid, msg = InputValidator.validate_required_fields(
    data={'username': 'john', 'email': ''},
    required_fields=['username', 'email']
)
```

### File Operations

```python
from utils.file_operations import FileManager

manager = FileManager(upload_base_dir="uploads")

# Create upload folder
upload_path = manager.create_upload_folder("user_upload")

# Save file
file_path = manager.save_file_to_local(content, "file.txt", upload_path)

# Create ZIP
zip_buffer, zip_name = manager.create_zip_from_folder(upload_path)

# Get folder size
size = manager.get_folder_size(upload_path)

# Count files
count = manager.count_files_in_folder(upload_path)

# Delete folder
manager.delete_folder(upload_path)
```

### Task Manager

```python
from services.task_manager import TaskManager

# Initialize (usually done in app factory)
task_manager = TaskManager(queue_size=1000)

# Create task
task_id = "user_123456_789"
task_manager.create_task(task_id, "john", "upload_file.txt")

# Queue for processing
task_manager.queue_task(task_id, files, user_info)

# Update progress
task_manager.progress.update_progress(
    task_id,
    progress=50,
    status='processing',
    message='Processing file...',
    metadata={'periodeData': 'Januari 2025'}
)

# Get progress
progress = task_manager.progress.get_progress(task_id)

# Mark task complete/error
task_manager.registry.mark_completed(task_id)
task_manager.registry.mark_error(task_id)

# Get result
result = task_manager.get_result(task_id)

# Cleanup
stats = task_manager.cleanup()
```

### Configuration

```python
from config.app_config import get_config, FACILITY_TYPES

# Get configuration
config = get_config('production')  # or 'development', 'testing'

# Use config
app.config.from_object(config)
max_size = config.MAX_FILE_BIG_SIZE
workers = config.NUM_WORKER_THREADS

# Facility types
for ftype, info in FACILITY_TYPES.items():
    print(f"Type: {info['name']}")
    print(f"Active table: {info['active_table']}")
```

## Blueprint Pattern

### Creating a New Blueprint

```python
# routes/new_feature.py
from flask import Blueprint, request, jsonify

new_bp = Blueprint('new_feature', __name__, url_prefix='/new-feature')

@new_bp.route('/action', methods=['POST'])
def perform_action():
    """Perform action"""
    data = request.get_json()
    # Implementation
    return jsonify({'success': True})

# In app_refactored.py
from routes.new_feature import new_bp
app.register_blueprint(new_bp)
```

### Accessing Global Objects from Blueprint

```python
from flask import current_app

@auth_bp.route('/check-status')
def check_status():
    # Access app configuration
    config = current_app.config

    # Access task manager
    task_manager = current_app.task_manager

    # Access logger
    logger = current_app.logger

    return jsonify({'status': 'ok'})
```

## Database Usage Pattern

```python
from config.database import get_db_connection

conn = None
cursor = None

try:
    conn = get_db_connection()
    cursor = conn.cursor()

    # Execute query
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()

    if not user:
        return jsonify({'error': 'User not found'}), 404

    # Update data with transaction
    conn.autocommit = False
    cursor.execute("UPDATE users SET email = ? WHERE id = ?", (email, user_id))
    conn.commit()

except Exception as e:
    if conn:
        conn.rollback()
    logger.error(f"Database error: {e}")
    return jsonify({'error': 'Database error'}), 500

finally:
    if cursor:
        cursor.close()
    if conn:
        conn.close()
```

## Error Handling Pattern

```python
from flask import jsonify
import logging

logger = logging.getLogger(__name__)

@upload_bp.route('/upload', methods=['POST'])
def upload_file():
    try:
        # Validate input
        from utils.validators import FileValidator
        files = request.files.getlist('file')

        if not files:
            return jsonify({'error': 'No files selected'}), 400

        # Process files
        for file in files:
            if not FileValidator.is_allowed_file(file.filename):
                return jsonify({'error': f'Invalid file: {file.filename}'}), 400

        # Business logic
        result = process_files(files)

        return jsonify({'success': True, 'result': result}), 200

    except ValueError as e:
        logger.warning(f"Validation error: {e}")
        return jsonify({'error': str(e)}), 400

    except Exception as e:
        logger.error(f"Upload error: {e}")
        return jsonify({'error': 'Internal server error'}), 500
```

## Testing Pattern

```python
import pytest
from app_refactored import create_app
from utils.validators import PasswordValidator

@pytest.fixture
def app():
    app = create_app('testing')
    return app

@pytest.fixture
def client(app):
    return app.test_client()

def test_password_validator():
    # Valid password
    is_valid, msg = PasswordValidator.validate("Valid@Pass123")
    assert is_valid == True

    # Invalid password
    is_valid, msg = PasswordValidator.validate("weak")
    assert is_valid == False
    assert "at least" in msg

def test_login(client):
    response = client.post('/', data={
        'username': 'testuser',
        'password': 'TestPass@123'
    })
    assert response.status_code in [200, 302]  # Success or redirect
```

## Migration Checklist

- [ ] Create `routes/upload.py` with upload handlers
- [ ] Create `routes/download.py` with download handlers
- [ ] Create `routes/user_management.py` with user routes
- [ ] Create `routes/api.py` with API endpoints
- [ ] Create `services/upload_service.py` with upload logic
- [ ] Create `services/export_service.py` with export logic
- [ ] Create `services/report_service.py` with report logic
- [ ] Create `services/workers.py` with worker threads
- [ ] Update `app_refactored.py` with all blueprints
- [ ] Create `utils/database.py` with DB utilities
- [ ] Create `utils/exceptions.py` with custom exceptions
- [ ] Create `tests/` directory with unit tests
- [ ] Test all new routes and services
- [ ] Performance test refactored app
- [ ] Switch production to `app_refactored.py`
- [ ] Archive old `app.py`

## Key Files by Feature

| Feature | Location | Key Class/Function |
|---------|----------|-------------------|
| Login/Logout | `routes/auth.py` | `auth_bp`, `login()`, `logout()` |
| File Upload | `routes/upload.py` (TODO) | `upload_big_size_file()` |
| File Download | `routes/download.py` (TODO) | `download_big_size()` |
| Users | `routes/user_management.py` (TODO) | `create_user()`, `update_user()` |
| API | `routes/api.py` (TODO) | `api_upload_data()`, `get_progress_status()` |
| Upload Processing | `services/upload_service.py` (TODO) | `UploadService` |
| Excel Export | `services/export_service.py` (TODO) | `ExportService` |
| Reports | `services/report_service.py` (TODO) | `ReportService` |
| Validators | `utils/validators.py` | `PasswordValidator`, `EmailValidator`, `FileValidator` |
| Files | `utils/file_operations.py` | `FileManager` |
| Tasks | `services/task_manager.py` | `TaskManager`, `TaskRegistry`, `ProgressTracker` |
| Config | `config/app_config.py` | `Config`, `DevelopmentConfig`, `ProductionConfig` |

---

**Last Updated**: January 8, 2025
