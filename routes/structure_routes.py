from flask import Blueprint, render_template, request, make_response
from datetime import datetime
from parts.config import Config

structure_routes = Blueprint('structure_routes', __name__)

@structure_routes.route('/api/docs')
def api_docs():
    return render_template('api_docs.html')


@structure_routes.route('/')
def home():
    return render_template('index.html')

@structure_routes.route('/about')
def about():
    return render_template('structure/about.html')

@structure_routes.route('/tools')
def tools():
    return render_template('utils/tools.html')

@structure_routes.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        # Future: send email or store in DB
        from flask import flash, redirect, url_for
        flash('Thanks for reaching out! We\'ll get back to you within 48 hours.', 'success')
        return redirect(url_for('structure_routes.contact'))
    return render_template('structure/contact.html')

@structure_routes.route('/get_started')
def get_started():
    name = request.args.get('name')
    return render_template('structure/getstarted.html', name=name)

@structure_routes.route('/privacy-policy')
def privacy():
    return render_template('legal/privacy.html')

@structure_routes.route('/terms')
def terms():
    return render_template('legal/terms.html')

@structure_routes.route('/sitemap.xml')
def sitemap():
    pages = [
        {'url': '/',                      'priority': '1.0', 'freq': 'weekly'},
        {'url': '/tools',                 'priority': '0.9', 'freq': 'weekly'},
        {'url': '/about',                 'priority': '0.7', 'freq': 'monthly'},
        {'url': '/contact',               'priority': '0.6', 'freq': 'monthly'},
        {'url': '/privacy-policy',        'priority': '0.4', 'freq': 'yearly'},
        {'url': '/terms',                 'priority': '0.4', 'freq': 'yearly'},
        {'url': '/Youtube-video-download','priority': '0.9', 'freq': 'weekly'},
        {'url': '/Insta-video-download',  'priority': '0.8', 'freq': 'weekly'},
        {'url': '/ai/resume',             'priority': '0.9', 'freq': 'weekly'},
        {'url': '/ai/mentor',             'priority': '0.8', 'freq': 'weekly'},
        {'url': '/ai/dream',              'priority': '0.8', 'freq': 'weekly'},
        {'url': '/ai/roaster',            'priority': '0.7', 'freq': 'weekly'},
        {'url': '/ai/advice',             'priority': '0.7', 'freq': 'weekly'},
        {'url': '/ai/shell',              'priority': '0.7', 'freq': 'monthly'},
        {'url': '/signup',                'priority': '0.6', 'freq': 'monthly'},
        {'url': '/login',                 'priority': '0.5', 'freq': 'monthly'},
    ]
    today = datetime.utcnow().strftime('%Y-%m-%d')
    base = Config.SITE_DOMAIN.rstrip('/')
    xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>',
                 '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for p in pages:
        xml_lines.append(f"""  <url>
    <loc>{base}{p['url']}</loc>
    <lastmod>{today}</lastmod>
    <changefreq>{p['freq']}</changefreq>
    <priority>{p['priority']}</priority>
  </url>""")
    xml_lines.append('</urlset>')
    resp = make_response('\n'.join(xml_lines))
    resp.headers['Content-Type'] = 'application/xml'
    return resp

@structure_routes.route('/robots.txt')
def robots():
    sitemap_url = Config.SITE_DOMAIN.rstrip('/') + '/sitemap.xml'
    content = f"""User-agent: *
Allow: /
Disallow: /admin
Disallow: /admin_dashboard
Disallow: /admin/
Disallow: /logout_admin
Disallow: /session

Sitemap: {sitemap_url}
"""
    resp = make_response(content)
    resp.headers['Content-Type'] = 'text/plain'

    return resp
