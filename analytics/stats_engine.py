import pandas as pd
import numpy as np

class StatsEngine:
    @staticmethod
    def get_basic_analytics(file_path, mapping):
        """
        Compute basic analytics from the CSV.
        mapping: dict containing 'date_col', 'category_col', 'region_col', 'lat_col', 'lng_col'
        """
        df = pd.read_csv(file_path)
        
        date_col = mapping.get('date_col')
        category_col = mapping.get('category_col')
        region_col = mapping.get('region_col')
        lat_col = mapping.get('lat_col')
        lng_col = mapping.get('lng_col')
        
        results = {
            'total_incidents': len(df),
            'category_distribution': {},
            'region_distribution': {},
            'monthly_trend': {},
            'yearly_trend': {},
            'day_of_week_distribution': {},
            'hourly_distribution': {},
            'statistical_summary': {}
        }
        
        # 1. Category Distribution
        if category_col and category_col in df.columns:
            cat_counts = df[category_col].fillna('Unknown').value_counts().head(20)
            results['category_distribution'] = {
                str(k): {'count': int(v), 'percentage': round((int(v) / len(df)) * 100, 2)}
                for k, v in cat_counts.items()
            }
            
        # 2. Region-wise Analysis
        if region_col and region_col in df.columns:
            region_counts = df[region_col].fillna('Unknown').value_counts().head(20)
            results['region_distribution'] = {
                str(k): {'count': int(v), 'percentage': round((int(v) / len(df)) * 100, 2)}
                for k, v in region_counts.items()
            }
            
        # 3. Parse Dates for Trends
        if date_col and date_col in df.columns:
            dates = pd.to_datetime(df[date_col], errors='coerce')
            valid_dates = dates.dropna()
            
            if not valid_dates.empty:
                # Monthly Trend (grouped by YYYY-MM)
                monthly = valid_dates.dt.to_period('M').value_counts().sort_index()
                results['monthly_trend'] = {str(k): int(v) for k, v in monthly.items()}
                
                # Yearly Trend (grouped by YYYY)
                yearly = valid_dates.dt.year.value_counts().sort_index()
                results['yearly_trend'] = {str(k): int(v) for k, v in yearly.items()}
                
                # Day of Week Distribution
                dow = valid_dates.dt.day_name().value_counts()
                results['day_of_week_distribution'] = {str(k): int(v) for k, v in dow.items()}
                
                # Hourly Distribution
                hours = valid_dates.dt.hour
                hourly = hours.value_counts().sort_index()
                results['hourly_distribution'] = {int(k): int(v) for k, v in hourly.items()}
                    
        # 4. Statistical Summary (for numerical columns)
        numeric_cols = df.select_dtypes(include=['number']).columns
        summary_dict = {}
        for col in numeric_cols:
            if col in [lat_col, lng_col]:
                continue
            desc = df[col].describe()
            summary_dict[col] = {
                'count': int(desc.get('count', 0)),
                'mean': float(desc.get('mean', 0)) if not pd.isna(desc.get('mean')) else 0.0,
                'std': float(desc.get('std', 0)) if not pd.isna(desc.get('std')) else 0.0,
                'min': float(desc.get('min', 0)) if not pd.isna(desc.get('min')) else 0.0,
                'max': float(desc.get('max', 0)) if not pd.isna(desc.get('max')) else 0.0
            }
        results['statistical_summary'] = summary_dict
        
        return results
