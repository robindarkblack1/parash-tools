# models.py
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date
import secrets

db = SQLAlchemy()

class UserInfo(db.Model):
    __tablename__ = 'user_info'
    sno           = db.Column(db.Integer, primary_key=True)
    name          = db.Column(db.String(100), nullable=False)
    email         = db.Column(db.String(100), unique=True, nullable=False)
    password      = db.Column(db.String(255))
    role          = db.Column(db.String(50), default='user')
    date_created  = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    api_keys      = db.relationship('ApiKey', backref='user', lazy=True,
                                    foreign_keys='ApiKey.user_email',
                                    primaryjoin='UserInfo.email == ApiKey.user_email')

    def __repr__(self):
        return f'<User {self.email}>'


class ApiKey(db.Model):
    __tablename__ = 'api_keys'
    id              = db.Column(db.Integer, primary_key=True)
    user_email      = db.Column(db.String(100), db.ForeignKey('user_info.email'), nullable=False)
    key             = db.Column(db.String(64), unique=True, nullable=False, default=lambda: secrets.token_hex(32))
    plan            = db.Column(db.String(20), default='free')   # free | pro | enterprise
    is_active       = db.Column(db.Boolean, default=True)
    requests_today  = db.Column(db.Integer, default=0)
    total_requests  = db.Column(db.Integer, default=0)
    last_reset_date = db.Column(db.Date, default=date.today)
    created_at      = db.Column(db.DateTime, default=datetime.utcnow)

    # Per-plan limits
    PLAN_LIMITS = {'free': 100, 'pro': 5000, 'enterprise': 50000}

    @property
    def daily_limit(self):
        return self.PLAN_LIMITS.get(self.plan, 100)

    def reset_if_new_day(self):
        today = date.today()
        if self.last_reset_date != today:
            self.requests_today = 0
            self.last_reset_date = today
            db.session.commit()

    def increment(self):
        self.reset_if_new_day()
        self.requests_today += 1
        self.total_requests  += 1
        db.session.commit()

    def __repr__(self):
        return f'<ApiKey {self.key[:8]}... ({self.plan})>'


class LoginHistory(db.Model):
    __tablename__ = 'login_history'
    id          = db.Column(db.Integer, primary_key=True)
    email       = db.Column(db.String(100), nullable=False)
    ip_address  = db.Column(db.String(45), nullable=False)
    login_time  = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<LoginHistory {self.email}>'


class ActivityLog(db.Model):
    __tablename__ = 'activity_log'
    id          = db.Column(db.Integer, primary_key=True)
    user_email  = db.Column(db.String(255), nullable=False)
    action      = db.Column(db.Text, nullable=False)
    timestamp   = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<ActivityLog {self.user_email}>'


class ToolConfig(db.Model):
    __tablename__ = 'tool_config'
    id          = db.Column(db.Integer, primary_key=True)
    tool_name   = db.Column(db.String(100), unique=True, nullable=False)
    is_active   = db.Column(db.Boolean, default=True)
    description = db.Column(db.String(255))

    def __repr__(self):
        return f'<ToolConfig {self.tool_name}={self.is_active}>'

class SmartContent(db.Model):
    __tablename__ = 'smart_content'
    id = db.Column(db.Integer, primary_key=True)
    content_type = db.Column(db.String(50), nullable=False, index=True) # e.g. joke, quote, roast
    language = db.Column(db.String(20), default='en', index=True) # en, hi, hinglish
    tone = db.Column(db.String(50), index=True) # funny, dark, motivational, etc.
    text = db.Column(db.Text, nullable=False, unique=True)
    has_emojis = db.Column(db.Boolean, default=False)
    is_safe = db.Column(db.Boolean, default=True)
    usage_count = db.Column(db.Integer, default=0)
    likes = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<SmartContent {self.content_type} ({self.language})>'
