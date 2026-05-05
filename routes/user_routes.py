from flask import Blueprint, request, session, redirect, flash, render_template, url_for
from parts.models import db, UserInfo, ApiKey
from sqlalchemy.exc import IntegrityError
from parts.functions import generate_otp, send_otp
from datetime import datetime, timedelta
import re, secrets

user_routes = Blueprint('user_routes', __name__)

# ─── Helpers ─────────────────────────────────────────────────────────────────

def _valid_email(email: str) -> bool:
    return bool(re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email))

def _valid_password(pw: str) -> tuple[bool, str]:
    if len(pw) < 8:
        return False, "Password must be at least 8 characters."
    if not any(c.isupper() for c in pw):
        return False, "Password must contain at least one uppercase letter."
    if not any(c.isdigit() for c in pw):
        return False, "Password must contain at least one number."
    return True, ""

def _otp_expired() -> bool:
    issued_at = session.get('otp_issued_at')
    if not issued_at:
        return True
    return datetime.utcnow() > datetime.fromisoformat(issued_at) + timedelta(minutes=10)


# ─── Signup ───────────────────────────────────────────────────────────────────

@user_routes.route('/signup', methods=['GET', 'POST'])
def signup():
    if session.get('user'):
        return redirect('/dashboard')
    return render_template('user/signup.html')


@user_routes.route('/newuser', methods=['POST'])
def newuser():
    name     = request.form.get('name', '').strip()
    email    = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '')

    # Validation
    if not name or not email or not password:
        flash('All fields are required.', 'error')
        return redirect('/signup')
    if not _valid_email(email):
        flash('Please enter a valid email address.', 'error')
        return redirect('/signup')
    ok, msg = _valid_password(password)
    if not ok:
        flash(msg, 'error')
        return redirect('/signup')
    if UserInfo.query.filter_by(email=email).first():
        flash('This email is already registered. Please log in.', 'error')
        return redirect('/login')

    # Issue OTP
    otp = generate_otp()
    session['otp']          = otp
    session['otp_issued_at']= datetime.utcnow().isoformat()
    session['reg_name']     = name
    session['reg_email']    = email
    session['reg_pass']     = password

    try:
        send_otp(email, otp, purpose="verification")
    except Exception as e:
        flash('Failed to send OTP. Check your email address and try again.', 'error')
        return redirect('/signup')

    flash(f'OTP sent to {email}. Check your inbox (and spam folder).', 'success')
    return redirect('/verify')


@user_routes.route('/verify', methods=['GET', 'POST'])
def verify():
    if not session.get('reg_email'):
        return redirect('/signup')

    if request.method == 'POST':
        otp_input = request.form.get('otp', '').strip()

        if _otp_expired():
            flash('OTP has expired. Please request a new one.', 'error')
            return redirect('/signup')

        if otp_input != str(session.get('otp')):
            flash('Incorrect OTP. Please try again.', 'error')
            return render_template('user/verify.html', email=session.get('reg_email'))

        # OTP correct — create user
        name     = session.pop('reg_name', '')
        email    = session.pop('reg_email', '')
        password = session.pop('reg_pass', '')
        session.pop('otp', None)
        session.pop('otp_issued_at', None)

        new_user = UserInfo(name=name, email=email, password=password)
        db.session.add(new_user)
        try:
            db.session.flush()
            api_key = ApiKey(user_email=email, plan='free')
            db.session.add(api_key)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash('Email already registered. Please log in.', 'error')
            return redirect('/login')

        session['user'] = email
        session['name'] = name
        flash(f'Welcome to Parash Tools, {name}! 🎉 Your free API key is ready in your dashboard.', 'success')
        return redirect('/dashboard')

    return render_template('user/verify.html', email=session.get('reg_email'))


@user_routes.route('/verify/resend', methods=['POST'])
def resend_otp():
    email = session.get('reg_email')
    if not email:
        return redirect('/signup')
    otp = generate_otp()
    session['otp']           = otp
    session['otp_issued_at'] = datetime.utcnow().isoformat()
    try:
        send_otp(email, otp, purpose="verification")
        flash('New OTP sent! Check your inbox.', 'success')
    except Exception:
        flash('Failed to resend OTP.', 'error')
    return redirect('/verify')


# ─── Login ────────────────────────────────────────────────────────────────────

@user_routes.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('user'):
        return redirect('/dashboard')

    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not email or not password:
            flash('Email and password are required.', 'error')
            return render_template('user/login.html')

        user = UserInfo.query.filter_by(email=email).first()
        if user and user.password == password:
            session['user'] = user.email
            session['name'] = user.name
            flash(f'Welcome back, {user.name}! 👋', 'success')
            next_url = request.args.get('next', '/dashboard')
            return redirect(next_url)

        flash('Invalid email or password. Please try again.', 'error')
    return render_template('user/login.html')


@user_routes.route('/logout')
def logout():
    session.pop('user', None)
    session.pop('name', None)
    flash('You have been logged out successfully.', 'success')
    return redirect('/')


# ─── Dashboard ────────────────────────────────────────────────────────────────

@user_routes.route('/dashboard')
def dashboard():
    if not session.get('user'):
        flash('Please log in to access your dashboard.', 'error')
        return redirect(url_for('user_routes.login', next='/dashboard'))

    email   = session['user']
    user    = UserInfo.query.filter_by(email=email).first()
    api_key = ApiKey.query.filter_by(user_email=email, is_active=True).first()

    if not api_key:
        api_key = ApiKey(user_email=email, plan='free')
        db.session.add(api_key)
        db.session.commit()

    api_key.reset_if_new_day()
    return render_template('user/dashboard.html', user=user, api_key=api_key)


@user_routes.route('/dashboard/regenerate-key', methods=['POST'])
def regenerate_key():
    if not session.get('user'):
        return redirect('/login')
    email   = session['user']
    api_key = ApiKey.query.filter_by(user_email=email, is_active=True).first()
    if api_key:
        api_key.key = secrets.token_hex(32)
        db.session.commit()
        flash('API key regenerated successfully.', 'success')
    return redirect('/dashboard')


# ─── Password Reset ───────────────────────────────────────────────────────────

@user_routes.route('/reset_password', methods=['GET', 'POST'])
def reset_password():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        user  = UserInfo.query.filter_by(email=email).first()
        if user:
            otp = generate_otp()
            session['otp']           = otp
            session['otp_issued_at'] = datetime.utcnow().isoformat()
            session['email']         = email
            try:
                send_otp(email, otp, purpose="reset")
                flash('OTP sent to your email. Check your inbox.', 'success')
                return redirect('/reset_password_verify')
            except Exception:
                flash('Error sending OTP. Please try again.', 'error')
        else:
            flash('No account found with that email address.', 'error')
    return render_template('user/reset_password.html')


@user_routes.route('/reset_password_verify', methods=['GET', 'POST'])
def reset_password_verify():
    if request.method == 'POST':
        otp_input = request.form.get('otp', '').strip()
        if _otp_expired():
            flash('OTP expired. Request a new one.', 'error')
            return redirect('/reset_password')
        if otp_input == str(session.get('otp')):
            session.pop('otp', None)
            session.pop('otp_issued_at', None)
            return redirect('/new_password')
        flash('Invalid OTP. Please try again.', 'error')
    return render_template('user/otp_verify.html')


@user_routes.route('/new_password', methods=['GET', 'POST'])
def new_password():
    if not session.get('email'):
        return redirect('/reset_password')
    if request.method == 'POST':
        email    = session.get('email')
        password = request.form.get('password', '')
        ok, msg  = _valid_password(password)
        if not ok:
            flash(msg, 'error')
            return render_template('user/new_password.html')
        user = UserInfo.query.filter_by(email=email).first()
        if user:
            user.password = password
            db.session.commit()
            session.pop('email', None)
            flash('Password reset successfully! You can now log in.', 'success')
            return redirect('/login')
    return render_template('user/new_password.html')


# ─── Debug (remove in prod) ───────────────────────────────────────────────────
@user_routes.route('/session')
def session_view():
    return str({k: v for k, v in session.items() if k != 'otp'})