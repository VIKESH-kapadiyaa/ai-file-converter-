"""
intent_detector.py — AI-powered intent detection
Step 1: Rule-based regex (fast, always-on)
Step 2: TinyLlama via Ollama (fallback for complex commands)

Note: TinyLlama is lightweight (600MB) compared to Phi-3 (2GB)
To use: ollama pull tinyllama
"""

import re
import os
import requests
from dotenv import load_dotenv

load_dotenv()

OLLAMA_URL   = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "tinyllama")

# All valid output formats the system supports
VALID_FORMATS = ["pdf", "docx", "pptx", "xlsx", "txt", "csv", "odt", "rtf"]

# Aliases: common words the user might say instead of exact format
FORMAT_ALIASES: dict[str, str] = {
    # PDF
    "pdf": "pdf",
    "portable": "pdf",
    # Word / DOCX
    "docx": "docx",
    "doc": "docx",
    "word": "docx",
    "document": "docx",
    # PowerPoint / PPTX
    "pptx": "pptx",
    "ppt": "pptx",
    "powerpoint": "pptx",
    "presentation": "pptx",
    "slides": "pptx",
    "slide": "pptx",
    # Excel / XLSX
    "xlsx": "xlsx",
    "xls": "xlsx",
    "excel": "xlsx",
    "spreadsheet": "xlsx",
    # Plain text
    "txt": "txt",
    "text": "txt",
    "plain": "txt",
    # CSV
    "csv": "csv",
    "comma": "csv",
    # ODT
    "odt": "odt",
    "opendocument": "odt",
    # RTF
    "rtf": "rtf",
    "rich": "rtf",
}


# ── Step 1: Rule-based detector ───────────────────────────────────────────────
def detect_with_rules(command: str) -> str | None:
    """
    Fast keyword/alias scan of the user command.
    Returns a valid format string or None if nothing matched.
    """
    command_lower = command.lower()

    # Tokenize (split on spaces + punctuation)
    tokens = re.split(r"[\s,.\-_/\\()]+", command_lower)

    # Check each token against alias map
    for token in tokens:
        token = token.strip()
        if token in FORMAT_ALIASES:
            return FORMAT_ALIASES[token]

    # Fallback: substring scan for exact format names
    for fmt in VALID_FORMATS:
        if fmt in command_lower:
            return fmt

    return None


# ── Step 2: Cloud APIs & Ollama Fallbacks ─────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY   = os.getenv("GROQ_API_KEY")

def detect_with_gemini(command: str) -> str | None:
    """Use Gemini API (free tier) for intent detection."""
    prompt = f"""You are a file conversion assistant.
Your ONLY job is to extract the target file format from the user's command.
Reply with ONLY the format extension in lowercase. No explanation. No punctuation. No extra words.
Valid formats: pdf, docx, pptx, xlsx, txt, csv, odt, rtf

Examples:
User: "convert this to pdf" → pdf
User: "i need a word document" → docx
User: "turn this into a spreadsheet" → xlsx
User: "make it a presentation" → pptx

User command: "{command}"
Target format:"""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 10
        }
    }
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
        res_json = response.json()
        raw = res_json["candidates"][0]["content"]["parts"][0]["text"].strip().lower()
        cleaned = re.sub(r"[^a-z]", " ", raw).split()
        for word in cleaned:
            if word in VALID_FORMATS:
                return word
    except Exception as e:
        print(f"[intent_detector] Gemini API error: {e}")
    return None


def detect_with_groq(command: str) -> str | None:
    """Use Groq API for intent detection."""
    prompt = f"""You are a file conversion assistant.
Your ONLY job is to extract the target file format from the user's command.
Reply with ONLY the format extension in lowercase. No explanation. No punctuation. No extra words.
Valid formats: pdf, docx, pptx, xlsx, txt, csv, odt, rtf

User command: "{command}"
Target format:"""

    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "llama-3.3-70b-specdec",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1,
        "max_tokens": 10
    }
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
        res_json = response.json()
        raw = res_json["choices"][0]["message"]["content"].strip().lower()
        cleaned = re.sub(r"[^a-z]", " ", raw).split()
        for word in cleaned:
            if word in VALID_FORMATS:
                return word
    except Exception as e:
        print(f"[intent_detector] Groq API error: {e}")
    return None


def detect_with_ollama(command: str) -> str | None:
    """Ask TinyLlama to extract the target format from the user's command."""
    prompt = f"""You are a file conversion assistant.
Your ONLY job is to extract the target file format from the user's command.
Reply with ONLY the format extension in lowercase. No explanation. No punctuation. No extra words.
Valid formats: pdf, docx, pptx, xlsx, txt, csv, odt, rtf

User command: "{command}"
Target format:"""

    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "num_predict": 10,
                }
            },
            timeout=15
        )
        response.raise_for_status()
        raw = response.json().get("response", "").strip().lower()
        cleaned = re.sub(r"[^a-z]", " ", raw).split()
        for word in cleaned:
            if word in VALID_FORMATS:
                return word
    except requests.exceptions.ConnectionError:
        print("[intent_detector] WARNING: Ollama not running - skipping LLM fallback")
    except requests.exceptions.Timeout:
        print("[intent_detector] WARNING: Ollama timed out - skipping LLM fallback")
    except Exception as e:
        print(f"[intent_detector] WARNING: LLM error: {e}")
    return None


def detect_with_llm(command: str) -> str | None:
    """Orchestrate intent detection using configured LLM providers."""
    if GEMINI_API_KEY:
        print(f"[intent_detector] Calling Gemini API...")
        return detect_with_gemini(command)
    elif GROQ_API_KEY:
        print(f"[intent_detector] Calling Groq API...")
        return detect_with_groq(command)
    else:
        print(f"[intent_detector] Calling local Ollama ({OLLAMA_MODEL})...")
        return detect_with_ollama(command)



# ── Step 3: Combined detector (public API) ────────────────────────────────────
def detect_intent(command: str) -> str:
    """
    Detect the target file format from a natural language command.

    Priority:
      1. Rule-based (instant, no model needed)
      2. TinyLlama via Ollama (handles complex/ambiguous commands)

    Returns:
        A valid format string e.g. "pdf", "docx"

    Raises:
        ValueError — if neither method could detect a valid format
    """
    if not command or not command.strip():
        raise ValueError("Command is empty. Please type what format you want.")

    # 1. Try rule-based first
    fmt = detect_with_rules(command)
    if fmt:
        print(f"[intent_detector] RULE-BASED detected: '{fmt}'")
        return fmt

    # 2. Fall back to TinyLlama
    print(f"[intent_detector] LLM: Trying TinyLlama for: '{command}'")
    fmt = detect_with_llm(command)
    if fmt:
        print(f"[intent_detector] TINYLLAMA detected: '{fmt}'")
        return fmt

    raise ValueError(
        f"Could not detect a target format from: '{command}'. "
        f"Try saying something like 'convert to pdf' or 'give me a docx'."
    )
