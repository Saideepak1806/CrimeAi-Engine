from flask import Blueprint, request, render_template, redirect, url_for, flash, session, g
from functools import wraps
from services.auth_service import AuthService

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

@auth_bp.before_app_request
def load_logged_in_user():
    user_id = session.get('user_id')
    if user_id is None:
        g.user = None
    else:
        g.user = AuthService.get_user_by_id(user_id)

@auth_bp.route('/signup', methods=['GET', 'POST'])
def signup():
    if g.user:
        return redirect(url_for('datasets.list_datasets'))
        
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        user, error = AuthService.register_user(username, password)
        if error:
            flash(error, "danger")
        else:
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for('auth.login'))
            
    return render_template('auth/signup.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if g.user:
        return redirect(url_for('datasets.list_datasets'))
        
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        user, error = AuthService.authenticate_user(username, password)
        if error:
            flash(error, "danger")
        else:
            session.clear()
            session['user_id'] = user.id
            flash(f"Welcome back, {user.username}!", "success")
            return redirect(url_for('datasets.list_datasets'))
            
    return render_template('auth/login.html')

@auth_bp.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for('auth.login'))
