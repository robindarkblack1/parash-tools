from flask import Blueprint, render_template, request, jsonify, flash, redirect
from parts.extenstion import limiter
from parts.models import ToolConfig, SeoAnalysis, db
import parts.web_intel as web_intel
import parts.ai_engine as engine
from datetime import datetime, timedelta
from sqlalchemy import func
import re

ai_seo = Blueprint('ai_seo', __name__)

# Global domain scan limit — no matter what IP or device, a domain
# can only trigger FRESH AI scans this many times in total.
DOMAIN_GLOBAL_FRESH_LIMIT = 2

@ai_seo.route('/seo-auditor')
def seo_home():
    tool = ToolConfig.query.filter_by(tool_name='seo_auditor', is_active=True).first()
    if not tool:
        flash("The SEO Auditor tool is currently disabled for maintenance.", "error")
        return redirect('/tools')
    return render_template('tools/ai/ai_seo.html')


@ai_seo.route('/seo-auditor/scan', methods=['POST'])
@limiter.limit("2 per day")   # Layer 2: IP-based hard cap (flask-limiter)
def seo_scan():
    try:
        tool = ToolConfig.query.filter_by(tool_name='seo_auditor', is_active=True).first()
        if not tool:
            return jsonify({"success": False, "error": "Tool is currently disabled."}), 403

        data = request.get_json()
        url = (data.get('url') or '').strip()

        if not url:
            return jsonify({"success": False, "error": "URL is required."}), 400

        # ── URL Validation ────────────────────────────────────────────────────
        url_regex = re.compile(
            r'^(?:http|ftp)s?://'
            r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+(?:[A-Z]{2,6}\.?|[A-Z0-9-]{2,}\.?)|'
            r'localhost|\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'
            r'(?::\d+)?(?:/?|[/?]\S+)$', re.IGNORECASE)

        if not re.match(url_regex, url):
            return jsonify({"success": False, "error": "Invalid URL. Please provide a valid URL starting with https://"}), 400

        normalized = web_intel.normalize_url(url)
        uhash      = web_intel.url_hash(normalized)
        domain     = web_intel.get_domain(normalized)

        # ── Layer 1a: Cache lookup (skip stale or missing content_analysis) ──
        cached = SeoAnalysis.query.filter_by(url_hash=uhash).first()
        cache_valid = (
            cached and
            not cached.is_expired() and
            cached.analysis and
            cached.analysis.get("content_analysis") is not None
        )
        if cache_valid:
            cached.analysis_count += 1
            db.session.commit()
            return jsonify({
                "success": True,
                "analysis": cached.analysis,
                "domain": domain,
                "cached": True,
                "scans_remaining": None   # cache hits don't burn quota
            })

        # ── Layer 3: Global domain fresh-scan limit ───────────────────────────
        domain_fresh_total = db.session.query(
            func.sum(SeoAnalysis.fresh_scan_count)
        ).filter_by(domain=domain).scalar() or 0

        if domain_fresh_total >= DOMAIN_GLOBAL_FRESH_LIMIT:
            # Return whatever cached data we have (even if expired), else block
            best_cache = (
                SeoAnalysis.query.filter_by(domain=domain)
                .order_by(SeoAnalysis.created_at.desc()).first()
            )
            if best_cache and best_cache.analysis:
                best_cache.analysis_count += 1
                db.session.commit()
                return jsonify({
                    "success": True,
                    "analysis": best_cache.analysis,
                    "domain": domain,
                    "cached": True,
                    "domain_limit_reached": True,
                    "scans_remaining": 0
                })
            return jsonify({
                "success": False,
                "error": f"This domain has reached the global scan limit of {DOMAIN_GLOBAL_FRESH_LIMIT} scans. Please try a different URL."
            }), 429

        # ── Fresh AI analysis ─────────────────────────────────────────────────
        seo_data = web_intel.scrape_seo_data(normalized)
        analysis = engine.analyze_seo_ai(seo_data)

        # ── Save / update cache ───────────────────────────────────────────────
        expires = datetime.utcnow() + timedelta(days=7)
        if cached:
            cached.schema_data       = seo_data.get("schema_data", [])
            cached.analysis          = analysis
            cached.expires_at        = expires
            cached.analysis_count    += 1
            cached.fresh_scan_count  += 1
        else:
            cached = SeoAnalysis(
                url_hash=uhash, domain=domain, original_url=normalized,
                schema_data=seo_data.get("schema_data", []),
                analysis=analysis, expires_at=expires,
                fresh_scan_count=1
            )
            db.session.add(cached)
        db.session.commit()

        # How many domain-fresh scans are left globally?
        domain_fresh_total += 1
        scans_remaining = max(0, DOMAIN_GLOBAL_FRESH_LIMIT - domain_fresh_total)

        return jsonify({
            "success": True,
            "analysis": analysis,
            "domain": domain,
            "cached": False,
            "scans_remaining": scans_remaining
        })

    except engine.QuotaExceededError:
        return jsonify({"success": False, "error": "AI quota exceeded. Please try again later."}), 429
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
