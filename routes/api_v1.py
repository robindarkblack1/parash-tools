# routes/api_v1.py
# Public REST API — all tools accessible via API key
# Blueprint prefix: /api/v1

from flask import Blueprint, request, jsonify, g
from parts.api_auth import require_api_key, api_usage_response
from parts.models import ApiKey, SmartContent, WebsiteAnalysis, SeoAnalysis, db
from sqlalchemy.sql import func
from parts.config import Config
from parts.extenstion import limiter
import parts.ai_engine as engine
import parts.web_intel as web_intel
from datetime import datetime, timedelta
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
@limiter.limit("20 per minute")
def dream():
    body = request.get_json(silent=True) or {}
    message = body.get('message', '').strip()
    history = body.get('history')
    custom_key = request.headers.get('X-Gemini-Key') or body.get('gemini_api_key')

    if not message:
        return jsonify({"success": False, "error": "'message' field is required."}), 400

    err = check_history_limits(history, g.api_key.plan)
    if err:
        return jsonify({"success": False, "error": err}), 400

    try:
        session = engine.create_dream_session(custom_history=history)
        result = engine.run_dream_chat(session, message, custom_key)
        return jsonify(api_usage_response(g.api_key, {"interpretation": result}, "dream"))
    except engine.QuotaExceededError as e:
        return jsonify({"success": False, "error": str(e)}), 429
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Mentor Chat ──────────────────────────────────────────────────────────────
# Stateless single-turn for API; web UI maintains session separately
@api_v1.route('/mentor', methods=['POST'])
@require_api_key
@limiter.limit("20 per minute")
def mentor():
    body = request.get_json(silent=True) or {}
    message = body.get('message', '').strip()
    history = body.get('history')
    custom_key = request.headers.get('X-Gemini-Key') or body.get('gemini_api_key')

    if not message:
        return jsonify({"success": False, "error": "'message' field is required."}), 400

    err = check_history_limits(history, g.api_key.plan)
    if err:
        return jsonify({"success": False, "error": err}), 400

    try:
        chat = engine.create_mentor_session(custom_history=history)
        result = engine.run_mentor_chat(chat, message, custom_key)
        return jsonify(api_usage_response(g.api_key, {"reply": result}, "mentor"))
    except engine.QuotaExceededError as e:
        return jsonify({"success": False, "error": str(e)}), 429
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Resume Analyzer ──────────────────────────────────────────────────────────
# Accepts multipart file upload OR JSON text field
@api_v1.route('/resume', methods=['POST'])
@require_api_key
@limiter.limit("10 per minute") # slightly stricter for files
def resume():
    custom_key = request.headers.get('X-Gemini-Key')
    try:
        # File upload path
        if 'file' in request.files:
            if custom_key:
                return jsonify({"success": False, "error": "Custom Gemini API keys (BYOK) are only supported for plain-text resume analysis, not file uploads. Please use JSON payload."}), 400
                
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
            if not custom_key: custom_key = body.get('gemini_api_key')
            
            text = body.get('text', '').strip()
            if not text or len(text) < 50:
                return jsonify({"success": False, "error": "Provide 'file' (multipart) or 'text' (min 50 chars) in JSON body."}), 400
            
            if g.api_key.plan == 'free' and len(text.split()) > 5000:
                return jsonify({"success": False, "error": "Free tier is limited to a maximum of 5000 words for text analysis."}), 400
                
            result = engine.run_resume_analyze_text(text, custom_key)

        return jsonify(api_usage_response(g.api_key, {"analysis": result}, "resume"))
    except engine.QuotaExceededError as e:
        return jsonify({"success": False, "error": str(e)}), 429
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── AI Roaster ────────────────────────────────────────────────────────────────
@api_v1.route('/roaster', methods=['POST'])
@require_api_key
@limiter.limit("20 per minute")
def roaster():
    body = request.get_json(silent=True) or {}
    topic = body.get('topic', '').strip()
    history = body.get('history')
    custom_key = request.headers.get('X-Gemini-Key') or body.get('gemini_api_key')
    
    if not topic:
        return jsonify({"success": False, "error": "'topic' field is required. Describe yourself or what to roast."}), 400
    if len(topic) > 500:
        return jsonify({"success": False, "error": "'topic' max 500 characters."}), 400

    err = check_history_limits(history, g.api_key.plan)
    if err:
        return jsonify({"success": False, "error": err}), 400

    try:
        session = engine.create_roaster_session(custom_history=history)
        result = engine.run_roaster_chat(session, topic, custom_key)
        return jsonify(api_usage_response(g.api_key, {"roast": result}, "roaster"))
    except engine.QuotaExceededError as e:
        return jsonify({"success": False, "error": str(e)}), 429
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Bad Advice Bot ────────────────────────────────────────────────────────────
@api_v1.route('/advice', methods=['POST'])
@require_api_key
@limiter.limit("20 per minute")
def advice():
    body = request.get_json(silent=True) or {}
    question = body.get('question', '').strip()
    history = body.get('history')
    custom_key = request.headers.get('X-Gemini-Key') or body.get('gemini_api_key')
    
    if not question:
        return jsonify({"success": False, "error": "'question' field is required."}), 400

    err = check_history_limits(history, g.api_key.plan)
    if err:
        return jsonify({"success": False, "error": err}), 400

    try:
        session = engine.create_advice_session(custom_history=history)
        result = engine.run_advice_chat(session, question, custom_key)
        return jsonify(api_usage_response(g.api_key, {"advice": result}, "advice"))
    except engine.QuotaExceededError as e:
        return jsonify({"success": False, "error": str(e)}), 429
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Smart Random Content Engine ───────────────────────────────────────────────
@api_v1.route('/content/generate', methods=['POST'])
@require_api_key
@limiter.limit("20 per minute")
def smart_content():
    body = request.get_json(silent=True) or {}
    
    content_type = body.get('type', '').strip().lower()
    language = body.get('language', 'en').strip().lower()
    tone = body.get('tone', 'neutral').strip().lower()
    count = body.get('count', 1)
    emojis = bool(body.get('emojis', False))
    safe_only = bool(body.get('safe', True))
    
    if not content_type:
        return jsonify({"success": False, "error": "'type' field is required (e.g., joke, quote, roast)."}), 400
        
    try:
        count = int(count)
        if count < 1: count = 1
    except ValueError:
        return jsonify({"success": False, "error": "'count' must be an integer."}), 400
        
    # Free tier limits
    if g.api_key.plan == 'free' and count > 5:
        return jsonify({"success": False, "error": "Free tier allows a maximum of 5 items per request."}), 400
    if count > 20:
        return jsonify({"success": False, "error": "Maximum allowed count per request is 20."}), 400

    try:
        # 1. Check how many items exist in DB for these specific parameters
        query_filter = dict(
            content_type=content_type,
            language=language,
            tone=tone,
            has_emojis=emojis,
            is_safe=safe_only
        )
        db_count = SmartContent.query.filter_by(**query_filter).count()
        results = []

        # 2. If DB has 1000+ items, we have enough! Stop calling AI and serve randomly from DB.
        if db_count >= 1000:
            db_items = SmartContent.query.filter_by(**query_filter).order_by(func.random()).limit(count).all()
            for item in db_items:
                item.usage_count += 1
                results.append(item.text)
            db.session.commit()
            
        else:
            # 3. If < 1000 items, ALWAYS hit the AI to organically build the database
            custom_key = request.headers.get('X-Gemini-Key') or body.get('gemini_api_key')
            
            try:
                ai_generated = engine.generate_smart_content_ai(
                    content_type=content_type, 
                    language=language, 
                    tone=tone, 
                    count=count, 
                    emojis=emojis, 
                    safe_only=safe_only,
                    custom_api_key=custom_key
                )
            except Exception as e:
                if "Quota" in str(e) or "429" in str(e):
                    if db_count == 0: raise engine.QuotaExceededError(str(e))
                ai_error = str(e)
                ai_generated = [] # Force fallback on any error
            
            if ai_generated and len(ai_generated) > 0:
                # Save new AI content to DB permanently
                for text in ai_generated:
                    results.append(text)
                    new_item = SmartContent(
                        text=text,
                        usage_count=1,
                        **query_filter
                    )
                    db.session.add(new_item)
                try:
                    db.session.commit()
                except Exception:
                    db.session.rollback() # Skip saving if unique constraint fails
            else:
                # 4. AI Failed (timeout, filter block, API error). Fallback to database!
                if db_count > 0:
                    fallback_items = SmartContent.query.filter_by(**query_filter).order_by(func.random()).limit(count).all()
                    for item in fallback_items:
                        item.usage_count += 1
                        results.append(item.text)
                    db.session.commit()
                else:
                    return jsonify({"success": False, "error": f"AI generation failed and no cached content exists. Reason: {locals().get('ai_error', 'Unknown error.')}"}), 500

        return jsonify(api_usage_response(g.api_key, {"results": results, "count": len(results)}, "content_engine"))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Website Business Intelligence ─────────────────────────────────────────────
def _analyze_single_url(url: str, custom_key: str, user_email: str) -> dict:
    """Core logic: cache lookup → scrape → AI → cache store. Returns analysis dict."""
    normalized = web_intel.normalize_url(url)
    uhash = web_intel.url_hash(normalized)
    domain = web_intel.get_domain(normalized)

    # 1. Cache lookup
    cached = WebsiteAnalysis.query.filter_by(url_hash=uhash).first()
    if cached and not cached.is_expired():
        cached.analysis_count += 1
        db.session.commit()
        return {"analysis": cached.analysis, "domain": domain, "cached": True,
                "cached_at": cached.created_at.isoformat(), "url": normalized}

    # 2. Scrape + detect
    try:
        intel = web_intel.build_intel_payload(normalized)
    except Exception as e:
        raise Exception(f"Failed to fetch URL: {str(e)}")

    # 3. AI analysis
    analysis = engine.analyze_website_ai(intel, custom_api_key=custom_key)

    # 4. Save to cache (upsert)
    expires = datetime.utcnow() + timedelta(days=7)
    if cached:
        cached.analysis = analysis
        cached.raw_data = {"scraped": {k: v for k, v in intel["scraped"].items() if k != "visible_text"},
                           "technologies": intel["technologies"]}
        cached.expires_at = expires
        cached.analysis_count += 1
        cached.queried_by = user_email
    else:
        cached = WebsiteAnalysis(
            url_hash=uhash, domain=domain, original_url=normalized,
            raw_data={"scraped": {k: v for k, v in intel["scraped"].items() if k != "visible_text"},
                      "technologies": intel["technologies"]},
            analysis=analysis,
            queried_by=user_email,
            expires_at=expires
        )
        db.session.add(cached)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()

    return {"analysis": analysis, "domain": domain, "cached": False,
            "technologies": intel["technologies"], "url": intel["final_url"]}


@api_v1.route('/analyze-website', methods=['POST'])
@require_api_key
@limiter.limit("10 per minute")
def analyze_website():
    body = request.get_json(silent=True) or {}
    url = body.get('url', '').strip()
    custom_key = request.headers.get('X-Gemini-Key') or body.get('gemini_api_key')

    if not url:
        return jsonify({"success": False, "error": "'url' field is required."}), 400

    # Free tier: max 10 website analyses per day (tracked via daily usage)
    if g.api_key.plan == 'free' and g.api_key.requests_today >= 10:
        return jsonify({"success": False, "error": "Free tier allows 10 website analyses per day. Upgrade for more."}), 429

    try:
        result = _analyze_single_url(url, custom_key, g.api_key.user_email)
        return jsonify(api_usage_response(g.api_key, result, "website_intelligence"))
    except engine.QuotaExceededError as e:
        return jsonify({"success": False, "error": str(e)}), 429
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_v1.route('/analyze-website/batch', methods=['POST'])
@require_api_key
@limiter.limit("5 per minute")
def analyze_website_batch():
    body = request.get_json(silent=True) or {}
    urls = body.get('urls', [])
    custom_key = request.headers.get('X-Gemini-Key') or body.get('gemini_api_key')

    if not urls or not isinstance(urls, list):
        return jsonify({"success": False, "error": "'urls' must be a non-empty array."}), 400

    # Per-plan batch limits
    plan_batch_limits = {'free': 3, 'pro': 10, 'enterprise': 25}
    max_urls = plan_batch_limits.get(g.api_key.plan, 3)
    if len(urls) > max_urls:
        return jsonify({"success": False,
                        "error": f"{g.api_key.plan.capitalize()} plan allows max {max_urls} URLs per batch."}), 400

    results = []
    errors = []
    for url in urls:
        try:
            r = _analyze_single_url(url.strip(), custom_key, g.api_key.user_email)
            results.append({"url": url, "success": True, **r})
        except engine.QuotaExceededError as e:
            errors.append({"url": url, "success": False, "error": str(e), "type": "quota"})
            break  # Stop on quota errors to avoid wasting calls
        except Exception as e:
            errors.append({"url": url, "success": False, "error": str(e)})

    return jsonify(api_usage_response(g.api_key,
        {"results": results, "errors": errors,
         "total": len(urls), "succeeded": len(results), "failed": len(errors)},
        "website_intelligence_batch"))


# ── SEO and Content Quality Auditor ──────────────────────────────────────────
def _analyze_single_seo(url: str, custom_key: str, user_email: str) -> dict:
    normalized = web_intel.normalize_url(url)
    uhash = web_intel.url_hash(normalized)
    domain = web_intel.get_domain(normalized)

    # 1. Cache lookup
    cached = SeoAnalysis.query.filter_by(url_hash=uhash).first()
    if cached and not cached.is_expired():
        cached.analysis_count += 1
        db.session.commit()
        return {"analysis": cached.analysis, "domain": domain, "cached": True,
                "cached_at": cached.created_at.isoformat(), "url": normalized}

    # 2. Scrape SEO data
    try:
        seo_data = web_intel.scrape_seo_data(normalized)
    except Exception as e:
        raise Exception(f"Failed to fetch or parse URL: {str(e)}")

    # 3. AI analysis
    analysis = engine.analyze_seo_ai(seo_data, custom_api_key=custom_key)

    # 4. Save to cache
    expires = datetime.utcnow() + timedelta(days=7)
    if cached:
        cached.schema_data = seo_data.get("schema_data", [])
        cached.analysis = analysis
        cached.expires_at = expires
        cached.analysis_count += 1
        cached.queried_by = user_email
    else:
        cached = SeoAnalysis(
            url_hash=uhash, domain=domain, original_url=normalized,
            schema_data=seo_data.get("schema_data", []),
            analysis=analysis,
            queried_by=user_email,
            expires_at=expires
        )
        db.session.add(cached)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()

    return {"analysis": analysis, "domain": domain, "cached": False, "url": seo_data["final_url"]}


@api_v1.route('/analyze-seo', methods=['POST'])
@require_api_key
@limiter.limit("10 per minute")
def analyze_seo():
    body = request.get_json(silent=True) or {}
    url = body.get('url', '').strip()
    custom_key = request.headers.get('X-Gemini-Key') or body.get('gemini_api_key')

    if not url:
        return jsonify({"success": False, "error": "'url' field is required."}), 400

    if g.api_key.plan == 'free' and g.api_key.requests_today >= 10:
        return jsonify({"success": False, "error": "Free tier allows 10 analyses per day. Upgrade for more."}), 429

    try:
        result = _analyze_single_seo(url, custom_key, g.api_key.user_email)
        return jsonify(api_usage_response(g.api_key, result, "seo_intelligence"))
    except engine.QuotaExceededError as e:
        return jsonify({"success": False, "error": str(e)}), 429
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_v1.route('/analyze-seo/batch', methods=['POST'])
@require_api_key
@limiter.limit("5 per minute")
def analyze_seo_batch():
    body = request.get_json(silent=True) or {}
    urls = body.get('urls', [])
    custom_key = request.headers.get('X-Gemini-Key') or body.get('gemini_api_key')

    if not urls or not isinstance(urls, list):
        return jsonify({"success": False, "error": "'urls' must be a non-empty array."}), 400

    plan_batch_limits = {'free': 3, 'pro': 10, 'enterprise': 25}
    max_urls = plan_batch_limits.get(g.api_key.plan, 3)
    if len(urls) > max_urls:
        return jsonify({"success": False, "error": f"{g.api_key.plan.capitalize()} plan allows max {max_urls} URLs per batch."}), 400

    results = []
    errors = []
    for url in urls:
        try:
            r = _analyze_single_seo(url.strip(), custom_key, g.api_key.user_email)
            results.append({"url": url, "success": True, **r})
        except engine.QuotaExceededError as e:
            errors.append({"url": url, "success": False, "error": str(e), "type": "quota"})
            break
        except Exception as e:
            errors.append({"url": url, "success": False, "error": str(e)})

    return jsonify(api_usage_response(g.api_key,
        {"results": results, "errors": errors, "total": len(urls), "succeeded": len(results), "failed": len(errors)},
        "seo_intelligence_batch"))


# ── 404 within API namespace ─────────────────────────────────────────────────
@api_v1.app_errorhandler(404)
def not_found(e):
    if request.path.startswith('/api/'):
        return jsonify({"success": False, "error": "Endpoint not found.", "docs": Config.SITE_DOMAIN.rstrip('/') + '/api/docs'}), 404
    return e
