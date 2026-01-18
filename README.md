# AI-Driven Call Insights

This project demonstrates a local proof-of-concept for recording phone calls (via Twilio), transcribing with Whisper, extracting insights (summary, key points, sentiment, action items) using OpenAI GPT, and presenting results in a Streamlit dashboard.

Folder structure

project/
├── backend/
│   ├── server.py       # Flask backend
│   └── whisper_utils.py
├── frontend/
│   └── app.py          # Streamlit dashboard
├── audio/              # Temporary audio files (deleted after processing)
├── results/            # JSON output (`call_output.json`)
├── requirements.txt
└── README.md

Requirements

- Python 3.9+
- ffmpeg must be installed and available on PATH (required by Whisper)
- See `requirements.txt` for Python packages

Environment

Create a `.env` file in the project root with these variables:

```
OPENAI_API_KEY=your_openai_api_key
TWILIO_ACCOUNT_SID=your_twilio_sid  # optional, used to auth downloads
TWILIO_AUTH_TOKEN=your_twilio_auth_token  # optional
OPENAI_MODEL=gpt-3.5-turbo
WHISPER_MODEL=small
```

How it works

- Twilio records calls and POSTs a `RecordingUrl` to the `/handle-call` webhook.
- The Flask backend downloads the recording, runs Whisper transcription, then sends the transcript to OpenAI to produce structured insights.
- The backend writes `results/call_output.json` with:
  - `transcript` - full transcript
  - `audio` - base64-encoded audio for playback
  - `insights` - JSON from GPT with `summary`, `key_points`, `sentiment`, `action_items`

Run locally

1. Create & activate a virtualenv

```powershell
python -m venv .venv; .\.venv\Scripts\Activate
pip install -r requirements.txt
```

2. Start the Flask backend

```powershell
python backend/server.py
```

3. Expose the Flask server to the internet (for Twilio) with `ngrok`:

```powershell
ngrok http 5000
```

Copy the `https://...` URL and configure Twilio to POST recording events to:

```
https://<your-ngrok-domain>/handle-call
```

4. Open Streamlit dashboard in another terminal

```powershell
streamlit run frontend/app.py
```

Testing without Twilio

You can simulate a Twilio webhook with `curl` (replace RECORDING_URL with a publicly accessible audio file):

```powershell
curl -X POST -F "RecordingUrl=https://example.com/path/to/audio.wav" http://localhost:5000/handle-call
```

Example `call_output.json` schema

```json
{
  "timestamp": 1690000000,
  "call_sid": "CA...",
  "recording_sid": "RE...",
  "transcript": "Full transcript text...",
  "segments": [],
  "audio": {
    "filename": "call_...wav",
    "mime": "audio/wav",
    "base64": "<base64-encoded-audio>"
  },
  "insights": {
    "summary": "Short summary...",
    "key_points": ["Point 1", "Point 2"],
    "sentiment": "neutral",
    "action_items": ["Follow up with X"],
    "_raw_model_text": "...",
    "_model_usage": {}
  }
}
```

Notes & next steps

- This project stores results to `results/call_output.json` (no DB). In production, use persistent storage and authentication.
- Whisper model selection affects CPU/GPU requirements and run time. For quick local tests use `small` or `tiny`.
- Ensure `ffmpeg` is installed and available on PATH before using Whisper.
