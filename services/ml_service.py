import os
import json
import joblib
import pandas as pd
import numpy as np
from datetime import datetime
from models import db
from models.dataset import Dataset, TrainedModel
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.decomposition import PCA
from sklearn.naive_bayes import GaussianNB
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.cluster import KMeans
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix

class MLService:
    @staticmethod
    def get_trained_models(dataset_id):
        return TrainedModel.query.filter_by(dataset_id=dataset_id).all()
        
    @staticmethod
    def train_model(dataset_id, model_type, options, user_id, models_folder):
        """
        Trains a model of model_type ('Naive Bayes', 'Logistic Regression', 'Random Forest', 'K-Means')
        on the dataset_id.
        """
        dataset = Dataset.query.filter_by(id=dataset_id, uploaded_by=user_id).first()
        if not dataset:
            return None, "Dataset not found"
            
        summary = dataset.get_summary()
        mapping = summary.get('detected_columns', {})
        
        try:
            df = pd.read_csv(dataset.file_path)
        except Exception as e:
            return None, f"Failed to read dataset file: {str(e)}"
            
        if df.empty:
            return None, "The dataset is empty."
            
        os.makedirs(models_folder, exist_ok=True)
        
        category_col = mapping.get('category_col')
        region_col = mapping.get('region_col')
        date_col = mapping.get('date_col')
        lat_col = mapping.get('lat_col')
        lng_col = mapping.get('lng_col')
        
        # 1. K-Means spatial hotspot clustering
        if model_type == 'K-Means':
            n_clusters = int(options.get('n_clusters', 5))
            
            cluster_cols = []
            if lat_col and lng_col and lat_col in df.columns and lng_col in df.columns:
                cluster_cols = [lat_col, lng_col]
            else:
                num_cols = df.select_dtypes(include=['number']).columns.tolist()
                cluster_cols = num_cols[:2]
                
            if len(cluster_cols) < 2:
                return None, "K-Means hotspot clustering requires at least 2 numerical columns (e.g. Latitude & Longitude)."
                
            X_cluster = df[cluster_cols].dropna()
            if X_cluster.shape[0] < n_clusters:
                return None, f"Dataset has fewer rows than the requested number of clusters ({n_clusters})."
                
            kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init='auto')
            kmeans.fit(X_cluster)
            
            centers = kmeans.cluster_centers_.tolist()
            labels = kmeans.labels_
            label_counts = pd.Series(labels).value_counts().to_dict()
            
            cluster_info = []
            for i in range(n_clusters):
                cluster_info.append({
                    'cluster_id': i,
                    'center': centers[i],
                    'count': int(label_counts.get(i, 0)),
                    'percentage': round((int(label_counts.get(i, 0)) / len(X_cluster)) * 100, 2)
                })
                
            model_filename = f"kmeans_{dataset_id}_{int(datetime.utcnow().timestamp())}.joblib"
            model_path = os.path.join(models_folder, model_filename)
            joblib.dump(kmeans, model_path)
            
            metrics = {
                'clusters': cluster_info,
                'columns_used': cluster_cols,
                'inertia': float(kmeans.inertia_)
            }
            
            trained_model = TrainedModel(
                dataset_id=dataset_id,
                model_type=model_type,
                file_path=model_path,
                target_column=None
            )
            trained_model.set_features(cluster_cols)
            trained_model.set_metrics(metrics)
            
            TrainedModel.query.filter_by(dataset_id=dataset_id, model_type=model_type).delete()
            db.session.add(trained_model)
            db.session.commit()
            
            return trained_model, None
            
        # 2. Classification Models
        if not category_col or category_col not in df.columns:
            return None, "A Crime Category column is required to train classification models."
            
        df_ml = df.copy()
        
        feature_cols = []
        if date_col and date_col in df_ml.columns:
            dates = pd.to_datetime(df_ml[date_col], errors='coerce')
            df_ml['ml_hour'] = dates.dt.hour.fillna(12).astype(int)
            df_ml['ml_day'] = dates.dt.dayofweek.fillna(0).astype(int)
            df_ml['ml_month'] = dates.dt.month.fillna(1).astype(int)
            feature_cols.extend(['ml_hour', 'ml_day', 'ml_month'])
            
        if lat_col and lng_col and lat_col in df_ml.columns and lng_col in df_ml.columns:
            df_ml['ml_lat'] = pd.to_numeric(df_ml[lat_col], errors='coerce').fillna(df_ml[lat_col].mean() if not df_ml[lat_col].isna().all() else 0.0)
            df_ml['ml_lng'] = pd.to_numeric(df_ml[lng_col], errors='coerce').fillna(df_ml[lng_col].mean() if not df_ml[lng_col].isna().all() else 0.0)
            feature_cols.extend(['ml_lat', 'ml_lng'])
            
        region_encoder = None
        region_mapping = {}
        if region_col and region_col in df_ml.columns:
            encoder = LabelEncoder()
            df_ml['ml_region_clean'] = df_ml[region_col].fillna('Unknown').astype(str)
            df_ml['ml_region'] = encoder.fit_transform(df_ml['ml_region_clean'])
            feature_cols.append('ml_region')
            region_encoder = encoder
            region_mapping = {str(c): int(i) for i, c in enumerate(encoder.classes_)}
            
        if not feature_cols:
            return None, "Not enough columns (Date, Location, or Region) to construct a feature matrix."
            
        category_encoder = LabelEncoder()
        df_ml['ml_target_clean'] = df_ml[category_col].fillna('Unknown').astype(str)
        
        unique_classes = df_ml['ml_target_clean'].nunique()
        if unique_classes < 2:
            return None, f"Classification requires at least 2 distinct crime categories. Found only {unique_classes}."
            
        y = category_encoder.fit_transform(df_ml['ml_target_clean'])
        category_classes = category_encoder.classes_.tolist()
        
        X = df_ml[feature_cols]
        
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        pca_model = None
        use_pca = options.get('use_pca', False)
        n_components = int(options.get('pca_components', 2))
        
        if use_pca and len(feature_cols) > n_components:
            pca_model = PCA(n_components=n_components, random_state=42)
            X_train = pca_model.fit_transform(X_train)
            X_test = pca_model.transform(X_test)
            
        if model_type == 'Naive Bayes':
            clf = GaussianNB()
        elif model_type == 'Logistic Regression':
            clf = LogisticRegression(max_iter=1000, random_state=42)
        elif model_type == 'Random Forest':
            clf = RandomForestClassifier(n_estimators=100, max_depth=12, random_state=42)
        else:
            return None, f"Unknown classification model type: {model_type}"
            
        clf.fit(X_train, y_train)
        
        y_pred = clf.predict(X_test)
        
        accuracy = float(accuracy_score(y_test, y_pred))
        precision_vals, recall_vals, f1_vals, _ = precision_recall_fscore_support(y_test, y_pred, average='weighted', zero_division=0)
        precision = float(precision_vals)
        recall = float(recall_vals)
        f1 = float(f1_vals)
        
        cm = confusion_matrix(y_test, y_pred)
        
        model_payload = {
            'classifier': clf,
            'feature_cols': feature_cols,
            'category_encoder': category_encoder,
            'region_encoder': region_encoder,
            'pca_model': pca_model,
            'use_pca': use_pca,
            'pca_components': n_components if use_pca else 0
        }
        
        model_filename = f"{model_type.lower().replace(' ', '_')}_{dataset_id}_{int(datetime.utcnow().timestamp())}.joblib"
        model_path = os.path.join(models_folder, model_filename)
        joblib.dump(model_payload, model_path)
        
        metrics = {
            'accuracy': accuracy,
            'precision': precision,
            'recall': recall,
            'f1_score': f1,
            'confusion_matrix': cm.tolist(),
            'category_classes': category_classes,
            'region_mapping': region_mapping
        }
        
        trained_model = TrainedModel(
            dataset_id=dataset_id,
            model_type=model_type,
            file_path=model_path,
            target_column=category_col
        )
        trained_model.set_features(feature_cols)
        trained_model.set_metrics(metrics)
        
        TrainedModel.query.filter_by(dataset_id=dataset_id, model_type=model_type).delete()
        db.session.add(trained_model)
        db.session.commit()
        
        return trained_model, None

    @staticmethod
    def predict(model_id, input_data, user_id):
        """
        Executes prediction on input_data using model_id.
        """
        model = TrainedModel.query.join(Dataset).filter(
            TrainedModel.id == model_id, 
            Dataset.uploaded_by == user_id
        ).first()
        
        if not model:
            return None, "Model not found."
            
        try:
            payload = joblib.load(model.file_path)
        except Exception as e:
            return None, f"Failed to load trained model payload: {str(e)}"
            
        clf = payload['classifier']
        feature_cols = payload['feature_cols']
        cat_encoder = payload['category_encoder']
        reg_encoder = payload['region_encoder']
        pca_model = payload['pca_model']
        use_pca = payload['use_pca']
        
        features_dict = {}
        if 'ml_hour' in feature_cols:
            features_dict['ml_hour'] = int(input_data.get('hour', 12))
        if 'ml_day' in feature_cols:
            features_dict['ml_day'] = int(input_data.get('day_of_week', 0))
        if 'ml_month' in feature_cols:
            features_dict['ml_month'] = int(input_data.get('month', 1))
        if 'ml_lat' in feature_cols:
            features_dict['ml_lat'] = float(input_data.get('latitude', 0.0))
        if 'ml_lng' in feature_cols:
            features_dict['ml_lng'] = float(input_data.get('longitude', 0.0))
        if 'ml_region' in feature_cols:
            region_str = str(input_data.get('region', 'Unknown'))
            try:
                region_val = int(reg_encoder.transform([region_str])[0])
            except Exception:
                region_val = 0
            features_dict['ml_region'] = region_val
            
        x_vec = np.array([[features_dict[col] for col in feature_cols]])
        
        if use_pca and pca_model:
            x_vec = pca_model.transform(x_vec)
            
        predicted_class_encoded = clf.predict(x_vec)[0]
        predicted_category = str(cat_encoder.inverse_transform([predicted_class_encoded])[0])
        
        probabilities = {}
        confidence = 1.0
        
        if hasattr(clf, 'predict_proba'):
            probs = clf.predict_proba(x_vec)[0]
            classes = cat_encoder.classes_
            for cl, pr in zip(classes, probs):
                probabilities[str(cl)] = round(float(pr), 4)
                
            confidence = float(probs[predicted_class_encoded])
            
        return {
            'predicted_category': predicted_category,
            'confidence_score': round(confidence, 4),
            'probabilities': probabilities,
            'feature_vector': features_dict
        }, None
