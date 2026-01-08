"""
Helper classes and utilities for file processing and data insertion.
Provides modular, testable components for the process_uploaded_files function.
"""

import re
import json
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any, Set
from datetime import datetime


# ============================================================================
# CONSTANTS
# ============================================================================

MONTH_NAMES = {
    1: "Januari", 2: "Februari", 3: "Maret", 4: "April",
    5: "Mei", 6: "Juni", 7: "Juli", 8: "Agustus",
    9: "September", 10: "Oktober", 11: "November", 12: "Desember"
}
"""Indonesian month names for date formatting and localization"""


# ============================================================================
# SCHEMA VALIDATION - DYNAMIC COLUMN DISCOVERY
# ============================================================================

_db_column_cache = {}  # Cache for database column lookups

def get_table_columns(cursor, table_name: str) -> Set[str]:
    """
    Get actual columns that exist in a database table by querying SQL Server schema.
    Results are cached to avoid repeated database hits.

    Args:
        cursor: Database cursor
        table_name: Name of the table (e.g., 'slik_fasilitas_kredit_pembiayaan')

    Returns:
        set: Column names that exist in the table
    """
    global _db_column_cache

    # Return cached result if available
    if table_name in _db_column_cache:
        return _db_column_cache[table_name]

    try:
        # Query SQL Server schema
        query = """
            SELECT COLUMN_NAME
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = ? AND TABLE_SCHEMA = 'dbo'
        """
        cursor.execute(query, (table_name,))
        columns = set(row[0] for row in cursor.fetchall())

        # Cache the result
        _db_column_cache[table_name] = columns
        return columns
    except Exception as e:
        # On error, return empty set (will skip column filtering)
        print(f"Warning: Could not query schema for {table_name}: {e}")
        return set()


def filter_columns_by_schema(df: pd.DataFrame, cursor, table_name: str) -> pd.DataFrame:
    """
    Filter DataFrame columns to only those that exist in the target table.

    Args:
        df: DataFrame to filter
        cursor: Database cursor
        table_name: Target table name

    Returns:
        pd.DataFrame: DataFrame with only valid columns
    """
    valid_columns = get_table_columns(cursor, table_name)

    if not valid_columns:
        # If we can't get schema, return original DataFrame
        return df

    # Keep only columns that exist in the table AND don't have merge suffixes
    valid_cols = [col for col in df.columns
                  if col in valid_columns and
                  not col.endswith('_x') and
                  not col.endswith('_y')]

    return df[valid_cols] if valid_cols else df[[]]  # Return empty DataFrame if no valid columns


# ============================================================================
# CONFIGURATION CONSTANTS
# ============================================================================

class Config:
    """Configuration constants for file processing and database operations"""

    # File validation
    SUPPORTED_EXTENSION = '.txt'
    SUPPORTED_MIME_TYPE = 'text/plain'
    SUPPORTED_ENCODINGS = ['utf-8', 'utf-16', 'latin-1', 'ascii']

    # Database columns
    COLUMNS_TO_REMOVE = ['agunan', 'penjamin']
    METADATA_COLUMNS = ['periodeData', 'username', 'namaFileUpload', 'uploadDate']

    # Valid columns for facility tables (extracted from actual schema)
    # These are all columns that exist in slik_fasilitas_kredit_pembiayaan and similar tables
    VALID_FACILITY_COLUMNS = {
        'id', 'periodeData', 'namaFileUpload', 'username', 'uploadDate',
        'ljk', 'ljkKet', 'cabang', 'cabangKet', 'bakiDebet',
        'tanggalDibentuk', 'tanggalUpdate', 'bulan', 'tahun',
        'sifatKreditPembiayaan', 'sifatKreditPembiayaanKet',
        'jenisKreditPembiayaan', 'jenisKreditPembiayaanKet',
        'akadKreditPembiayaan', 'akadKreditPembiayaanKet',
        'noRekening', 'frekPerpjganKreditPembiayaan',
        'noAkadAwal', 'tanggalAkadAwal', 'noAkadAkhir', 'tanggalAkadAkhir',
        'tanggalAwalKredit', 'tanggalMulai', 'tanggalJatuhTempo',
        'kategoriDebiturKode', 'kategoriDebiturKet',
        'jenisPenggunaan', 'jenisPenggunaanKet',
        'sektorEkonomi', 'sektorEkonomiKet',
        'kreditProgramPemerintah', 'kreditProgramPemerintahKet',
        'lokasiProyek', 'lokasiProyekKet',
        'valutaKode', 'sukuBungaImbalan',
        'jenisSukuBungaImbalan', 'jenisSukuBungaImbalanKet',
        'kualitas', 'kualitasKet', 'jumlahHariTunggakan',
        'nilaiProyek', 'plafonAwal', 'plafon',
        'realisasiBulanBerjalan', 'nilaiDalamMataUangAsal',
        'kodeSebabMacet', 'sebabMacetKet', 'tanggalMacet',
        'tunggakanPokok', 'tunggakanBunga',
        'frekuensiTunggakan', 'denda',
        'frekuensiRestrukturisasi', 'tanggalRestrukturisasiAkhir',
        'kodeCaraRestrukturisasi', 'restrukturisasiKet',
        'kondisi', 'kondisiKet', 'tanggalKondisi', 'keterangan',
        'urutanFile', 'npwp', 'namaDebitur',
        # Monthly columns (tahunBulan01 through tahunBulan24)
        'tahunBulan01Ht', 'tahunBulan01', 'tahunBulan01Kol',
        'tahunBulan02Ht', 'tahunBulan02', 'tahunBulan02Kol',
        'tahunBulan03Ht', 'tahunBulan03', 'tahunBulan03Kol',
        'tahunBulan04Ht', 'tahunBulan04', 'tahunBulan04Kol',
        'tahunBulan05Ht', 'tahunBulan05', 'tahunBulan05Kol',
        'tahunBulan06Ht', 'tahunBulan06', 'tahunBulan06Kol',
        'tahunBulan07Ht', 'tahunBulan07', 'tahunBulan07Kol',
        'tahunBulan08Ht', 'tahunBulan08', 'tahunBulan08Kol',
        'tahunBulan09Ht', 'tahunBulan09', 'tahunBulan09Kol',
        'tahunBulan10Ht', 'tahunBulan10', 'tahunBulan10Kol',
        'tahunBulan11Ht', 'tahunBulan11', 'tahunBulan11Kol',
        'tahunBulan12Ht', 'tahunBulan12', 'tahunBulan12Kol',
        'tahunBulan13Ht', 'tahunBulan13', 'tahunBulan13Kol',
        'tahunBulan14Ht', 'tahunBulan14', 'tahunBulan14Kol',
        'tahunBulan15Ht', 'tahunBulan15', 'tahunBulan15Kol',
        'tahunBulan16Ht', 'tahunBulan16', 'tahunBulan16Kol',
        'tahunBulan17Ht', 'tahunBulan17', 'tahunBulan17Kol',
        'tahunBulan18Ht', 'tahunBulan18', 'tahunBulan18Kol',
        'tahunBulan19Ht', 'tahunBulan19', 'tahunBulan19Kol',
        'tahunBulan20Ht', 'tahunBulan20', 'tahunBulan20Kol',
        'tahunBulan21Ht', 'tahunBulan21', 'tahunBulan21Kol',
        'tahunBulan22Ht', 'tahunBulan22', 'tahunBulan22Kol',
        'tahunBulan23Ht', 'tahunBulan23', 'tahunBulan23Kol',
        'tahunBulan24Ht', 'tahunBulan24', 'tahunBulan24Kol'
    }

    # Facility conditions
    FACILITY_CONDITIONS = {
        'active': ['00', '03', '13', '16'],
        'closed': ['01', '02', '04', '05', '06', '07', '08', '09', '12', '17']
    }

    # Facility type configuration
    FACILITY_TYPES = {
        'kreditPembiayaan': {
            'table': 'slik_fasilitas_kredit_pembiayaan',
            'active_table': 'slik_fasilitas_aktif_kredit_pembiayaan',
            'active_summary_table': 'slik_summary_fasilitas_aktif',
            'closed_table': 'slik_fasilitas_lunas_kredit_pembiayaan',
            'json_key': 'kreditPembiayan',
            'facility_key': 'jenisKreditPembiayaanKet'
        },
        'lc': {
            'table': 'slik_fasilitas_lc',
            'active_table': 'slik_fasilitas_aktif_lc',
            'active_summary_table': 'slik_summary_fasilitas_aktif',
            'closed_table': 'slik_fasilitas_lunas_lc',
            'json_key': 'lc',
            'facility_key': 'jenisLcKet'
        },
        'garansi': {
            'table': 'slik_fasilitas_bank_garansi',
            'active_table': 'slik_fasilitas_aktif_bank_garansi',
            'active_summary_table': 'slik_summary_fasilitas_aktif',
            'closed_table': 'slik_fasilitas_lunas_bank_garansi',
            'json_key': 'garansiYgDiberikan',
            'facility_key': 'jenisGaransiKet'
        },
        'fasilitasLain': {
            'table': 'slik_fasilitas_lainnya',
            'active_table': 'slik_fasilitas_aktif_lainnya',
            'active_summary_table': 'slik_summary_fasilitas_aktif',
            'closed_table': 'slik_fasilitas_lunas_lainnya',
            'json_key': 'fasilitasLain',
            'facility_key': 'jenisFasilitasLainKet'
        },
        'suratBerharga': {
            'table': 'slik_fasilitas_surat_berharga',
            'active_table': 'slik_fasilitas_aktif_surat_berharga',
            'active_summary_table': 'slik_summary_fasilitas_aktif',
            'closed_table': 'slik_fasilitas_lunas_surat_berharga',
            'json_key': 'suratBerharga',
            'facility_key': 'jenisSuratBerharga'
        }
    }


# ============================================================================
# CUSTOM EXCEPTIONS
# ============================================================================

class FileProcessingError(Exception):
    """Base exception for file processing errors"""
    pass


class ValidationError(FileProcessingError):
    """Raised when file validation fails"""
    pass


class EncodingError(FileProcessingError):
    """Raised when file encoding fails"""
    pass


class JSONError(FileProcessingError):
    """Raised when JSON parsing fails"""
    pass


class DataExtractionError(FileProcessingError):
    """Raised when data extraction fails"""
    pass


# ============================================================================
# FILE VALIDATOR CLASS
# ============================================================================

class FileValidator:
    """Validates and processes uploaded files"""

    @staticmethod
    def validate_file(uploaded_file) -> None:
        """
        Validate file extension and MIME type

        Args:
            uploaded_file: werkzeug FileStorage object

        Raises:
            ValidationError: If file doesn't meet requirements
        """
        filename = uploaded_file.filename

        # Check extension
        if not filename.lower().endswith(Config.SUPPORTED_EXTENSION):
            raise ValidationError(
                f"File {filename} must have a {Config.SUPPORTED_EXTENSION} extension"
            )

        # Check MIME type
        if uploaded_file.mimetype != Config.SUPPORTED_MIME_TYPE:
            raise ValidationError(
                f"File {filename} must be a plain text file (text/plain)"
            )

    @staticmethod
    def decode_file(uploaded_file) -> str:
        """
        Decode file content trying multiple encodings

        Args:
            uploaded_file: werkzeug FileStorage object

        Returns:
            str: Decoded and cleaned file content

        Raises:
            EncodingError: If file cannot be decoded
        """
        file_content = uploaded_file.stream.read()

        for encoding in Config.SUPPORTED_ENCODINGS:
            try:
                decoded = file_content.decode(encoding, errors='ignore').strip()
                return FileValidator._clean_content(decoded)
            except (UnicodeDecodeError, LookupError):
                continue

        raise EncodingError(
            f"Could not decode file '{uploaded_file.filename}' with any supported encoding: "
            f"{', '.join(Config.SUPPORTED_ENCODINGS)}"
        )

    @staticmethod
    def _clean_content(content: str) -> str:
        """
        Remove non-printable characters from content

        Args:
            content: Raw content string

        Returns:
            str: Cleaned content
        """
        return re.sub(r'[^\x20-\x7E\t\r\n]', '', content)

    @staticmethod
    def parse_json(content: str) -> Dict:
        """
        Parse JSON content

        Args:
            content: JSON string

        Returns:
            dict: Parsed JSON data

        Raises:
            JSONError: If JSON is invalid
        """
        if not content or len(content) == 0:
            raise JSONError("File content is empty")

        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            raise JSONError(f"Invalid JSON format: {str(e)}")


# ============================================================================
# DEBTOR DATA EXTRACTOR CLASS
# ============================================================================

class DebtorDataExtractor:
    """Extracts structured data from JSON for both individual and perusahaan"""

    @staticmethod
    def extract_from_data(data: Dict) -> Dict:
        """
        Extract debtor data (individual or perusahaan)

        Args:
            data: Parsed JSON data containing header and entity info

        Returns:
            dict: Extracted and structured debtor data

        Raises:
            DataExtractionError: If data structure is invalid
        """
        # Determine entity type
        entity_type, entity_data = DebtorDataExtractor._identify_entity(data)

        if entity_type is None:
            raise DataExtractionError(
                "Data must contain either 'individual' or 'perusahaan' with 'posisiDataTerakhir'"
            )

        # Extract common data
        extracted = {
            'entity_type': entity_type,
            'entity_data': entity_data.copy(),
            'search_params': entity_data.get('parameterPencarian', {}),
            'debtor_data': entity_data.get('dataPokokDebitur', []),
            'facility_summary': entity_data.get('ringkasanFasilitas', {}),
            'facilities': DebtorDataExtractor._extract_facilities(entity_data),
            'nomor_laporan': entity_data.get('nomorLaporan')
        }

        # Extract management data if perusahaan
        if entity_type == 'perusahaan':
            extracted['management'] = entity_data.get('kelompokPengurusPemilik')

        return extracted

    @staticmethod
    def _identify_entity(data: Dict) -> Tuple[Optional[str], Optional[Dict]]:
        """
        Identify entity type (individual or perusahaan)

        Returns:
            tuple: (entity_type, entity_data) or (None, None) if not found
        """
        if ('individual' in data and isinstance(data['individual'], dict) and
                data['individual'].get('posisiDataTerakhir')):
            return 'individual', data['individual']

        if ('perusahaan' in data and isinstance(data['perusahaan'], dict) and
                data['perusahaan'].get('posisiDataTerakhir')):
            return 'perusahaan', data['perusahaan']

        return None, None

    @staticmethod
    def _extract_facilities(entity_data: Dict) -> Dict:
        """
        Extract all facility types from entity data

        Args:
            entity_data: Individual or perusahaan data

        Returns:
            dict: Dictionary with all facility types
        """
        facilities = entity_data.get('fasilitas', {})

        return {
            'kreditPembiayaan': facilities.get('kreditPembiayan', []),
            'lc': facilities.get('lc', []),
            'garansi': facilities.get('garansiYgDiberikan', []),
            'fasilitasLain': facilities.get('fasilitasLain', []),
            'suratBerharga': facilities.get('suratBerharga', [])
        }


# ============================================================================
# FACILITY DATA PROCESSOR CLASS
# ============================================================================

class FacilityDataProcessor:
    """Processes facility data consistently regardless of type"""

    @staticmethod
    def process_facility(
        cursor,
        facility_type: str,
        facility_data: List[Dict],
        extra_columns: Dict,
        columns_to_remove: List[str],
        urutan_file: int
    ) -> Optional[pd.DataFrame]:
        """
        Process single facility type

        Args:
            cursor: Database cursor
            facility_type: Type of facility (kreditPembiayaan, lc, garansi, etc.)
            facility_data: List of facility items
            extra_columns: Metadata columns to add (periodeData, username, etc.)
            columns_to_remove: Columns to exclude from DataFrame
            urutan_file: File order number

        Returns:
            pd.DataFrame: Processed facility data, or None if empty
        """
        # Import here to avoid circular imports
        import sys
        # Get functions from app module
        if 'app' in sys.modules:
            clean_data_for_sql = sys.modules['app'].clean_data_for_sql
            insert_data = sys.modules['app'].insert_data
        else:
            # Fallback implementations
            def clean_data_for_sql(df):
                return df.where(pd.notna(df), None)

            def insert_data(*args, **kwargs):
                pass

        if not facility_data:
            return None

        config = Config.FACILITY_TYPES.get(facility_type)
        if not config:
            raise ValueError(f"Unknown facility type: {facility_type}")

        # Prepare DataFrame (don't insert here - insertion happens in FacilityStatusProcessor)
        df = pd.DataFrame(facility_data)
        df.drop(
            columns=[col for col in columns_to_remove if col in df.columns],
            inplace=True,
            errors='ignore'
        )

        if len(df) > 0:
            df['urutanFile'] = urutan_file

        return df if len(df) > 0 else None


# ============================================================================
# FACILITY STATUS PROCESSOR CLASS
# ============================================================================

class FacilityStatusProcessor:
    """Processes facilities by status (active or closed)"""

    @staticmethod
    def process(
        cursor,
        merged_data: pd.DataFrame,
        facility_type: str,
        status: str,
        extra_columns: Dict,
        nomor_laporan: Optional[str] = None,
        columns_to_remove: Optional[List[str]] = None
    ) -> Optional[pd.DataFrame]:
        """
        Process facilities by status (active/closed)

        Args:
            cursor: Database cursor
            merged_data: Merged DataFrame with facility data
            facility_type: Type of facility
            status: 'active' or 'closed'
            extra_columns: Metadata columns
            nomor_laporan: Report number for summary
            columns_to_remove: Columns to remove

        Returns:
            pd.DataFrame: Processed facility data, or None if empty
        """
        # Import here to avoid circular imports
        import sys
        # Get functions from app module
        if 'app' in sys.modules:
            clean_data_for_sql = sys.modules['app'].clean_data_for_sql
            insert_data = sys.modules['app'].insert_data
        else:
            # Fallback implementations
            def clean_data_for_sql(df):
                return df.where(pd.notna(df), None)

            def insert_data(*args, **kwargs):
                pass

        if columns_to_remove is None:
            columns_to_remove = Config.COLUMNS_TO_REMOVE

        # Get table names first
        config = Config.FACILITY_TYPES.get(facility_type)
        if not config:
            raise ValueError(f"Unknown facility type: {facility_type}")

        table_name = config.get('active_table') if status == 'active' else config.get('closed_table')
        if not table_name:
            raise ValueError(f"No table defined for {facility_type} ({status})")

        # Filter by condition status (must be done BEFORE schema filtering to preserve 'kondisi' column)
        conditions = Config.FACILITY_CONDITIONS.get(status, [])
        if 'kondisi' in merged_data.columns:
            filtered_df = merged_data[merged_data['kondisi'].isin(conditions)]
        else:
            # If kondisi column doesn't exist, use all data (will be filtered by schema)
            filtered_df = merged_data.copy()

        if filtered_df.empty:
            return None

        # Prepare DataFrame
        result_df = filtered_df.copy()

        # Add metadata
        for col, val in extra_columns.items():
            result_df[col] = val

        # Clean for SQL
        result_df = clean_data_for_sql(result_df)

        # IMPORTANT: Save unfiltered copy for summary before schema filtering
        # Summary table needs columns that may not be in the active facility table
        result_df_for_summary = result_df.copy() if status == 'active' and nomor_laporan else None

        # Filter columns: Keep only those that exist in the target database table
        # This uses dynamic schema validation to ensure columns actually exist
        result_df = filter_columns_by_schema(result_df, cursor, table_name)

        # Insert to database - only use valid columns
        if not result_df.empty:
            columns = ', '.join(result_df.columns)
            placeholders = ', '.join(['?'] * len(result_df.columns))
            query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"

            data_tuples = list(result_df.itertuples(index=False, name=None))
            cursor.executemany(query, data_tuples)

        # Insert summary ONLY for active facilities (status == 'active')
        # Summary table is for ACTIVE facilities only
        # Closed facilities should NOT be in summary
        if status == 'active' and nomor_laporan and result_df_for_summary is not None and not result_df_for_summary.empty:
            FacilityStatusProcessor._insert_summary(
                cursor, result_df_for_summary, facility_type, nomor_laporan, extra_columns
            )

        return result_df

    @staticmethod
    def _insert_summary(
        cursor,
        facility_df: pd.DataFrame,
        facility_type: str,
        nomor_laporan: str,
        extra_columns: Dict
    ) -> None:
        """Insert facility summary for active facilities"""

        summary_columns = [
            'periodeData', 'username', 'namaFileUpload', 'uploadDate',
            'namaDebitur', 'nomorLaporan', 'nomorIdentitas',
            'kreditur', 'jenisPembiayaan', 'kodeKolektibilitas', 'kolektibilitas'
        ]

        # Build summary DataFrame
        summary_data = pd.DataFrame()

        for col, val in extra_columns.items():
            summary_data[col] = facility_df.get(col, val)

        summary_data['nomorLaporan'] = nomor_laporan

        # Map columns - try multiple source columns for each target
        # Define mapping as target -> [possible source columns]
        target_mappings = {
            'nomorIdentitas': ['npwp', 'noIdentitas'],  # Try npwp first, then noIdentitas
            # Try description first (Ket), then code/alternatives as fallback
            'kreditur': ['ljkKet', 'ljk', 'namaLJK'],  # Try ljkKet, then ljk, then namaLJK
            'kodeKolektibilitas': ['kualitas', 'kodeKolektibilitas', 'kodeKolektif'],  # Try multiple variants
            'kolektibilitas': ['kualitasKet', 'kolektibilitas', 'status'],  # Try description first, then code/status
            # Try description columns first (Ket), then code columns as fallback
            # Order matches actual facility tables in database
            'jenisPembiayaan': [
                'jenisKreditPembiayaanKet', 'jenisKreditPembiayaan',  # FROM slik_fasilitas_aktif_kredit_pembiayaan
                'jenisSuratBerharga',  # FROM slik_fasilitas_aktif_surat_berharga
                'jenisLcKet', 'jenisLc',  # FROM slik_fasilitas_aktif_lc
                'jenisFasilitasKet', 'jenisFasilitasLainKet', 'jenisFasilitasLain',  # FROM slik_fasilitas_aktif_lainnya (try all variants)
                'jenisGaransiKet', 'jenisGaransi'  # FROM slik_fasilitas_aktif_bank_garansi
            ],
            'namaDebitur': ['namaDebitur']
        }

        # Also add facility-specific key if available
        config = Config.FACILITY_TYPES.get(facility_type, {})
        if 'facility_key' in config:
            facility_key = config['facility_key']
            if 'jenisPembiayaan' not in target_mappings:
                target_mappings['jenisPembiayaan'] = [facility_key]
            else:
                # Ensure facility_key is in the list (move it to front for priority)
                current_list = target_mappings['jenisPembiayaan']
                if facility_key not in current_list:
                    target_mappings['jenisPembiayaan'] = [facility_key] + current_list

        # DEBUG: Log available columns for jenisPembiayaan mapping
        jenis_sources = ['jenisKreditPembiayaanKet', 'jenisKreditPembiayaan', 'jenisLcKet', 'jenisLc',
                        'jenisGaransiKet', 'jenisGaransi', 'jenisFasilitasLainKet', 'jenisFasilitasLain', 'jenisSuratBerharga']
        available_jenis = [col for col in jenis_sources if col in facility_df.columns]
        if not available_jenis:
            # Log warning if NO jenisPembiayaan columns available
            print(f"WARNING: Facility type {facility_type} has NO jenisPembiayaan source columns available")
            print(f"Available columns in facility_df: {list(facility_df.columns)[:20]}")  # Print first 20 columns

        # For each target column, try to find a source column
        for target_col, source_cols in target_mappings.items():
            value_found = False
            # Try each possible source column
            for source_col in source_cols:
                if source_col in facility_df.columns:
                    summary_data[target_col] = facility_df[source_col]
                    value_found = True
                    break
            # If no source found, set to None
            if not value_found and target_col not in summary_data.columns:
                summary_data[target_col] = None

        # Filter to required columns
        available_cols = [col for col in summary_columns if col in summary_data.columns]
        summary_data = summary_data[available_cols]

        # Insert
        columns = ', '.join(summary_data.columns)
        placeholders = ', '.join(['?'] * len(summary_data.columns))
        query = f"INSERT INTO slik_summary_fasilitas_aktif ({columns}) VALUES ({placeholders})"

        data_tuples = list(summary_data.itertuples(index=False, name=None))
        if data_tuples:
            cursor.executemany(query, data_tuples)


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def format_date(date_obj) -> str:
    """Convert date object to formatted string (e.g., 'Januari 2023')"""
    bulan_dict = {
        1: "Januari", 2: "Februari", 3: "Maret", 4: "April",
        5: "Mei", 6: "Juni", 7: "Juli", 8: "Agustus",
        9: "September", 10: "Oktober", 11: "November", 12: "Desember"
    }
    return f"{bulan_dict[date_obj.month]} {date_obj.year}"


def merge_npwp_columns(df: pd.DataFrame, entity_type: str) -> pd.DataFrame:
    """
    Merge npwp and noIdentitas columns with proper priority

    Args:
        df: DataFrame to process
        entity_type: 'individual' or 'perusahaan'

    Returns:
        pd.DataFrame: DataFrame with merged npwp column
    """
    if 'npwp' not in df.columns and 'noIdentitas' not in df.columns:
        return df

    if 'npwp' in df.columns and 'noIdentitas' in df.columns:
        if entity_type == 'individual':
            # For individual: prioritize noIdentitas
            df['npwp'] = df.apply(
                lambda row: row['noIdentitas'] if pd.notna(row['noIdentitas']) and str(row['noIdentitas']).strip() != ''
                else (row['npwp'] if pd.notna(row['npwp']) and str(row['npwp']).strip() != '' else None),
                axis=1
            )
        else:
            # For perusahaan: prioritize npwp
            df['npwp'] = df.apply(
                lambda row: row['npwp'] if pd.notna(row['npwp']) and str(row['npwp']).strip() != ''
                else (row['noIdentitas'] if pd.notna(row['noIdentitas']) and str(row['noIdentitas']).strip() != '' else None),
                axis=1
            )
    elif 'noIdentitas' in df.columns and 'npwp' not in df.columns:
        df = df.rename(columns={'noIdentitas': 'npwp'})

    return df
