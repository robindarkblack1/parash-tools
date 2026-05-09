from parts.web_intel import scrape_seo_data
from parts.ai_engine import analyze_seo_ai, configure
from parts.config import Config

configure(Config.API_KEY)

url = "https://example.com"
print(f"Scraping {url}...")
try:
    seo_data = scrape_seo_data(url)
    print("Scrape successful!")
    print(f"Title: {seo_data['title']}")
    print(f"Schemas Found: {len(seo_data['schema_data'])}")
    print(f"Markdown Length: {len(seo_data['markdown_content'])}")
    
    print("\nAnalyzing with Gemini...")
    analysis = analyze_seo_ai(seo_data)
    print("Analysis successful!")
    print("Keys returned:", analysis.keys())
    print("Overall Rating:", analysis.get('overall_rating'))
except Exception as e:
    print(f"Error: {str(e)}")
