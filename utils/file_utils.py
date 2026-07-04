import os
import pandas as pd
import numpy as np
from werkzeug.utils import secure_filename

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() == 'csv'

def validate_csv(file_path):
    """
    Validates if a file is a valid CSV and can be read by pandas.
    Returns (success, dataframe_or_error_message)
    """
    try:
        # Read a small portion first or load fully if small
        df = pd.read_csv(file_path)
        if df.empty:
            return False, "The CSV file is empty."
        return True, df
    except pd.errors.EmptyDataError:
        return False, "The CSV file contains no data."
    except pd.errors.ParserError as e:
        return False, f"Failed to parse CSV. It may be malformed: {str(e)}"
    except Exception as e:
        return False, f"An unexpected error occurred reading the CSV file: {str(e)}"

def detect_crime_columns(df):
    """
    Analyze column names to auto-detect critical fields:
    - Date / Timestamp
    - Crime Type / Category
    - Region / Area
    - Latitude / Longitude
    """
    cols = [str(c) for c in df.columns]
    mapping = {
        'date_col': None,
        'category_col': None,
        'region_col': None,
        'lat_col': None,
        'lng_col': None
    }
    
    # Lowercase lists for search
    cols_lower = [c.lower() for c in cols]
    
    # 1. Date Col
    date_indicators = ['date', 'time', 'occurred', 'timestamp', 'datetime']
    for ind in date_indicators:
        for i, cl in enumerate(cols_lower):
            if ind in cl and mapping['date_col'] is None:
                mapping['date_col'] = cols[i]
                break
                
    # 2. Category Col
    cat_indicators = ['category', 'offense', 'crime', 'type', 'description', 'class', 'primary']
    for ind in cat_indicators:
        for i, cl in enumerate(cols_lower):
            if ind in cl and mapping['category_col'] is None:
                mapping['category_col'] = cols[i]
                break
                
    # 3. Region Col
    reg_indicators = ['region', 'district', 'area', 'beat', 'neighborhood', 'location', 'sector', 'ward', 'city']
    for ind in reg_indicators:
        for i, cl in enumerate(cols_lower):
            if ind in cl and 'latitude' not in cl and 'longitude' not in cl and 'lat' not in cl and 'lon' not in cl and mapping['region_col'] is None:
                mapping['region_col'] = cols[i]
                break
                
    # 4. Lat Col
    lat_indicators = ['latitude', 'lat', 'y_coord', 'y']
    for ind in lat_indicators:
        for i, cl in enumerate(cols_lower):
            if cl == ind or cl.startswith('lat') or 'lat' in cl:
                # verify if it is numeric
                try:
                    # check if the column can be converted to float
                    pd.to_numeric(df[cols[i]].dropna().head(10))
                    mapping['lat_col'] = cols[i]
                    break
                except Exception:
                    continue
        if mapping['lat_col']:
            break
            
    # 5. Lng Col
    lng_indicators = ['longitude', 'longitude', 'lng', 'lon', 'x_coord', 'x']
    for ind in lng_indicators:
        for i, cl in enumerate(cols_lower):
            if cl == ind or cl.startswith('lng') or cl.startswith('lon') or 'lon' in cl or 'lng' in cl:
                try:
                    pd.to_numeric(df[cols[i]].dropna().head(10))
                    mapping['lng_col'] = cols[i]
                    break
                except Exception:
                    continue
        if mapping['lng_col']:
            break
            
    # Fallbacks if none found
    if not mapping['date_col'] and len(cols) > 0:
        mapping['date_col'] = cols[0]
    if not mapping['category_col'] and len(cols) > 1:
        mapping['category_col'] = cols[1]
    if not mapping['region_col'] and len(cols) > 2:
        mapping['region_col'] = cols[2]
        
    return mapping
