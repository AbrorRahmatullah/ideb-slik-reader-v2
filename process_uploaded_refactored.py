"""
Refactored process_uploaded_files function and supporting helpers.
This is the new implementation with improved structure, testability, and maintainability.
"""

import re
import json
import pandas as pd
import logging
from datetime import datetime
from typing import Dict, Optional, Tuple, List, Any

from config.database import get_db_connection, insert_data
from functions.popup_notification import clean_data_for_sql, render_alert
from helpers import (
    FileValidator, DebtorDataExtractor, FacilityDataProcessor,
    FacilityStatusProcessor, Config, format_date, merge_npwp_columns,
    ValidationError, EncodingError, JSONError, DataExtractionError
)

app_logger = logging.getLogger(__name__)

# Global progress tracking (from main app.py)
# task_progress and task_results are injected from main module
task_progress = None
task_results = None


# ============================================================================
# HELPER FUNCTIONS FOR REFACTORED MAIN FUNCTION
# ============================================================================

def update_progress(task_id: str, progress_value: int, message: str = "") -> None:
    """Update task progress safely"""
    if task_id in task_progress:
        task_progress[task_id]['progress'] = progress_value
        if message:
            task_progress[task_id]['message'] = message


def handle_validation_error(task_id: str, error: ValidationError) -> Dict:
    """Handle validation error and return error response"""
    app_logger.warning(f"[{task_id}] Validation error: {str(error)}")
    update_progress(task_id, 0, 'error')
    return {
        "error": True,
        "error_type": "validation_error",
        "message": str(error),
        "redirect_url": "/upload-big-size"
    }


def handle_encoding_error(task_id: str, error: EncodingError) -> Dict:
    """Handle encoding error and return error response"""
    app_logger.warning(f"[{task_id}] Encoding error: {str(error)}")
    update_progress(task_id, 0, 'error')
    return {
        "error": True,
        "error_type": "encoding_error",
        "message": str(error),
        "redirect_url": "/upload-big-size"
    }


def handle_json_error(task_id: str, error: JSONError) -> Dict:
    """Handle JSON parsing error and return error response"""
    app_logger.warning(f"[{task_id}] JSON parsing error: {str(error)}")
    update_progress(task_id, 0, 'error')
    return {
        "error": True,
        "error_type": "json_error",
        "message": str(error),
        "redirect_url": "/upload-big-size"
    }


def handle_data_error(task_id: str, error: DataExtractionError) -> Dict:
    """Handle data extraction error and return error response"""
    app_logger.warning(f"[{task_id}] Data extraction error: {str(error)}")
    update_progress(task_id, 0, 'error')
    return {
        "error": True,
        "error_type": "data_error",
        "message": str(error),
        "redirect_url": "/upload-big-size"
    }


def insert_header_data(
    cursor,
    header: Dict,
    extra_columns: Dict
) -> None:
    """
    Insert header data into slik_header table

    Args:
        cursor: Database cursor
        header: Header data from JSON
        extra_columns: Metadata columns
    """
    if not header:
        return

    try:
        # Remove unwanted columns
        filtered_item = {
            k: v for k, v in header.items()
            if k not in Config.COLUMNS_TO_REMOVE
        }

        # Prepare columns and values
        base_columns = ['periodeData', 'username', 'namaFileUpload', 'uploadDate']
        base_values = [
            extra_columns['periodeData'],
            extra_columns['username'],
            extra_columns['namaFileUpload'],
            extra_columns['uploadDate']
        ]

        all_columns = base_columns + list(filtered_item.keys())
        all_values = tuple(base_values + list(filtered_item.values()))

        # Insert
        columns = ', '.join(all_columns)
        placeholders = ', '.join(['?'] * len(all_columns))
        query = f"INSERT INTO slik_header ({columns}) VALUES ({placeholders})"

        cursor.execute(query, all_values)

    except Exception as e:
        app_logger.error(f"Error inserting header data: {str(e)}")
        raise


def insert_entity_data(
    cursor,
    debtor: Dict,
    extra_columns: Dict
) -> None:
    """
    Insert debtor entity data (individual or perusahaan)

    Args:
        cursor: Database cursor
        debtor: Extracted debtor data
        extra_columns: Metadata columns
    """
    entity_type = debtor['entity_type']
    entity_data = debtor['entity_data'].copy()
    search_params = debtor['search_params']
    debtor_data_list = debtor['debtor_data']
    facility_summary = debtor['facility_summary']
    management = debtor.get('management')

    # Remove nested structures
    for key in ['dataPokokDebitur', 'parameterPencarian', 'ringkasanFasilitas', 'fasilitas', 'kelompokPengurusPemilik']:
        entity_data.pop(key, None)

    # Insert entity data
    if entity_data:
        entity_df = pd.DataFrame([entity_data])
        entity_clean = clean_data_for_sql(entity_df).to_dict('records')[0]

        if entity_type == 'perusahaan':
            # For perusahaan, insert only specific columns
            filtered_entity = {
                "nomorLaporan": entity_clean.get("nomorLaporan"),
                "posisiDataTerakhir": entity_clean.get("posisiDataTerakhir"),
                "tanggalPermintaan": entity_clean.get("tanggalPermintaan")
            }
            insert_data(cursor, "slik_perusahaan", filtered_entity, extra_columns=extra_columns)
        else:
            # For individual, insert all data
            insert_data(cursor, "slik_perusahaan", entity_clean, Config.COLUMNS_TO_REMOVE,
                       extra_columns=extra_columns)

    # Insert search parameters
    if search_params:
        search_df = pd.DataFrame([search_params])
        search_clean = clean_data_for_sql(search_df).to_dict('records')[0]
        insert_data(cursor, "slik_parameter_pencarian", search_clean, Config.COLUMNS_TO_REMOVE,
                   extra_columns=extra_columns)

    # Insert debtor data
    if debtor_data_list:
        for item in debtor_data_list:
            item_df = pd.DataFrame([item])
            item_clean = clean_data_for_sql(item_df).to_dict('records')[0]
            insert_data(cursor, "slik_data_pokok_debitur", item_clean, Config.COLUMNS_TO_REMOVE,
                       extra_columns=extra_columns)

    # Insert facility summary
    if facility_summary:
        summary_df = pd.DataFrame([facility_summary])
        summary_clean = clean_data_for_sql(summary_df).to_dict('records')[0]
        insert_data(cursor, "slik_ringkasan_fasilitas", summary_clean, Config.COLUMNS_TO_REMOVE,
                   extra_columns=extra_columns)

    # Insert management data (for perusahaan)
    if management and entity_type == 'perusahaan':
        for kelompok in management:
            kelompok_df = pd.DataFrame([kelompok])
            kelompok_clean = clean_data_for_sql(kelompok_df).to_dict('records')[0]

            for pengurus in kelompok.get("pengurusPemilik", []):
                pengurus_df = pd.DataFrame([pengurus])
                pengurus_clean = clean_data_for_sql(pengurus_df).to_dict('records')[0]

                full_item = {
                    "kodeLJK": kelompok_clean.get("kodeLJK"),
                    "namaLJK": kelompok_clean.get("namaLJK"),
                    **pengurus_clean
                }
                insert_data(cursor, "slik_kelompok_pengurus_pemilik", full_item,
                           Config.COLUMNS_TO_REMOVE, extra_columns=extra_columns)


def process_facilities(
    cursor,
    debtor: Dict,
    extra_columns: Dict,
    file_index: int
) -> None:
    """
    Process all facilities for debtor

    Args:
        cursor: Database cursor
        debtor: Extracted debtor data with facilities
        extra_columns: Metadata columns
        file_index: File order number
    """
    facilities = debtor['facilities']
    entity_type = debtor['entity_type']
    debtor_data_list = debtor['debtor_data']

    # Prepare debtor lookup data (for merging facility with debtor info)
    if debtor_data_list:
        debtor_df = pd.DataFrame(debtor_data_list).drop_duplicates(subset=['pelapor', 'pelaporKet'])
    else:
        debtor_df = pd.DataFrame()

    # Process each facility type
    for facility_type, facility_data in facilities.items():
        if not facility_data:
            continue

        try:
            # Process facility items
            facility_df = FacilityDataProcessor.process_facility(
                cursor=cursor,
                facility_type=facility_type,
                facility_data=facility_data,
                extra_columns=extra_columns,
                columns_to_remove=Config.COLUMNS_TO_REMOVE,
                urutan_file=file_index
            )

            if facility_df is None or facility_df.empty:
                continue

            # Merge with debtor data if applicable
            if not debtor_df.empty and 'ljk' in facility_df.columns:
                merged_df = facility_df.merge(
                    debtor_df,
                    left_on=['ljk', 'ljkKet'],
                    right_on=['pelapor', 'pelaporKet'],
                    how='left'
                )
                facility_df = merge_npwp_columns(merged_df, entity_type)

            # Process active facilities
            if not facility_df.empty:
                active_df = FacilityStatusProcessor.process(
                    cursor=cursor,
                    merged_data=facility_df,
                    facility_type=facility_type,
                    status='active',
                    extra_columns=extra_columns,
                    nomor_laporan=debtor['nomor_laporan'],
                    columns_to_remove=Config.COLUMNS_TO_REMOVE
                )

                # Process closed facilities
                closed_df = FacilityStatusProcessor.process(
                    cursor=cursor,
                    merged_data=facility_df,
                    facility_type=facility_type,
                    status='closed',
                    extra_columns=extra_columns,
                    nomor_laporan=None,
                    columns_to_remove=Config.COLUMNS_TO_REMOVE
                )

        except Exception as e:
            app_logger.error(f"Error processing {facility_type} facilities: {str(e)}")
            raise


def process_single_file(
    cursor,
    uploaded_file,
    metadata: Dict,
    file_index: int,
    total_files: int,
    task_id: str
) -> Dict:
    """
    Process a single uploaded file

    Args:
        cursor: Database cursor
        uploaded_file: werkzeug FileStorage object
        metadata: File metadata (periodeData, username, etc.)
        file_index: File order number
        total_files: Total number of files
        task_id: Task identifier

    Returns:
        dict: {success: True} or error information
    """
    try:
        # Validate file
        FileValidator.validate_file(uploaded_file)
        update_progress(task_id, 10 + int(70 * (file_index / total_files)))

        # Decode file content
        content = FileValidator.decode_file(uploaded_file)
        update_progress(task_id, 20 + int(50 * (file_index / total_files)))

        # Parse JSON
        data = FileValidator.parse_json(content)
        update_progress(task_id, 30 + int(40 * (file_index / total_files)))

        # Validate and extract header
        if 'header' not in data:
            raise DataExtractionError("JSON must contain 'header' field")

        # Insert header data
        insert_header_data(cursor, data['header'], metadata)
        update_progress(task_id, 40 + int(30 * (file_index / total_files)))

        # Extract debtor data
        debtor = DebtorDataExtractor.extract_from_data(data)
        update_progress(task_id, 50 + int(20 * (file_index / total_files)))

        # Format date for display
        try:
            from dateutil import parser
            date_obj = parser.parse(debtor['nomor_laporan']) if isinstance(debtor.get('nomor_laporan'), str) else None
        except:
            date_obj = None

        # Insert entity and related data
        insert_entity_data(cursor, debtor, metadata)
        update_progress(task_id, 70 + int(10 * (file_index / total_files)))

        # Process facilities
        process_facilities(cursor, debtor, metadata, file_index)
        update_progress(task_id, 85 + int(5 * (file_index / total_files)))

        return {'success': True}

    except ValidationError as e:
        return handle_validation_error(task_id, e)
    except EncodingError as e:
        return handle_encoding_error(task_id, e)
    except JSONError as e:
        return handle_json_error(task_id, e)
    except DataExtractionError as e:
        return handle_data_error(task_id, e)
    except Exception as e:
        app_logger.error(f"[{task_id}] Unexpected error: {str(e)}")
        update_progress(task_id, 0, 'error')
        return {
            "error": True,
            "error_type": "system_error",
            "message": f"Unexpected error: {str(e)}",
            "redirect_url": "/upload-big-size"
        }


def process_uploaded_files(task_id, files, uploaded_files, user_info, uploaded_at):
    """
    Process uploaded files with task-scoped variables (not global).
    This prevents race conditions when multiple uploads happen simultaneously.

    REFACTORED VERSION: Modular, testable, maintainable

    Args:
        task_id: Unique task identifier
        files: File metadata
        uploaded_files: List of werkzeug FileStorage objects
        user_info: User metadata {username, nama_file, ...}
        uploaded_at: Upload timestamp

    Returns:
        dict: {list_table_data: [...]} on success
        dict: {error: True, message: "..."} on failure
    """

    conn = None

    try:
        # Prepare metadata
        from datetime import datetime
        current_datetime = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

        metadata = {
            'periodeData': 'Data Processing Date',  # This should be derived from data
            'username': user_info['username'],
            'namaFileUpload': user_info['nama_file'],
            'uploadDate': current_datetime
        }

        list_table_data = []
        total_files = len(uploaded_files)

        # Get database connection
        conn = get_db_connection()
        conn.autocommit = False

        # Process each file
        for idx, uploaded_file in enumerate(uploaded_files, start=1):
            result = process_single_file(
                cursor=conn.cursor(),
                uploaded_file=uploaded_file,
                metadata=metadata,
                file_index=idx,
                total_files=total_files,
                task_id=task_id
            )

            # Handle error
            if "error" in result:
                return result

        # Commit all changes
        conn.commit()
        update_progress(task_id, 100)

        # Update task results
        if task_id in task_results:
            task_results[task_id] = {
                "status": "success",
                "completed": True,
                "redirect_url": "/upload-success",
                "data": list_table_data,
                "message": "File berhasil diproses"
            }

        app_logger.info(f"Task {task_id} completed successfully")

        # Return success response
        return {
            "list_table_data": list_table_data,
        }

    except Exception as e:
        # Update progress on error
        if task_id in task_progress:
            task_progress[task_id].update({
                'progress': 0,
                'status': 'error',
                'error_message': str(e),
                'message': f'Error processing file: {str(e)}'
            })

        # Update task results
        if task_id in task_results:
            task_results[task_id] = {
                "status": "error",
                "completed": True,
                "error": True,
                "error_type": "system_error",
                "message": f"Error processing file: {str(e)}",
                "redirect_url": "/upload-big-size"
            }

        # Rollback
        if conn:
            conn.rollback()

        # Log error
        app_logger.error(f"[{task_id}] Error processing file: {str(e)}")

        # Return error response
        return {
            "error": True,
            "error_type": "system_error",
            "message": f"Error processing file: {str(e)}",
            "redirect_url": "/upload-big-size"
        }

    finally:
        # Close connection
        if conn:
            conn.close()
