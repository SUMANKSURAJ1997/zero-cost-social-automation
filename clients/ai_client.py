"""Free-tier Gemini AI text generator with deterministic fallback."""

import os
import requests


def generate_post_text(prompt: str, fallback_text: str) -> str:
    """Generate post text via Google Gemini free tier, or return fallback."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return fallback_text

    model = os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest").strip()
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.9, "maxOutputTokens": 400},
    }
    resp = requests.post(url, json=payload, timeout=45)
    resp.raise_for_status()
    data = resp.json()
    candidates = data.get("candidates", [])
    if not candidates:
        return fallback_text
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts).strip()
    return text or fallback_text
