from flask import Blueprint, render_template, request, redirect, url_for, flash
from sqlalchemy.exc import IntegrityError
from . import db, login_limit
import os
import re
from .models import User
from functools import wraps
from flask_login import current_user

RECRUITER_DEMO_EMAIL = os.getenv('RECRUITER_DEMO_EMAIL', 'recruiter@demo.com')
RECRUITER_DEMO_KEY = os.getenv('RECRUITER_DEMO_KEY', 'DemoUser123!')

ADMIN_DEMO_EMAIL = os.getenv('ADMIN_DEMO_EMAIL', 'admin@demo.com')
ADMIN_DEMO_KEY = os.getenv('ADMIN_DEMO_KEY', 'AdminDemo123!')


MIN_PASSWORD_LENGTH = 8


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or getattr(current_user, 'role', None) != 'admin':
            flash('Admin access required.', 'error')
            return redirect(url_for('index'))
        return fn(*args, **kwargs)

    return wrapper

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        form = {
            'email': request.form.get('email', '').strip().lower(),
            'username': request.form.get('username', '').strip(),
            'password': request.form.get('password', ''),
            'confirm_password': request.form.get('confirm_password', ''),
            'terms': request.form.get('terms'),
        }

        errors = {}

        # Username validation
        if not form['username']:
            errors['username'] = '⚠ Username is required.'
        elif len(form['username']) < 3:
            errors['username'] = '⚠ Username must be at least 3 characters.'
        elif len(form['username']) > 30:
            errors['username'] = '⚠ Username must be 30 characters or fewer.'
        elif not re.match(r'^[a-zA-Z0-9_]+$', form['username']):
            errors['username'] = '⚠ Only letters, numbers, and underscores allowed.'

        # Email validation
        if not form['email']:
            errors['email'] = '⚠ Email address is required.'
        else:
            if not re.match(r'^[^\s@]+@[^\s@]+\.[^\s@]+$', form['email']):
                errors['email'] = '⚠ Please enter a valid email address.'

        # Password validation
        pw = form['password']
        if len(pw) < MIN_PASSWORD_LENGTH:
            errors['password'] = f'⚠ Password must be at least {MIN_PASSWORD_LENGTH} characters.'
        elif pw != form['confirm_password']:
            errors['confirm_password'] = '⚠ Passwords do not match.'

        # Terms must be checked
        if form.get('terms') not in ('on', 'true', '1'):
            errors['terms'] = '⚠ You must agree to the Terms of Service to continue.'

        # Uniqueness checks
        if 'email' not in errors and User.query.filter_by(email=form['email']).first():
            errors['email'] = '⚠ Email already exists. Please log in or use another email.'

        if 'username' not in errors and User.query.filter_by(username=form['username']).first():
            errors['username'] = '⚠ Username already taken. Choose another.'

        if errors:
            return render_template('register.html', errors=errors, form_data={'email': form['email'], 'username': form['username']})

        user = User(email=form['email'], username=form['username'], role='user')
        user.set_password(pw)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            errors['email'] = '⚠ Email already exists. Please log in or use another email.'
            return render_template('register.html', errors=errors, form_data={'email': form['email'], 'username': form['username']})

        flash('Registration successful. Please log in.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('register.html', errors={}, form_data={})


def _ensure_recruiter_account(email, candidate_key):
    if email != RECRUITER_DEMO_EMAIL or candidate_key != RECRUITER_DEMO_KEY:
        return
    demo_user = User.query.filter_by(email=RECRUITER_DEMO_EMAIL).first()
    if not demo_user:
        try:
            demo_user = User(
                email=RECRUITER_DEMO_EMAIL,
                username='RecruiterGuest',
                role='user'
            )
            demo_user.set_password(candidate_key)
            db.session.add(demo_user)
            db.session.commit()
        except Exception:
            db.session.rollback()
    elif not demo_user.check_password(candidate_key):
        try:
            demo_user.set_password(candidate_key)
            db.session.commit()
        except Exception:
            db.session.rollback()


def _too_many_tries(email):
    """The public demo logins have no limit, or anyone could lock them for everybody."""
    if email in (RECRUITER_DEMO_EMAIL, ADMIN_DEMO_EMAIL) or login_limit.may_try(email):
        return False
    flash('Too many attempts for this account. Please try again in 15 minutes.', 'error')
    return True


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    status = 200
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        key = request.form.get('password', '')

        if _too_many_tries(email):
            status = 429
        else:
            _ensure_recruiter_account(email, key)

            user = User.query.filter_by(email=email).first()
            if not user or not user.check_password(key):
                flash('Invalid email or password.', 'error')
                return redirect(url_for('auth.login'))

            from flask_login import login_user
            login_limit.forget(email)
            login_user(user)
            flash('Logged in successfully.', 'success')
            return redirect(url_for('pred.predict_get'))

    return render_template(
        'login.html',
        demo_email=RECRUITER_DEMO_EMAIL,
        demo_password=RECRUITER_DEMO_KEY
    ), status


@auth_bp.route('/logout', methods=['POST'])
def logout():
    from flask_login import logout_user
    logout_user()
    # Redirect to homepage with a flag so the homepage can show a modal (avoid using flash here)
    return redirect(url_for('index', logged_out=1))


def _authenticate_admin(email, candidate_key):
    env_email = os.getenv('ADMIN_EMAIL')
    env_pass = os.getenv('ADMIN_PASSWORD')

    is_demo = (email == ADMIN_DEMO_EMAIL and candidate_key == ADMIN_DEMO_KEY)
    is_env = bool(env_email and env_pass and email == env_email and candidate_key == env_pass)

    if not (is_demo or is_env):
        return None

    user = User.query.filter_by(email=email).first()
    if not user:
        uname = 'DemoAdmin' if is_demo else (os.getenv('ADMIN_USERNAME') or email.split('@')[0])
        user = User(email=email, username=uname, role='admin')
        user.set_password(candidate_key)
        db.session.add(user)
        try:
            db.session.commit()
            return user
        except Exception:
            db.session.rollback()
            return User.query.filter_by(email=email).first()

    if user.role != 'admin' or not user.check_password(candidate_key):
        try:
            user.role = 'admin'
            user.set_password(candidate_key)
            db.session.commit()
        except Exception:
            db.session.rollback()

    return user


@auth_bp.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    status = 200
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        key = request.form.get('password', '')

        if _too_many_tries(email):
            status = 429
        else:
            user = _authenticate_admin(email, key)
            if not user:
                flash('Invalid admin credentials.', 'error')
                return redirect(url_for('auth.admin_login'))

            from flask_login import login_user
            login_limit.forget(email)
            login_user(user)
            flash('Admin logged in successfully.', 'success')
            return redirect(url_for('admin.admin_panel'))

    return render_template(
        'admin_login.html',
        demo_admin_email=ADMIN_DEMO_EMAIL,
        demo_admin_password=ADMIN_DEMO_KEY
    ), status
