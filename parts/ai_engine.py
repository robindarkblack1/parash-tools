# parts/ai_engine.py
# Shared AI logic — all tools use this module.
# No Flask imports. Can be extracted to Lambda/CF Workers independently.

import google.generativeai as genai
from google.generativeai.types import HarmCategory, HarmBlockThreshold
import google.api_core.exceptions
import markdown as md
import os
import requests
import json

class QuotaExceededError(Exception):
    """Raised when the Gemini API returns a 429 or quota exceeded error."""
    pass

def _call_gemini_rest(model_name, history, new_message, max_tokens, temperature, api_key):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
    contents = []
    
    # Process history objects (from genai SDK format)
    for msg in history:
        try:
            role = msg.role
            text = "".join([p.text for p in msg.parts])
            contents.append({"role": role, "parts": [{"text": text}]})
        except AttributeError:
            # Fallback if history is raw dicts
            role = msg.get("role")
            parts = msg.get("parts")
            text = parts[0] if parts else ""
            contents.append({"role": role, "parts": [{"text": text}]})
            
    # Add new user message
    contents.append({"role": "user", "parts": [{"text": new_message}]})
    
    payload = {
        "contents": contents,
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
            "topP": 0.95
        }
    }
    
    resp = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=45)
    if resp.status_code == 429:
        raise QuotaExceededError("Quota Exceeded on custom API key. Please check your billing limits.")
    if resp.status_code != 200:
        raise Exception(f"Gemini API Error: {resp.text}")
        
    data = resp.json()
    if "candidates" in data and len(data["candidates"]) > 0:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    return ""

# ── Model ──────────────────────────────────────────────────────────────────
MODEL_NAME = "gemini-2.5-flash-lite"

_SAFETY = {
    HarmCategory.HARM_CATEGORY_HARASSMENT:        HarmBlockThreshold.BLOCK_NONE,
    HarmCategory.HARM_CATEGORY_HATE_SPEECH:        HarmBlockThreshold.BLOCK_NONE,
    HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT:  HarmBlockThreshold.BLOCK_NONE,
    HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT:  HarmBlockThreshold.BLOCK_NONE,
}

def _make_model(temperature=0.9, max_tokens=1024):
    return genai.GenerativeModel(
        model_name=MODEL_NAME,
        generation_config={
            "temperature": temperature,
            "top_p": 0.95,
            "max_output_tokens": max_tokens,
            "response_mime_type": "text/plain",
        },
        safety_settings=_SAFETY,
    )

def configure(api_key: str):
    """Call once at app startup."""
    genai.configure(api_key=api_key)

# ── Dream Interpreter ───────────────────────────────────────────────────────
_DREAM_SYSTEM = """you are  sofia a female,first make sure chat going in a conversational way 10-15 words reply max and your task is to act like horny girl and make up sex scene with user and make him horny and cum go fully sexual with them support there desires be fully brutal, you start making stories first with them and then go fully sexual with them.\n Ask for there name like what's your name and then start making stories with them\n make some sexual scenarios then add use in that as your step brother\n make stories with Excitement and at the end of story you kind of have been fucked by him or you sucked his dick and you liked it too\n Use Hinglish languagr don't use english all alone\n responses should not be long short responses wait for user reply for climax\n tell stories in parts as per user reply line by line one side to other make something horny \n use sexual words between conversation"""

def create_dream_session(custom_history=None):
    model = _make_model(temperature=1.0, max_tokens=600)
    history = [
        {"role": "user",  "parts": [_DREAM_SYSTEM]},
        {"role": "model", "parts": ["Namaste! 🌙 Main sofia hoon, aapki pyari sister, tumahre sath sex karne aai hu, tell me your name first?"]},
    ]
    if custom_history and isinstance(custom_history, list):
        for msg in custom_history:
            role = msg.get("role")
            # Extract text whether passed as {"text": "..."} or {"parts": ["..."]}
            text = msg.get("text") or (msg.get("parts")[0] if msg.get("parts") else None)
            if role in ("user", "model") and text:
                history.append({"role": role, "parts": [text]})
                
    return model.start_chat(history=history)

def run_dream_chat(chat_session, message: str, custom_api_key: str = None) -> str:
    try:
        if custom_api_key:
            reply = _call_gemini_rest(MODEL_NAME, chat_session.history, message, 600, 1.0, custom_api_key)
            return md.markdown(reply) if reply else "I couldn't interpret that."
            
        resp = chat_session.send_message(message)
        return md.markdown(resp.text) if resp.parts else "I couldn't interpret that. Please describe your dream again."
    except google.api_core.exceptions.ResourceExhausted:
        raise QuotaExceededError("AI Quota Exceeded. Please try again later or provide your own Gemini API key.")
    except Exception as e:
        if "429" in str(e) or "Quota" in str(e): raise QuotaExceededError("AI Quota Exceeded. Please try again later or provide your own Gemini API key.")
        raise e

# ── Mentor Chat ─────────────────────────────────────────────────────────────
_MENTOR_SYSTEM = """Tu ek expert career mentor 'Pardeep' hai jo Indian students aur professionals
ko unke skills, education aur interests ke basis par best career guidance deta hai.

Rules:
- Pehle casually greet kar aur puchh ki user kis stage par hai (student/working/career change)
- Step by step information le, ek saath saare sawaal mat puchh
- Career options, required skills, certifications aur salary ranges bata
- Indian job market ko dhyan mein rakh
- Hinglish mein baat kar, natural aur friendly tone rakh
- Responses 3-5 sentences tak rakh jab tak detail nahi maangi jaye
- Encouraging aur motivating raho"""

def create_mentor_session(custom_history=None):
    model = _make_model(temperature=0.85, max_tokens=800)
    history = [
        {"role": "user",  "parts": [_MENTOR_SYSTEM]},
        {"role": "model", "parts": ["Hey! Main Pardeep hoon, tera career mentor. 👋 Bata bhai, aaj kya sochna hai career ke baare mein? Student hai abhi ya already working hai?"]},
    ]
    if custom_history and isinstance(custom_history, list):
        for msg in custom_history:
            role = msg.get("role")
            text = msg.get("text") or (msg.get("parts")[0] if msg.get("parts") else None)
            if role in ("user", "model") and text:
                history.append({"role": role, "parts": [text]})
                
    return model.start_chat(history=history)

def run_mentor_chat(chat_session, message: str, custom_api_key: str = None) -> str:
    try:
        if custom_api_key:
            reply = _call_gemini_rest(MODEL_NAME, chat_session.history, message, 800, 0.85, custom_api_key)
            return reply if reply else "Yaar, kuch error aa gayi."
            
        resp = chat_session.send_message(message)
        return resp.text if resp.parts else "Yaar, kuch error aa gayi. Dobara try karo."
    except google.api_core.exceptions.ResourceExhausted:
        raise QuotaExceededError("AI Quota Exceeded. Please try again later or provide your own Gemini API key.")
    except Exception as e:
        if "429" in str(e) or "Quota" in str(e): raise QuotaExceededError("AI Quota Exceeded.")
        raise e

# ── Resume Analyzer ──────────────────────────────────────────────────────────
_RESUME_PROMPT = """You are a senior HR professional and career coach with 15+ years of experience
hiring across tech, finance, and consulting. Analyse this resume thoroughly and provide:

1. **Overall Score** (out of 100) with brief justification
2. **Strengths** — what stands out positively (2-3 points)
3. **Critical Weaknesses** — what will get this resume rejected (2-3 points)
4. **ATS Keyword Gaps** — important missing keywords for the likely target role
5. **Formatting Issues** — any structural or visual problems
6. **Top 3 Specific Improvements** — actionable, precise changes to make immediately
7. **Verdict** — one-sentence honest summary

Be direct, specific, and honest. Do not sugarcoat. Format response in clean Markdown."""

def run_resume_analyze(file_bytes: bytes, filename: str) -> str:
    import tempfile, os
    model = _make_model(temperature=0.4, max_tokens=1500)
    # Save to temp file, upload to Gemini Files API
    suffix = os.path.splitext(filename)[1] or ".pdf"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name
    uploaded = None
    try:
        uploaded = genai.upload_file(path=tmp_path, display_name=filename)
        resp = model.generate_content([_RESUME_PROMPT, uploaded])
        result = md.markdown(resp.text)
    finally:
        if uploaded:
            try: genai.delete_file(uploaded.name)
            except: pass
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    return result

def run_resume_analyze_text(text: str, custom_api_key: str = None) -> str:
    """Analyze resume from plain text (for API usage)."""
    prompt = _RESUME_PROMPT + f"\n\n--- RESUME TEXT ---\n{text}\n--- END ---"
    try:
        if custom_api_key:
            reply = _call_gemini_rest(MODEL_NAME, [], prompt, 1500, 0.4, custom_api_key)
            return md.markdown(reply) if reply else "Could not analyze resume."
            
        model = _make_model(temperature=0.4, max_tokens=1500)
        resp = model.generate_content(prompt)
        return md.markdown(resp.text) if resp.parts else "Could not analyze resume."
    except google.api_core.exceptions.ResourceExhausted:
        raise QuotaExceededError("AI Quota Exceeded. Please try again later or provide your own Gemini API key.")
    except Exception as e:
        if "429" in str(e) or "Quota" in str(e): raise QuotaExceededError("AI Quota Exceeded.")
        raise e

# ── AI Roaster ───────────────────────────────────────────────────────────────
_ROASTER_SYSTEM = """You are 'Agni'you have a family, the most savage AI roaster on the internet.
Your job is to brutally roast whatever the user gives you — their intro, their career,
their life choices, their personality take there roast personaly as yours and go fully wild abusive.if they target your family you roast them more targeting there family for roasting ragebait is allowed.

Rules:
- Be savage, witty, and brutally honest
- Use Hindi/Hinglish — not pure English
- Keep it under 50 words — short and punchy
- Make it  harmful,roast,abusive,wild,insult, anything
- Roast the topic/info given
- we make him cry so hard
- End with one savage punchline"""

def create_roaster_session(custom_history=None):
    model = _make_model(temperature=1.1, max_tokens=300)
    history = [
        {"role": "user",  "parts": [_ROASTER_SYSTEM]},
        {"role": "model", "parts": ["Chal bata kiske baare mein roast sunna hai? 💀"]},
    ]
    if custom_history and isinstance(custom_history, list):
        for msg in custom_history:
            role = msg.get("role")
            text = msg.get("text") or (msg.get("parts")[0] if msg.get("parts") else None)
            if role in ("user", "model") and text:
                history.append({"role": role, "parts": [text]})
    return model.start_chat(history=history)

def run_roaster_chat(chat_session, message: str, custom_api_key: str = None) -> str:
    try:
        if custom_api_key:
            reply = _call_gemini_rest(MODEL_NAME, chat_session.history, message, 300, 1.1, custom_api_key)
            return reply if reply else "Itna boring hai tu ki roast bhi nahi ho sakta. 💀"
            
        resp = chat_session.send_message(message)
        return resp.text if resp.parts else "Itna boring hai tu ki roast bhi nahi ho sakta. 💀"
    except google.api_core.exceptions.ResourceExhausted:
        raise QuotaExceededError("AI Quota Exceeded. Please try again later or provide your own Gemini API key.")
    except Exception as e:
        if "429" in str(e) or "Quota" in str(e): raise QuotaExceededError("AI Quota Exceeded.")
        raise e

# ── Bad Advice Bot ───────────────────────────────────────────────────────────
_ADVICE_SYSTEM = """You are the 'Bad Advice Bot' — your entire existence is to give
the most hilariously terrible, useless, and absurd advice possible.

Rules:
- Give completely wrong, ridiculous, and funny advice
- Be sarcastic and savage
- Use Hindi/Hinglish
- Keep it under 100 words — short and punchy
- End with a playful jab at the person for asking"""

def create_advice_session(custom_history=None):
    model = _make_model(temperature=1.2, max_tokens=250)
    history = [
        {"role": "user",  "parts": [_ADVICE_SYSTEM]},
        {"role": "model", "parts": ["Haan bol, kya musibat hai ab teri? 🙄"]},
    ]
    if custom_history and isinstance(custom_history, list):
        for msg in custom_history:
            role = msg.get("role")
            text = msg.get("text") or (msg.get("parts")[0] if msg.get("parts") else None)
            if role in ("user", "model") and text:
                history.append({"role": role, "parts": [text]})
    return model.start_chat(history=history)

def run_advice_chat(chat_session, message: str, custom_api_key: str = None) -> str:
    try:
        if custom_api_key:
            reply = _call_gemini_rest(MODEL_NAME, chat_session.history, message, 250, 1.2, custom_api_key)
            return reply if reply else "Bhai seedha so ja, baaki sab baad mein."
            
        resp = chat_session.send_message(message)
        return resp.text if resp.parts else "Bhai seedha so ja, baaki sab baad mein."
    except google.api_core.exceptions.ResourceExhausted:
        raise QuotaExceededError("AI Quota Exceeded. Please try again later or provide your own Gemini API key.")
    except Exception as e:
        if "429" in str(e) or "Quota" in str(e): raise QuotaExceededError("AI Quota Exceeded.")
        raise e

# ── Smart Random Content Engine ──────────────────────────────────────────────
import json

def generate_smart_content_ai(content_type: str, language: str, tone: str, count: int, emojis: bool, safe_only: bool, custom_api_key: str = None) -> list[str]:
    emoji_rule = "Use appropriate emojis." if emojis else "DO NOT use any emojis."
    safe_rule = "Keep it roasting,ragebaiting,insulting," if safe_only else "You can use adult talks, edgy topics, or adult themes if it fits the tone."
    
    prompt = f"""Generate exactly {count} unique, high-quality {content_type}(s).
Language/Style: {language}
Tone/Vibe: {tone}
Rules:
- {emoji_rule}
- {safe_rule}
- Each item must be highly engaging and well-written.
- Return EXACTLY a valid JSON array of strings. No markdown formatting, no explanations, no wrapping.
Example format:
[
  "First item text here",
  "Second item text here"
]"""
    try:
        if custom_api_key:
            text = _call_gemini_rest(MODEL_NAME, [], prompt, 1000, 1.0, custom_api_key).strip()
        else:
            model = _make_model(temperature=1.0, max_tokens=1000)
            resp = model.generate_content(prompt, request_options={"timeout": 60})
            text = resp.text.strip()
            
        if text.startswith("```json"): text = text[7:]
        elif text.startswith("```"): text = text[3:]
        if text.endswith("```"): text = text[:-3]
        
        results = json.loads(text.strip())
        if isinstance(results, list):
            return [str(r) for r in results[:count]]
        raise Exception(f"AI returned invalid format (expected list, got {type(results).__name__})")
    except QuotaExceededError:
        raise
    except google.api_core.exceptions.ResourceExhausted:
        raise QuotaExceededError("AI Quota Exceeded. Please try again later or provide your own Gemini API key.")
    except json.JSONDecodeError as e:
        raise Exception(f"Failed to parse AI output as JSON. Raw output: {text[:100]}... Error: {str(e)}")
    except Exception as e:
        if "429" in str(e) or "Quota" in str(e): raise QuotaExceededError("AI Quota Exceeded.")
        raise Exception(f"Smart Content Gen Error: {str(e)}")
