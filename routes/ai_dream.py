from flask import Blueprint, render_template, request, jsonify, session, redirect, flash
import uuid, parts.ai_engine as engine
from parts.models import ToolConfig

aidream = Blueprint('aidream', __name__)

_sessions = {}   # In-memory session store (per server instance)

@aidream.route('/ai/dream')
def dreamhome():
    tool = ToolConfig.query.filter_by(tool_name='dream_interpreter', is_active=True).first()
    if not tool:
        flash("The Dream Interpreter tool is currently disabled for maintenance.", "error")
        return redirect('/tools')

    if "dream_sid" not in session:
        session["dream_sid"] = str(uuid.uuid4())
    return render_template("tools/ai/ai_dream.html")

@aidream.route('/dream/chat', methods=['POST'])
def chat():
    try:
        tool = ToolConfig.query.filter_by(tool_name='dream_interpreter', is_active=True).first()
        if not tool:
            return jsonify({"error": "Tool is currently disabled for maintenance."}), 403
            
        data    = request.get_json()
        message = data.get("message", "").strip()
        sid     = session.get("dream_sid")

        if not sid:
            session["dream_sid"] = str(uuid.uuid4())
            sid = session["dream_sid"]

        if sid not in _sessions:
            _sessions[sid] = engine.create_dream_session()

        result = engine.run_dream_chat(_sessions[sid], message)
        return jsonify({"response": result})

    except Exception as e:
        return jsonify({"error": "AI error. Please try again."}), 500