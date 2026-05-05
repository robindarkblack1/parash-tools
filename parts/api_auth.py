# parts/api_auth.py
# API key authentication decorator + rate limiting

from functools import wraps
from flask import request, jsonify, g
from parts.models import db, ApiKey
from parts.config import Config
from datetime import date

DOCS_URL = lambda: Config.SITE_DOMAIN.rstrip('/') + '/api/docs'


def require_api_key(f):
    """Decorator: validates API key, enforces rate limit, attaches key obj to g.api_key"""
    @wraps(f)
    def decorated(*args, **kwargs):
        # Accept key from header OR query param
        raw_key = (
            request.headers.get('X-API-Key') or
            request.args.get('api_key') or
            (request.get_json(silent=True) or {}).get('api_key')
        )

        if not raw_key:
            return jsonify({
                "success": False,
                "error": "API key required. Pass it via X-API-Key header or ?api_key= query param.",
                "docs": DOCS_URL()
            }), 401

        key_obj = ApiKey.query.filter_by(key=raw_key, is_active=True).first()
        if not key_obj:
            return jsonify({
                "success": False,
                "error": "Invalid or inactive API key.",
                "docs": DOCS_URL()
            }), 401

        # Reset counter if new day
        key_obj.reset_if_new_day()

        # Check rate limit
        if key_obj.requests_today >= key_obj.daily_limit:
            return jsonify({
                "success": False,
                "error": f"Daily rate limit exceeded ({key_obj.daily_limit} requests/day for '{key_obj.plan}' plan).",
                "usage": {
                    "requests_today": key_obj.requests_today,
                    "limit": key_obj.daily_limit,
                    "plan": key_obj.plan,
                    "resets": "Midnight UTC"
                }
            }), 429

        # Attach key to Flask g for use in route
        g.api_key = key_obj
        g.api_user = key_obj.user_email
        return f(*args, **kwargs)

    return decorated


def api_usage_response(key_obj: ApiKey, data: dict, tool: str) -> dict:
    """Standard API response envelope."""
    key_obj.increment()
    return {
        "success": True,
        "tool": tool,
        "data": data,
        "usage": {
            "requests_today": key_obj.requests_today,
            "limit": key_obj.daily_limit,
            "plan": key_obj.plan,
            "remaining": max(0, key_obj.daily_limit - key_obj.requests_today)
        }
    }
