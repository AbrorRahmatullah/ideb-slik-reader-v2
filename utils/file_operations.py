"""
File operations module for SLIK Reader application.

Contains all file handling logic for:
- File uploads and storage
- ZIP file creation
- Directory management
- File cleanup
"""

import os
import shutil
import zipfile
from io import BytesIO
from datetime import datetime
from typing import Tuple, Optional


class FileManager:
    """Manages file operations"""

    def __init__(self, upload_base_dir: str = "uploads"):
        """
        Initialize FileManager.

        Args:
            upload_base_dir: Base directory for uploads
        """
        self.upload_base_dir = upload_base_dir
        self.ensure_upload_dir()

    def ensure_upload_dir(self) -> None:
        """Ensure upload directory exists"""
        if not os.path.exists(self.upload_base_dir):
            os.makedirs(self.upload_base_dir)

    @staticmethod
    def sanitize_folder_name(nama_file: str) -> str:
        """
        Convert file name to valid folder name.

        Args:
            nama_file: Original file name

        Returns:
            Sanitized folder name
        """
        return nama_file.lower().replace(" ", "_").replace("-", "_")

    def create_upload_folder(self, nama_file_upload: str) -> str:
        """
        Create folder for upload session.

        Args:
            nama_file_upload: Name of the uploaded file

        Returns:
            Path to created folder
        """
        self.ensure_upload_dir()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        folder_name = self.sanitize_folder_name(nama_file_upload)
        folder_name = f"{folder_name}_{timestamp}"
        upload_path = os.path.join(self.upload_base_dir, folder_name)

        os.makedirs(upload_path, exist_ok=True)
        return upload_path

    @staticmethod
    def save_file_to_local(content: bytes, filename: str, folder_path: str) -> str:
        """
        Save file content to local folder.

        Args:
            content: File content (bytes)
            filename: Name of the file
            folder_path: Path to save folder

        Returns:
            Full path to saved file

        Raises:
            Exception: If save fails
        """
        try:
            os.makedirs(folder_path, exist_ok=True)
            file_path = os.path.join(folder_path, filename)

            with open(file_path, 'wb') as f:
                f.write(content)

            return file_path

        except Exception as e:
            raise Exception(f"Error saving file {filename}: {str(e)}")

    @staticmethod
    def create_zip_from_folder(folder_path: str, zip_name: Optional[str] = None) -> Tuple[BytesIO, str]:
        """
        Create ZIP file from all files in folder.

        Args:
            folder_path: Path to folder containing files
            zip_name: Name for ZIP file (optional)

        Returns:
            Tuple of (BytesIO object, zip filename)

        Raises:
            FileNotFoundError: If folder doesn't exist
        """
        if not os.path.exists(folder_path):
            raise FileNotFoundError(f"Folder {folder_path} tidak ditemukan")

        if zip_name is None:
            zip_name = f"{os.path.basename(folder_path)}.zip"

        # Create ZIP file in memory
        memory_file = BytesIO()

        with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(folder_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    # Add file to ZIP with relative path
                    arcname = os.path.relpath(file_path, folder_path)
                    zipf.write(file_path, arcname)

        memory_file.seek(0)
        return memory_file, zip_name

    @staticmethod
    def delete_folder(folder_path: str) -> bool:
        """
        Delete folder and all contents.

        Args:
            folder_path: Path to folder to delete

        Returns:
            True if successful, False otherwise
        """
        try:
            if os.path.exists(folder_path):
                shutil.rmtree(folder_path)
            return True
        except Exception:
            return False

    @staticmethod
    def get_folder_size(folder_path: str) -> int:
        """
        Calculate total size of folder in bytes.

        Args:
            folder_path: Path to folder

        Returns:
            Total size in bytes
        """
        total_size = 0
        for dirpath, dirnames, filenames in os.walk(folder_path):
            for filename in filenames:
                filepath = os.path.join(dirpath, filename)
                if os.path.exists(filepath):
                    total_size += os.path.getsize(filepath)
        return total_size

    @staticmethod
    def count_files_in_folder(folder_path: str) -> int:
        """
        Count files in folder (non-recursive).

        Args:
            folder_path: Path to folder

        Returns:
            Number of files
        """
        try:
            return len([f for f in os.listdir(folder_path)
                       if os.path.isfile(os.path.join(folder_path, f))])
        except Exception:
            return 0
