from dotenv import load_dotenv
load_dotenv()

from flask import Flask
from parts.extenstion import mail, limiter
from flask_session import Session
from parts.models import db
from parts.config import Config
import parts.ai_engine as engine

from routes.user_routes import user_routes
from routes.structure_routes import structure_routes
from routes.admin_routes import admin_routes
from routes.util_routes import util_routes
from routes.ai_fucker import aifucker
from routes.ai_dream import aidream
from routes.ai_routes import ai
from routes.ai_resume import ai_resume
from routes.ai_mentor import ai_mentor
from routes.api_v1 import api_v1
from routes.ai_seo import ai_seo

app = Flask(__name__)
app.config.from_object(Config)
app.config['UPLOAD_FOLDER'] = Config.UPLOAD_FOLDER

# Register blueprints
app.register_blueprint(user_routes)
app.register_blueprint(structure_routes)
app.register_blueprint(admin_routes)
app.register_blueprint(util_routes)
app.register_blueprint(aifucker)
app.register_blueprint(aidream)
app.register_blueprint(ai)
app.register_blueprint(ai_resume)
app.register_blueprint(ai_mentor)
app.register_blueprint(api_v1)
app.register_blueprint(ai_seo)

Session(app)
db.init_app(app)
mail.init_app(app)
limiter.init_app(app)

# Configure AI engine once
engine.configure(Config.API_KEY)

# ── Inject site identity into ALL templates automatically ────────────────────
# Change SITE_DOMAIN / SITE_NAME / SITE_EMAIL in .env and it updates everywhere.
@app.context_processor
def inject_site_config():
    return dict(
        SITE_DOMAIN = app.config.get('SITE_DOMAIN', 'https://parashtools.in').rstrip('/'),
        SITE_NAME   = app.config.get('SITE_NAME',   'Parash Tools'),
        SITE_EMAIL  = app.config.get('SITE_EMAIL',  'hello@parashtools.in'),
    )

with app.app_context():
    db.create_all()
    
    # Auto-create default admin if none exists
    from parts.models import UserInfo, ApiKey, ToolConfig
    admin_email = "admin@parash.in"
    if not UserInfo.query.filter_by(email=admin_email).first():
        admin_user = UserInfo(
            name="Super Admin",
            email=admin_email,
            password="ffjf84j@*#jdw8",
            role="admin"
        )
        db.session.add(admin_user)
        try:
            db.session.flush()
            api_key = ApiKey(user_email=admin_email, plan='enterprise')
            db.session.add(api_key)
            db.session.commit()
            print("Default root admin created.")
        except Exception as e:
            db.session.rollback()
            print("Could not create default root admin:", e)

    # Initialize default tools if not exist
    default_tools = {
        'youtube_downloader': 'YouTube Video Downloader',
        'insta_downloader': 'Instagram Video Downloader',
        'resume_analyzer': 'AI Resume Analyzer',
        'ai_mentor': 'AI Mentor Chat',
        'dream_interpreter': 'AI Dream Interpreter',
        'ai_roaster': 'AI Roaster',
        'shell_ai': 'AI Shell Command Generator',
        'seo_auditor': 'AI SEO Auditor'
    }
    
    for t_name, t_desc in default_tools.items():
        if not ToolConfig.query.filter_by(tool_name=t_name).first():
            db.session.add(ToolConfig(tool_name=t_name, description=t_desc, is_active=True))
    db.session.commit()

if __name__ == "__main__":
    app.run(debug=True)
