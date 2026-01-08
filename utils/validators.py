"""
Validators module for SLIK Reader application.

Contains all validation logic for:
- Password validation
- Email validation
- File validation
- Input validation
"""

import re
import os
from typing import Tuple


class PasswordValidator:
    """Validates password strength"""

    MIN_LENGTH = 9
    REQUIRES_UPPERCASE = True
    REQUIRES_NUMBER = True
    REQUIRES_SPECIAL = True
    SPECIAL_CHARS = '@$!%*?&'

    @classmethod
    def validate(cls, password: str) -> Tuple[bool, str]:
        """
        Validate password strength.

        Args:
            password: Password string to validate

        Returns:
            Tuple of (is_valid, message)
        """
        if len(password) < cls.MIN_LENGTH:
            return False, f"Password must be at least {cls.MIN_LENGTH} characters long"

        if cls.REQUIRES_UPPERCASE and not re.search(r'[A-Z]', password):
            return False, "Password must contain at least one uppercase letter"

        if cls.REQUIRES_NUMBER and not re.search(r'\d', password):
            return False, "Password must contain at least one number"

        if cls.REQUIRES_SPECIAL and not re.search(rf'[{re.escape(cls.SPECIAL_CHARS)}]', password):
            return False, f"Password must contain at least one special character ({cls.SPECIAL_CHARS})"

        return True, "Password is valid"


class EmailValidator:
    """Validates email addresses"""

    PATTERN = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'

    @classmethod
    def validate(cls, email: str) -> bool:
        """
        Validate email format.

        Args:
            email: Email address to validate

        Returns:
            True if valid, False otherwise
        """
        return re.match(cls.PATTERN, email) is not None


class FileValidator:
    """Validates file uploads"""

    ALLOWED_EXTENSIONS = {'.txt'}
    ALLOWED_MIMETYPES = ['text/plain', 'application/octet-stream']
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    MAX_FILE_BIG_SIZE = 200 * 1024 * 1024  # 200MB

    @classmethod
    def is_allowed_file(cls, filename: str, mimetype: str = None) -> bool:
        """
        Check if file is allowed (.txt and correct MIME type).

        Args:
            filename: Name of the file
            mimetype: MIME type of the file

        Returns:
            True if file is allowed, False otherwise
        """
        # Check extension
        if not any(filename.lower().endswith(ext) for ext in cls.ALLOWED_EXTENSIONS):
            return False

        # Check MIME type if provided
        if mimetype and mimetype not in cls.ALLOWED_MIMETYPES:
            return False

        return True

    @classmethod
    def is_txt_file(cls, filename: str) -> bool:
        """Check if file has .txt extension"""
        ext = os.path.splitext(filename)[1].lower()
        return ext in cls.ALLOWED_EXTENSIONS

    @classmethod
    def validate_size(cls, file_size: int, max_size: int = None) -> Tuple[bool, str]:
        """
        Validate file size.

        Args:
            file_size: Size of file in bytes
            max_size: Maximum allowed size (defaults to MAX_FILE_BIG_SIZE)

        Returns:
            Tuple of (is_valid, message)
        """
        if max_size is None:
            max_size = cls.MAX_FILE_BIG_SIZE

        if file_size > max_size:
            max_mb = max_size / (1024 * 1024)
            actual_mb = file_size / (1024 * 1024)
            return False, f"File too large: {actual_mb:.1f}MB > {max_mb:.1f}MB"

        return True, "File size is valid"


class InputValidator:
    """Validates user input"""

    @staticmethod
    def validate_required_fields(data: dict, required_fields: list) -> Tuple[bool, str]:
        """
        Validate that all required fields are present and non-empty.

        Args:
            data: Dictionary containing data to validate
            required_fields: List of required field names

        Returns:
            Tuple of (is_valid, message)
        """
        for field in required_fields:
            if field not in data or data[field] == '' or data[field] is None:
                return False, f"{field} is required"
        return True, "All required fields present"

    @staticmethod
    def sanitize_string(value: str, max_length: int = None) -> str:
        """
        Sanitize string input.

        Args:
            value: String to sanitize
            max_length: Maximum allowed length

        Returns:
            Sanitized string
        """
        if not isinstance(value, str):
            return str(value)

        # Strip whitespace
        value = value.strip()

        # Truncate if needed
        if max_length and len(value) > max_length:
            value = value[:max_length]

        return value
