"""
Database Utilities Module

Provides database connection management, query helpers, and common database operations.
Consolidates 15+ database connection patterns into reusable functions.
"""

from contextlib import contextmanager
from typing import Optional, Dict, Any
import logging

from config.database import get_db_connection
from config.database_pool import get_db_connection_context

logger = logging.getLogger(__name__)


@contextmanager
def get_db_cursor(use_pool: bool = True):
    """
    Context manager for database cursor with automatic cleanup.

    Handles connection retrieval, cursor creation, and guaranteed cleanup.
    Replaces 15+ manual try-finally blocks in the codebase.

    Args:
        use_pool (bool): Use connection pool if True, else direct connection

    Yields:
        pyodbc.Cursor: Database cursor ready for queries

    Example:
        with get_db_cursor() as cursor:
            cursor.execute("SELECT * FROM table")
            result = cursor.fetchone()
    """
    conn = None
    cursor = None
    try:
        if use_pool:
            # get_db_connection_context() is itself a context manager, so use it properly
            with get_db_connection_context() as pool_conn:
                conn = pool_conn
                cursor = conn.cursor()
                yield cursor
        else:
            conn = get_db_connection()
            cursor = conn.cursor()
            yield cursor
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception as e:
                logger.warning(f"Error closing cursor: {e}")
        if conn and not use_pool:
            try:
                conn.close()
            except Exception as e:
                logger.warning(f"Error closing connection: {e}")


def check_filename_exists(nama_file_upload: str) -> bool:
    """
    Check if a filename already exists in the database.

    Args:
        nama_file_upload (str): Filename to check

    Returns:
        bool: True if filename exists, False otherwise
    """
    try:
        with get_db_cursor() as cursor:
            query = """
                SELECT COUNT(*) as count
                FROM slik_upload_logging
                WHERE namaFileUpload = ?
            """
            cursor.execute(query, (nama_file_upload,))
            count = cursor.fetchone()[0]
            return count > 0
    except Exception as e:
        logger.error(f"Error checking filename exists: {e}")
        return False


def get_existing_filenames() -> Dict[str, tuple]:
    """
    Get all existing filenames with their metadata from database.

    Returns:
        Dict[str, tuple]: Dictionary mapping filename to metadata tuple
                          (periodeData, uploadDate, username)
    """
    try:
        filenames = {}
        with get_db_cursor() as cursor:
            query = """
                SELECT namaFileUpload, periodeData, uploadDate, username
                FROM slik_upload_logging
                ORDER BY uploadDate DESC
            """
            cursor.execute(query)
            for row in cursor.fetchall():
                nama_file = row[0]
                filenames[nama_file] = (row[1], row[2], row[3])
        return filenames
    except Exception as e:
        logger.error(f"Error getting existing filenames: {e}")
        return {}


def escape_sql(val: Any) -> str:
    """
    Escape SQL values to prevent injection.

    Args:
        val: Value to escape (string, number, etc.)

    Returns:
        str: Escaped SQL value
    """
    if val is None:
        return "NULL"
    elif isinstance(val, str):
        # Escape single quotes
        escaped = val.replace("'", "''")
        return f"'{escaped}'"
    elif isinstance(val, bool):
        return "1" if val else "0"
    else:
        return str(val)


def save_file_metadata_to_db(
    periode_data: str,
    nama_file_upload: str,
    username: str,
    upload_date: str,
    download_type: str = "File Upload TXT"
) -> bool:
    """
    Save file metadata to database logging table.

    Args:
        periode_data (str): Period/date of data
        nama_file_upload (str): Original filename
        username (str): User who uploaded
        upload_date (str): Upload timestamp
        download_type (str): Type of upload/download

    Returns:
        bool: True if successful, False otherwise
    """
    try:
        with get_db_cursor() as cursor:
            query = """
                INSERT INTO slik_upload_logging
                (periodeData, namaFileUpload, downloadType, username, downloadDate)
                VALUES (?, ?, ?, ?, ?)
            """
            cursor.execute(query, (periode_data, nama_file_upload, download_type, username, upload_date))
            cursor.connection.commit()
            logger.info(f"Saved metadata for {nama_file_upload} by {username}")
            return True
    except Exception as e:
        logger.error(f"Error saving file metadata: {e}")
        return False


def get_table_record_count(table_name: str) -> int:
    """
    Get record count for a specific table.

    Args:
        table_name (str): Name of the table

    Returns:
        int: Number of records in table
    """
    try:
        with get_db_cursor() as cursor:
            query = f"SELECT COUNT(*) FROM [{table_name}]"
            cursor.execute(query)
            count = cursor.fetchone()[0]
            return count
    except Exception as e:
        logger.error(f"Error getting record count for {table_name}: {e}")
        return 0


def execute_query(query: str, params: tuple = None) -> list:
    """
    Execute a query and return all results.

    Args:
        query (str): SQL query to execute
        params (tuple): Query parameters

    Returns:
        list: List of result rows
    """
    try:
        with get_db_cursor() as cursor:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            return cursor.fetchall()
    except Exception as e:
        logger.error(f"Error executing query: {e}")
        return []


def execute_update(query: str, params: tuple = None) -> bool:
    """
    Execute an update/insert/delete query.

    Args:
        query (str): SQL query to execute
        params (tuple): Query parameters

    Returns:
        bool: True if successful, False otherwise
    """
    try:
        with get_db_cursor() as cursor:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            cursor.connection.commit()
            return True
    except Exception as e:
        logger.error(f"Error executing update: {e}")
        return False
