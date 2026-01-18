# frontend/app.py
import json
import base64
import time
from pathlib import Path
from datetime import datetime
import streamlit as st

# Paths
ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "backend" / "results"

# ---------- PAGE SETUP ----------
st.set_page_config(
    page_title="AI Call Insights Dashboard",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------- GLOBAL STYLES ----------
st.markdown("""
<style>
/* Page background */
body {
    background-color: #0f1116;
}

/* Header Styling */
.title-text {
    font-size: 32px;
    font-weight: 700;
    color: #f5f5f5;
}

/* Section headers */
.section-header {
    font-size: 22px;
    font-weight: 600;
    margin-top: 30px;
    color: #ffffffde;
    padding-bottom: 4px;
    border-bottom: 1px solid #2d2f33;
}

/* Cards */
.card {
    background: #1a1c22;
    padding: 18px 22px;
    border-radius: 12px;
    border: 1px solid #2b2d32;
    margin-bottom: 20px;
}

.badge {
    background: #2a2d33;
    color: #d6d6d6;
    padding: 6px 14px;
    border-radius: 14px;
    font-size: 13px;
}

/* Transcript box */
.transcript-box {
    background: #14161a;
    padding: 18px;
    border-radius: 10px;
    border: 1px solid #2d2f33;
    height: 260px;
    overflow-y: scroll;
    color: #dcdcdc;
}

/* Bullets */
.bullet {
    margin-left: 15px;
    font-size: 15px;
    color: #e6e6e6;
}

/* JSON Expander */
.json-box {
    background: #16181d;
    padding: 12px;
    border-radius: 8px;
    border: 1px solid #2d2f33;
    color: #cfcfcf;
}

</style>
""", unsafe_allow_html=True)


# ---------- TITLE ----------
st.markdown('<p class="title-text">📞 AI-Driven Call Insights Dashboard</p>', unsafe_allow_html=True)
st.write("")

# ---------- LOAD RESULTS ----------
files = sorted(RESULTS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)


if not files:
    st.info("No call results yet. Make a call to your Twilio number.")
    st.stop()

selected_file = st.selectbox("Select a call record:", [f.name for f in files])

with open(RESULTS_DIR / selected_file, "r", encoding="utf-8") as f:
    data = json.load(f)

timestamp = data.get("timestamp")
if timestamp:
    st.caption("Processed at: " + datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S"))

# ---------- AUDIO SECTION ----------
st.markdown("### 🎧 Call Audio")
audio_info = data.get("audio", {})

if audio_info.get("base64"):
    st.audio(base64.b64decode(audio_info["base64"]), format=audio_info.get("mime", "audio/wav"))
elif audio_info.get("file_rel"):
    audio_path = ROOT / audio_info["file_rel"]
    if audio_path.exists():
        st.audio(audio_path.read_bytes(), format=audio_info.get("mime", "audio/wav"))

st.write("")

# ---------- INSIGHTS SECTION ----------
insights = data.get("insights", {})

col1, col2, col3 = st.columns([1, 1, 1])

# Summary
with col1:
    st.markdown('<div class="section-header">Summary</div>', unsafe_allow_html=True)
    st.markdown(f"<div class='card'>{insights.get('summary', 'No summary available')}</div>", unsafe_allow_html=True)

# Sentiment
with col2:
    st.markdown('<div class="section-header">Sentiment</div>', unsafe_allow_html=True)
    st.markdown(f"<div class='card badge'>{insights.get('sentiment', 'unknown').capitalize()}</div>", unsafe_allow_html=True)

# Action Items
with col3:
    st.markdown('<div class="section-header">Action Items</div>', unsafe_allow_html=True)
    action_items = insights.get("action_items", [])
    if action_items:
        st.markdown("<div class='card'>" + "<br>".join(f"• {ai}" for ai in action_items) + "</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='card'>No action items.</div>", unsafe_allow_html=True)

# ---------- KEY POINTS ----------
st.markdown('<div class="section-header">Key Points</div>', unsafe_allow_html=True)

kp_list = insights.get("key_points", [])
if kp_list:
    st.markdown("<div class='card'>" + "<br>".join(f"• {kp}" for kp in kp_list) + "</div>", unsafe_allow_html=True)
else:
    st.markdown("<div class='card'>No key points found.</div>", unsafe_allow_html=True)

# ---------- TRANSCRIPT ----------
st.markdown('<div class="section-header">Transcript</div>', unsafe_allow_html=True)

transcript = data.get("transcript", "")
st.markdown(f"<div class='transcript-box'>{transcript.replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)

# ---------- DOWNLOAD JSON ----------
st.write("")
st.download_button(
    "⬇️ Download Call JSON",
    data=json.dumps(data, indent=2),
    file_name=f"call_result_{int(time.time())}.json",
    mime="application/json",
)

# ---------- RAW MODEL OUTPUT ----------
with st.expander("Show Raw Model Output"):
    st.markdown(f"<div class='json-box'>{insights.get('_raw_model_text', '')}</div>", unsafe_allow_html=True)
