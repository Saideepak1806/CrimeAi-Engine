from models import db
from models.user import User

class AuthService:
    @staticmethod
    def register_user(username, password):
        if not username or not password:
            return None, "Username and password are required"
            
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            return None, "Username already exists"
            
        try:
            user = User(username=username)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            return user, None
        except Exception as e:
            db.session.rollback()
            return None, f"Database error: {str(e)}"
            
    @staticmethod
    def authenticate_user(username, password):
        if not username or not password:
            return None, "Username and password are required"
            
        user = User.query.filter_by(username=username).first()
        if not user or not user.check_password(password):
            return None, "Invalid username or password"
            
        return user, None
        
    @staticmethod
    def get_user_by_id(user_id):
        return User.query.get(user_id)
