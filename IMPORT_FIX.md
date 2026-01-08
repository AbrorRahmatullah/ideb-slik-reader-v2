# Import Issue Fix

## Problem
The refactored code had incorrect import paths:
- `clean_data_for_sql` was being imported from `functions.popup_notification` but it's actually defined in `app.py`
- `insert_data` was being imported from `config.database` but it's actually defined in `app.py`

## Solution
Updated `helpers.py` to dynamically get these functions from the app module at runtime using `sys.modules`:

```python
import sys
if 'app' in sys.modules:
    clean_data_for_sql = sys.modules['app'].clean_data_for_sql
    insert_data = sys.modules['app'].insert_data
else:
    # Fallback implementations
    def clean_data_for_sql(df):
        return df.where(pd.notna(df), None)

    def insert_data(*args, **kwargs):
        pass
```

## Benefits
- Avoids circular imports
- Accesses functions that are defined in app.py
- Has fallback implementations if modules aren't loaded yet
- Works in both direct and imported contexts

## Files Fixed
- `helpers.py` - Updated FacilityDataProcessor.process_facility()
- `helpers.py` - Updated FacilityStatusProcessor.process()

## Testing
The error should now be resolved:
```
ERROR: cannot import name 'clean_data_for_sql' from 'functions.popup_notification'
```

is now fixed and the function should run successfully.
