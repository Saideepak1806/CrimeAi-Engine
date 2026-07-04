import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev_secret_key_for_crime_ai_123!')
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    
    # Database
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(BASE_DIR, 'database', 'db.sqlite')}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Uploads
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    ALLOWED_EXTENSIONS = {'csv'}
    MAX_CONTENT_LENGTH = 32 * 1024 * 1024  # 32 MB limit
    
    # Model storage
    TRAINED_MODELS_FOLDER = os.path.join(BASE_DIR, 'trained_models')
    
    # Reports storage
    REPORTS_FOLDER = os.path.join(BASE_DIR, 'reports')
