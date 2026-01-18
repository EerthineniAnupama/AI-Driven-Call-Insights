import os
import uuid
import json
import time
import base64
import logging
import tempfile
import mimetypes
from pathlib import Path

import requests
from flask import Flask, request, Response
from dotenv import load_dotenv
import openai

from backend.whisper_utils import transcribe_audio

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")



OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")

if not OPENAI_API_KEY:
    raise RuntimeError("OPENAI_API_KEY not set in environment or .env")

openai.api_key = OPENAI_API_KEY

# Directories
AUDIODIR = ROOT / "audio"
RESULTSDIR = ROOT / "results"
AUDIODIR.mkdir(exist_ok=True, parents=True)
RESULTSDIR.mkdir(exist_ok=True, parents=True)

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Limits
MAX_DOWNLOAD_BYTES = 25 * 1024 * 1024
BASE64_EMBED_LIMIT = 2 * 1024 * 1024
DOWNLOAD_TIMEOUT = 30


from openai import OpenAI
client = OpenAI()



def call_gpt_for_insights(transcript: str) -> dict:
    system_prompt = (
        "Extract concise meeting/call insights. "
        "Return valid JSON with keys: summary, key_points, sentiment, action_items."
    )

    user_prompt = (
        f"Transcript:\n{transcript}\n\n"
        "Return only JSON. Keep answers short and precise."
    )

    resp = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        max_tokens=800,
    )

    text = resp.choices[0].message.content.strip()

    try:
        data = json.loads(text)
    except Exception:
        data = {
            "summary": text,
            "sentiment": "neutral",
            "key_points": [],
            "action_items": [],
            "_raw_model_text": text,
        }

    # Attach raw and usage as JSON-safe dict
    data["_raw_model_text"] = text
    data["_model_usage"] = (
        resp.usage.model_dump() if hasattr(resp.usage, "model_dump") else dict(resp.usage)
    )

    return data

@app.route("/handle-call", methods=["POST"])
def handle_call():
    logger.info("[Webhook] Received /handle-call")

    # Prevent duplicate callbacks
    recording_sid = request.form.get("RecordingSid")
    if recording_sid:
        marker_file = RESULTSDIR / f"done_{recording_sid}.txt"
        if marker_file.exists():
            logger.info(f"Skipping duplicate callback for recording {recording_sid}")
            return Response("Already processed", 200)
        else:
            marker_file.touch()

    recording_url = (
        request.form.get("RecordingUrl")
        or request.form.get("RecordingUrl0")
        or (request.json or {}).get("recording_url")
    )

    call_sid = request.form.get("CallSid") or request.form.get("CallSid0")

    if not recording_url:
        return Response("Missing RecordingUrl", status=400)

    if not recording_url.lower().endswith((".wav", ".mp3", ".m4a", ".ogg")):
        download_url = recording_url + ".wav"
    else:
        download_url = recording_url

    # Download audio safely
    tmp_filepath = None
    auth = (
        (TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        if TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN
        else None
    )

    try:
        with requests.get(download_url, auth=auth, stream=True, timeout=DOWNLOAD_TIMEOUT) as r:
            r.raise_for_status()

            with tempfile.NamedTemporaryFile(delete=False, suffix=".wav", dir=AUDIODIR) as tf:
                total_bytes = 0
                for chunk in r.iter_content(chunk_size=8192):
                    if not chunk:
                        continue
                    total_bytes += len(chunk)
                    if total_bytes > MAX_DOWNLOAD_BYTES:
                        return Response("Audio too large", 413)
                    tf.write(chunk)
                tmp_filepath = tf.name

    except Exception:
        logger.exception("Failed downloading audio")
        return Response("Download failed", status=500)

    # Transcribe using Whisper
    try:
        transcript, segments = transcribe_audio(tmp_filepath)
    except Exception:
        logger.exception("Whisper failed")
        return Response("Transcription failed", status=500)

    # GPT insights
    try:
        insights = call_gpt_for_insights(transcript)
    except Exception:
        logger.exception("GPT failed")
        return Response("GPT failed", status=500)

    # Handle audio output
    audio_b64 = None
    audio_file_rel = None
    size = os.path.getsize(tmp_filepath)
    mime = mimetypes.guess_type(tmp_filepath)[0] or "audio/wav"

    if size <= BASE64_EMBED_LIMIT:
        with open(tmp_filepath, "rb") as f:
            audio_b64 = base64.b64encode(f.read()).decode("utf-8")
        os.remove(tmp_filepath)
    else:
        dest_name = f"{int(time.time())}_{uuid.uuid4().hex}.wav"
        dest_path = RESULTSDIR / "audio" / dest_name
        RESULTSDIR.joinpath("audio").mkdir(exist_ok=True, parents=True)
        os.replace(tmp_filepath, dest_path)
        audio_file_rel = str(dest_path.relative_to(ROOT))

    # Create JSON result file (single canonical path)
    out_path = RESULTSDIR / f"call_{int(time.time())}.json"


    output = {
        "timestamp": int(time.time()),
        "call_sid": call_sid,
        "transcript": transcript,
        "segments": segments,
        "audio": {
            "base64": audio_b64,
            "file_rel": audio_file_rel,
            "mime": mime,
            "size_bytes": size,
        },
        "insights": insights,
    }

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    logger.info(f"Saved insights → {out_path}")
    return Response("OK", 200)




@app.route("/answer", methods=["POST"])
def answer_call():
    # This tells Twilio: "Record the call and then send it to /handle-call"
    twiml = """<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say voice="woman">Your call is now being recorded.</Say>
    <Record
       
        method="POST"
        recordingStatusCallback="/handle-call"
        recordingStatusCallbackMethod="POST"
        playBeep="true"
    />
</Response>
"""
    return Response(twiml, mimetype="text/xml")



if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
