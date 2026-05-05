from flask import Blueprint, render_template, request, jsonify, session, redirect, flash
import uuid, parts.ai_engine as engine
from parts.models import ToolConfig

aifucker = Blueprint('aifucker', __name__)

_sessions = {}

@aifucker.route('/ai/roaster')
def roasterhome():
    tool = ToolConfig.query.filter_by(tool_name='ai_roaster', is_active=True).first()
    if not tool:
        flash("The AI Roaster tool is currently disabled for maintenance.", "error")
        return redirect('/tools')

    if "fucker_sid" not in session:
        session["roaster_sid"] = str(uuid.uuid4())
    return render_template("tools/ai/ai_fucker.html")

@aifucker.route('/chat', methods=['POST'])
def chat():
    try:
        tool = ToolConfig.query.filter_by(tool_name='ai_roaster', is_active=True).first()
        if not tool:
            return jsonify({"error": "Tool is currently disabled for maintenance."}), 403
            
        data    = request.get_json()
        message = data.get("message", "").strip()
        
        sid = session.get("roaster_sid")
        if not sid or sid not in _sessions:
            if not sid:
                sid = str(uuid.uuid4())
                session["roaster_sid"] = sid
            _sessions[sid] = engine.create_roaster_session()
            
        result = engine.run_roaster_chat(_sessions[sid], message)
        return jsonify({"response": result})
    except Exception as e:
        return jsonify({"error": "AI error. Try again."}), 500
