from flask import Blueprint, render_template, request, jsonify, session, redirect, flash
import uuid, parts.ai_engine as engine
from parts.models import ToolConfig

ai_mentor = Blueprint('aimentor', __name__)

_sessions = {}

@ai_mentor.route('/ai/mentor')
def roasterhome():
    tool = ToolConfig.query.filter_by(tool_name='ai_mentor', is_active=True).first()
    if not tool:
        flash("The AI Mentor tool is currently disabled for maintenance.", "error")
        return redirect('/tools')

    if "mentor_sid" not in session:
        session["mentor_sid"] = str(uuid.uuid4())
    return render_template("tools/ai/ai_mentor.html")

@ai_mentor.route('/mentor/chat', methods=['POST'])
def chat():
    try:
        tool = ToolConfig.query.filter_by(tool_name='ai_mentor', is_active=True).first()
        if not tool:
            return jsonify({"error": "Tool is currently disabled for maintenance."}), 403
            
        data    = request.get_json()
        message = data.get("message", "").strip()
        sid     = session.get("mentor_sid")

        if not sid:
            session["mentor_sid"] = str(uuid.uuid4())
            sid = session["mentor_sid"]

        if sid not in _sessions:
            _sessions[sid] = engine.create_mentor_session()

        result = engine.run_mentor_chat(_sessions[sid], message)
        return jsonify({"response": result})

    except Exception as e:
        return jsonify({"error": "AI error. Please try again."}), 500
