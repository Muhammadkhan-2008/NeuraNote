# -*- coding: utf-8 -*-
import streamlit as st
import sys, os, time, json
sys.path.insert(0, os.path.dirname(__file__))

import config
import rag.chat
import rag.vectorstore
import rag.llm
import generators.flashcard_gen
import generators.podcast_gen

from config import APP_TITLE, APP_SUBTITLE
from ingestion.youtube_loader   import load_youtube
from ingestion.web_scraper      import load_website
from ingestion.document_loader  import load_document
from ingestion.audio_loader     import load_audio
from ingestion.image_loader     import load_image
from ingestion.wikipedia_loader import load_wikipedia
from ingestion.arxiv_loader     import load_arxiv
from ingestion.rss_loader       import load_rss
from rag.vectorstore            import add_source, get_all_sources, delete_source
from rag.chat                   import ask
from generators.flashcard_gen   import generate_flashcards, export_anki, sm2_update
from generators.quiz_gen        import generate_quiz
from generators.mindmap_gen     import generate_mindmap_html
from generators.podcast_gen     import generate_podcast_script, generate_podcast_audio
from generators.summary_gen     import generate_summary
from generators.export_utils    import (
    summary_to_pdf, quiz_to_pdf, flashcards_to_csv, quiz_to_csv
)
from db.history import (
    create_session, rename_session, delete_session,
    list_sessions, add_message, load_chat_history,
    save_quiz_result, get_quiz_stats,
)

def sync_config_with_modules():
    import importlib
    importlib.reload(config)
    rag.llm.LLM_PROVIDER = getattr(config, "LLM_PROVIDER", "groq")
    rag.llm.GROQ_API_KEY = getattr(config, "GROQ_API_KEY", "")
    rag.llm.OPENAI_API_KEY = getattr(config, "OPENAI_API_KEY", "")
    rag.llm.GROQ_MODEL = getattr(config, "GROQ_MODEL", "llama-3.3-70b-versatile")
    rag.llm.OPENAI_MODEL = getattr(config, "OPENAI_MODEL", "gpt-4o-mini")
    rag.vectorstore.CHUNK_SIZE = getattr(config, "CHUNK_SIZE", 1000)
    rag.vectorstore.CHUNK_OVERLAP = getattr(config, "CHUNK_OVERLAP", 200)

sync_config_with_modules()

# Monkeypatch query to use dynamic config.RAG_RESULTS
original_query = rag.vectorstore.query
def dynamic_query(question: str, n_results: int = None, collection_name: str = "neuranote"):
    if n_results is None or n_results == 5: # default is 5
        n_results = getattr(config, "RAG_RESULTS", 5)
    return original_query(question, n_results=n_results, collection_name=collection_name)

rag.vectorstore.query = dynamic_query
rag.chat.query = dynamic_query

# Monkeypatch ask to use dynamic language selector
original_ask = rag.chat.ask
def dynamic_ask(question: str, history: list = []):
    lang = getattr(config, "LANGUAGE", "English")
    if lang == "Urdu":
        question = question + " (Please respond in Urdu language using Urdu script)"
    elif lang == "Hindi":
        question = question + " (Please respond in Hindi language using Devanagari script)"
    return original_ask(question, history)
rag.chat.ask = dynamic_ask

# ─── PAGE CONFIG ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="NeuraNote",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

def get_root_css():
    theme = getattr(config, "THEME_COLOR", "Purple")
    mode = getattr(config, "LIGHT_DARK_MODE", "Dark")
    
    if theme == "Blue":
        accent = "#3b82f6"
        accent2 = "#60a5fa"
        accent_rgb = "59, 130, 246"
        accent_glow = "rgba(59, 130, 246, 0.4)"
    elif theme == "Green":
        accent = "#10b981"
        accent2 = "#34d399"
        accent_rgb = "16, 185, 129"
        accent_glow = "rgba(16, 185, 129, 0.4)"
    else: # Purple
        accent = "#a855f7"
        accent2 = "#c084fc"
        accent_rgb = "168, 85, 247"
        accent_glow = "rgba(168, 85, 247, 0.4)"
        
    if mode == "Light":
        bg = "#f4f6fc"
        surface = "rgba(255, 255, 255, 0.8)"
        card = "rgba(241, 245, 249, 0.9)"
        border = "rgba(203, 213, 225, 0.7)"
        text = "#0f172a"
        muted = "#64748b"
    else: # Dark
        bg = "#080b11"
        surface = "rgba(22, 27, 34, 0.65)"
        card = "rgba(30, 41, 59, 0.45)"
        border = "rgba(255, 255, 255, 0.08)"
        text = "#e6edf3"
        muted = "#8b949e"
        
    return f"""
<style>
:root {{
  --bg:       {bg};
  --surface:  {surface};
  --card:     {card};
  --border:   {border};
  --accent:   {accent};
  --accent2:  {accent2};
  --accent-rgb: {accent_rgb};
  --accent-glow: {accent_glow};
  --green:    #10b981;
  --orange:   #f59e0b;
  --red:      #ef4444;
  --text:     {text};
  --muted:    {muted};
  --radius:   16px;
  --accent-alpha: {accent}18;
  --accent2-alpha: {accent2}18;
  --brand-header-bg: linear-gradient(135deg, {accent}1c, {accent2}0e);
  --brand-header-border: 1px solid {accent}2a;
  --brand-box-bg: linear-gradient(135deg, {accent}15, {accent2}15);
  --brand-box-border: 1px solid {accent}33;
}}
</style>
"""

st.markdown(get_root_css(), unsafe_allow_html=True)

# ─── THEME CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&display=swap');

/* ── BASE ── */
html, body {
  font-family: 'Plus Jakarta Sans', sans-serif !important;
  color: var(--text) !important;
}
.stMarkdown, .stMarkdown p, .stMarkdown span, .stMarkdown li, .stMarkdown div, .stMarkdown td, .stMarkdown th {
  color: var(--text) !important;
}
h1, h2, h3, h4, h5, h6 {
  color: var(--text) !important;
  font-family: 'Plus Jakarta Sans', sans-serif !important;
}
.stApp {
  background: var(--bg) !important;
  background-image: 
    radial-gradient(at 0% 0%, rgba(var(--accent-rgb), 0.05) 0px, transparent 50%),
    radial-gradient(at 100% 100%, rgba(var(--accent-rgb), 0.03) 0px, transparent 50%) !important;
  background-attachment: fixed !important;
}
section[data-testid="stSidebar"] {
  background: var(--surface) !important;
  backdrop-filter: blur(20px) !important;
  -webkit-backdrop-filter: blur(20px) !important;
  border-right: 1px solid var(--border) !important;
}
section[data-testid="stSidebar"] .stMarkdown {
  color: var(--text) !important;
}
#MainMenu, footer, header { visibility: hidden; }
.stDeployButton { display: none; }

/* ── BRANDING & SVG LOGO ── */
.brand-box {
  background: var(--brand-box-bg);
  border: var(--brand-box-border);
  border-radius: var(--radius);
  padding: 20px;
  margin-bottom: 16px;
  text-align: center;
  backdrop-filter: blur(12px);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.2);
}
.brand-title {
  font-size: 1.5rem;
  font-weight: 800;
  background: linear-gradient(135deg, var(--accent), var(--accent2));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  margin: 12px 0 2px 0;
  letter-spacing: -0.02em;
}
.brand-sub {
  font-size: 0.78rem;
  color: var(--muted) !important;
  margin: 0;
  font-weight: 500;
}
.section-label {
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--muted) !important;
  margin: 20px 0 6px 0;
  border-left: 2px solid var(--accent);
  padding-left: 8px;
}

/* ── INPUTS & INTERFACE ── */
.stTextInput input, .stNumberInput input, .stSelectbox select, .stTextArea textarea {
  background: var(--card) !important;
  border: 1px solid var(--border) !important;
  border-radius: 10px !important;
  color: var(--text) !important;
  font-size: 0.875rem !important;
  padding: 10px 14px !important;
  transition: all 0.3s ease !important;
}
.stTextInput input:focus, .stNumberInput input:focus, .stSelectbox select:focus, .stTextArea textarea:focus {
  border-color: var(--accent) !important;
  box-shadow: 0 0 12px var(--accent-glow) !important;
  background: rgba(var(--accent-rgb), 0.03) !important;
}

/* ── BUTTONS ── */
.stButton > button {
  background: linear-gradient(135deg, var(--accent), var(--accent2)) !important;
  color: #fff !important;
  border: none !important;
  border-radius: 10px !important;
  font-weight: 700 !important;
  font-size: 0.85rem !important;
  padding: 10px 20px !important;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
  box-shadow: 0 4px 14px var(--accent-glow) !important;
  letter-spacing: 0.01em !important;
}
.stButton > button:hover {
  opacity: 0.95 !important;
  transform: translateY(-2px) !important;
  box-shadow: 0 6px 20px var(--accent-glow), 0 0 0 2px rgba(255, 255, 255, 0.1) !important;
}
.stButton > button:active {
  transform: translateY(0) !important;
}

/* ── SOURCES CARD ── */
.src-card {
  background: var(--card);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: 10px;
  padding: 12px 14px;
  margin: 6px 0;
  font-size: 0.82rem;
  color: var(--text);
  transition: all 0.3s ease;
  backdrop-filter: blur(8px);
}
.src-card:hover {
  transform: translateX(4px);
  border-color: var(--accent);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  background: rgba(var(--accent-rgb), 0.03);
}

/* ── PAGE HEADER ── */
.page-header {
  background: var(--brand-header-bg);
  border: var(--brand-header-border);
  border-radius: var(--radius);
  padding: 24px 28px;
  margin-bottom: 24px;
  backdrop-filter: blur(16px);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
}
.page-header h1 {
  font-size: 1.85rem;
  font-weight: 800;
  color: var(--text) !important;
  margin: 0 0 6px 0;
  letter-spacing: -0.02em;
}
.page-header p {
  font-size: 0.88rem;
  color: var(--muted);
  margin: 0;
  line-height: 1.5;
}

/* ── TABS STYLING ── */
.stTabs [data-baseweb="tab-list"] {
  background: var(--surface) !important;
  border-radius: 12px !important;
  padding: 6px !important;
  gap: 4px !important;
  border: 1px solid var(--border) !important;
  backdrop-filter: blur(12px) !important;
  margin-bottom: 20px !important;
}
.stTabs [data-baseweb="tab"] {
  background: transparent !important;
  color: var(--muted) !important;
  border-radius: 8px !important;
  font-size: 0.85rem !important;
  font-weight: 600 !important;
  padding: 10px 18px !important;
  border: none !important;
  transition: all 0.3s ease !important;
}
.stTabs [data-baseweb="tab"]:hover {
  color: var(--text) !important;
  background: rgba(255, 255, 255, 0.04) !important;
}
.stTabs [aria-selected="true"] {
  background: linear-gradient(135deg, var(--accent), var(--accent2)) !important;
  color: #fff !important;
  box-shadow: 0 4px 12px var(--accent-glow) !important;
}

/* ── TOOL BANNERS ── */
.tool-banner {
  display: flex;
  align-items: center;
  gap: 20px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 18px 24px;
  margin-bottom: 24px;
  backdrop-filter: blur(12px);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.15);
}
.tool-banner-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(var(--accent-rgb), 0.1);
  border: 1px solid rgba(var(--accent-rgb), 0.2);
  border-radius: 12px;
  width: 56px;
  height: 56px;
  box-shadow: 0 0 15px rgba(var(--accent-rgb), 0.15);
  flex-shrink: 0;
}
.tool-banner-text {
  flex: 1;
}
.tool-banner-title {
  font-size: 1.35rem !important;
  font-weight: 800 !important;
  color: var(--text) !important;
  margin: 0 0 4px 0 !important;
}
.tool-banner-desc {
  font-size: 0.82rem !important;
  color: var(--muted) !important;
  margin: 0 !important;
  font-weight: 500;
  line-height: 1.4;
}

/* ── CHAT PANEL ── */
.chat-wrap {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 18px;
}
.chat-envelope {
  display: flex;
  flex-direction: column;
  margin-bottom: 8px;
}
.chat-user {
  background: rgba(var(--accent-rgb), 0.08);
  border: 1px solid rgba(var(--accent-rgb), 0.18);
  border-radius: 14px 14px 4px 14px;
  padding: 14px 18px;
  margin-left: 15%;
  font-size: 0.875rem;
  line-height: 1.5;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}
.chat-bot {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px 14px 14px 4px;
  padding: 14px 18px;
  margin-right: 15%;
  font-size: 0.875rem;
  line-height: 1.6;
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.1);
  backdrop-filter: blur(12px);
}
.chat-label {
  font-size: 0.72rem;
  font-weight: 700;
  color: var(--muted);
  margin-bottom: 6px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  display: flex;
  align-items: center;
  gap: 6px;
}
.session-btn {
  background: var(--card) !important;
  border: 1px solid var(--border) !important;
  color: var(--text) !important;
  box-shadow: none !important;
  font-weight: 600 !important;
  font-size: 0.8rem !important;
  text-align: left !important;
  border-radius: 8px !important;
  padding: 8px 12px !important;
}
.session-btn.active {
  border-color: var(--accent) !important;
  background: rgba(var(--accent-rgb), 0.1) !important;
  color: var(--accent) !important;
}

/* ── FLASHCARDS ── */
.fc-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 36px 28px;
  text-align: center;
  min-height: 200px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 16px;
  margin: 16px 0;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.15);
  backdrop-filter: blur(12px);
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
}
.fc-card:hover {
  transform: translateY(-4px);
  border-color: var(--accent);
  box-shadow: 0 15px 35px var(--accent-glow);
}
.fc-card::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0; height: 4px;
  background: linear-gradient(90deg, var(--accent), var(--accent2));
}
.fc-question {
  font-size: 1.15rem;
  font-weight: 700;
  color: var(--text);
  line-height: 1.5;
}
.fc-answer {
  font-size: 1.0rem;
  color: var(--text);
  line-height: 1.6;
}
.fc-answer-box {
  background: rgba(16, 185, 129, 0.05);
  border: 1px solid rgba(16, 185, 129, 0.15);
  border-radius: 10px;
  padding: 18px 22px;
  margin-top: 6px;
  width: 100%;
}

.badge {
  display: inline-block;
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 0.7rem;
  font-weight: 800;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}
.badge-easy   { background: rgba(16, 185, 129, 0.1); color: #10b981; border: 1px solid rgba(16, 185, 129, 0.2); }
.badge-medium { background: rgba(245, 158, 11, 0.1); color: #f59e0b; border: 1px solid rgba(245, 158, 11, 0.2); }
.badge-hard   { background: rgba(239, 68, 68, 0.1);  color: #ef4444; border: 1px solid rgba(239, 68, 68, 0.2); }

.quiz-q {
  font-size: 1.1rem;
  font-weight: 700;
  color: var(--text);
  margin-bottom: 20px;
  line-height: 1.5;
}

.score-box {
  background: linear-gradient(135deg, rgba(var(--accent-rgb), 0.1), rgba(var(--accent-rgb), 0.03));
  border: 1px solid rgba(var(--accent-rgb), 0.2);
  border-radius: var(--radius);
  padding: 28px;
  text-align: center;
  margin: 18px 0;
  backdrop-filter: blur(12px);
}
.score-num {
  font-size: 3.0rem;
  font-weight: 800;
  color: var(--accent);
  text-shadow: 0 0 15px var(--accent-glow);
}
.score-label {
  font-size: 0.9rem;
  color: var(--muted);
  font-weight: 600;
  margin-top: 4px;
}

.pod-alex {
  background: rgba(var(--accent-rgb), 0.06);
  border-left: 4px solid var(--accent);
  border-radius: 0 10px 10px 0;
  padding: 12px 18px;
  margin: 8px 0;
  font-size: 0.88rem;
  line-height: 1.5;
}
.pod-sam {
  background: var(--surface);
  border-left: 4px solid #10b981;
  border-radius: 0 10px 10px 0;
  padding: 12px 18px;
  margin: 8px 0;
  font-size: 0.88rem;
  line-height: 1.5;
}
.pod-speaker {
  font-size: 0.72rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  margin-bottom: 4px;
}
.pod-alex .pod-speaker { color: var(--accent); }
.pod-sam .pod-speaker { color: #10b981; }

.stat-card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px 18px;
  margin: 6px 0;
  font-size: 0.85rem;
  transition: all 0.3s ease;
}
.stat-card:hover {
  border-color: var(--accent);
  transform: translateX(2px);
}

/* ── KEYFRAME ANIMATIONS ── */
@keyframes rotateOrbit1 {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}
@keyframes rotateOrbit2 {
  0% { transform: rotate(360deg); }
  100% { transform: rotate(0deg); }
}
@keyframes floatBrain {
  0%, 100% { transform: translateY(0px) scale(1); }
  50% { transform: translateY(-6px) scale(1.02); }
}
@keyframes tiltCard {
  0%, 100% { transform: rotate(0deg) translateY(0px); }
  50% { transform: rotate(6deg) translateY(-2px); }
}
@keyframes drawCheck {
  0%, 100% { stroke-dashoffset: 30; opacity: 0; }
  30%, 70% { stroke-dashoffset: 0; opacity: 1; }
}
@keyframes bounceQ {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-3px); }
}
@keyframes bounceBar {
  0% { transform: scaleY(0.3); }
  100% { transform: scaleY(1); }
}
@keyframes scanLaser {
  0%, 100% { transform: translateY(0); opacity: 0.7; }
  50% { transform: translateY(24px); opacity: 0.2; }
}
@keyframes growCol {
  0% { transform: scaleY(0.4); }
  100% { transform: scaleY(1); }
}
@keyframes spinGear {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}
@keyframes spinGearRev {
  0% { transform: rotate(360deg); }
  100% { transform: rotate(0deg); }
}

/* ── RESPONSIVENESS ── */
@media (max-width: 1024px) {
  /* Stack dual columns vertically on small laptops, tablets & mobiles */
  div[data-testid="column"] {
    width: 100% !important;
    flex: 1 1 100% !important;
    max-width: 100% !important;
    margin-bottom: 20px !important;
  }
}
img, svg, iframe {
  max-width: 100% !important;
  height: auto !important;
}
</style>
""", unsafe_allow_html=True)

def get_svg_logo():
    return '''<svg width="100%" height="155" viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg" style="filter: drop-shadow(0 0 15px var(--accent-glow));">
  <defs>
    <radialGradient id="brainGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="var(--accent)" stop-opacity="0.8"/>
      <stop offset="100%" stop-color="var(--accent2)" stop-opacity="0"/>
    </radialGradient>
    <filter id="glow">
      <feGaussianBlur stdDeviation="2.5" result="coloredBlur"/>
      <feMerge>
        <feMergeNode in="coloredBlur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>
  
  <g style="transform-origin: 100px 100px; animation: rotateOrbit1 12s linear infinite;">
    <ellipse cx="100" cy="100" rx="90" ry="25" fill="none" stroke="var(--accent)" stroke-width="1.5" stroke-dasharray="8 12" transform="rotate(-30 100 100)" opacity="0.6"/>
    <circle cx="10" cy="100" r="3.5" fill="var(--accent2)" filter="url(#glow)"/>
    <circle cx="190" cy="100" r="3" fill="var(--accent)" filter="url(#glow)"/>
  </g>

  <g style="transform-origin: 100px 100px; animation: rotateOrbit2 8s linear infinite;">
    <ellipse cx="100" cy="100" rx="75" ry="20" fill="none" stroke="var(--accent2)" stroke-width="1" stroke-dasharray="4 6" transform="rotate(45 100 100)" opacity="0.8"/>
    <circle cx="100" cy="80" r="3" fill="var(--accent)" filter="url(#glow)"/>
  </g>
  
  <circle cx="100" cy="100" r="40" fill="url(#brainGlow)" opacity="0.4"/>
  
  <g style="transform-origin: 100px 100px; animation: floatBrain 4s ease-in-out infinite;">
    <path d="M100 65 C85 65, 72 73, 72 85 C72 91, 76 96, 80 100 C76 102, 68 107, 68 115 C68 127, 80 135, 96 135 C98 135, 100 134, 100 134" fill="none" stroke="var(--accent)" stroke-width="2.5" stroke-linecap="round" filter="url(#glow)"/>
    <path d="M100 65 C115 65, 128 73, 128 85 C128 91, 124 96, 120 100 C124 102, 132 107, 132 115 C132 127, 120 135, 104 135 C102 135, 100 134, 100 134" fill="none" stroke="var(--accent2)" stroke-width="2.5" stroke-linecap="round" filter="url(#glow)"/>
    
    <line x1="80" y1="85" x2="100" y2="100" stroke="var(--accent)" stroke-width="0.5" opacity="0.6"/>
    <line x1="120" y1="85" x2="100" y2="100" stroke="var(--accent2)" stroke-width="0.5" opacity="0.6"/>
    <line x1="80" y1="115" x2="100" y2="100" stroke="var(--accent)" stroke-width="0.5" opacity="0.6"/>
    <line x1="120" y1="115" x2="100" y2="100" stroke="var(--accent2)" stroke-width="0.5" opacity="0.6"/>

    <circle cx="100" cy="65" r="3" fill="#ffffff" filter="url(#glow)"/>
    <circle cx="72" cy="85" r="3" fill="var(--accent)" filter="url(#glow)"/>
    <circle cx="128" cy="85" r="3" fill="var(--accent2)" filter="url(#glow)"/>
    <circle cx="80" cy="100" r="2.5" fill="var(--accent2)" filter="url(#glow)"/>
    <circle cx="120" cy="100" r="2.5" fill="var(--accent)" filter="url(#glow)"/>
    <circle cx="68" cy="115" r="3" fill="var(--accent)" filter="url(#glow)"/>
    <circle cx="132" cy="115" r="3" fill="var(--accent2)" filter="url(#glow)"/>
    <circle cx="96" cy="135" r="2.5" fill="var(--accent)" filter="url(#glow)"/>
    <circle cx="104" cy="135" r="2.5" fill="var(--accent2)" filter="url(#glow)"/>
    <circle cx="100" cy="100" r="4.5" fill="#ffffff" filter="url(#glow)"/>
  </g>
</svg>'''

SVG_ICONS = {
    "chat": '''<svg width="40" height="40" viewBox="0 0 40 40">
  <rect x="5" y="6" width="30" height="22" rx="5" fill="none" stroke="var(--accent)" stroke-width="2.5"/>
  <path d="M12 28 L12 34 L20 28 Z" fill="var(--accent2)" stroke="var(--accent2)" stroke-width="2" stroke-linejoin="round"/>
  <circle cx="13" cy="17" r="2" fill="var(--accent2)"><animate attributeName="opacity" values="0.2;1;0.2" dur="1s" begin="0s" repeatCount="indefinite"/></circle>
  <circle cx="20" cy="17" r="2" fill="var(--accent2)"><animate attributeName="opacity" values="0.2;1;0.2" dur="1s" begin="0.2s" repeatCount="indefinite"/></circle>
  <circle cx="27" cy="17" r="2" fill="var(--accent2)"><animate attributeName="opacity" values="0.2;1;0.2" dur="1s" begin="0.4s" repeatCount="indefinite"/></circle>
</svg>''',

    "flashcards": '''<svg width="40" height="40" viewBox="0 0 40 40">
  <rect x="8" y="12" width="22" height="18" rx="3" fill="none" stroke="var(--accent2)" stroke-width="2" transform="rotate(-10 19 21)" opacity="0.6"/>
  <g style="transform-origin: 20px 20px; animation: tiltCard 3s ease-in-out infinite;">
    <rect x="12" y="8" width="22" height="18" rx="3" fill="var(--card)" stroke="var(--accent)" stroke-width="2.5"/>
    <line x1="17" y1="14" x2="29" y2="14" stroke="var(--accent)" stroke-width="2" stroke-linecap="round"/>
    <line x1="17" y1="20" x2="25" y2="20" stroke="var(--accent2)" stroke-width="1.5" stroke-linecap="round"/>
  </g>
</svg>''',

    "quiz": '''<svg width="40" height="40" viewBox="0 0 40 40">
  <circle cx="20" cy="20" r="16" fill="none" stroke="var(--accent)" stroke-width="2.5"/>
  <path d="M12 20 L17 25 L28 14" fill="none" stroke="var(--accent2)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" style="stroke-dasharray: 30; stroke-dashoffset: 30; animation: drawCheck 3s ease-out infinite;"/>
  <text x="20" y="25" font-family="'Inter', sans-serif" font-weight="bold" font-size="14" fill="var(--text)" text-anchor="middle" style="animation: bounceQ 2s ease-in-out infinite;">?</text>
</svg>''',

    "mindmap": '''<svg width="40" height="40" viewBox="0 0 40 40">
  <line x1="20" y1="20" x2="8" y2="10" stroke="var(--border)" stroke-width="2"/>
  <line x1="20" y1="20" x2="32" y2="10" stroke="var(--border)" stroke-width="2"/>
  <line x1="20" y1="20" x2="10" y2="30" stroke="var(--border)" stroke-width="2"/>
  <line x1="20" y1="20" x2="30" y2="30" stroke="var(--border)" stroke-width="2"/>
  <circle cx="20" cy="20" r="5" fill="var(--accent)"/>
  <circle cx="8" cy="10" r="3.5" fill="var(--accent2)"/>
  <circle cx="32" cy="10" r="3.5" fill="var(--accent2)"/>
  <circle cx="10" cy="30" r="3.5" fill="var(--accent2)"/>
  <circle cx="30" cy="30" r="3.5" fill="var(--accent2)"/>
  <circle cx="20" cy="20" r="10" fill="none" stroke="var(--accent)" stroke-width="1" opacity="0.8">
    <animate attributeName="r" values="5;15" dur="2s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.8;0" dur="2s" repeatCount="indefinite"/>
  </circle>
</svg>''',

    "podcast": '''<svg width="40" height="40" viewBox="0 0 40 40">
  <rect x="6" y="10" width="4" height="20" rx="2" fill="var(--accent)" style="animation: bounceBar 1.2s ease-in-out infinite alternate; transform-origin: bottom;"/>
  <rect x="13" y="6" width="4" height="28" rx="2" fill="var(--accent2)" style="animation: bounceBar 0.9s ease-in-out infinite alternate; transform-origin: bottom; animation-delay: 0.2s;"/>
  <rect x="20" y="12" width="4" height="16" rx="2" fill="var(--accent)" style="animation: bounceBar 1.4s ease-in-out infinite alternate; transform-origin: bottom; animation-delay: 0.4s;"/>
  <rect x="27" y="4" width="4" height="32" rx="2" fill="var(--accent2)" style="animation: bounceBar 0.8s ease-in-out infinite alternate; transform-origin: bottom; animation-delay: 0.1s;"/>
  <rect x="34" y="14" width="4" height="12" rx="2" fill="var(--accent)" style="animation: bounceBar 1.1s ease-in-out infinite alternate; transform-origin: bottom; animation-delay: 0.3s;"/>
</svg>''',

    "summary": '''<svg width="40" height="40" viewBox="0 0 40 40">
  <rect x="8" y="4" width="24" height="32" rx="3" fill="none" stroke="var(--accent)" stroke-width="2.5"/>
  <line x1="13" y1="12" x2="27" y2="12" stroke="var(--accent2)" stroke-width="2" stroke-linecap="round"/>
  <line x1="13" y1="18" x2="27" y2="18" stroke="var(--border)" stroke-width="1.5" stroke-linecap="round"/>
  <line x1="13" y1="24" x2="23" y2="24" stroke="var(--border)" stroke-width="1.5" stroke-linecap="round"/>
  <line x1="6" y1="10" x2="34" y2="10" stroke="var(--accent2)" stroke-width="1.5" style="animation: scanLaser 3s ease-in-out infinite;"/>
</svg>''',

    "stats": '''<svg width="40" height="40" viewBox="0 0 40 40">
  <path d="M4 34 L36 34" stroke="var(--border)" stroke-width="2" stroke-linecap="round"/>
  <rect x="8" y="20" width="6" height="14" rx="1.5" fill="var(--accent)" style="animation: growCol 1.5s cubic-bezier(0.4, 0, 0.2, 1) infinite alternate; transform-origin: bottom;"/>
  <rect x="17" y="10" width="6" height="24" rx="1.5" fill="var(--accent2)" style="animation: growCol 1.5s cubic-bezier(0.4, 0, 0.2, 1) infinite alternate; transform-origin: bottom; animation-delay: 0.2s;"/>
  <rect x="26" y="15" width="6" height="19" rx="1.5" fill="var(--accent)" style="animation: growCol 1.5s cubic-bezier(0.4, 0, 0.2, 1) infinite alternate; transform-origin: bottom; animation-delay: 0.4s;"/>
</svg>''',

    "settings": '''<svg width="40" height="40" viewBox="0 0 40 40">
  <g style="transform-origin: 16px 16px; animation: spinGear 8s linear infinite;">
    <circle cx="16" cy="16" r="9" fill="none" stroke="var(--accent)" stroke-width="3"/>
    <circle cx="16" cy="16" r="4" fill="none" stroke="var(--accent)" stroke-width="1.5"/>
    <path d="M16 4 L16 7 M16 25 L16 28 M4 16 L7 16 M25 16 L28 16 M7.5 7.5 L9.6 9.6 M22.4 22.4 L24.5 24.5 M7.5 22.4 L9.6 20.3 M22.4 7.5 L20.3 9.6" stroke="var(--accent)" stroke-width="3" stroke-linecap="round"/>
  </g>
  <g style="transform-origin: 27px 27px; animation: spinGearRev 6s linear infinite;">
    <circle cx="27" cy="27" r="7" fill="none" stroke="var(--accent2)" stroke-width="2.5"/>
    <circle cx="27" cy="27" r="3" fill="none" stroke="var(--accent2)" stroke-width="1"/>
    <path d="M27 18 L27 20 M27 34 L27 36 M18 27 L20 27 M34 27 L36 27 M20.6 20.6 L22 22 M33.4 33.4 L32 32 M20.6 33.4 L22 32 M33.4 20.6 L32 22" stroke="var(--accent2)" stroke-width="2.5" stroke-linecap="round"/>
  </g>
</svg>'''
}

def get_tool_banner(tool_key, title, desc):
    svg = SVG_ICONS.get(tool_key, "")
    return f'''
    <div class="tool-banner">
      <div class="tool-banner-icon">{svg}</div>
      <div class="tool-banner-text">
        <h2 class="tool-banner-title">{title}</h2>
        <p class="tool-banner-desc">{desc}</p>
      </div>
    </div>
    '''

# ─── LANGUAGE OPTIONS ──────────────────────────────────────────────────────────
LANGUAGES = {
    "🇺🇸 English": "en", "🇵🇰 Urdu": "ur", "🇮🇳 Hindi": "hi",
    "🇸🇦 Arabic": "ar",  "🇫🇷 French": "fr", "🇩🇪 German": "de",
    "🇪🇸 Spanish": "es", "🇨🇳 Chinese": "zh",
}

# ─── SESSION STATE ─────────────────────────────────────────────────────────────
for key, default in {
    "chat_history": [], "flashcards": [], "fc_index": 0,
    "fc_show_answer": False, "quiz_questions": [], "quiz_index": 0,
    "quiz_score": 0, "quiz_answered": False, "podcast_script": [],
    "current_session_id": None, "output_lang": "en",
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

with st.sidebar:
    logo_svg = get_svg_logo()
    st.markdown('<div class="brand-box">' + logo_svg + '<p class="brand-title">NeuraNote AI</p><p class="brand-sub">Your AI-Powered Study Studio</p></div>', unsafe_allow_html=True)

    st.markdown('<p class="section-label">🌟 Workspace View</p>', unsafe_allow_html=True)
    layout_mode = st.selectbox(
        "",
        ["🌟 NotebookLM Splitscreen", "📝 Study Studio Focused", "💬 Chat Focused"],
        label_visibility="collapsed",
        key="layout_sel_box"
    )

    # ── Language selector ──────────────────────────────────────────────────────
    st.markdown('<p class="section-label">🌍 Output Language</p>', unsafe_allow_html=True)
    lang_choice = st.selectbox(
        "", list(LANGUAGES.keys()), label_visibility="collapsed", key="lang_sel"
    )
    st.session_state.output_lang = LANGUAGES[lang_choice]

    # ── Add Source ─────────────────────────────────────────────────────────────
    st.markdown('<p class="section-label">➕ Add Source</p>', unsafe_allow_html=True)
    source_type = st.selectbox("", [
        "🎬 YouTube URL", "🌐 Website URL", "📄 Upload File",
        "🎧 Audio File",  "🖼️ Image / Screenshot",
        "📖 Wikipedia",   "📚 arXiv Paper",  "📡 RSS Feed",
    ], label_visibility="collapsed")

    if source_type == "🎬 YouTube URL":
        yt_url = st.text_input("", placeholder="https://youtube.com/watch?v=...", label_visibility="collapsed")
        if st.button("Add YouTube →", use_container_width=True):
            with st.spinner("Fetching transcript..."):
                doc = load_youtube(yt_url)
            if doc.get("error"):  st.error(f"Error: {doc['error']}")
            elif doc.get("content"):
                n = add_source(doc); st.success(f"✅ Added! ({n} chunks)")

    elif source_type == "🌐 Website URL":
        web_url = st.text_input("", placeholder="https://example.com/article", label_visibility="collapsed")
        if st.button("Add Website →", use_container_width=True):
            with st.spinner("Scraping..."):
                doc = load_website(web_url)
            if doc.get("error"):  st.error(f"Error: {doc['error']}")
            elif doc.get("content"):
                n = add_source(doc); st.success(f"✅ Added! ({n} chunks)")

    elif source_type == "📄 Upload File":
        uploaded = st.file_uploader("", type=["pdf", "docx", "txt"], label_visibility="collapsed")
        if uploaded and st.button("Add File →", use_container_width=True):
            with st.spinner("Processing..."):
                import tempfile
                suffix = os.path.splitext(uploaded.name)[1]
                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                    tmp.write(uploaded.getbuffer())
                    tmp_path = tmp.name
                doc = load_document(tmp_path)
                doc["title"] = uploaded.name
                n = add_source(doc)
                os.unlink(tmp_path)
            st.success(f"✅ Added! ({n} chunks)")

    elif source_type == "🎧 Audio File":
        st.caption("Supports: mp3, wav, ogg, m4a — transcribed via Groq Whisper (free)")
        audio_up = st.file_uploader("", type=["mp3", "wav", "ogg", "m4a"], label_visibility="collapsed")
        if audio_up and st.button("Transcribe & Add →", use_container_width=True):
            with st.spinner("Transcribing audio..."):
                import tempfile
                suffix = os.path.splitext(audio_up.name)[1]
                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                    tmp.write(audio_up.getbuffer())
                    tmp_path = tmp.name
                doc = load_audio(tmp_path)
                doc["title"] = audio_up.name
                os.unlink(tmp_path)
            if doc.get("error"):  st.error(f"Error: {doc['error']}")
            elif doc.get("content"):
                n = add_source(doc); st.success(f"✅ Transcribed & Added! ({n} chunks)")

    elif source_type == "🖼️ Image / Screenshot":
        st.caption("OCR via pytesseract — works for typed text & screenshots")
        img_up = st.file_uploader("", type=["png", "jpg", "jpeg", "webp", "bmp"], label_visibility="collapsed")
        if img_up and st.button("Extract Text & Add →", use_container_width=True):
            with st.spinner("Running OCR..."):
                import tempfile
                suffix = os.path.splitext(img_up.name)[1] or ".png"
                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                    tmp.write(img_up.getbuffer())
                    tmp_path = tmp.name
                doc = load_image(tmp_path)
                doc["title"] = img_up.name
                os.unlink(tmp_path)
            if doc.get("error"):  st.error(f"Error: {doc['error']}")
            elif doc.get("content"):
                n = add_source(doc); st.success(f"✅ Text extracted! ({n} chunks)")

    elif source_type == "📖 Wikipedia":
        wiki_q = st.text_input("", placeholder="e.g. Neural Networks", label_visibility="collapsed")
        wiki_lang = st.selectbox("Language", ["en", "ur", "hi", "ar", "fr", "de", "es", "zh"],
                                 key="wiki_lang", label_visibility="visible")
        if st.button("Add Wikipedia →", use_container_width=True):
            with st.spinner("Fetching Wikipedia article..."):
                doc = load_wikipedia(wiki_q, lang=wiki_lang)
            if doc.get("error"):  st.error(f"Error: {doc['error']}")
            elif doc.get("content"):
                n = add_source(doc); st.success(f"✅ Added! ({n} chunks)")

    elif source_type == "📚 arXiv Paper":
        arxiv_q = st.text_input("", placeholder="e.g. 2301.07041 or 'attention is all you need'", label_visibility="collapsed")
        if st.button("Add arXiv Paper →", use_container_width=True):
            with st.spinner("Fetching paper..."):
                doc = load_arxiv(arxiv_q)
            if doc.get("error"):  st.error(f"Error: {doc['error']}")
            elif doc.get("content"):
                n = add_source(doc); st.success(f"✅ Added! ({n} chunks)")

    elif source_type == "📡 RSS Feed":
        rss_url = st.text_input("", placeholder="https://example.com/feed.xml", label_visibility="collapsed")
        rss_n   = st.slider("Articles to fetch", 1, 10, 5, key="rss_n")
        if st.button("Add RSS Feed →", use_container_width=True):
            with st.spinner("Fetching RSS articles..."):
                doc = load_rss(rss_url, max_articles=rss_n)
            if doc.get("error"):  st.error(f"Error: {doc['error']}")
            elif doc.get("content"):
                n = add_source(doc); st.success(f"✅ Added! ({n} chunks)")

    # ── Sources List ───────────────────────────────────────────────────────────
    st.markdown('<p class="section-label">📚 Sources</p>', unsafe_allow_html=True)
    sources = get_all_sources()
    SRC_ICON = {"youtube":"🎬","website":"🌐","pdf":"📄","docx":"📝","txt":"📃",
                "audio":"🎧","image":"🖼️","wikipedia":"📖","arxiv":"📚","rss":"📡"}
    if sources:
        for s in sources:
            icon = SRC_ICON.get(s.get("source_type",""), "📌")
            col1, col2 = st.columns([5, 1])
            with col1:
                st.markdown(f'<div class="src-card">{icon} {s["title"][:38]}</div>', unsafe_allow_html=True)
            with col2:
                if st.button("✕", key=f"del_{s['source'][:20]}"):
                    delete_source(s["source"]); st.rerun()
    else:
        st.markdown('<p style="color:#8b949e;font-size:0.8rem;padding:8px 0">No sources yet. Add one above!</p>', unsafe_allow_html=True)

    st.markdown('<p class="section-label">⚙️ Settings</p>', unsafe_allow_html=True)
    st.markdown('<p style="color:#8b949e;font-size:0.75rem">Edit <code>.env</code> for API keys</p>', unsafe_allow_html=True)

# Helper Tab Render Functions

def render_chat_tab(compact=False):
    st.markdown(get_tool_banner("chat", "AI Conversation Center", "Engage in deep contextual discussions synthesized from your active corpus."), unsafe_allow_html=True)
    
    if compact:
        col_sess, col_chat = st.columns([1, 2.2])
    else:
        col_sess, col_chat = st.columns([1, 3])

    with col_sess:
        st.markdown("**💬 Chats**")
        if st.button("＋ New Chat", use_container_width=True, key="new_chat_btn"):
            sid = create_session("New Chat")
            st.session_state.current_session_id = sid
            st.session_state.chat_history = []
            st.rerun()

        sessions = list_sessions()
        for sess in sessions:
            is_active = sess["id"] == st.session_state.current_session_id
            label = sess["title"][:22] + ("…" if len(sess["title"]) > 22 else "")
            prefix = "▶ " if is_active else "   "
            if st.button(f"{prefix}{label}", key=f"sess_{sess['id']}", use_container_width=True):
                st.session_state.current_session_id = sess["id"]
                st.session_state.chat_history = load_chat_history(sess["id"])
                st.rerun()

        if st.session_state.current_session_id:
            st.divider()
            new_title = st.text_input("Rename", placeholder="Chat title…", key="rename_input", label_visibility="collapsed")
            if st.button("✏️ Rename", use_container_width=True, key="rename_btn") and new_title:
                rename_session(st.session_state.current_session_id, new_title)
                st.rerun()
            if st.button("🗑️ Delete Chat", use_container_width=True, key="del_chat_btn"):
                delete_session(st.session_state.current_session_id)
                st.session_state.current_session_id = None
                st.session_state.chat_history = []
                st.rerun()

    with col_chat:
        st.markdown('<p style="color:#8b949e;font-size:0.82rem;margin-bottom:12px">Ask anything — answers come from YOUR sources with citations 📎</p>', unsafe_allow_html=True)

        if st.session_state.chat_history:
            st.markdown('<div class="chat-wrap">', unsafe_allow_html=True)
            for msg in st.session_state.chat_history:
                st.markdown(f'''
                <div class="chat-envelope">
                  <div class="chat-user"><div class="chat-label">🧑 You</div>{msg["user"]}</div>
                </div>
                <div class="chat-envelope">
                  <div class="chat-bot"><div class="chat-label">🤖 NeuraNote</div>{msg["assistant"]}</div>
                </div>
                ''', unsafe_allow_html=True)
                if msg.get("sources"):
                    with st.expander(f"📎 {len(msg['sources'])} source(s) used"):
                        for s in msg["sources"]:
                            st.caption(f"• {s['title']}")
            st.markdown('</div>', unsafe_allow_html=True)
        else:
            st.markdown('''
            <div style="text-align:center;padding:40px 20px;color:#8b949e;">
              <div style="font-size:2.5rem;margin-bottom:8px">💬</div>
              <div style="font-size:0.9rem">Select or create a chat session, add a source, then ask anything!</div>
            </div>
            ''', unsafe_allow_html=True)

        user_q = st.chat_input("Ask a question about your sources...", key="chat_input_box")
        if user_q:
            if not st.session_state.current_session_id:
                sid = create_session(user_q[:40])
                st.session_state.current_session_id = sid

            with st.spinner("Thinking..."):
                result = ask(user_q, st.session_state.chat_history)

            add_message(st.session_state.current_session_id, "user", user_q)
            add_message(st.session_state.current_session_id, "assistant",
                        result["answer"], result["sources"])

            sessions = list_sessions()
            current = next((s for s in sessions if s["id"] == st.session_state.current_session_id), None)
            if current and current["title"] == "New Chat":
                rename_session(st.session_state.current_session_id, user_q[:40])

            st.session_state.chat_history.append({
                "user": user_q, "assistant": result["answer"], "sources": result["sources"],
            })
            st.rerun()

def render_flashcards_tab():
    st.markdown(get_tool_banner("flashcards", "Flashcards Studio", "Spaced repetition dynamic decks optimized for retention (SM-2 Spacing Algorithm)."), unsafe_allow_html=True)
    
    col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
    with col1:
        fc_topic = st.text_input("Topic (optional)", placeholder="e.g. Machine Learning basics", key="fc_topic")
    with col2:
        fc_n = st.number_input("Cards", min_value=5, max_value=30, value=10, key="fc_n")
    with col3:
        fc_lang_name = st.selectbox("Language", list(LANGUAGES.keys()),
                                    index=list(LANGUAGES.values()).index(st.session_state.output_lang),
                                    key="fc_lang")
        fc_lang = LANGUAGES[fc_lang_name]
    with col4:
        st.markdown("<div style='margin-top:28px'>", unsafe_allow_html=True)
        if st.button("Generate 🎴", use_container_width=True, key="gen_fc_btn"):
            with st.spinner("Generating flashcards..."):
                cards = generate_flashcards(fc_topic, fc_n, lang=fc_lang)
            if cards:
                st.session_state.flashcards = cards
                st.session_state.fc_index = 0
                st.session_state.fc_show_answer = False
                st.rerun()
            else:
                st.error("No sources found. Add a source first!")
        st.markdown("</div>", unsafe_allow_html=True)

    if st.session_state.flashcards:
        cards = st.session_state.flashcards
        idx   = st.session_state.fc_index
        card  = cards[idx]
        diff  = card.get("difficulty", "medium")

        st.progress((idx + 1) / len(cards))
        st.markdown(f'<p style="color:#8b949e;font-size:0.78rem;margin:4px 0 12px">Card {idx+1} of {len(cards)} &nbsp;·&nbsp; {card.get("topic","General")}</p>', unsafe_allow_html=True)

        st.markdown(f'''
        <div class="fc-card">
          <div style="font-size:1.8rem">❓</div>
          <div class="fc-question">{card["question"]}</div>
          <span class="badge badge-{diff}">{diff}</span>
        </div>
        ''', unsafe_allow_html=True)

        if st.session_state.fc_show_answer:
            st.markdown(f'''
            <div class="fc-card" style="border-color:#10b98133;">
              <div style="font-size:1.5rem">✅</div>
              <div class="fc-answer-box"><div class="fc-answer">{card["answer"]}</div></div>
            </div>
            ''', unsafe_allow_html=True)
            st.markdown("**How well did you know this?**")
            c1, c2, c3, c4 = st.columns(4)
            for col_b, (label, q) in zip([c1,c2,c3,c4], [("😞 Again",1),("😐 Hard",2),("🙂 Good",4),("😄 Easy",5)]):
                with col_b:
                    if st.button(label, key=f"r_{q}", use_container_width=True):
                        st.session_state.flashcards[idx] = sm2_update(card, q)
                        st.session_state.fc_index = (idx + 1) % len(cards)
                        st.session_state.fc_show_answer = False
                        st.rerun()
        else:
            if st.button("👁️ Reveal Answer", use_container_width=True, key="reveal_fc_btn"):
                st.session_state.fc_show_answer = True
                st.rerun()

        c1, c2, c3 = st.columns([1, 2, 1])
        with c1:
            if st.button("⬅ Prev", key="prev_fc_btn"):
                st.session_state.fc_index = max(0, idx-1)
                st.session_state.fc_show_answer = False
                st.rerun()
        with c3:
            if st.button("Next ➡", key="next_fc_btn"):
                st.session_state.fc_index = min(len(cards)-1, idx+1)
                st.session_state.fc_show_answer = False
                st.rerun()

        st.divider()
        ec1, ec2, ec3 = st.columns(3)
        with ec1:
            if st.button("📥 Export Anki (.apkg)", use_container_width=True, key="export_anki_btn"):
                with st.spinner("Exporting..."):
                    path = export_anki(cards)
                if not path.startswith("Error"):
                    with open(path, "rb") as f:
                        st.download_button("⬇️ Download Anki Deck", f, file_name="neuranote.apkg", key="anki_download_btn")
                else:
                    st.error(path)
        with ec2:
            csv_data = flashcards_to_csv(cards)
            st.download_button("📊 Export CSV", csv_data, file_name="neuranote_flashcards.csv", mime="text/csv", use_container_width=True, key="fc_csv_btn")
        with ec3:
            st.caption("CSV works with Google Sheets, Quizlet, etc.")

def render_quiz_tab():
    st.markdown(get_tool_banner("quiz", "Quiz Assessment", "Interactive customized evaluations to test comprehension and lock in learning."), unsafe_allow_html=True)
    
    col1, col2, col3, col4, col5 = st.columns([3, 1, 1, 1, 1])
    with col1:
        q_topic = st.text_input("Topic", placeholder="e.g. Neural Networks", key="q_topic")
    with col2:
        q_n = st.number_input("Questions", min_value=3, max_value=20, value=5, key="q_n")
    with col3:
        q_diff = st.selectbox("Difficulty", ["easy", "medium", "hard"], index=1, key="q_diff")
    with col4:
        q_lang_name = st.selectbox("Language", list(LANGUAGES.keys()),
                                   index=list(LANGUAGES.values()).index(st.session_state.output_lang),
                                   key="q_lang")
        q_lang = LANGUAGES[q_lang_name]
    with col5:
        st.markdown("<div style='margin-top:28px'>", unsafe_allow_html=True)
        if st.button("Generate ❓", use_container_width=True, key="gen_quiz_btn"):
            with st.spinner("Generating quiz..."):
                qs = generate_quiz(q_topic, q_n, q_diff, lang=q_lang)
            if qs:
                st.session_state.quiz_questions = qs
                st.session_state.quiz_index    = 0
                st.session_state.quiz_score    = 0
                st.session_state.quiz_answered = False
                st.rerun()
            else:
                st.error("No sources found. Add a source first!")
        st.markdown("</div>", unsafe_allow_html=True)

    if st.session_state.quiz_questions:
        qs  = st.session_state.quiz_questions
        idx = st.session_state.quiz_index

        if idx < len(qs):
            q = qs[idx]
            st.progress((idx) / len(qs))
            st.markdown(f'<p style="color:#8b949e;font-size:0.78rem">Question {idx+1} of {len(qs)}</p>', unsafe_allow_html=True)
            st.markdown(f'<div class="quiz-q">{q["question"]}</div>', unsafe_allow_html=True)

            if not st.session_state.quiz_answered:
                for opt in q.get("options", []):
                    if st.button(opt, key=f"opt_{idx}_{opt}", use_container_width=True):
                        letter = opt[0]
                        correct = q.get("correct", "")
                        if letter == correct:
                            st.session_state.quiz_score += 1
                            st.success(f"✅ Correct! {q.get('explanation','')}")
                        else:
                            st.error(f"❌ Wrong. Correct: {correct}. {q.get('explanation','')}")
                        st.session_state.quiz_answered = True
                        st.rerun()
            else:
                st.info(f"**Explanation:** {q.get('explanation','')}")
                if st.button("Next Question →", use_container_width=True, key="next_q_btn"):
                    st.session_state.quiz_index    += 1
                    st.session_state.quiz_answered  = False
                    st.rerun()
        else:
            score = st.session_state.quiz_score
            total = len(qs)
            pct   = int(score / total * 100)
            st.markdown(f'''
            <div class="score-box">
              <div class="score-num">{score}/{total}</div>
              <div class="score-label">Score: {pct}% {'🎉' if pct>=70 else '📚'}</div>
            </div>
            ''', unsafe_allow_html=True)
            save_quiz_result(q_topic, score, total, q_diff)

            ec1, ec2 = st.columns(2)
            with ec1:
                try:
                    pdf_bytes = quiz_to_pdf(qs, f"Quiz: {q_topic or 'General'}")
                    st.download_button("📄 Export PDF", pdf_bytes, file_name="neuranote_quiz.pdf", mime="application/pdf", use_container_width=True, key="quiz_pdf_btn")
                except Exception as e:
                    st.caption(f"PDF export: {e}")
            with ec2:
                csv_data = quiz_to_csv(qs)
                st.download_button("📊 Export CSV", csv_data, file_name="neuranote_quiz.csv", mime="text/csv", use_container_width=True, key="quiz_csv_btn")

            if st.button("🔄 Retry Quiz", use_container_width=True, key="retry_quiz_btn"):
                st.session_state.quiz_index    = 0
                st.session_state.quiz_score    = 0
                st.session_state.quiz_answered = False
                st.rerun()

def render_mindmap_tab():
    st.markdown(get_tool_banner("mindmap", "Interactive Mind Map", "Visual relational maps tracing connection paths across core concepts."), unsafe_allow_html=True)
    
    mm_topic = st.text_input("Topic (optional)", placeholder="Leave blank for all sources", key="mm_topic")
    if st.button("Generate Mind Map 🗺️", use_container_width=True, key="gen_mm_btn"):
        with st.spinner("Building mind map..."):
            html_content = generate_mindmap_html(mm_topic)
        if html_content:
            import tempfile
            mm_path = os.path.join(tempfile.gettempdir(), "neuranote_mindmap.html")
            with open(mm_path, "w", encoding="utf-8") as f:
                f.write(html_content)
            st.success("Mind map generated!")
            st.components.v1.html(html_content, height=600, scrolling=True)
            with open(mm_path, "r", encoding="utf-8") as f:
                st.download_button("⬇️ Download HTML", f, file_name="mindmap.html", mime="text/html", use_container_width=True, key="download_mm_btn")
        else:
            st.error("No sources found. Add a source first!")

def render_podcast_tab():
    st.markdown(get_tool_banner("podcast", "DeepDive Podcast Studio", "Dual-host synthetic podcast featuring distinct pitched accents of Sam (Male US) & Alex (Female UK)."), unsafe_allow_html=True)
    
    pod_topic = st.text_input("Topic (optional)", placeholder="Leave blank for all sources", key="pod_topic")
    if st.button("Generate Podcast Script 🎙️", use_container_width=True, key="gen_pod_btn"):
        with st.spinner("Writing podcast script..."):
            script = generate_podcast_script(pod_topic)
        if script:
            st.session_state.podcast_script = script
        else:
            st.error("No sources found. Add a source first!")

    if st.session_state.podcast_script:
        for line in st.session_state.podcast_script:
            css_cls = "pod-alex" if line.get("speaker") == "Alex" else "pod-sam"
            st.markdown(f'''
            <div class="{css_cls}">
              <div class="pod-speaker">{line.get("speaker","Host")}</div>
              {line.get("text","")}
            </div>
            ''', unsafe_allow_html=True)

        if st.button("🔊 Generate Audio (gTTS + pydub)", use_container_width=True, key="gen_pod_audio_btn"):
            with st.spinner("Generating audio..."):
                audio_path = generate_podcast_audio(st.session_state.podcast_script)
            if audio_path and not audio_path.startswith("Error"):
                with open(audio_path, "rb") as f:
                    st.audio(f.read(), format="audio/mp3")
                    st.download_button("⬇️ Download Podcast MP3", f, file_name="neuranote_podcast.mp3", key="download_pod_mp3")
            else:
                st.error(audio_path or "Audio generation failed")

def render_summary_tab():
    st.markdown(get_tool_banner("summary", "Executive Summary", "Structured, high-level summaries translated and styled to fit your learning depth."), unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([3, 1, 1])
    with col1:
        sum_topic = st.text_input("Topic (optional)", placeholder="Leave blank for all sources", key="sum_topic")
    with col2:
        sum_style = st.selectbox("Style", ["detailed", "brief", "bullet", "eli5"], key="sum_style")
    with col3:
        sum_lang_name = st.selectbox("Language", list(LANGUAGES.keys()),
                                     index=list(LANGUAGES.values()).index(st.session_state.output_lang),
                                     key="sum_lang")
        sum_lang = LANGUAGES[sum_lang_name]

    if st.button("Generate Summary 📝", use_container_width=True, key="gen_sum_btn"):
        with st.spinner("Summarizing..."):
            summary = generate_summary(sum_topic, sum_style, lang=sum_lang)
        st.session_state["last_summary"]       = summary
        st.session_state["last_summary_title"] = sum_topic or "All Sources"

    if st.session_state.get("last_summary"):
        st.markdown(st.session_state["last_summary"])
        st.divider()
        ec1, ec2 = st.columns(2)
        with ec1:
            try:
                pdf_bytes = summary_to_pdf(
                    st.session_state["last_summary"],
                    st.session_state["last_summary_title"]
                )
                st.download_button("📄 Export PDF", pdf_bytes,
                                   file_name="neuranote_summary.pdf",
                                   mime="application/pdf", use_container_width=True, key="sum_pdf_btn")
            except Exception as e:
                st.caption(f"PDF: {e}")
        with ec2:
            st.download_button("📋 Export TXT", st.session_state["last_summary"],
                               file_name="neuranote_summary.txt",
                               mime="text/plain", use_container_width=True, key="sum_txt_btn")

def render_stats_tab():
    st.markdown(get_tool_banner("stats", "Performance Dashboard", "Advanced analytics tracking quiz scores, session duration, and overall progress."), unsafe_allow_html=True)
    
    stats = get_quiz_stats()

    if not stats:
        st.markdown('''
        <div style="text-align:center;padding:40px 20px;color:#8b949e;">
          <div style="font-size:2.5rem;margin-bottom:8px">📊</div>
          <div style="font-size:0.9rem">Take some quizzes to see your progress here!</div>
        </div>
        ''', unsafe_allow_html=True)
    else:
        total_quizzes = len(stats)
        avg_pct       = sum(r["score"]/r["total"]*100 for r in stats) / total_quizzes
        best          = max(stats, key=lambda r: r["score"]/r["total"])

        mc1, mc2, mc3 = st.columns(3)
        with mc1:
            st.markdown(f'''<div class="score-box"><div class="score-num">{total_quizzes}</div><div class="score-label">Quizzes Taken</div></div>''', unsafe_allow_html=True)
        with mc2:
            st.markdown(f'''<div class="score-box"><div class="score-num">{avg_pct:.0f}%</div><div class="score-label">Average Score</div></div>''', unsafe_allow_html=True)
        with mc3:
            bp = int(best["score"]/best["total"]*100)
            st.markdown(f'''<div class="score-box"><div class="score-num">{bp}%</div><div class="score-label">Best Score ({best["topic"]})</div></div>''', unsafe_allow_html=True)

        st.divider()
        st.markdown("**Recent Quiz History**")
        for r in stats[:20]:
            pct   = int(r["score"]/r["total"]*100)
            emoji = "🟢" if pct >= 70 else "🟡" if pct >= 50 else "🔴"
            import datetime
            ts = datetime.datetime.fromtimestamp(r["ts"]).strftime("%b %d, %H:%M")
            st.markdown(f'''
            <div class="stat-card">
              {emoji} <b>{r["topic"]}</b> &nbsp;·&nbsp; {r["score"]}/{r["total"]} ({pct}%) &nbsp;·&nbsp;
              <span style="color:#8b949e;font-size:0.75rem">{r["difficulty"]} · {ts}</span>
            </div>
            ''', unsafe_allow_html=True)

def render_settings_tab():
    st.markdown(get_tool_banner("settings", "Control Panel Settings", "Adjust LLM provider parameters, dynamic layouts, active weights, and custom CSS colors."), unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    with col1:
        groq_key = st.text_input("Groq API Key", value=getattr(config, "GROQ_API_KEY", ""), type="password", key="settings_groq_key")
        openai_key = st.text_input("OpenAI API Key", value=getattr(config, "OPENAI_API_KEY", ""), type="password", key="settings_openai_key")
        llm_provider = st.selectbox("LLM Provider", ["groq", "openai"], index=0 if getattr(config, "LLM_PROVIDER", "groq") == "groq" else 1, key="settings_provider")
        
        # Models
        groq_models = ["llama-3.3-70b-versatile", "mixtral-8x7b-32768", "gemma2-9b-it"]
        current_groq_model = getattr(config, "GROQ_MODEL", "llama-3.3-70b-versatile")
        if current_groq_model not in groq_models:
            groq_models.insert(0, current_groq_model)
        groq_model = st.selectbox("Groq Model", groq_models, index=groq_models.index(current_groq_model), key="settings_groq_model")
        
    with col2:
        theme_color = st.selectbox("Theme Color", ["Purple", "Blue", "Green"], index=["Purple", "Blue", "Green"].index(getattr(config, "THEME_COLOR", "Purple")), key="settings_theme_color")
        rag_results = st.slider("Number of RAG Results", min_value=3, max_value=10, value=int(getattr(config, "RAG_RESULTS", 5)), key="settings_rag_results")
        chunk_size = st.slider("Chunk Size", min_value=500, max_value=2000, value=int(getattr(config, "CHUNK_SIZE", 1000)), step=100, key="settings_chunk_size")
        mode = st.selectbox("Theme Mode", ["Dark", "Light"], index=["Dark", "Light"].index(getattr(config, "LIGHT_DARK_MODE", "Dark")), key="settings_mode")
        language = st.selectbox("Response Language", ["English", "Urdu", "Hindi"], index=["English", "Urdu", "Hindi"].index(getattr(config, "LANGUAGE", "English")), key="settings_language")

    if st.button("Save Settings", use_container_width=True, key="save_settings_btn"):
        updates = {
            "GROQ_API_KEY": groq_key,
            "OPENAI_API_KEY": openai_key,
            "LLM_PROVIDER": llm_provider,
            "GROQ_MODEL": groq_model,
            "THEME_COLOR": theme_color,
            "RAG_RESULTS": rag_results,
            "CHUNK_SIZE": chunk_size,
            "LIGHT_DARK_MODE": mode,
            "LANGUAGE": language
        }
        config.update_config(updates)
        sync_config_with_modules()
        st.success("✅ Settings saved successfully! The app has reloaded with the new configuration.")
        st.rerun()

# ─── MAIN HEADER ───
st.markdown("""
<div class="page-header">
  <h1>🧠 NeuraNote AI Workspace</h1>
  <p>Add study sources on the sidebar and toggle workspace views dynamically to optimize your cognitive retention.</p>
</div>
""", unsafe_allow_html=True)

# ─── CONDITIONAL ROUTER ───
if layout_mode == "🌟 NotebookLM Splitscreen":
    col_left, col_right = st.columns([1.1, 1.3], gap="large")
    with col_left:
        render_chat_tab(compact=True)
    with col_right:
        studio_tabs = st.tabs([
            "🃏 Flashcards", "❓ Quiz", "🗺️ Mind Map",
            "🎙️ Podcast", "📝 Summary", "📊 Stats", "⚙️ Settings"
        ])
        with studio_tabs[0]: render_flashcards_tab()
        with studio_tabs[1]: render_quiz_tab()
        with studio_tabs[2]: render_mindmap_tab()
        with studio_tabs[3]: render_podcast_tab()
        with studio_tabs[4]: render_summary_tab()
        with studio_tabs[5]: render_stats_tab()
        with studio_tabs[6]: render_settings_tab()

elif layout_mode == "📝 Study Studio Focused":
    full_tabs = st.tabs([
        "💬 Chat Panel", "🃏 Flashcards", "❓ Quiz", "🗺️ Mind Map",
        "🎙️ Podcast", "📝 Summary", "📊 Stats", "⚙️ Settings"
    ])
    with full_tabs[0]: render_chat_tab(compact=False)
    with full_tabs[1]: render_flashcards_tab()
    with full_tabs[2]: render_quiz_tab()
    with full_tabs[3]: render_mindmap_tab()
    with full_tabs[4]: render_podcast_tab()
    with full_tabs[5]: render_summary_tab()
    with full_tabs[6]: render_stats_tab()
    with full_tabs[7]: render_settings_tab()

else: # Chat Focused
    render_chat_tab(compact=False)
