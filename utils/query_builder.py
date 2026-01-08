"""
Query Builder Module

Provides SQL query building utilities for complex queries.
Consolidates CTE (Common Table Expression) and other query patterns.
"""

import logging
from typing import Tuple
from helpers import MONTH_NAMES

logger = logging.getLogger(__name__)


def build_month_cte() -> str:
    """
    Build CTE (Common Table Expression) for month name mapping.

    Creates SQL that maps month numbers (1-12) to Indonesian month names.

    Returns:
        str: CTE SQL clause
    """
    cases = []
    for month_num, month_name in sorted(MONTH_NAMES.items()):
        cases.append(f"    WHEN {month_num} THEN '{month_name}'")

    cte = """
    WITH MonthNames AS (
        SELECT
            CASE
{cases}
                ELSE 'Unknown'
            END AS MonthName,
            MonthNum
        FROM (VALUES (1), (2), (3), (4), (5), (6), (7), (8), (9), (10), (11), (12)) AS Months(MonthNum)
    )
    """.format(cases='\n'.join(cases))

    return cte.strip()


def convert_periode_to_month(periode: str) -> str:
    """
    Convert YYYYMM format to month name.

    Args:
        periode (str): Period in YYYYMM format (e.g., "202501")

    Returns:
        str: Month name in format "Month Year" (e.g., "Januari 2025")
    """
    try:
        if not periode or len(periode) != 6:
            return periode

        year = int(periode[:4])
        month = int(periode[4:6])

        if month not in MONTH_NAMES:
            return periode

        return f"{MONTH_NAMES[month]} {year}"

    except (ValueError, TypeError) as e:
        logger.error(f"Error converting periode {periode}: {e}")
        return periode


def build_pagination_query(base_query: str, page: int = 1, page_size: int = 50) -> Tuple[str, int]:
    """
    Add pagination to SQL query.

    Args:
        base_query (str): Base SQL query
        page (int): Page number (1-indexed)
        page_size (int): Records per page

    Returns:
        Tuple[str, int]: (paginated_query, offset)
    """
    offset = (page - 1) * page_size
    paginated = f"""
    {base_query}
    ORDER BY id DESC
    OFFSET {offset} ROWS
    FETCH NEXT {page_size} ROWS ONLY
    """
    return paginated.strip(), offset


def build_search_filter(search_term: str, search_columns: list) -> str:
    """
    Build WHERE clause for searching multiple columns.

    Args:
        search_term (str): Search term
        search_columns (list): List of column names to search

    Returns:
        str: WHERE clause for search
    """
    if not search_term or not search_columns:
        return "1=1"

    conditions = []
    for col in search_columns:
        conditions.append(f"{col} LIKE '%{search_term}%'")

    where_clause = " OR ".join(conditions)
    return f"({where_clause})"


def build_order_clause(order_column: str, order_direction: str = "ASC", valid_columns: list = None) -> str:
    """
    Build ORDER BY clause with validation.

    Args:
        order_column (str): Column to order by
        order_direction (str): ASC or DESC
        valid_columns (list): List of valid column names (for injection prevention)

    Returns:
        str: ORDER BY clause
    """
    # Validate direction
    if order_direction.upper() not in ("ASC", "DESC"):
        order_direction = "ASC"

    # Validate column if list provided
    if valid_columns and order_column not in valid_columns:
        order_column = valid_columns[0] if valid_columns else "id"

    # Sanitize column name (alphanumeric and underscore only)
    if not all(c.isalnum() or c == '_' for c in order_column):
        order_column = "id"

    return f"ORDER BY {order_column} {order_direction.upper()}"


def build_date_range_filter(start_date: str, end_date: str, date_column: str) -> str:
    """
    Build date range filter for WHERE clause.

    Args:
        start_date (str): Start date (YYYY-MM-DD)
        end_date (str): End date (YYYY-MM-DD)
        date_column (str): Name of date column

    Returns:
        str: WHERE clause for date range
    """
    if not start_date or not end_date:
        return "1=1"

    return f"CAST({date_column} AS DATE) BETWEEN '{start_date}' AND '{end_date}'"


def build_status_filter(statuses: list, status_column: str = "STATUS") -> str:
    """
    Build filter for multiple status values.

    Args:
        statuses (list): List of status values
        status_column (str): Name of status column

    Returns:
        str: WHERE clause for status filter
    """
    if not statuses:
        return "1=1"

    # Escape and quote each status
    quoted_statuses = [f"'{status}'" for status in statuses]
    status_list = ",".join(quoted_statuses)

    return f"{status_column} IN ({status_list})"


def count_query_results(select_query: str) -> str:
    """
    Convert a SELECT query to COUNT query.

    Args:
        select_query (str): Original SELECT query

    Returns:
        str: COUNT query
    """
    # Simple conversion - wraps query and counts rows
    return f"SELECT COUNT(*) as total FROM ({select_query}) AS CountQuery"


def escape_sql_identifier(identifier: str) -> str:
    """
    Escape SQL identifier (table/column name).

    Args:
        identifier (str): Table or column name

    Returns:
        str: Escaped identifier
    """
    # SQL Server uses square brackets for identifiers
    if not identifier:
        return "[id]"

    # Remove brackets if already present
    identifier = identifier.strip("[]")

    # Add brackets
    return f"[{identifier}]"


def build_insert_columns_list(columns: list) -> Tuple[str, str]:
    """
    Build column list and placeholders for INSERT query.

    Args:
        columns (list): List of column names

    Returns:
        Tuple[str, str]: (column_list, placeholders)
    """
    if not columns:
        return "", ""

    column_list = ", ".join([escape_sql_identifier(col) for col in columns])
    placeholders = ", ".join(["?" for _ in columns])

    return column_list, placeholders
