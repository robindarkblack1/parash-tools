import requests, json

# Make sure your Flask server is running on port 5000
KEY = "cdc88e2b48842371a032952d70adafb418f5ff69351fcbb929d2e503c27cdacb"
URL = "http://127.0.0.1:5000/api/v1/analyze-website"

resp = requests.post(URL, headers={"X-API-Key": KEY, "Content-Type": "application/json"},
                     json={"url": "https://stripe.com"}, timeout=60)
print("STATUS:", resp.status_code)
data = resp.json()
print("SUCCESS:", data.get("success"))
if data.get("success"):
    d = data["data"]
    print("DOMAIN:", d.get("domain"))
    print("CACHED:", d.get("cached"))
    a = d.get("analysis", {})
    print("BUSINESS TYPE:", a.get("business_type"))
    print("PRICING MODEL:", a.get("pricing_model"))
    print("CONFIDENCE:", a.get("confidence_score"))
    print("TECHS:", json.dumps(d.get("technologies", {}), indent=2))
else:
    print("ERROR:", data.get("error"))
