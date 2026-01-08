# Refactoring Examples: Before & After

## Example 1: File Validation & Parsing

### BEFORE (Current - Messy & Mixed Concerns)
```python
def process_uploaded_files(task_id, files, uploaded_files, user_info, uploaded_at):
    # ... initialization
    try:
        conn = get_db_connection()
        for idx, uploaded_file in enumerate(uploaded_files, start=1):
            progress = 10 + int(70 * (idx / total_files))
            if task_id in task_progress:
                task_progress[task_id]['progress'] = progress

            filename = uploaded_file.filename

            # Validation scattered throughout
            if not filename.lower().endswith('.txt'):
                task_progress[task_id]['status'] = 'error'
                return {
                    "error": True,
                    "error_type": "validation_error",
                    "message": f"File {filename} must have a .txt extension",
                    "redirect_url": "/upload-big-size"
                }

            if uploaded_file.mimetype != 'text/plain':
                task_progress[task_id]['status'] = 'error'
                return {
                    "error": True,
                    "error_type": "validation_error",
                    "message": f"File {filename} must be a plain text (.txt) file",
                    "redirect_url": "/upload-big-size"
                }

            if uploaded_file:
                try:
                    # Parsing logic mixed with validation
                    encodings = ['utf-8', 'utf-16', 'latin-1', 'ascii']
                    content = None
                    file_content = uploaded_file.stream.read()

                    for encoding in encodings:
                        try:
                            uncleaned_content = file_content.decode(encoding, errors='ignore').strip()
                            content = re.sub(r'[^\x20-\x7E\t\r\n]', '', uncleaned_content)
                            break
                        except (UnicodeDecodeError, LookupError):
                            continue

                    if content is None or len(content) == 0:
                        task_progress[task_id]['status'] = 'error'
                        return {...}

                    # JSON parsing
                    try:
                        data = json.loads(content)
                    except json.JSONDecodeError as e:
                        task_progress[task_id]['status'] = 'error'
                        return {...}
```

### AFTER (Clean & Separated Concerns)
```python
class FileValidator:
    SUPPORTED_EXTENSION = '.txt'
    SUPPORTED_MIME_TYPE = 'text/plain'
    SUPPORTED_ENCODINGS = ['utf-8', 'utf-16', 'latin-1', 'ascii']

    @staticmethod
    def validate_file(uploaded_file):
        """Validate file extension and MIME type"""
        if not uploaded_file.filename.lower().endswith(FileValidator.SUPPORTED_EXTENSION):
            raise ValidationError(f"File must have .txt extension")

        if uploaded_file.mimetype != FileValidator.SUPPORTED_MIME_TYPE:
            raise ValidationError(f"File must be plain text file")

    @staticmethod
    def decode_file(uploaded_file):
        """Decode file with multiple encoding attempts"""
        file_content = uploaded_file.stream.read()

        for encoding in FileValidator.SUPPORTED_ENCODINGS:
            try:
                decoded = file_content.decode(encoding, errors='ignore').strip()
                return FileValidator._clean_content(decoded)
            except (UnicodeDecodeError, LookupError):
                continue

        raise EncodingError(f"Could not decode file with supported encodings")

    @staticmethod
    def _clean_content(content):
        """Remove non-printable characters"""
        return re.sub(r'[^\x20-\x7E\t\r\n]', '', content)

    @staticmethod
    def parse_json(content):
        """Parse JSON content"""
        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            raise JSONError(f"Invalid JSON: {str(e)}")


# Usage in main function:
def process_uploaded_files(task_id, files, uploaded_files, user_info, uploaded_at):
    for idx, uploaded_file in enumerate(uploaded_files, start=1):
        try:
            FileValidator.validate_file(uploaded_file)
            content = FileValidator.decode_file(uploaded_file)
            data = FileValidator.parse_json(content)

            process_file_data(conn, data, metadata)

        except ValidationError as e:
            return error_response("validation_error", str(e))
        except EncodingError as e:
            return error_response("encoding_error", str(e))
        except JSONError as e:
            return error_response("json_error", str(e))
```

**Benefits:**
- Validation logic is isolated and testable
- Clear error types instead of generic exceptions
- Reusable for other file operations
- Easy to add new encodings or rules

---

## Example 2: Data Extraction Repetition

### BEFORE (Duplicated 10+ Times)
```python
# Individual processing (lines ~1939-1984)
if 'individual' in data:
    json_individual = data['individual']
    json_paramPencarian = json_individual.get('parameterPencarian', {})
    json_dpdebitur = json_individual.get('dataPokokDebitur', [])
    json_rFasilitas = json_individual.get('ringkasanFasilitas', {})
    fasilitas = json_individual.get('fasilitas', {})
    json_fKreditPembiayan = fasilitas.get('kreditPembiayan', [])
    json_fLC = fasilitas.get('lc', [])
    json_fGaransi = fasilitas.get('garansiYgDiberikan', [])
    json_fFasilitasLain = fasilitas.get('fasilitasLain', [])

    # 50+ lines of processing

# Perusahaan processing (lines ~2036-2190)
elif 'perusahaan' in data:
    json_perusahaan = data['perusahaan']
    json_paramPencarian = json_perusahaan.get('parameterPencarian', {})
    json_dpdebitur = json_perusahaan.get('dataPokokDebitur', [])
    json_rFasilitas = json_perusahaan.get('ringkasanFasilitas', {})
    fasilitas = json_perusahaan.get('fasilitas', {})
    json_fKreditPembiayan = fasilitas.get('kreditPembiayan', [])
    json_fLC = fasilitas.get('lc', [])
    json_fGaransi = fasilitas.get('garansiYgDiberikan', [])
    json_fFasilitasLain = fasilitas.get('fasilitasLain', [])
    json_kPengurusPemilik = json_perusahaan.get('kelompokPengurusPemilik', None)

    # 50+ lines of processing (nearly identical)
```

### AFTER (Single Reusable Function)
```python
class DebtorDataExtractor:
    @staticmethod
    def extract_from_data(data):
        """Extract debtor data (individual or perusahaan) - same logic for both"""

        if 'individual' in data and data['individual'].get('posisiDataTerakhir'):
            entity_data = data['individual']
            entity_type = 'individual'
        elif 'perusahaan' in data and data['perusahaan'].get('posisiDataTerakhir'):
            entity_data = data['perusahaan']
            entity_type = 'perusahaan'
        else:
            raise ValidationError("No valid individual or perusahaan data found")

        extracted = {
            'entity_type': entity_type,
            'entity_data': entity_data,
            'search_params': entity_data.get('parameterPencarian', {}),
            'debtor_data': entity_data.get('dataPokokDebitur', []),
            'facility_summary': entity_data.get('ringkasanFasilitas', {}),
            'facilities': DebtorDataExtractor._extract_facilities(entity_data),
            'management': entity_data.get('kelompokPengurusPemilik') if entity_type == 'perusahaan' else None,
            'nomor_laporan': entity_data.get('nomorLaporan')
        }

        return extracted

    @staticmethod
    def _extract_facilities(entity_data):
        """Extract all facility types"""
        fasilitas = entity_data.get('fasilitas', {})
        return {
            'kreditPembiayaan': fasilitas.get('kreditPembiayan', []),
            'lc': fasilitas.get('lc', []),
            'garansi': fasilitas.get('garansiYgDiberikan', []),
            'fasilitasLain': fasilitas.get('fasilitasLain', []),
            'suratBerharga': fasilitas.get('suratBerharga', [])
        }


# Usage in main function:
debtor = DebtorDataExtractor.extract_from_data(data)

# Now both individual and perusahaan use the same processing pipeline
process_debtor_entity(conn, debtor, metadata)
```

**Benefits:**
- Single source of truth for extraction logic
- No duplication between individual and perusahaan processing
- Easy to add new facility types
- Easier to maintain and test

---

## Example 3: Database Operations Repetition

### BEFORE (Duplicated Pattern)
```python
# Pattern repeated 30+ times with slight variations
if json_fKreditPembiayan:
    for item in json_fKreditPembiayan:
        item_clean = clean_data_for_sql(pd.DataFrame([item])).to_dict('records')[0]
        insert_data(cur, "slik_fasilitas_kredit_pembiayaan", item_clean, columns_to_remove, extra_columns=extra)

    uploaded_data_6 = pd.DataFrame(json_fKreditPembiayan)
    uploaded_data_6.drop(columns=[col for col in columns_to_remove if col in uploaded_data_6.columns], inplace=True)
    if len(uploaded_data_6) > 0:
        uploaded_data_6 = uploaded_data_6.assign(**{'urutanFile': idx})
    list_uploaded_data_6.append(uploaded_data_6)

# Similar block for LC
if json_fLC:
    for item in json_fLC:
        item_clean = clean_data_for_sql(pd.DataFrame([item])).to_dict('records')[0]
        insert_data(cur, "slik_fasilitas_lc", item_clean, columns_to_remove, extra_columns=extra)
    # ... similar logic

# Similar block for Garansi
if json_fGaransi:
    for item in json_fGaransi:
        item_clean = clean_data_for_sql(pd.DataFrame([item])).to_dict('records')[0]
        insert_data(cur, "slik_fasilitas_garansi", item_clean, columns_to_remove, extra_columns=extra)
    # ... similar logic
```

### AFTER (Generic Handler)
```python
class FacilityDataProcessor:
    """Process any facility type with consistent logic"""

    FACILITY_CONFIG = {
        'kreditPembiayaan': {
            'table': 'slik_fasilitas_kredit_pembiayaan',
            'list_key': 'list_uploaded_data_6'
        },
        'lc': {
            'table': 'slik_fasilitas_lc',
            'list_key': 'list_uploaded_data_7'
        },
        'garansi': {
            'table': 'slik_fasilitas_garansi',
            'list_key': 'list_uploaded_data_8'
        },
        'fasilitasLain': {
            'table': 'slik_fasilitas_lainnya',
            'list_key': 'list_uploaded_data_9'
        },
        'suratBerharga': {
            'table': 'slik_fasilitas_surat_berharga',
            'list_key': 'list_uploaded_data_10'
        }
    }

    @staticmethod
    def process_facility(cur, facility_type, facility_data, extra_columns,
                        columns_to_remove, urutan_file):
        """Process single facility type"""

        if not facility_data:
            return None

        config = FacilityDataProcessor.FACILITY_CONFIG.get(facility_type)
        if not config:
            raise ValueError(f"Unknown facility type: {facility_type}")

        # Insert individual items
        for item in facility_data:
            item_clean = clean_data_for_sql(pd.DataFrame([item])).to_dict('records')[0]
            insert_data(cur, config['table'], item_clean, columns_to_remove,
                       extra_columns=extra_columns)

        # Prepare batch data
        df = pd.DataFrame(facility_data)
        df.drop(columns=[col for col in columns_to_remove if col in df.columns],
               inplace=True)
        if len(df) > 0:
            df['urutanFile'] = urutan_file

        return df


# Usage in main function:
for facility_type, facility_data in debtor['facilities'].items():
    df = FacilityDataProcessor.process_facility(
        cur=conn.cursor(),
        facility_type=facility_type,
        facility_data=facility_data,
        extra_columns=metadata.to_dict(),
        columns_to_remove=COLUMNS_TO_REMOVE,
        urutan_file=idx
    )

    if df is not None and len(df) > 0:
        facility_results[facility_type] = df
```

**Benefits:**
- Single implementation for all facility types
- Configuration-driven (easy to add new facilities)
- Consistent error handling
- Reduced code lines from 200+ to 50

---

## Example 4: Active vs. Closed Facility Processing

### BEFORE (Massive Duplication)
```python
# Active Facility Processing (~100 lines)
if not active_fKP.empty:
    columns = [
        'namaDebitur', 'npwp', 'alamat', 'ljkKet',
        'jenisKreditPembiayaanKet', 'jenisPenggunaanKet', 'plafon',
        'bakiDebet', 'tunggakanPokok', 'tunggakanBunga', 'denda',
        'jumlahHariTunggakan', 'kualitas', 'kualitasKet', 'tahunBulan24', 'urutanFile'
    ]
    # ... 50+ lines of column handling, filtering, metadata addition
    active_facility_1 = active_fKP[available_columns].copy()
    active_facility_1 = clean_data_for_sql(active_facility_1)
    active_facility_1['periodeData'] = json_posisiDataTerakhir
    # ... more metadata columns
    # Insert to database
    # Create summary data
    # Rename columns for display
    # ... 50+ more lines

# Closed Facility Processing (~100 lines)
closed_fKP = merged_fKP[merged_fKP['kondisi'].isin(['01', '02', '04', '05', '06', '07', '08', '09', '12', '17'])]
columns_closed = [...]  # Nearly identical list
# ... 100+ lines nearly identical to active facility processing
closed_facility_1 = closed_fKP[available_columns_closed].copy()
# ... rest is almost identical to active processing
```

### AFTER (Generic Facility Processor)
```python
class FacilityStatusProcessor:
    """Process active or closed facilities with consistent logic"""

    CONDITION_GROUPS = {
        'active': ['00', '03', '13', '16'],
        'closed': ['01', '02', '04', '05', '06', '07', '08', '09', '12', '17']
    }

    REQUIRED_COLUMNS = [
        'namaDebitur', 'npwp', 'alamat', 'ljkKet',
        'jenisKreditPembiayaanKet', 'jenisPenggunaanKet', 'plafon',
        'bakiDebet', 'tunggakanPokok', 'tunggakanBunga', 'denda',
        'jumlahHariTunggakan', 'kualitas', 'kualitasKet', 'tahunBulan24', 'urutanFile'
    ]

    @staticmethod
    def process(cur, merged_data, facility_type, status, extra_columns,
                nomor_laporan=None):
        """
        Process facilities by status (active/closed)

        Args:
            merged_data: Merged dataframe with facility data
            facility_type: 'kreditPembiayaan', 'lc', etc.
            status: 'active' or 'closed'
            extra_columns: Metadata to add
            nomor_laporan: For summary insertion
        """

        conditions = FacilityStatusProcessor.CONDITION_GROUPS[status]
        filtered_df = merged_data[merged_data['kondisi'].isin(conditions)]

        if filtered_df.empty:
            return None

        # Process consistently for both active and closed
        result_df = FacilityStatusProcessor._prepare_dataframe(
            filtered_df, facility_type
        )

        # Add metadata
        for col, val in extra_columns.items():
            result_df[col] = val

        # Insert to database
        table_name = FacilityStatusProcessor._get_table_name(facility_type, status)
        FacilityStatusProcessor._insert_to_db(cur, table_name, result_df)

        # Add to summary if active
        if status == 'active' and nomor_laporan:
            FacilityStatusProcessor._insert_summary(cur, result_df, facility_type,
                                                    nomor_laporan, extra_columns)

        return result_df

    @staticmethod
    def _prepare_dataframe(df, facility_type):
        """Prepare DataFrame with required columns"""
        available_cols = [col for col in FacilityStatusProcessor.REQUIRED_COLUMNS
                         if col in df.columns]
        return df[available_cols].copy()

    @staticmethod
    def _get_table_name(facility_type, status):
        """Get target table name"""
        mapping = {
            ('kreditPembiayaan', 'active'): 'slik_fasilitas_aktif_kredit_pembiayaan',
            ('kreditPembiayaan', 'closed'): 'slik_fasilitas_lunas_kredit_pembiayaan',
            ('lc', 'active'): 'slik_fasilitas_aktif_lc',
            ('lc', 'closed'): 'slik_fasilitas_lunas_lc',
            # ... etc
        }
        return mapping.get((facility_type, status))

    @staticmethod
    def _insert_to_db(cur, table_name, df):
        """Insert DataFrame to database"""
        columns = ', '.join(df.columns)
        placeholders = ', '.join(['?'] * len(df.columns))
        query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
        data = list(df.itertuples(index=False, name=None))
        cur.executemany(query, data)


# Usage:
merged_data = merge_facility_data(...)

# Active facilities
active_df = FacilityStatusProcessor.process(
    cur, merged_data, 'kreditPembiayaan', 'active',
    extra_columns=metadata, nomor_laporan=nomor_laporan
)

# Closed facilities
closed_df = FacilityStatusProcessor.process(
    cur, merged_data, 'kreditPembiayaan', 'closed',
    extra_columns=metadata
)
```

**Benefits:**
- ~200 lines of duplication becomes 1 generic function
- Single source of truth for active/closed logic
- Configuration-driven table mapping
- Easy to add new facility types

---

## Example 5: Main Function Simplification

### BEFORE (Nested Hell)
```python
def process_uploaded_files(task_id, files, uploaded_files, user_info, uploaded_at):
    # ... 100+ lines of initialization

    try:
        conn = get_db_connection()

        for idx, uploaded_file in enumerate(uploaded_files, start=1):
            progress = 10 + int(70 * (idx / total_files))
            if task_id in task_progress:
                task_progress[task_id]['progress'] = progress

            filename = uploaded_file.filename

            # Validation (20 lines)
            if not filename.lower().endswith('.txt'):
                # ... error handling

            if uploaded_file.mimetype != 'text/plain':
                # ... error handling

            if uploaded_file:
                try:
                    # Encoding (30 lines)
                    encodings = ['utf-8', 'utf-16', 'latin-1', 'ascii']
                    content = None
                    file_content = uploaded_file.stream.read()

                    for encoding in encodings:
                        try:
                            uncleaned_content = file_content.decode(encoding, errors='ignore').strip()
                            content = re.sub(r'[^\x20-\x7E\t\r\n]', '', uncleaned_content)
                            break
                        except (UnicodeDecodeError, LookupError):
                            continue

                    if content is None or len(content) == 0:
                        # ... error handling

                    # JSON parsing (10 lines)
                    try:
                        data = json.loads(content)
                    except json.JSONDecodeError as e:
                        # ... error handling

                    # Header processing (40 lines)
                    json_header = data['header']
                    if json_header:
                        try:
                            filtered_item = {k: v for k, v in json_header.items() if k not in columns_to_remove}
                            # ... build query, execute
                            cur.execute(query, all_values)
                        except Exception as e:
                            # ... error handling

                    # Data extraction (20 lines)
                    if 'individual' in data and isinstance(data['individual'], dict) and data['individual'].get('posisiDataTerakhir'):
                        # ... extract data
                    elif 'perusahaan' in data and isinstance(data['perusahaan'], dict) and data['perusahaan'].get('posisiDataTerakhir'):
                        # ... extract data (duplicate)

                    # Individual processing (150 lines)
                    if 'individual' in data:
                        json_individual = data['individual']
                        # ... 150 lines of processing

                    # Perusahaan processing (150 lines)
                    elif 'perusahaan' in data:
                        json_perusahaan = data['perusahaan']
                        # ... 150 lines of processing (nearly identical)

                except Exception as e:
                    # ... error handling

        # Final commit and response (20 lines)
        conn.commit()
        return success_response()

    except Exception as e:
        # ... generic error handling
```

### AFTER (Clean & Readable)
```python
def process_uploaded_files(task_id, files, uploaded_files, user_info, uploaded_at):
    """
    Process uploaded files and insert into database.

    Args:
        task_id: Unique task identifier
        files: File metadata
        uploaded_files: List of werkzeug FileStorage objects
        user_info: User metadata (username, nama_file, etc.)
        uploaded_at: Upload timestamp

    Returns:
        dict: {list_table_data: [...]} on success
        dict: {error: True, message: "..."} on failure
    """

    metadata = build_metadata(
        user_info, current_datetime,
        total_files=len(uploaded_files)
    )

    try:
        conn = get_db_connection()

        for idx, uploaded_file in enumerate(uploaded_files, start=1):
            result = process_single_file(
                conn=conn,
                uploaded_file=uploaded_file,
                metadata=metadata,
                file_index=idx,
                total_files=len(uploaded_files),
                task_id=task_id
            )

            if not result['success']:
                return format_error_response(result['error'])

        conn.commit()
        update_task_progress(task_id, 100, 'completed')

        return format_success_response(metadata)

    except Exception as e:
        handle_fatal_error(task_id, e)


def process_single_file(conn, uploaded_file, metadata, file_index, total_files, task_id):
    """
    Process a single uploaded file.

    Returns:
        dict: {success: True, data: {...}} or {success: False, error: "..."}
    """

    try:
        # Validate file
        FileValidator.validate_file(uploaded_file)
        update_progress(task_id, 20)

        # Decode content
        content = FileValidator.decode_file(uploaded_file)
        update_progress(task_id, 30)

        # Parse JSON
        data = FileValidator.parse_json(content)
        update_progress(task_id, 40)

        # Extract and validate header
        header = extract_header(data)
        nomor_laporan = insert_header(conn, header, metadata)
        update_progress(task_id, 50)

        # Extract debtor data
        debtor = DebtorDataExtractor.extract_from_data(data)
        update_progress(task_id, 60)

        # Process debtor entity
        process_debtor_entity(conn, debtor, metadata, nomor_laporan)
        update_progress(task_id, 80)

        # Process facilities
        process_facilities(conn, debtor, metadata, file_index)
        update_progress(task_id, 90)

        return {'success': True}

    except ValidationError as e:
        return {'success': False, 'error': {'type': 'validation', 'message': str(e)}}
    except EncodingError as e:
        return {'success': False, 'error': {'type': 'encoding', 'message': str(e)}}
    except JSONError as e:
        return {'success': False, 'error': {'type': 'json', 'message': str(e)}}
    except Exception as e:
        return {'success': False, 'error': {'type': 'system', 'message': str(e)}}
```

**Benefits:**
- Main function now reads like pseudocode (15 lines instead of 1610)
- Each step is clear and testable independently
- Error handling is specific and informative
- Easy to understand data flow
- Progress tracking is clean

---

## Summary of Improvements

| Issue | Lines | Solution | New Lines | Savings |
|-------|-------|----------|-----------|---------|
| Validation duplication | 20 | FileValidator class | 40 | Extracted |
| Parsing logic | 30 | Parser class | 25 | -5 lines |
| Data extraction duplication | 40 | DebtorDataExtractor | 30 | -10 lines |
| Facility processing (5x) | 150 | FacilityDataProcessor | 40 | -110 lines |
| Active/Closed duplication (5x) | 500 | FacilityStatusProcessor | 80 | -420 lines |
| Main function | 1610 | Modular helpers | 100 | -1510 lines |
| **TOTAL** | **2350** | **Modular approach** | **315** | **-2035 lines** |

**Result:** From 1610+ lines → 100 lines main function + 200 helper lines = cleaner, testable code

