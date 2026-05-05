from flask import Blueprint, render_template, request, jsonify, flash, redirect
from werkzeug.utils import secure_filename
import os, PyPDF2
import parts.ai_engine as engine
from parts.models import ToolConfig

ai_resume = Blueprint('ai_resume', __name__)

@ai_resume.route('/ai/resume')
def index():
    tool = ToolConfig.query.filter_by(tool_name='resume_analyzer', is_active=True).first()
    if not tool:
        flash("The AI Resume Analyzer tool is currently disabled for maintenance.", "error")
        return redirect('/tools')
    return render_template('/tools/ai/ai_resume.html')

@ai_resume.route('/ai/upload', methods=['POST'])
def upload_file():
    tool = ToolConfig.query.filter_by(tool_name='resume_analyzer', is_active=True).first()
    if not tool:
        return jsonify({"error": "Tool is currently disabled for maintenance."}), 403

    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    f = request.files['file']
    if f.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    try:
        result = engine.run_resume_analyze(f.read(), f.filename)
        return jsonify({'result': result})
    except Exception as e:
        return jsonify({'error': str(e)}), 500