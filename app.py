import streamlit as st
import sys, os, time, json
sys.path.insert(0, os.path.dirname(__file__))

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

# ─── PAGE CONFIG ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="NeuraNote",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── THEME CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

:root {
  --bg:      #0d1117;  --surface: #161b22;  --card:   #1c2128;
  --border:  #30363d;  --accent:  #7c3aed;  --accent2:#a855f7;
  --green:   #10b981;  --orange:  #f59e0b;  --red:    #ef4444;
  --text:    #e6edf3;  --muted:   #8b949e;  --radius: 12px;
}

html, body, [class*="css"] { font-family: 'Inter', sans-serif !important; color: var(--text) !important; }
.stApp { background: var(--bg) !important; }
section[data-testid="stSidebar"] { background: var(--surface) !important; border-right: 1px solid var(--border) !important; }
section[data-testid="stSidebar"] * { color: var(--text) !important; }
#MainMenu, footer, header { visibility: hidden; }
.stDeployButton { display: none; }

.brand-box { background: linear-gradient(135deg,#7c3aed22,#a855f722); border:1px solid #7c3aed44; border-radius:var(--radius); padding:16px; margin-bottom:8px; text-align:center; }
.brand-title { font-size:1.4rem; font-weight:700; color:#a855f7 !important; margin:0; }
.brand-sub   { font-size:0.75rem; color:var(--muted) !important; margin:4px 0 0; }
.section-label { font-size:0.65rem; font-weight:600; letter-spacing:0.1em; text-transform:uppercase; color:var(--muted) !important; margin:16px 0 8px; }

.stTextInput input, .stNumberInput input, .stSelectbox select {
  background:var(--card) !important; border:1px solid var(--border) !important;
  border-radius:8px !important; color:var(--text) !important; font-size:0.875rem !important;
}
.stTextInput input:focus { border-color:var(--accent) !important; box-shadow:0 0 0 3px #7c3aed22 !important; }

.stButton > button {
  background: linear-gradient(135deg,var(--accent),var(--accent2)) !important;
  color:#fff !important; border:none !important; border-radius:8px !important;
  font-weight:600 !important; font-size:0.8rem !important; padding:8px 16px !important;
  transition:all .2s !important; box-shadow:0 2px 8px #7c3aed33 !important;
}
.stButton > button:hover { opacity:.9 !important; transform:translateY(-1px) !important; }

.src-card { background:var(--card); border:1px solid var(--border); border-left:3px solid var(--accent); border-radius:8px; padding:10px 12px; margin:4px 0; font-size:0.8rem; color:var(--text); overflow:hidden; white-space:nowrap; text-overflow:ellipsis; }

.page-header { background:linear-gradient(135deg,#7c3aed18,#a855f710); border:1px solid #7c3aed33; border-radius:var(--radius); padding:20px 24px; margin-bottom:20px; }
.page-header h1 { font-size:1.6rem; font-weight:700; color:#a855f7 !important; margin:0 0 4px; }
.page-header p  { font-size:0.85rem; color:var(--muted); margin:0; }

.stTabs [data-baseweb="tab-list"] { background:var(--surface) !important; border-radius:10px !important; padding:4px !important; gap:2px !important; border:1px solid var(--border) !important; }
.stTabs [data-baseweb="tab"] { background:transparent !important; color:var(--muted) !important; border-radius:8px !important; font-size:0.82rem !important; font-weight:500 !important; padding:8px 14px !important; border:none !important; }
.stTabs [aria-selected="true"] { background:linear-gradient(135deg,var(--accent),var(--accent2)) !important; color:#fff !important; }

.chat-wrap { display:flex; flex-direction:column; gap:10px; margin-bottom:16px; }
.chat-user { background:#7c3aed22; border:1px solid #7c3aed44; border-radius:12px 12px 4px 12px; padding:12px 16px; margin-left:20%; font-size:0.875rem; }
.chat-bot  { background:var(--card); border:1px solid var(--border); border-radius:12px 12px 12px 4px; padding:12px 16px; margin-right:20%; font-size:0.875rem; line-height:1.6; }
.chat-label { font-size:0.7rem; font-weight:600; color:var(--muted); margin-bottom:4px; text-transform:uppercase; letter-spacing:.05em; }

.session-btn { background:var(--card) !important; border:1px solid var(--border) !important; color:var(--text) !important; box-shadow:none !important; font-weight:400 !important; font-size:0.78rem !important; text-align:left !important; }
.session-btn.active { border-color:var(--accent) !important; background:#7c3aed15 !important; }

.fc-card { background:var(--card); border:1px solid var(--border); border-radius:var(--radius); padding:32px 24px; text-align:center; min-height:180px; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:12px; margin:12px 0; }
.fc-question { font-size:1.1rem; font-weight:600; color:var(--text); line-height:1.5; }
.fc-answer   { font-size:0.95rem; color:#d1fae5; line-height:1.6; }
.fc-answer-box { background:#10b98115; border:1px solid #10b98133; border-radius:8px; padding:16px 20px; margin-top:4px; width:100%; }

.badge { display:inline-block; padding:3px 10px; border-radius:20px; font-size:0.68rem; font-weight:700; letter-spacing:.05em; text-transform:uppercase; }
.badge-easy   { background:#10b98122; color:#10b981; border:1px solid #10b98133; }
.badge-medium { background:#f59e0b22; color:#f59e0b; border:1px solid #f59e0b33; }
.badge-hard   { background:#ef444422; color:#ef4444; border:1px solid #ef444433; }

.quiz-q { font-size:1.05rem; font-weight:600; color:var(--text); margin-bottom:16px; line-height:1.5; }
.stProgress > div > div { background:linear-gradient(90deg,var(--accent),var(--accent2)) !important; border-radius:4px !important; }
.stProgress > div { background:var(--border) !important; border-radius:4px !important; }
hr { border-color:var(--border) !important; }

.stSuccess { background:#10b98115 !important; border:1px solid #10b98133 !important; color:#10b981 !important; border-radius:8px !important; }
.stError   { background:#ef444415 !important; border:1px solid #ef444433 !important; color:#ef4444 !important; border-radius:8px !important; }
.stInfo    { background:#7c3aed15 !important; border:1px solid #7c3aed33 !important; color:#a855f7 !important; border-radius:8px !important; }
.stWarning { background:#f59e0b15 !important; border:1px solid #f59e0b33 !important; color:#f59e0b !important; border-radius:8px !important; }

.streamlit-expanderHeader { background:var(--card) !important; border:1px solid var(--border) !important; border-radius:8px !important; color:var(--text) !important; font-size:0.8rem !important; }
.streamlit-expanderContent { background:var(--card) !important; border:1px solid var(--border) !important; border-top:none !important; }
[data-baseweb="select"] { background:var(--card) !important; }
[data-baseweb="select"] * { background:var(--card) !important; color:var(--text) !important; }
[data-baseweb="popover"] { background:var(--card) !important; border:1px solid var(--border) !important; }
[data-testid="stFileUploader"] { background:var(--card) !important; border:1px dashed var(--border) !important; border-radius:8px !important; }

.score-box { background:linear-gradient(135deg,#7c3aed22,#a855f715); border:1px solid #7c3aed44; border-radius:var(--radius); padding:24px; text-align:center; margin:16px 0; }
.score-num   { font-size:2.5rem; font-weight:700; color:#a855f7; }
.score-label { font-size:0.85rem; color:var(--muted); }

.pod-alex { background:#7c3aed15; border-left:3px solid var(--accent); border-radius:0 8px 8px 0; padding:10px 14px; margin:4px 0; font-size:0.85rem; }
.pod-sam  { background:var(--card);  border-left:3px solid var(--green);  border-radius:0 8px 8px 0; padding:10px 14px; margin:4px 0; font-size:0.85rem; }
.pod-speaker { font-size:0.68rem; font-weight:700; text-transform:uppercase; letter-spacing:.05em; margin-bottom:3px; }
.pod-alex .pod-speaker { color:var(--accent2); }
.pod-sam  .pod-speaker { color:var(--green);   }

.stat-card { background:var(--card); border:1px solid var(--border); border-radius:8px; padding:12px 16px; margin:4px 0; font-size:0.82rem; }
</style>
""", unsafe_allow_html=True)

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

# ─── SIDEBAR ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div class="brand-box">
      <p class="brand-title">🧠 NeuraNote</p>
      <p class="brand-sub">Your AI-Powered Learning Companion</p>
    </div>
    """, unsafe_allow_html=True)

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

# ─── MAIN ─────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="page-header">
  <h1>🧠 NeuraNote</h1>
  <p>Add YouTube, websites, documents, audio, images, Wikipedia, arXiv or RSS — then chat, quiz, flashcard & podcast your way to mastery.</p>
</div>
""", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
    "💬 Chat", "🃏 Flashcards", "❓ Quiz", "🗺️ Mind Map",
    "🎙️ Podcast", "📝 Summary", "📊 Stats"
])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — CHAT  (persistent sessions)
# ══════════════════════════════════════════════════════════════════════════════
with tab1:
    col_sess, col_chat = st.columns([1, 3])

    with col_sess:
        st.markdown("**💬 Chats**")
        if st.button("＋ New Chat", use_container_width=True):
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
            if st.button("✏️ Rename", use_container_width=True) and new_title:
                rename_session(st.session_state.current_session_id, new_title)
                st.rerun()
            if st.button("🗑️ Delete Chat", use_container_width=True):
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
                <div class="chat-user"><div class="chat-label">🧑 You</div>{msg["user"]}</div>
                <div class="chat-bot"><div class="chat-label">🤖 NeuraNote</div>{msg["assistant"]}</div>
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

        user_q = st.chat_input("Ask a question about your sources...")
        if user_q:
            # Auto-create session if none selected
            if not st.session_state.current_session_id:
                sid = create_session(user_q[:40])
                st.session_state.current_session_id = sid

            with st.spinner("Thinking..."):
                result = ask(user_q, st.session_state.chat_history)

            add_message(st.session_state.current_session_id, "user", user_q)
            add_message(st.session_state.current_session_id, "assistant",
                        result["answer"], result["sources"])

            # Auto-rename session with first question
            sessions = list_sessions()
            current = next((s for s in sessions if s["id"] == st.session_state.current_session_id), None)
            if current and current["title"] == "New Chat":
                rename_session(st.session_state.current_session_id, user_q[:40])

            st.session_state.chat_history.append({
                "user": user_q, "assistant": result["answer"], "sources": result["sources"],
            })
            st.rerun()

# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — FLASHCARDS
# ══════════════════════════════════════════════════════════════════════════════
with tab2:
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
        if st.button("Generate 🎴", use_container_width=True):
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
            if st.button("👁️ Reveal Answer", use_container_width=True):
                st.session_state.fc_show_answer = True
                st.rerun()

        c1, c2, c3 = st.columns([1, 2, 1])
        with c1:
            if st.button("⬅ Prev"):
                st.session_state.fc_index = max(0, idx-1)
                st.session_state.fc_show_answer = False
                st.rerun()
        with c3:
            if st.button("Next ➡"):
                st.session_state.fc_index = min(len(cards)-1, idx+1)
                st.session_state.fc_show_answer = False
                st.rerun()

        st.divider()
        ec1, ec2, ec3 = st.columns(3)
        with ec1:
            if st.button("📥 Export Anki (.apkg)", use_container_width=True):
                with st.spinner("Exporting..."):
                    path = export_anki(cards)
                if not path.startswith("Error"):
                    with open(path, "rb") as f:
                        st.download_button("⬇️ Download Anki Deck", f, file_name="neuranote.apkg")
                else:
                    st.error(path)
        with ec2:
            csv_data = flashcards_to_csv(cards)
            st.download_button("📊 Export CSV", csv_data, file_name="neuranote_flashcards.csv", mime="text/csv", use_container_width=True)
        with ec3:
            st.caption("CSV works with Google Sheets, Quizlet, etc.")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 — QUIZ
# ══════════════════════════════════════════════════════════════════════════════
with tab3:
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
        if st.button("Generate ❓", use_container_width=True):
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
                if st.button("Next Question →", use_container_width=True):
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
                    st.download_button("📄 Export PDF", pdf_bytes, file_name="neuranote_quiz.pdf", mime="application/pdf", use_container_width=True)
                except Exception as e:
                    st.caption(f"PDF export: {e}")
            with ec2:
                csv_data = quiz_to_csv(qs)
                st.download_button("📊 Export CSV", csv_data, file_name="neuranote_quiz.csv", mime="text/csv", use_container_width=True)

            if st.button("🔄 Retry Quiz", use_container_width=True):
                st.session_state.quiz_index    = 0
                st.session_state.quiz_score    = 0
                st.session_state.quiz_answered = False
                st.rerun()

# ══════════════════════════════════════════════════════════════════════════════
# TAB 4 — MIND MAP
# ══════════════════════════════════════════════════════════════════════════════
with tab4:
    mm_topic = st.text_input("Topic (optional)", placeholder="Leave blank for all sources", key="mm_topic")
    if st.button("Generate Mind Map 🗺️", use_container_width=True):
        with st.spinner("Building mind map..."):
            html = generate_mindmap_html(mm_topic)
        if html:
            st.components.v1.html(html, height=600, scrolling=True)
        else:
            st.error("No sources found. Add a source first!")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 5 — PODCAST
# ══════════════════════════════════════════════════════════════════════════════
with tab5:
    pod_topic = st.text_input("Topic (optional)", placeholder="Leave blank for all sources", key="pod_topic")
    if st.button("Generate Podcast Script 🎙️", use_container_width=True):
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

        if st.button("🔊 Generate Audio (gTTS)", use_container_width=True):
            with st.spinner("Generating audio..."):
                audio_path = generate_podcast_audio(st.session_state.podcast_script)
            if audio_path and not audio_path.startswith("Error"):
                with open(audio_path, "rb") as f:
                    st.audio(f.read(), format="audio/mp3")
                    st.download_button("⬇️ Download Podcast MP3", f, file_name="neuranote_podcast.mp3")
            else:
                st.error(audio_path or "Audio generation failed")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 6 — SUMMARY  (with PDF export + language)
# ══════════════════════════════════════════════════════════════════════════════
with tab6:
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

    if st.button("Generate Summary 📝", use_container_width=True):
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
                                   mime="application/pdf", use_container_width=True)
            except Exception as e:
                st.caption(f"PDF: {e}")
        with ec2:
            st.download_button("📋 Export TXT", st.session_state["last_summary"],
                               file_name="neuranote_summary.txt",
                               mime="text/plain", use_container_width=True)

# ══════════════════════════════════════════════════════════════════════════════
# TAB 7 — STATS  (quiz history + progress)
# ══════════════════════════════════════════════════════════════════════════════
with tab7:
    st.markdown("### 📊 Learning Stats")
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
