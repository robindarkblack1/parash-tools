# config.py
import os

class Config:
    # ─── Database ────────────────────────────────────────────────────────────
    SQLALCHEMY_DATABASE_URI      = os.environ.get('DATABASE_URLS', 'sqlite:///default.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_recycle": 280,
        "pool_pre_ping": True,
    }

    # ─── Session ─────────────────────────────────────────────────────────────
    SESSION_PERMANENT = False
    SESSION_TYPE      = "filesystem"
    SECRET_KEY        = os.environ.get('SECRET_KEY', 'change_me_in_production')

    # ─── Flask-Mail (reads ALL settings from .env) ───────────────────────────
    MAIL_SERVER   = os.environ.get('MAIL_SERVER',  'mail.uvkart.com')
    MAIL_PORT     = int(os.environ.get('MAIL_PORT', 465))
    MAIL_USE_SSL  = os.environ.get('MAIL_USE_SSL',  'True').lower() == 'true'
    MAIL_USE_TLS  = os.environ.get('MAIL_USE_TLS',  'False').lower() == 'true'
    MAIL_USERNAME = os.environ.get('EMAIL_USER')
    MAIL_PASSWORD = os.environ.get('EMAIL_PASS')

    # ─── Gemini AI ───────────────────────────────────────────────────────────
    API_KEY = os.environ.get('API_KEY')

    # ─── Site Identity (used in templates + sitemaps via context_processor) ──
    SITE_DOMAIN = os.environ.get('SITE_DOMAIN','https://clicksearn.in' ).rstrip('/')
    SITE_NAME   = os.environ.get('SITE_NAME',   'Parash Tools')
    SITE_EMAIL  = os.environ.get('SITE_EMAIL',  'hello@clicksearn.in')

    # ─── File Upload ─────────────────────────────────────────────────────────
    UPLOAD_FOLDER = os.path.join(os.getcwd(), "uploads")
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)