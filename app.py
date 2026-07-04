import os
from flask import Flask
from config import Config
from models import db

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # Initialize Extensions
    db.init_app(app)
    
    # Ensure directories exist
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.config['TRAINED_MODELS_FOLDER'], exist_ok=True)
    os.makedirs(app.config['REPORTS_FOLDER'], exist_ok=True)
    os.makedirs(os.path.join(app.config['BASE_DIR'], 'database'), exist_ok=True)
    
    # Register Blueprints
    from routes.auth import auth_bp
    from routes.datasets import datasets_bp
    from routes.analytics import analytics_bp
    from routes.prediction import prediction_bp
    from routes.dashboard import dashboard_bp
    
    app.register_blueprint(auth_bp)
    app.register_blueprint(datasets_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(prediction_bp)
    app.register_blueprint(dashboard_bp)
    
    from flask import redirect, url_for, session
    @app.route('/')
    def index():
        if 'user_id' in session:
            return redirect(url_for('dashboard_bp.dashboard'))
        return redirect(url_for('auth.login'))
        
    return app

if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        from models.user import User
        from models.dataset import Dataset, TrainedModel
        db.create_all()
    app.run(debug=True, port=5000)
