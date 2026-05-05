from flask import Blueprint, abort, render_template, request, session, flash, redirect, url_for, jsonify
from parts.models import db, UserInfo, LoginHistory, ActivityLog, ApiKey, ToolConfig
from datetime import datetime, date, timedelta
from sqlalchemy.exc import IntegrityError
from parts.extenstion import limiter
import os, secrets

admin_routes = Blueprint('admin_routes', __name__)

COOKIES_FILE_PATH = 'parts/cookies.txt'

def log_activity(action):
    user_email = session.get('email', 'Unknown')
    db.session.add(ActivityLog(user_email=user_email, action=action))
    db.session.commit()

def admin_required(roles=('admin', 'editor', 'viewer')):
    """Check admin session."""
    if session.get('role') not in roles:
        flash('Access denied.', 'error')
        return redirect('/admin')
    return None

# ── Login ─────────────────────────────────────────────────────────────────────
@admin_routes.route('/admin', methods=['GET', 'POST'])
@limiter.limit("5 per minute", methods=['POST'])
def admin():
    if 'email' in session and session.get('role') in ('admin', 'editor', 'viewer'):
        return redirect('/admin_dashboard')

    error = None
    if request.method == 'POST':
        adminemail = request.form.get('email')
        adminpass  = request.form.get('password')
        ip_address = request.headers.get('X-Forwarded-For', request.remote_addr)

        # IP Whitelisting Check
        whitelist_raw = os.environ.get('ADMIN_IP_WHITELIST', '').strip()
        if whitelist_raw:
            allowed_ips = [ip.strip() for ip in whitelist_raw.split(',') if ip.strip()]
            if ip_address not in allowed_ips:
                # Log the blocked attempt
                db.session.add(LoginHistory(email=adminemail or 'unknown', ip_address=ip_address))
                db.session.add(ActivityLog(user_email=adminemail or 'unknown', action=f"BLOCKED IP {ip_address} tried admin login"))
                db.session.commit()
                # Generic message to not leak info
                error = 'Invalid login credentials or IP not authorized.'
                return render_template('admin/login.html', error=error)

        if adminemail and adminpass:
            admin_user = UserInfo.query.filter_by(email=adminemail).first()
            if admin_user and admin_user.password == adminpass:
                session['email'] = admin_user.email
                session['name']  = admin_user.name
                session['role']  = admin_user.role
                db.session.add(LoginHistory(email=admin_user.email, ip_address=ip_address))
                
                if admin_user.role != 'user':
                    db.session.add(ActivityLog(user_email=admin_user.email, action=f"Successful admin login (IP: {ip_address})"))
                    db.session.commit()
                    return redirect('/admin_dashboard')
                else:
                    db.session.add(ActivityLog(user_email=admin_user.email, action=f"Failed admin access (normal user) from IP {ip_address}"))
                    db.session.commit()
                    flash('You do not have admin privileges.', 'error')
                    return redirect('/')
            else:
                db.session.add(LoginHistory(email=adminemail, ip_address=ip_address))
                db.session.add(ActivityLog(user_email=adminemail, action=f"Failed admin login attempt from IP {ip_address}"))
                db.session.commit()
                error = 'Invalid login credentials.'
        else:
            error = 'Enter both email and password.'
    return render_template('admin/login.html', error=error)



@admin_routes.route('/logout_admin')
def logout():
    log_activity(f"{session.get('email')} logged out")
    session.pop('email', None)
    session.pop('name', None)
    session.pop('role', None)
    return redirect('/admin')


# ── Dashboard ─────────────────────────────────────────────────────────────────
@admin_routes.route('/admin_dashboard')
def admin_dashboard():
    redir = admin_required()
    if redir: return redir

    total_users     = UserInfo.query.count()
    active_keys     = ApiKey.query.filter_by(is_active=True).count()
    api_calls_today = db.session.query(db.func.sum(ApiKey.requests_today)).scalar() or 0
    week_ago        = datetime.utcnow() - timedelta(days=7)
    recent_signups  = UserInfo.query.filter(UserInfo.date_created >= week_ago).count()
    recent_activities = ActivityLog.query.order_by(ActivityLog.timestamp.desc()).limit(10).all()

    return render_template('admin/admin_dashboard.html',
        role=session.get('role'),
        total_users=total_users,
        active_keys=active_keys,
        api_calls_today=api_calls_today,
        recent_signups=recent_signups,
        recent_activities=recent_activities,
    )


# ── Users ─────────────────────────────────────────────────────────────────────
@admin_routes.route('/admin/records')
def show_records():
    redir = admin_required()
    if redir: return redir
    records = UserInfo.query.order_by(UserInfo.date_created.desc()).all()
    log_activity(f"{session.get('email')} viewed records")
    return render_template('admin/records.html', records=records)


@admin_routes.route('/admin/delete/<int:sno>')
def delete(sno):
    redir = admin_required(('admin', 'editor'))
    if redir: return redir
    user = UserInfo.query.get_or_404(sno)
    email = user.email
    # Delete associated API keys first
    ApiKey.query.filter_by(user_email=email).delete()
    db.session.delete(user)
    db.session.commit()
    log_activity(f"{session.get('email')} deleted user {email}")
    flash('User and their API keys deleted.', 'success')
    return redirect('/admin/records')


@admin_routes.route('/admin/update/<int:sno>', methods=['GET', 'POST'])
def update(sno):
    redir = admin_required(('admin', 'editor'))
    if redir: return redir
    user = UserInfo.query.get_or_404(sno)
    if request.method == 'POST':
        user.name     = request.form['name']
        user.email    = request.form['email']
        user.password = request.form['password']
        user.role     = request.form['role']
        db.session.commit()
        log_activity(f"{session.get('email')} updated user {user.email}")
        flash('User updated.', 'success')
        return redirect('/admin/records')
    return render_template('admin/updatedb.html', user=user)


@admin_routes.route('/admin/add', methods=['GET', 'POST'])
def add_user():
    redir = admin_required(('admin', 'editor'))
    if redir: return redir
    if request.method == 'POST':
        name  = request.form['name']
        email = request.form['email']
        password = request.form['password']
        role  = request.form['role']
        if not all([name, email, password]):
            flash('All fields required.', 'error')
            return redirect('/admin/add')
        new_user = UserInfo(name=name, email=email, password=password, role=role)
        try:
            db.session.add(new_user)
            db.session.flush()
            api_key = ApiKey(user_email=email, plan='free')
            db.session.add(api_key)
            db.session.commit()
            log_activity(f"{session.get('email')} added user {email}")
            flash('User added with a free API key.', 'success')
            return redirect('/admin/records')
        except IntegrityError:
            db.session.rollback()
            flash(f"Email '{email}' already exists.", 'error')
    return render_template('admin/add_user.html')


# ── API Keys ──────────────────────────────────────────────────────────────────
@admin_routes.route('/admin/api-keys')
def api_keys():
    redir = admin_required()
    if redir: return redir
    keys = ApiKey.query.order_by(ApiKey.created_at.desc()).all()
    return render_template('admin/api_keys.html', keys=keys)


@admin_routes.route('/admin/api-keys/toggle/<int:kid>', methods=['POST'])
def toggle_api_key(kid):
    redir = admin_required(('admin',))
    if redir: return redir
    key = ApiKey.query.get_or_404(kid)
    key.is_active = not key.is_active
    db.session.commit()
    status = 'activated' if key.is_active else 'deactivated'
    log_activity(f"{session.get('email')} {status} API key for {key.user_email}")
    flash(f"Key {status}.", 'success')
    return redirect('/admin/api-keys')


@admin_routes.route('/admin/api-keys/plan/<int:kid>', methods=['POST'])
def change_plan(kid):
    redir = admin_required(('admin',))
    if redir: return redir
    key  = ApiKey.query.get_or_404(kid)
    plan = request.form.get('plan', 'free')
    if plan in ('free', 'pro', 'enterprise'):
        key.plan = plan
        db.session.commit()
        log_activity(f"{session.get('email')} changed {key.user_email} plan to {plan}")
        flash(f"Plan updated to {plan}.", 'success')
    return redirect('/admin/api-keys')


# ── Login History ─────────────────────────────────────────────────────────────
@admin_routes.route('/admin/login_history')
def login_history():
    redir = admin_required()
    if redir: return redir
    records = LoginHistory.query.order_by(LoginHistory.login_time.desc()).limit(200).all()
    log_activity(f"{session.get('email')} viewed login history")
    return render_template('admin/login_history.html', records=records)


# ── Activity Log ──────────────────────────────────────────────────────────────
@admin_routes.route('/admin/activity')
def activity_log():
    redir = admin_required()
    if redir: return redir
    logs = ActivityLog.query.order_by(ActivityLog.timestamp.desc()).limit(300).all()
    return render_template('admin/activity.html', logs=logs)


# ── Cookies ───────────────────────────────────────────────────────────────────
@admin_routes.route('/admin/update_cookies', methods=['GET', 'POST'])
def update_cookies():
    redir = admin_required(('admin', 'editor'))
    if redir: return redir
    
    if request.method == 'POST':
        cookies_content = request.form.get('cookies_content', '')
        with open(COOKIES_FILE_PATH, 'w', encoding='utf-8') as f:
            f.write(cookies_content)
        log_activity(f"{session.get('email')} updated cookies manually via text")
        flash("Cookies updated successfully.", "success")
        return redirect(url_for('admin_routes.update_cookies'))
        
    # GET request - read current cookies if exists
    current_cookies = ""
    if os.path.exists(COOKIES_FILE_PATH):
        with open(COOKIES_FILE_PATH, 'r', encoding='utf-8') as f:
            current_cookies = f.read()
            
    return render_template('admin/update_cookies.html', current_cookies=current_cookies)


# ── Tools Management ──────────────────────────────────────────────────────────
@admin_routes.route('/admin/tools')
def manage_tools():
    redir = admin_required(('admin',))
    if redir: return redir
    tools = ToolConfig.query.order_by(ToolConfig.id).all()
    return render_template('admin/tools.html', tools=tools)


@admin_routes.route('/admin/tools/toggle/<int:tid>', methods=['POST'])
def toggle_tool(tid):
    redir = admin_required(('admin',))
    if redir: return jsonify({"success": False, "error": "Unauthorized"}), 403
    
    tool = ToolConfig.query.get_or_404(tid)
    # the client might send a JSON body with an intended state or just hit the toggle
    data = request.get_json()
    if data and 'is_active' in data:
        tool.is_active = bool(data['is_active'])
    else:
        tool.is_active = not tool.is_active
        
    db.session.commit()
    status = 'enabled' if tool.is_active else 'disabled'
    log_activity(f"{session.get('email')} {status} tool {tool.tool_name}")
    
    if request.headers.get('Accept') == 'application/json':
        return jsonify({"success": True, "is_active": tool.is_active, "tool_name": tool.tool_name})
    
    flash(f"Tool {tool.tool_name} {status}.", "success")
    return redirect('/admin/tools')

