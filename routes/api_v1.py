# routes/api_v1.py
# Public REST API — all tools accessible via API key
# Blueprint prefix: /api/v1

from flask import Blueprint, request, jsonify, g
from parts.api_auth import require_api_key, api_usage_response
from parts.models import ApiKey
from parts.config import Config
import parts.ai_engine as engine
import uuid

api_v1 = Blueprint('api_v1', __name__, url_prefix='/api/v1')

def check_history_limits(history, plan):
    if not history or not isinstance(history, list):
        return None
        
    if plan == 'free':
        if len(history) > 10:
            return "Free tier allows a maximum of 10 messages in conversation history."
        for msg in history:
            text = msg.get("text") or (msg.get("parts")[0] if msg.get("parts") else "")
            if len(str(text).split()) > 50:
                return "Free tier limits each history message to a maximum of 50 words."
    return None

@api_v1.route('/', methods=['GET'])
def index():
    return jsonify({
        "success": True,
        "message": "Welcome to the Parash Tools REST API v1.0",
        "docs": Config.SITE_DOMAIN.rstrip('/') + '/api/docs',
        "status_endpoint": "/api/v1/status"
    })

# ── Status / Health ──────────────────────────────────────────────────────────
@api_v1.route('/status', methods=['GET'])
@require_api_key
def status():
    k = g.api_key
    return jsonify({
        "success": True,
        "status": "online",
        "version": "1.0",
        "authenticated_as": k.user_email,
        "plan": k.plan,
        "usage": {
            "requests_today": k.requests_today,
            "limit": k.daily_limit,
            "remaining": max(0, k.daily_limit - k.requests_today),
        },
        "tools": ["dream", "mentor", "resume", "roaster", "advice"],
        "docs": Config.SITE_DOMAIN.rstrip('/') + '/api/docs'
    })


# ── Dream Interpreter ────────────────────────────────────────────────────────
# Stateless single-turn (history optional for API callers)
@api_v1.route('/dream', methods=['POST'])
@require_api_key
def dream():
    body = request.get_json(silent=True) or {}
    message = body.get('message', '').strip()
    history = body.get('history')

    if not message:
        return jsonify({"success": False, "error": "'message' field is required."}), 400

    err = check_history_limits(history, g.api_key.plan)
    if err:
        return jsonify({"success": False, "error": err}), 400

    try:
        session = engine.create_dream_session(custom_history=history)
        result = engine.run_dream_chat(session, message)
        return jsonify(api_usage_response(g.api_key, {"interpretation": result}, "dream"))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Mentor Chat ──────────────────────────────────────────────────────────────
# Stateless single-turn for API; web UI maintains session separately
@api_v1.route('/mentor', methods=['POST'])
@require_api_key
def mentor():
    body = request.get_json(silent=True) or {}
    message = body.get('message', '').strip()
    history = body.get('history')

    if not message:
        return jsonify({"success": False, "error": "'message' field is required."}), 400

    err = check_history_limits(history, g.api_key.plan)
    if err:
        return jsonify({"success": False, "error": err}), 400

    try:
        chat = engine.create_mentor_session(custom_history=history)
        result = engine.run_mentor_chat(chat, message)
        return jsonify(api_usage_response(g.api_key, {"reply": result}, "mentor"))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Resume Analyzer ──────────────────────────────────────────────────────────
# Accepts multipart file upload OR JSON text field
@api_v1.route('/resume', methods=['POST'])
@require_api_key
def resume():
    try:
        # File upload path
        if 'file' in request.files:
            f = request.files['file']
            if f.filename == '':
                return jsonify({"success": False, "error": "No file selected."}), 400
            allowed = {'.pdf', '.doc', '.docx', '.txt'}
            import os
            ext = os.path.splitext(f.filename)[1].lower()
            if ext not in allowed:
                return jsonify({"success": False, "error": f"File type '{ext}' not supported. Use: {allowed}"}), 400
                
            if g.api_key.plan == 'free':
                f.seek(0, os.SEEK_END)
                size = f.tell()
                f.seek(0)
                if size > 5 * 1024 * 1024:
                    return jsonify({"success": False, "error": "Free tier is limited to 5MB file uploads."}), 400
                    
            result = engine.run_resume_analyze(f.read(), f.filename)
        else:
            # Plain text path
            body = request.get_json(silent=True) or {}
            text = body.get('text', '').strip()
            if not text or len(text) < 50:
                return jsonify({"success": False, "error": "Provide 'file' (multipart) or 'text' (min 50 chars) in JSON body."}), 400
            
            if g.api_key.plan == 'free' and len(text.split()) > 5000:
                return jsonify({"success": False, "error": "Free tier is limited to a maximum of 5000 words for text analysis."}), 400
                
            result = engine.run_resume_analyze_text(text)

        return jsonify(api_usage_response(g.api_key, {"analysis": result}, "resume"))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── AI Roaster ────────────────────────────────────────────────────────────────
@api_v1.route('/roaster', methods=['POST'])
@require_api_key
def roaster():
    body = request.get_json(silent=True) or {}
    topic = body.get('topic', '').strip()
    history = body.get('history')
    
    if not topic:
        return jsonify({"success": False, "error": "'topic' field is required. Describe yourself or what to roast."}), 400
    if len(topic) > 500:
        return jsonify({"success": False, "error": "'topic' max 500 characters."}), 400

    err = check_history_limits(history, g.api_key.plan)
    if err:
        return jsonify({"success": False, "error": err}), 400

    try:
        session = engine.create_roaster_session(custom_history=history)
        result = engine.run_roaster_chat(session, topic)
        return jsonify(api_usage_response(g.api_key, {"roast": result}, "roaster"))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Bad Advice Bot ────────────────────────────────────────────────────────────
@api_v1.route('/advice', methods=['POST'])
@require_api_key
def advice():
    body = request.get_json(silent=True) or {}
    question = body.get('question', '').strip()
    history = body.get('history')
    
    if not question:
        return jsonify({"success": False, "error": "'question' field is required."}), 400

    err = check_history_limits(history, g.api_key.plan)
    if err:
        return jsonify({"success": False, "error": err}), 400

    try:
        session = engine.create_advice_session(custom_history=history)
        result = engine.run_advice_chat(session, question)
        return jsonify(api_usage_response(g.api_key, {"advice": result}, "advice"))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── 404 within API namespace ─────────────────────────────────────────────────
@api_v1.app_errorhandler(404)
def not_found(e):
    if request.path.startswith('/api/'):
        return jsonify({"success": False, "error": "Endpoint not found.", "docs": Config.SITE_DOMAIN.rstrip('/') + '/api/docs'}), 404
    return e
