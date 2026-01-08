"""
Validators Module

Provides input validation functions for passwords, emails, and dates.
"""

import re
from datetime import datetime
from typing import Tuple
import logging

from dateutil import parser

logger = logging.getLogger(__name__)


def validate_password(password: str) -> Tuple[bool, str]:
    """
    Validate password strength.

    Requirements:
    - Minimum 9 characters
    - At least one uppercase letter
    - At least one digit
    - At least one special character (@$!%*?&)

    Args:
        password (str): Password to validate

    Returns:
        Tuple[bool, str]: (is_valid, error_message)
    """
    if not password:
        return False, "Password cannot be empty"

    if len(password) < 9:
        return False, "Password must be at least 9 characters long"

    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"

    if not re.search(r'\d', password):
        return False, "Password must contain at least one digit"

    if not re.search(r'[@$!%*?&]', password):
        return False, "Password must contain at least one special character (@$!%*?&)"

    return True, "Password is valid"


def validate_email(email: str) -> bool:
    """
    Validate email format.

    Args:
        email (str): Email address to validate

    Returns:
        bool: True if valid email format, False otherwise
    """
    if not email:
        return False

    pattern = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
    return re.match(pattern, email) is not None


def try_parse_upload_date(date_str: str) -> datetime:
    """
    Try to parse upload date string in various formats.

    Supports:
    - "01 January 2025, 10:30"
    - "2025-01-01 10:30:00"
    - "2025/01/01"
    - ISO format
    - Other common formats via dateutil.parser

    Args:
        date_str (str): Date string to parse

    Returns:
        datetime: Parsed datetime object, or current time if parse fails
    """
    if not date_str:
        logger.warning("Empty date string provided")
        return datetime.now()

    try:
        # Try parsing with dateutil (handles most formats)
        dt_obj = parser.parse(date_str)
        logger.debug(f"Parsed date: {date_str} -> {dt_obj}")
        return dt_obj
    except Exception as e:
        logger.warning(f"Could not parse date '{date_str}': {e}")
        return datetime.now()


def validate_dataframe_columns(df, required_cols: list) -> bool:
    """
    Validate that DataFrame has all required columns.

    Args:
        df: pandas DataFrame to validate
        required_cols (list): List of required column names

    Returns:
        bool: True if all columns present, False otherwise
    """
    if df is None or df.empty:
        logger.warning("DataFrame is None or empty")
        return False

    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        logger.warning(f"Missing columns: {missing_cols}")
        return False

    return True


def validate_period_format(periode: str) -> bool:
    """
    Validate period format (YYYYMM).

    Args:
        periode (str): Period string to validate

    Returns:
        bool: True if valid YYYYMM format, False otherwise
    """
    if not periode or len(periode) != 6 or not periode.isdigit():
        logger.warning(f"Invalid period format: {periode}")
        return False

    year = int(periode[:4])
    month = int(periode[4:6])

    if not (1900 <= year <= 2100):
        logger.warning(f"Invalid year in period: {year}")
        return False

    if not (1 <= month <= 12):
        logger.warning(f"Invalid month in period: {month}")
        return False

    return True


def sanitize_string(value: str, max_length: int = 255) -> str:
    """
    Sanitize string input.

    - Strips whitespace
    - Removes null bytes
    - Limits length
    - Handles None values

    Args:
        value (str): String to sanitize
        max_length (int): Maximum string length

    Returns:
        str: Sanitized string
    """
    if value is None:
        return ""

    if not isinstance(value, str):
        value = str(value)

    # Strip whitespace
    value = value.strip()

    # Remove null bytes
    value = value.replace('\x00', '')

    # Limit length
    value = value[:max_length]

    return value


def validate_numeric_range(value: float, min_val: float = None, max_val: float = None) -> bool:
    """
    Validate numeric value is within range.

    Args:
        value (float): Value to validate
        min_val (float): Minimum allowed value
        max_val (float): Maximum allowed value

    Returns:
        bool: True if value in valid range, False otherwise
    """
    try:
        num = float(value)
        if min_val is not None and num < min_val:
            return False
        if max_val is not None and num > max_val:
            return False
        return True
    except (ValueError, TypeError):
        logger.warning(f"Could not convert to numeric: {value}")
        return False
