# parts/ai_engine.py
# Shared AI logic — all tools use this module.
# No Flask imports. Can be extracted to Lambda/CF Workers independently.

import google.generativeai as genai
from google.generativeai.types import HarmCategory, HarmBlockThreshold
import markdown as md
import os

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

def run_dream_chat(chat_session, message: str) -> str:
    resp = chat_session.send_message(message)
    return md.markdown(resp.text) if resp.parts else "I couldn't interpret that. Please describe your dream again."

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

def run_mentor_chat(chat_session, message: str) -> str:
    resp = chat_session.send_message(message)
    return resp.text if resp.parts else "Yaar, kuch error aa gayi. Dobara try karo."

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

def run_resume_analyze_text(text: str) -> str:
    """Analyze resume from plain text (for API usage)."""
    model = _make_model(temperature=0.4, max_tokens=1500)
    prompt = _RESUME_PROMPT + f"\n\n--- RESUME TEXT ---\n{text}\n--- END ---"
    resp = model.generate_content(prompt)
    return md.markdown(resp.text) if resp.parts else "Could not analyze resume."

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

def run_roaster_chat(chat_session, message: str) -> str:
    resp = chat_session.send_message(message)
    return resp.text if resp.parts else "Itna boring hai tu ki roast bhi nahi ho sakta. 💀"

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

def run_advice_chat(chat_session, message: str) -> str:
    resp = chat_session.send_message(message)
    return resp.text if resp.parts else "Bhai seedha so ja, baaki sab baad mein."
