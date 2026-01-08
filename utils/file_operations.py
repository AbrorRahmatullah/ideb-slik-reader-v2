"""
File Operations Module

Provides file validation, handling, and storage utilities.
Consolidates file-related functions from app.py.
"""

import os
import shutil
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Optional, Tuple
import logging

from werkzeug.utils import secure_filename

logger = logging.getLogger(__name__)


# File validation constants
ALLOWED_EXTENSIONS = {'.txt'}
ALLOWED_MIME_TYPES = {'text/plain', 'application/octet-stream'}
UPLOAD_BASE_DIR = "uploads"


def is_allowed_file(filename: str, mimetype: str) -> bool:
    """
    Check if file is allowed for upload.

    Args:
        filename (str): Original filename
        mimetype (str): MIME type of file

    Returns:
        bool: True if file is allowed, False otherwise
    """
    if not filename:
        return False

    # Check extension
    _, ext = os.path.splitext(filename.lower())
    if ext not in ALLOWED_EXTENSIONS:
        logger.warning(f"File rejected: invalid extension {ext}")
        return False

    # Check MIME type
    if mimetype not in ALLOWED_MIME_TYPES:
        logger.warning(f"File rejected: invalid MIME type {mimetype}")
        return False

    return True


def is_txt_file(filename: str) -> bool:
    """
    Check if file is a .txt file.

    Args:
        filename (str): Filename to check

    Returns:
        bool: True if .txt file, False otherwise
    """
    return filename.lower().endswith('.txt')


def sanitize_folder_name(nama_file: str, max_length: int = 200) -> str:
    """
    Sanitize folder name for safe file system storage.

    Removes/replaces problematic characters, limits length.

    Args:
        nama_file (str): Original folder name
        max_length (int): Maximum folder name length

    Returns:
        str: Sanitized folder name
    """
    if not nama_file:
        return "upload"

    # Remove invalid characters
    invalid_chars = r'<>:"/\|?*'
    sanitized = nama_file
    for char in invalid_chars:
        sanitized = sanitized.replace(char, '_')

    # Limit length
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length]

    # Remove trailing dots/spaces (Windows doesn't allow)
    sanitized = sanitized.rstrip('. ')

    return sanitized or "upload"


def ensure_upload_dir(upload_path: str) -> bool:
    """
    Ensure upload directory exists, create if needed.

    Args:
        upload_path (str): Path to upload directory

    Returns:
        bool: True if directory exists or was created, False on error
    """
    try:
        Path(upload_path).mkdir(parents=True, exist_ok=True)
        return True
    except Exception as e:
        logger.error(f"Error creating upload directory {upload_path}: {e}")
        return False


def create_upload_folder(username: str, upload_session: str) -> str:
    """
    Create user-specific upload folder for session.

    Args:
        username (str): Username
        upload_session (str): Unique session ID

    Returns:
        str: Path to created upload folder
    """
    try:
        folder_path = os.path.join(UPLOAD_BASE_DIR, username, upload_session)
        ensure_upload_dir(folder_path)
        logger.debug(f"Created upload folder: {folder_path}")
        return folder_path
    except Exception as e:
        logger.error(f"Error creating upload folder: {e}")
        return ""


def save_file_to_local(upload_session: str, file_obj, filename: str) -> str:
    """
    Save uploaded file to local storage.

    Args:
        upload_session (str): Unique session ID
        file_obj: Flask FileStorage object
        filename (str): Filename to save as

    Returns:
        str: Full path to saved file, empty string on error
    """
    try:
        if not file_obj or not filename:
            logger.warning("Invalid file or filename")
            return ""

        session_folder = os.path.join(UPLOAD_BASE_DIR, upload_session)
        ensure_upload_dir(session_folder)

        safe_filename = secure_filename(filename)
        if not safe_filename:
            logger.warning(f"Could not secure filename: {filename}")
            return ""

        file_path = os.path.join(session_folder, safe_filename)
        file_obj.save(file_path)
        logger.debug(f"Saved file: {file_path}")
        return file_path

    except Exception as e:
        logger.error(f"Error saving file to local: {e}")
        return ""


def create_zip_from_folder(folder_path: str, zip_name: str = "upload") -> BytesIO:
    """
    Create ZIP file from folder contents.

    Args:
        folder_path (str): Path to folder to zip
        zip_name (str): Name for the ZIP file (without .zip)

    Returns:
        BytesIO: ZIP file as bytes buffer, or None on error
    """
    try:
        if not os.path.exists(folder_path):
            logger.warning(f"Folder does not exist: {folder_path}")
            return None

        memory_file = BytesIO()
        with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(folder_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, folder_path)
                    zf.write(file_path, arcname)

        memory_file.seek(0)
        logger.info(f"Created ZIP: {zip_name}.zip from {folder_path}")
        return memory_file

    except Exception as e:
        logger.error(f"Error creating ZIP from folder: {e}")
        return None


def delete_folder(folder_path: str) -> bool:
    """
    Delete a folder and all its contents.

    Args:
        folder_path (str): Path to folder to delete

    Returns:
        bool: True if successful, False otherwise
    """
    try:
        if os.path.exists(folder_path):
            shutil.rmtree(folder_path)
            logger.debug(f"Deleted folder: {folder_path}")
            return True
        return False
    except Exception as e:
        logger.error(f"Error deleting folder {folder_path}: {e}")
        return False


def get_file_size(file_path: str) -> int:
    """
    Get file size in bytes.

    Args:
        file_path (str): Path to file

    Returns:
        int: File size in bytes, 0 if error
    """
    try:
        if os.path.exists(file_path):
            return os.path.getsize(file_path)
        return 0
    except Exception as e:
        logger.error(f"Error getting file size: {e}")
        return 0


def get_folder_size(folder_path: str) -> int:
    """
    Get total size of all files in folder.

    Args:
        folder_path (str): Path to folder

    Returns:
        int: Total size in bytes, 0 if error
    """
    try:
        total_size = 0
        for dirpath, dirnames, filenames in os.walk(folder_path):
            for filename in filenames:
                filepath = os.path.join(dirpath, filename)
                total_size += os.path.getsize(filepath)
        return total_size
    except Exception as e:
        logger.error(f"Error getting folder size: {e}")
        return 0
