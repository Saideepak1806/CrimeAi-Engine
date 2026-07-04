from models import db
from datetime import datetime
import json

class Dataset(db.Model):
    __tablename__ = 'datasets'
    
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    original_name = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(512), nullable=False)
    row_count = db.Column(db.Integer, default=0)
    column_count = db.Column(db.Integer, default=0)
    columns_json = db.Column(db.Text, default='[]')
    summary_json = db.Column(db.Text, default='{}')
    uploaded_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_cleaned = db.Column(db.Boolean, default=False)
    is_merged = db.Column(db.Boolean, default=False)
    parent_ids = db.Column(db.String(255), nullable=True) # "id1,id2" if merged
    
    # Relationships
    trained_models = db.relationship('TrainedModel', backref='dataset', lazy=True, cascade="all, delete-orphan")
    
    def get_columns(self):
        try:
            return json.loads(self.columns_json)
        except Exception:
            return []
        
    def set_columns(self, cols):
        self.columns_json = json.dumps(cols)
        
    def get_summary(self):
        try:
            return json.loads(self.summary_json)
        except Exception:
            return {}
        
    def set_summary(self, summary):
        self.summary_json = json.dumps(summary)


class TrainedModel(db.Model):
    __tablename__ = 'trained_models'
    
    id = db.Column(db.Integer, primary_key=True)
    dataset_id = db.Column(db.Integer, db.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False)
    model_type = db.Column(db.String(100), nullable=False) # 'Naive Bayes', 'Logistic Regression', 'Random Forest', 'K-Means'
    file_path = db.Column(db.String(512), nullable=False)
    trained_at = db.Column(db.DateTime, default=datetime.utcnow)
    metrics_json = db.Column(db.Text, default='{}')
    features_json = db.Column(db.Text, default='[]')
    target_column = db.Column(db.String(255), nullable=True)
    
    def get_metrics(self):
        try:
            return json.loads(self.metrics_json)
        except Exception:
            return {}
        
    def set_metrics(self, metrics):
        self.metrics_json = json.dumps(metrics)
        
    def get_features(self):
        try:
            return json.loads(self.features_json)
        except Exception:
            return []
        
    def set_features(self, features):
        self.features_json = json.dumps(features)
