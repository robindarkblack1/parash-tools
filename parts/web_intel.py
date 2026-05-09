# parts/web_intel.py
# Standalone web scraper + technology detection layer.
# No Flask imports. Safe to call from routes or background tasks.

import re
import hashlib
import requests
import json
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup
from markdownify import markdownify

# ── HTTP config ────────────────────────────────────────────────────────────────
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
_TIMEOUT = 20  # seconds


def normalize_url(url: str) -> str:
    """Ensure URL has a scheme. Default to https."""
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def get_domain(url: str) -> str:
    parsed = urlparse(normalize_url(url))
    return parsed.netloc.lower().lstrip("www.")


def url_hash(url: str) -> str:
    """MD5 of the normalized URL for cache keying."""
    return hashlib.md5(normalize_url(url).encode()).hexdigest()


# ── Scraper ────────────────────────────────────────────────────────────────────
def scrape_url(url: str) -> dict:
    """
    Fetch and parse a webpage.
    Returns a dict with title, meta_description, headings, visible_text,
    og_tags, canonical_url, internal_links_sample, and raw_html.
    Raises on failure.
    """
    url = normalize_url(url)
    resp = requests.get(url, headers=_HEADERS, timeout=_TIMEOUT, allow_redirects=True)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    # ── Meta tags ──
    title = soup.title.get_text(strip=True) if soup.title else ""
    meta_desc = ""
    meta_desc_tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    if meta_desc_tag:
        meta_desc = meta_desc_tag.get("content", "")

    # ── OG tags ──
    og_tags = {}
    for tag in soup.find_all("meta", property=re.compile(r"^og:")):
        og_tags[tag.get("property", "")[3:]] = tag.get("content", "")

    # ── Canonical ──
    canonical = ""
    can_tag = soup.find("link", rel="canonical")
    if can_tag:
        canonical = can_tag.get("href", "")

    # ── Headings ──
    headings = {
        "h1": [t.get_text(strip=True) for t in soup.find_all("h1")][:5],
        "h2": [t.get_text(strip=True) for t in soup.find_all("h2")][:8],
        "h3": [t.get_text(strip=True) for t in soup.find_all("h3")][:8],
    }

    # ── Visible text (stripped, capped at 6000 chars) ──
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header"]):
        tag.decompose()
    visible_text = " ".join(soup.stripped_strings)[:6000]

    # ── Internal link sample ──
    base = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    internal_links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith("/") or href.startswith(base):
            full = urljoin(base, href)
            text = a.get_text(strip=True)
            if text:
                internal_links.append({"url": full, "text": text})
    internal_links = internal_links[:20]

    return {
        "title": title,
        "meta_description": meta_desc,
        "og_tags": og_tags,
        "canonical_url": canonical or url,
        "headings": headings,
        "visible_text": visible_text,
        "internal_links_sample": internal_links,
        "final_url": resp.url,
        "status_code": resp.status_code,
        "_html": resp.text,  # kept for tech detection, stripped before storage
        "_resp_headers": dict(resp.headers),
    }


# ── Technology Detector ────────────────────────────────────────────────────────
def detect_technologies(html: str, resp_headers: dict) -> dict:
    """
    Scan HTML and HTTP headers for technology signals.
    Returns a dict of categorized detected technologies.
    """
    html_lower = html.lower()
    server_header = resp_headers.get("Server", "").lower()
    x_powered = resp_headers.get("X-Powered-By", "").lower()
    via_header = resp_headers.get("Via", "").lower()
    cf_ray = "cf-ray" in {k.lower() for k in resp_headers}

    detected = {
        "cms": [],
        "js_frameworks": [],
        "analytics": [],
        "payments": [],
        "hosting": [],
        "ecommerce": [],
        "other": [],
    }

    # ── CMS ──
    cms_signals = {
        "WordPress": ["wp-content", "wp-includes", "wp-json", "xmlrpc.php"],
        "Shopify": ["cdn.shopify.com", "shopify.com/s/", "shopify-section"],
        "Webflow": ["webflow.com", "data-wf-page"],
        "Wix": ["wix.com", "_wix_"],
        "Squarespace": ["squarespace.com", "squarespace-cdn"],
        "Ghost": ["/ghost/", "ghost-url"],
        "Drupal": ["drupal.js", "drupal.settings"],
        "Joomla": ["joomla", "/components/com_"],
    }
    for name, signals in cms_signals.items():
        if any(s in html_lower for s in signals):
            detected["cms"].append(name)

    # ── JS Frameworks ──
    fw_signals = {
        "React": ["react.production.min.js", "react-dom", "__reactfiber", "data-reactroot"],
        "Vue.js": ["vue.min.js", "vue.runtime", "__vue__", "v-bind:", "v-model="],
        "Angular": ["angular.min.js", "ng-version", "ng-app="],
        "Next.js": ["_next/static", "__next_data__", "next/dist"],
        "Nuxt.js": ["_nuxt/", "__nuxt__", "nuxtjs"],
        "Svelte": ["svelte", "__svelte"],
        "jQuery": ["jquery.min.js", "jquery-"],
        "Alpine.js": ["alpinejs", "x-data="],
        "HTMX": ["htmx.min.js", "hx-get="],
    }
    for name, signals in fw_signals.items():
        if any(s in html_lower for s in signals):
            detected["js_frameworks"].append(name)

    # ── Analytics ──
    analytics_signals = {
        "Google Analytics": ["google-analytics.com", "gtag.js", "ga('send'", "googletag"],
        "Facebook Pixel": ["connect.facebook.net/en_us/fbevents", "fbq("],
        "Hotjar": ["hotjar.com", "hjid"],
        "Microsoft Clarity": ["clarity.ms", "clarity("],
        "Mixpanel": ["mixpanel.com", "mixpanel.track"],
        "Segment": ["cdn.segment.com", "analytics.track"],
        "Heap": ["heapanalytics.com", "heap.track"],
        "PostHog": ["posthog.com", "posthog.capture"],
        "Plausible": ["plausible.io"],
        "Umami": ["umami.is"],
    }
    for name, signals in analytics_signals.items():
        if any(s in html_lower for s in signals):
            detected["analytics"].append(name)

    # ── Payment Providers ──
    payment_signals = {
        "Stripe": ["stripe.com/v3", "stripe.js", "stripe.createToken"],
        "PayPal": ["paypal.com/sdk", "paypalobjects.com"],
        "Razorpay": ["razorpay.com", "rzp_"],
        "Braintree": ["braintreegateway.com", "braintree-web"],
        "Paddle": ["paddle.com", "Paddle.Setup"],
        "LemonSqueezy": ["lemonsqueezy.com"],
        "Gumroad": ["gumroad.com", "gumroad-script"],
    }
    for name, signals in payment_signals.items():
        if any(s in html_lower for s in signals):
            detected["payments"].append(name)

    # ── E-commerce ──
    ecomm_signals = {
        "WooCommerce": ["woocommerce", "wc-add-to-cart"],
        "Magento": ["mage/cookies.js", "magento"],
        "BigCommerce": ["bigcommerce.com", "bigcommerce_"],
        "PrestaShop": ["prestashop"],
        "OpenCart": ["opencart", "catalog/view/theme"],
    }
    for name, signals in ecomm_signals.items():
        if any(s in html_lower for s in signals):
            detected["ecommerce"].append(name)

    # ── Hosting / CDN ──
    if cf_ray or "cloudflare" in server_header:
        detected["hosting"].append("Cloudflare")
    if "vercel" in server_header or "x-vercel-id" in {k.lower() for k in resp_headers}:
        detected["hosting"].append("Vercel")
    if "netlify" in server_header or "x-nf-request-id" in {k.lower() for k in resp_headers}:
        detected["hosting"].append("Netlify")
    if "github" in server_header or "fastly" in via_header:
        detected["hosting"].append("GitHub Pages / Fastly")
    if "aws" in server_header or "awselb" in server_header or "x-amz-cf-id" in {k.lower() for k in resp_headers}:
        detected["hosting"].append("AWS")
    if "gws" in server_header or "x-goog-" in " ".join(resp_headers.keys()).lower():
        detected["hosting"].append("Google Cloud")
    if "x-powered-by" in {k.lower() for k in resp_headers}:
        if x_powered:
            detected["other"].append(f"X-Powered-By: {x_powered}")

    # Deduplicate
    for k in detected:
        detected[k] = list(dict.fromkeys(detected[k]))

    return detected


def build_intel_payload(url: str) -> dict:
    """
    High-level function that scrapes + detects technologies.
    Returns a clean dict safe to pass to AI engine (no raw HTML).
    Raises on network or scraping failure.
    """
    scraped = scrape_url(url)
    raw_html = scraped.pop("_html")
    resp_headers = scraped.pop("_resp_headers")

    technologies = detect_technologies(raw_html, resp_headers)

    return {
        "scraped": scraped,
        "technologies": technologies,
        "domain": get_domain(url),
        "final_url": scraped.get("final_url", url),
    }

# ── SEO Data Extractor ─────────────────────────────────────────────────────────
def scrape_seo_data(url: str) -> dict:
    """
    Fetch and parse a webpage for SEO auditing.
    Extracts JSON-LD schema blocks and converts visible content to Markdown.
    """
    url = normalize_url(url)
    resp = requests.get(url, headers=_HEADERS, timeout=_TIMEOUT, allow_redirects=True)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else ""

    # ── Extract JSON-LD Schemas ──
    schemas = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            if script.string:
                schema_content = json.loads(script.string)
                if isinstance(schema_content, list):
                    schemas.extend(schema_content)
                else:
                    schemas.append(schema_content)
        except (json.JSONDecodeError, TypeError):
            continue

    # ── Convert Content to Markdown ──
    main_content = soup.find("main") or soup.find("article") or soup.find("body")
    
    if main_content:
        # Strip noisy elements before markdown conversion
        for tag in main_content(["nav", "footer", "aside", "style", "script", "noscript", "svg", "form", "iframe", "header"]):
            tag.decompose()
        markdown_text = markdownify(str(main_content), heading_style="ATX").strip()
    else:
        markdown_text = ""

    if len(markdown_text) > 30000:
        markdown_text = markdown_text[:30000] + "\n\n[Content truncated for length...]"

    return {
        "title": title,
        "schema_data": schemas,
        "markdown_content": markdown_text,
        "final_url": resp.url,
        "status_code": resp.status_code,
    }
