from flask import Blueprint, render_template, request, jsonify, redirect, flash, url_for, session
from parts.api_auth import require_api_key
import parts.ai_engine as engine
from parts.models import ToolConfig
import uuid

ai = Blueprint('ai', __name__)

_sessions = {}

@ai.route('/ai/shell')
def ai_home():
    tool = ToolConfig.query.filter_by(tool_name='shell_ai', is_active=True).first()
    if not tool:
        flash("The AI Shell tool is currently disabled for maintenance.", "error")
        return redirect('/tools')
        
    if "advice_sid" not in session:
        session["advice_sid"] = str(uuid.uuid4())
        
    return render_template('tools/ai/ai_shell.html')

@ai.route('/predict', methods=['POST'])
def predict():
    try:
        tool = ToolConfig.query.filter_by(tool_name='shell_ai', is_active=True).first()
        if not tool:
            return jsonify({"error": "Tool is currently disabled for maintenance."}), 403
            
        data = request.get_json()
        question = data.get('question', '')
        
        sid = session.get("advice_sid")
        if not sid or sid not in _sessions:
            if not sid:
                sid = str(uuid.uuid4())
                session["advice_sid"] = sid
            _sessions[sid] = engine.create_advice_session()
            
        response = engine.run_advice_chat(_sessions[sid], question)
        return jsonify({"result": response})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
