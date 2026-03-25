"""
Omi French ↔ English Real-Time Translator
==========================================
- Receives real-time French transcripts from your Omi device
- Translates French → English and sends a push notification to your phone
- Serves a web UI where you type English replies → translated to French to read aloud
"""

import os
import json
import asyncio
from collections import defaultdict
from typing import Optional

import httpx
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Omi French-English Translator")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
OMI_APP_ID = os.environ.get("OMI_APP_ID", "")
OMI_APP_SECRET = os.environ.get("OMI_APP_SECRET", "")

# Per-session conversation buffer: session_id -> list of transcript segments
session_buffers: dict[str, list[dict]] = defaultdict(list)
# Per-uid latest translation for the web UI to poll
latest_translations: dict[str, list[dict]] = defaultdict(list)


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

async def call_claude(prompt: str) -> str:
    """Call Claude claude-sonnet-4-20250514 with the given prompt and return the text."""
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 1000,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data["content"][0]["text"].strip()


async def send_omi_notification(uid: str, message: str, title: str = "🇫🇷 Translation") -> bool:
    """Send a push notification to the user's Omi app."""
    if not OMI_APP_ID or not OMI_APP_SECRET:
        print("⚠️  OMI_APP_ID/SECRET not set — skipping push notification")
        return False
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.post(
            f"https://api.omi.me/v1/apps/notifications?uid={uid}",
            headers={
                "app_id": OMI_APP_ID,
                "app_secret": OMI_APP_SECRET,
                "content-type": "application/json",
            },
            json={
                "notification": {
                    "title": title,
                    "body": message,
                }
            },
        )
        return resp.status_code == 200


# ─────────────────────────────────────────────
# Omi Webhook: Real-Time Transcript
# ─────────────────────────────────────────────

@app.post("/webhook/transcript")
async def receive_transcript(request: Request, uid: str, session_id: Optional[str] = None):
    """
    Omi sends real-time transcript segments here.
    We accumulate them and translate French → English.
    """
    try:
        segments = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    if not segments:
        return {"status": "empty"}

    key = session_id or uid

    # Accumulate new segments (avoid duplicates by checking start time)
    existing_starts = {s.get("start") for s in session_buffers[key]}
    new_segments = [s for s in segments if s.get("start") not in existing_starts]

    if not new_segments:
        return {"status": "no_new_segments"}

    session_buffers[key].extend(new_segments)

    # Build the French text from new segments only
    french_text = " ".join(s.get("text", "").strip() for s in new_segments if s.get("text", "").strip())

    if not french_text:
        return {"status": "no_text"}

    # Detect if it's actually French before translating
    prompt = f"""You are a French to English translator for live conversation support.

The following text was just spoken (may be French or already English):
"{french_text}"

If the text is in French, translate it to natural, clear English.
If it's already English, return it as-is.
If it's a mix, translate the French parts.
Return ONLY the English text with no preamble, no quotation marks, no explanations."""

    try:
        english_text = await call_claude(prompt)
    except Exception as e:
        print(f"Claude error: {e}")
        return {"status": "translation_error"}

    # Store for web UI polling
    entry = {
        "french": french_text,
        "english": english_text,
        "session_id": key,
    }
    latest_translations[uid].append(entry)
    # Keep only last 50 entries
    latest_translations[uid] = latest_translations[uid][-50:]

    # Send push notification to Omi app
    asyncio.create_task(
        send_omi_notification(uid, english_text, title="🇫🇷→🇬🇧 They said:")
    )

    return {"status": "ok", "english": english_text}


# ─────────────────────────────────────────────
# API: Translate English reply → French
# ─────────────────────────────────────────────

@app.post("/translate/to-french")
async def translate_to_french(request: Request):
    """
    Takes English text from the web UI reply box and returns French translation.
    """
    body = await request.json()
    english_text = body.get("text", "").strip()

    if not english_text:
        raise HTTPException(status_code=400, detail="No text provided")

    prompt = f"""Translate the following English text to natural, spoken French.
Return ONLY the French translation — no preamble, no quotation marks, no explanations.

English: "{english_text}"
French:"""

    try:
        french_text = await call_claude(prompt)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Translation error: {e}")

    return {"french": french_text, "english": english_text}


# ─────────────────────────────────────────────
# API: Poll latest translations (for web UI)
# ─────────────────────────────────────────────

@app.get("/translations/{uid}")
async def get_translations(uid: str, since: int = 0):
    """Return translations for the given uid, offset by `since`."""
    all_entries = latest_translations.get(uid, [])
    return {"entries": all_entries[since:], "total": len(all_entries)}


@app.delete("/translations/{uid}")
async def clear_translations(uid: str):
    latest_translations[uid] = []
    return {"status": "cleared"}


# ─────────────────────────────────────────────
# Web UI
# ─────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def serve_ui():
    with open("ui.html", "r") as f:
        return f.read()


@app.get("/health")
async def health():
    return {"status": "ok", "anthropic_key_set": bool(ANTHROPIC_API_KEY)}
