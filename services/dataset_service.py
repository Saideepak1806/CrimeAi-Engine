import os
import json
import pandas as pd
from werkzeug.utils import secure_filename
from models import db
from models.dataset import Dataset, TrainedModel
from utils.file_utils import validate_csv, detect_crime_columns

class DatasetService:
    @staticmethod
    def get_user_datasets(user_id):
        return Dataset.query.filter_by(uploaded_by=user_id).order_by(Dataset.uploaded_at.desc()).all()
        
    @staticmethod
    def get_dataset_by_id(dataset_id, user_id):
        return Dataset.query.filter_by(id=dataset_id, uploaded_by=user_id).first()
        
    @staticmethod
    def save_dataset(file, original_name, user_id, upload_folder):
        if not file:
            return None, "No file provided"
            
        filename = secure_filename(original_name)
        import time
        unique_filename = f"{user_id}_{int(time.time())}_{filename}"
        file_path = os.path.join(upload_folder, unique_filename)
        
        try:
            os.makedirs(upload_folder, exist_ok=True)
            file.save(file_path)
            
            success, result = validate_csv(file_path)
            if not success:
                if os.path.exists(file_path):
                    os.remove(file_path)
                return None, result
                
            df = result
            row_count = int(df.shape[0])
            column_count = int(df.shape[1])
            
            cols_info = []
            for col in df.columns:
                dtype = str(df[col].dtype)
                missing_count = int(df[col].isna().sum())
                unique_count = int(df[col].nunique())
                cols_info.append({
                    'name': col,
                    'type': dtype,
                    'missing': missing_count,
                    'unique': unique_count
                })
                
            detected_cols = detect_crime_columns(df)
            
            summary = {
                'row_count': row_count,
                'column_count': column_count,
                'detected_columns': detected_cols,
                'duplicate_rows': int(df.duplicated().sum()),
                'columns': cols_info
            }
            
            dataset = Dataset(
                filename=unique_filename,
                original_name=original_name,
                file_path=file_path,
                row_count=row_count,
                column_count=column_count,
                uploaded_by=user_id
            )
            dataset.set_columns(cols_info)
            dataset.set_summary(summary)
            
            db.session.add(dataset)
            db.session.commit()
            
            return dataset, None
            
        except Exception as e:
            if os.path.exists(file_path):
                os.remove(file_path)
            db.session.rollback()
            return None, f"Failed to save dataset: {str(e)}"

    @staticmethod
    def delete_dataset(dataset_id, user_id):
        dataset = Dataset.query.filter_by(id=dataset_id, uploaded_by=user_id).first()
        if not dataset:
            return False, "Dataset not found"
            
        try:
            if os.path.exists(dataset.file_path):
                os.remove(dataset.file_path)
                
            for model in dataset.trained_models:
                if os.path.exists(model.file_path):
                    os.remove(model.file_path)
            
            db.session.delete(dataset)
            db.session.commit()
            return True, None
        except Exception as e:
            db.session.rollback()
            return False, f"Failed to delete dataset: {str(e)}"
            
    @staticmethod
    def rename_dataset(dataset_id, new_name, user_id):
        if not new_name.lower().endswith('.csv'):
            new_name += '.csv'
            
        dataset = Dataset.query.filter_by(id=dataset_id, uploaded_by=user_id).first()
        if not dataset:
            return False, "Dataset not found"
            
        try:
            dataset.original_name = new_name
            db.session.commit()
            return True, None
        except Exception as e:
            db.session.rollback()
            return False, f"Failed to rename dataset: {str(e)}"

    @staticmethod
    def clean_dataset(dataset_id, options, user_id):
        dataset = Dataset.query.filter_by(id=dataset_id, uploaded_by=user_id).first()
        if not dataset:
            return False, "Dataset not found"
            
        try:
            df = pd.read_csv(dataset.file_path)
            
            # 1. Remove duplicates
            if options.get('remove_duplicates', False):
                df.drop_duplicates(inplace=True)
                
            # 2. Handle missing numeric values
            num_strat = options.get('missing_numeric_strategy', 'none')
            num_cols = df.select_dtypes(include=['number']).columns
            
            if num_strat == 'drop':
                df.dropna(subset=num_cols, inplace=True)
            elif num_strat in ['mean', 'median', 'mode']:
                for col in num_cols:
                    if df[col].isna().sum() > 0:
                        if num_strat == 'mean':
                            fill_val = df[col].mean()
                        elif num_strat == 'median':
                            fill_val = df[col].median()
                        else:
                            mode_val = df[col].mode()
                            fill_val = mode_val[0] if not mode_val.empty else 0
                        df[col].fillna(fill_val, inplace=True)
                        
            # 3. Handle missing categorical values
            cat_strat = options.get('missing_categorical_strategy', 'none')
            cat_cols = df.select_dtypes(exclude=['number']).columns
            
            if cat_strat == 'drop':
                df.dropna(subset=cat_cols, inplace=True)
            elif cat_strat == 'mode':
                for col in cat_cols:
                    if df[col].isna().sum() > 0:
                        mode_val = df[col].mode()
                        if not mode_val.empty:
                            df[col].fillna(mode_val[0], inplace=True)
            elif cat_strat == 'placeholder':
                placeholder = options.get('placeholder_value', 'Unknown')
                for col in cat_cols:
                    if df[col].isna().sum() > 0:
                        df[col].fillna(placeholder, inplace=True)
            
            df.to_csv(dataset.file_path, index=False)
            
            row_count = int(df.shape[0])
            column_count = int(df.shape[1])
            
            cols_info = []
            for col in df.columns:
                dtype = str(df[col].dtype)
                missing_count = int(df[col].isna().sum())
                unique_count = int(df[col].nunique())
                cols_info.append({
                    'name': col,
                    'type': dtype,
                    'missing': missing_count,
                    'unique': unique_count
                })
                
            summary = dataset.get_summary()
            summary['row_count'] = row_count
            summary['column_count'] = column_count
            summary['duplicate_rows'] = int(df.duplicated().sum())
            summary['columns'] = cols_info
            
            dataset.row_count = row_count
            dataset.column_count = column_count
            dataset.is_cleaned = True
            dataset.set_columns(cols_info)
            dataset.set_summary(summary)
            
            db.session.commit()
            return True, None
            
        except Exception as e:
            db.session.rollback()
            return False, f"Failed to clean dataset: {str(e)}"

    @staticmethod
    def merge_datasets(dataset_ids, merge_column, new_name, user_id, upload_folder):
        if not dataset_ids or len(dataset_ids) < 2:
            return None, "At least two datasets are required to merge."
            
        datasets = Dataset.query.filter(Dataset.id.in_(dataset_ids), Dataset.uploaded_by == user_id).all()
        if len(datasets) != len(dataset_ids):
            return None, "One or more selected datasets were not found."
            
        try:
            df_merged = pd.read_csv(datasets[0].file_path)
            
            if merge_column not in df_merged.columns:
                return None, f"Merge column '{merge_column}' not found in dataset '{datasets[0].original_name}'"
                
            for ds in datasets[1:]:
                df_next = pd.read_csv(ds.file_path)
                if merge_column not in df_next.columns:
                    return None, f"Merge column '{merge_column}' not found in dataset '{ds.original_name}'"
                df_merged = pd.merge(df_merged, df_next, on=merge_column, how='outer')
                
            import time
            filename = secure_filename(new_name)
            if not filename.lower().endswith('.csv'):
                filename += '.csv'
            unique_filename = f"{user_id}_merged_{int(time.time())}_{filename}"
            file_path = os.path.join(upload_folder, unique_filename)
            
            df_merged.to_csv(file_path, index=False)
            
            row_count = int(df_merged.shape[0])
            column_count = int(df_merged.shape[1])
            
            cols_info = []
            for col in df_merged.columns:
                dtype = str(df_merged[col].dtype)
                missing_count = int(df_merged[col].isna().sum())
                unique_count = int(df_merged[col].nunique())
                cols_info.append({
                    'name': col,
                    'type': dtype,
                    'missing': missing_count,
                    'unique': unique_count
                })
                
            detected_cols = detect_crime_columns(df_merged)
            
            summary = {
                'row_count': row_count,
                'column_count': column_count,
                'detected_columns': detected_cols,
                'duplicate_rows': int(df_merged.duplicated().sum()),
                'columns': cols_info
            }
            
            merged_dataset = Dataset(
                filename=unique_filename,
                original_name=new_name if new_name.lower().endswith('.csv') else new_name + '.csv',
                file_path=file_path,
                row_count=row_count,
                column_count=column_count,
                uploaded_by=user_id,
                is_merged=True,
                parent_ids=",".join(map(str, dataset_ids))
            )
            merged_dataset.set_columns(cols_info)
            merged_dataset.set_summary(summary)
            
            db.session.add(merged_dataset)
            db.session.commit()
            
            return merged_dataset, None
            
        except Exception as e:
            db.session.rollback()
            return None, f"An error occurred while merging datasets: {str(e)}"
            
    @staticmethod
    def compare_datasets(dataset_ids, user_id):
        if not dataset_ids or len(dataset_ids) < 2:
            return None, "At least two datasets are required to compare."
            
        datasets = Dataset.query.filter(Dataset.id.in_(dataset_ids), Dataset.uploaded_by == user_id).all()
        if len(datasets) != len(dataset_ids):
            return None, "One or more datasets not found."
            
        comparison = []
        for ds in datasets:
            summary = ds.get_summary()
            comparison.append({
                'id': ds.id,
                'name': ds.original_name,
                'uploaded_at': ds.uploaded_at.strftime('%Y-%m-%d %H:%M:%S'),
                'row_count': ds.row_count,
                'column_count': ds.column_count,
                'duplicate_rows': summary.get('duplicate_rows', 0),
                'columns': [c['name'] for c in ds.get_columns()],
                'missing_counts': {c['name']: c['missing'] for c in ds.get_columns() if c['missing'] > 0}
            })
            
        return comparison, None
