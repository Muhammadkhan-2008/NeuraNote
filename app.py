import streamlit as st
import sys, os, time, json
sys.path.insert(0, os.path.dirname(__file__))

from config import APP_TITLE, APP_SUBTITLE
from ingestion.youtube_loader import load_youtube
from ingestion.web_scraper import load_website
from ingestion.document_loader import load_document
from rag.vectorstore import add_source, get_all_sources, delete_source
from rag.chat import ask
from generators.flashcard_gen import generate_flashcards, export_anki, sm2_update
from generators.quiz_gen import generate_quiz
from generators.mindmap_gen import generate_mindmap_html
from generators.podcast_gen import generate_podcast_script, generate_podcast_audio
from generators.summary_gen import generate_summary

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

/* ── ROOT VARS ── */
:root {
  --bg:       #0d1117;
  --surface:  #161b22;
  --card:     #1c2128;
  --border:   #30363d;
  --accent:   #7c3aed;
  --accent2:  #a855f7;
  --green:    #10b981;
  --orange:   #f59e0b;
  --red:      #ef4444;
  --text:     #e6edf3;
  --muted:    #8b949e;
  --radius:   12px;
}

/* ── BASE ── */
html, body, [class*="css"] {
  font-family: 'Inter', sans-serif !important;
  color: var(--text) !important;
}
.stApp { background: var(--bg) !important; }
section[data-testid="stSidebar"] { background: var(--surface) !important; border-right: 1px solid var(--border) !important; }
section[data-testid="stSidebar"] * { color: var(--text) !important; }

/* ── HIDE STREAMLIT JUNK ── */
#MainMenu, footer, header { visibility: hidden; }
.stDeployButton { display: none; }

/* ── SIDEBAR BRANDING ── */
.brand-box {
  background: linear-gradient(135deg, #7c3aed22, #a855f722);
  border: 1px solid #7c3aed44;
  border-radius: var(--radius);
  padding: 16px;
  margin-bottom: 8px;
  text-align: center;
}
.brand-title { font-size: 1.4rem; font-weight: 700; color: #a855f7 !important; margin: 0; }
.brand-sub   { font-size: 0.75rem; color: var(--muted) !important; margin: 4px 0 0; }

/* ── SECTION HEADERS ── */
.section-label {
  font-size: 0.65rem;
  font-weight: 600;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--muted) !important;
  margin: 16px 0 8px;
}

/* ── INPUTS ── */
.stTextInput input, .stNumberInput input, .stSelectbox select {
  background: var(--card) !important;
  border: 1px solid var(--border) !important;
  border-radius: 8px !important;
  color: var(--text) !important;
  font-size: 0.875rem !important;
}
.stTextInput input:focus, .stSelectbox select:focus {
  border-color: var(--accent) !important;
  box-shadow: 0 0 0 3px #7c3aed22 !important;
}

/* ── BUTTONS ── */
.stButton > button {
  background: linear-gradient(135deg, var(--accent), var(--accent2)) !important;
  color: #fff !important;
  border: none !important;
  border-radius: 8px !important;
  font-weight: 600 !important;
  font-size: 0.8rem !important;
  padding: 8px 16px !important;
  transition: all .2s !important;
  box-shadow: 0 2px 8px #7c3aed33 !important;
}
.stButton > button:hover { opacity: .9 !important; transform: translateY(-1px) !important; box-shadow: 0 4px 16px #7c3aed44 !important; }

/* ── SOURCE CARD ── */
.src-card {
  background: var(--card);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: 8px;
  padding: 10px 12px;
  margin: 4px 0;
  font-size: 0.8rem;
  color: var(--text);
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

/* ── PAGE HEADER ── */
.page-header {
  background: linear-gradient(135deg, #7c3aed18, #a855f710);
  border: 1px solid #7c3aed33;
  border-radius: var(--radius);
  padding: 20px 24px;
  margin-bottom: 20px;
}
.page-header h1 { font-size: 1.6rem; font-weight: 700; color: #a855f7 !important; margin: 0 0 4px; }
.page-header p  { font-size: 0.85rem; color: var(--muted); margin: 0; }

/* ── TABS ── */
.stTabs [data-baseweb="tab-list"] {
  background: var(--surface) !important;
  border-radius: 10px !important;
  padding: 4px !important;
  gap: 2px !important;
  border: 1px solid var(--border) !important;
}
.stTabs [data-baseweb="tab"] {
  background: transparent !important;
  color: var(--muted) !important;
  border-radius: 8px !important;
  font-size: 0.82rem !important;
  font-weight: 500 !important;
  padding: 8px 14px !important;
  border: none !important;
}
.stTabs [aria-selected="true"] {
  background: linear-gradient(135deg, var(--accent), var(--accent2)) !important;
  color: #fff !important;
}

/* ── CHAT ── */
.chat-wrap { display: flex; flex-direction: column; gap: 10px; margin-bottom: 16px; }
.chat-user {
  background: #7c3aed22;
  border: 1px solid #7c3aed44;
  border-radius: 12px 12px 4px 12px;
  padding: 12px 16px;
  margin-left: 20%;
  font-size: 0.875rem;
}
.chat-bot {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 12px 12px 12px 4px;
  padding: 12px 16px;
  margin-right: 20%;
  font-size: 0.875rem;
  line-height: 1.6;
}
.chat-label { font-size: 0.7rem; font-weight: 600; color: var(--muted); margin-bottom: 4px; text-transform: uppercase; letter-spacing: .05em; }
.chat-input-area { background: var(--surface); border-top: 1px solid var(--border); padding-top: 12px; }

/* ── FLASHCARD ── */
.fc-card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 32px 24px;
  text-align: center;
  min-height: 180px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  margin: 12px 0;
}
.fc-question { font-size: 1.1rem; font-weight: 600; color: var(--text); line-height: 1.5; }
.fc-answer   { font-size: 0.95rem; color: #d1fae5; line-height: 1.6; }
.fc-answer-box {
  background: #10b98115;
  border: 1px solid #10b98133;
  border-radius: 8px;
  padding: 16px 20px;
  margin-top: 4px;
  width: 100%;
}
.badge { display: inline-block; padding: 3px 10px; border-radius: 20px; font-size: 0.68rem; font-weight: 700; letter-spacing: .05em; text-transform: uppercase; }
.badge-easy   { background: #10b98122; color: #10b981; border: 1px solid #10b98133; }
.badge-medium { background: #f59e0b22; color: #f59e0b; border: 1px solid #f59e0b33; }
.badge-hard   { background: #ef444422; color: #ef4444; border: 1px solid #ef444433; }

/* ── QUIZ ── */
.quiz-q { font-size: 1.05rem; font-weight: 600; color: var(--text); margin-bottom: 16px; line-height: 1.5; }
.stButton.quiz-opt > button {
  background: var(--card) !important;
  border: 1px solid var(--border) !important;
  color: var(--text) !important;
  text-align: left !important;
  box-shadow: none !important;
  font-weight: 400 !important;
}
.stButton.quiz-opt > button:hover { border-color: var(--accent) !important; background: #7c3aed11 !important; }

/* ── PROGRESS BAR ── */
.stProgress > div > div { background: linear-gradient(90deg, var(--accent), var(--accent2)) !important; border-radius: 4px !important; }
.stProgress > div { background: var(--border) !important; border-radius: 4px !important; }

/* ── DIVIDER ── */
hr { border-color: var(--border) !important; }

/* ── ALERTS ── */
.stSuccess { background: #10b98115 !important; border: 1px solid #10b98133 !important; color: #10b981 !important; border-radius: 8px !important; }
.stError   { background: #ef444415 !important; border: 1px solid #ef444433 !important; color: #ef4444 !important; border-radius: 8px !important; }
.stInfo    { background: #7c3aed15 !important; border: 1px solid #7c3aed33 !important; color: #a855f7 !important; border-radius: 8px !important; }
.stWarning { background: #f59e0b15 !important; border: 1px solid #f59e0b33 !important; color: #f59e0b !important; border-radius: 8px !important; }

/* ── EXPANDER ── */
.streamlit-expanderHeader { background: var(--card) !important; border: 1px solid var(--border) !important; border-radius: 8px !important; color: var(--text) !important; font-size: 0.8rem !important; }
.streamlit-expanderContent { background: var(--card) !important; border: 1px solid var(--border) !important; border-top: none !important; }

/* ── SELECTBOX / DROPDOWN ── */
[data-baseweb="select"] { background: var(--card) !important; }
[data-baseweb="select"] * { background: var(--card) !important; color: var(--text) !important; }
[data-baseweb="popover"] { background: var(--card) !important; border: 1px solid var(--border) !important; }

/* ── FILE UPLOADER ── */
[data-testid="stFileUploader"] { background: var(--card) !important; border: 1px dashed var(--border) !important; border-radius: 8px !important; }

/* ── SCORE BOX ── */
.score-box {
  background: linear-gradient(135deg, #7c3aed22, #a855f715);
  border: 1px solid #7c3aed44;
  border-radius: var(--radius);
  padding: 24px;
  text-align: center;
  margin: 16px 0;
}
.score-num { font-size: 2.5rem; font-weight: 700; color: #a855f7; }
.score-label { font-size: 0.85rem; color: var(--muted); }

/* ── PODCAST LINE ── */
.pod-alex { background: #7c3aed15; border-left: 3px solid var(--accent); border-radius: 0 8px 8px 0; padding: 10px 14px; margin: 4px 0; font-size: 0.85rem; }
.pod-sam  { background: var(--card); border-left: 3px solid var(--green); border-radius: 0 8px 8px 0; padding: 10px 14px; margin: 4px 0; font-size: 0.85rem; }
.pod-speaker { font-size: 0.68rem; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; margin-bottom: 3px; }
.pod-alex .pod-speaker { color: var(--accent2); }
.pod-sam  .pod-speaker { color: var(--green); }
</style>
""", unsafe_allow_html=True)

# ─── SESSION STATE ─────────────────────────────────────────────────────────────
for key, default in {
    "chat_history": [], "flashcards": [], "fc_index": 0,
    "fc_show_answer": False, "quiz_questions": [], "quiz_index": 0,
    "quiz_score": 0, "quiz_answered": False, "podcast_script": [],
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

    st.markdown('<p class="section-label">➕ Add Source</p>', unsafe_allow_html=True)
    source_type = st.selectbox("", ["🎬 YouTube URL", "🌐 Website URL", "📄 Upload File"], label_visibility="collapsed")

    if source_type == "🎬 YouTube URL":
        yt_url = st.text_input("", placeholder="https://youtube.com/watch?v=...", label_visibility="collapsed")
        if st.button("Add YouTube →", use_container_width=True):
            with st.spinner("Fetching transcript..."):
                doc = load_youtube(yt_url)
            if doc.get("error"):
                st.error(f"Error: {doc['error']}")
            elif doc.get("content"):
                n = add_source(doc)
                st.success(f"✅ Added! ({n} chunks)")

    elif source_type == "🌐 Website URL":
        web_url = st.text_input("", placeholder="https://example.com/article", label_visibility="collapsed")
        if st.button("Add Website →", use_container_width=True):
            with st.spinner("Scraping..."):
                doc = load_website(web_url)
            if doc.get("error"):
                st.error(f"Error: {doc['error']}")
            elif doc.get("content"):
                n = add_source(doc)
                st.success(f"✅ Added! ({n} chunks)")

    elif source_type == "📄 Upload File":
        uploaded = st.file_uploader("", type=["pdf", "docx", "txt"], label_visibility="collapsed")
        if uploaded and st.button("Add File →", use_container_width=True):
            with st.spinner("Processing..."):
                tmp = f"/tmp/{uploaded.name}"
                with open(tmp, "wb") as f:
                    f.write(uploaded.getbuffer())
                doc = load_document(tmp)
                n = add_source(doc)
            st.success(f"✅ Added! ({n} chunks)")

    st.markdown('<p class="section-label">📚 Sources</p>', unsafe_allow_html=True)
    sources = get_all_sources()
    if sources:
        for s in sources:
            icon = {"youtube":"🎬","website":"🌐","pdf":"📄","docx":"📝","txt":"📃"}.get(s.get("source_type",""),"📌")
            col1, col2 = st.columns([5, 1])
            with col1:
                st.markdown(f'<div class="src-card">{icon} {s["title"][:38]}</div>', unsafe_allow_html=True)
            with col2:
                st.markdown("<div style='margin-top:4px'>", unsafe_allow_html=True)
                if st.button("✕", key=f"del_{s['source'][:20]}"):
                    delete_source(s["source"])
                    st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)
    else:
        st.markdown('<p style="color:#8b949e;font-size:0.8rem;padding:8px 0">No sources yet. Add one above!</p>', unsafe_allow_html=True)

    st.markdown('<p class="section-label">⚙️ Settings</p>', unsafe_allow_html=True)
    st.markdown('<p style="color:#8b949e;font-size:0.75rem">Edit <code>config.py</code> for API keys</p>', unsafe_allow_html=True)

# ─── MAIN ─────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="page-header">
  <h1>🧠 NeuraNote</h1>
  <p>Add YouTube videos, websites or documents — then chat, quiz, flashcard & podcast your way to mastery.</p>
</div>
""", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "💬  Chat", "🃏  Flashcards", "❓  Quiz", "🗺️  Mind Map", "🎙️  Podcast", "📝  Summary"
])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — CHAT
# ══════════════════════════════════════════════════════════════════════════════
with tab1:
    st.markdown('<p style="color:#8b949e;font-size:0.82rem;margin-bottom:12px">Ask anything — answers come from YOUR sources with citations 📎</p>', unsafe_allow_html=True)

    # history
    if st.session_state.chat_history:
        st.markdown('<div class="chat-wrap">', unsafe_allow_html=True)
        for msg in st.session_state.chat_history:
            st.markdown(f'''
            <div class="chat-user">
              <div class="chat-label">🧑 You</div>
              {msg["user"]}
            </div>
            <div class="chat-bot">
              <div class="chat-label">🤖 NeuraNote</div>
              {msg["assistant"]}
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
          <div style="font-size:0.9rem">Add a source from the sidebar, then ask anything!</div>
        </div>
        ''', unsafe_allow_html=True)

    user_q = st.chat_input("Ask a question about your sources...")
    if user_q:
        with st.spinner("Thinking..."):
            result = ask(user_q, st.session_state.chat_history)
        st.session_state.chat_history.append({
            "user": user_q,
            "assistant": result["answer"],
            "sources": result["sources"],
        })
        st.rerun()

    if st.session_state.chat_history:
        if st.button("🗑️ Clear Chat"):
            st.session_state.chat_history = []
            st.rerun()

# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — FLASHCARDS
# ══════════════════════════════════════════════════════════════════════════════
with tab2:
    col1, col2, col3 = st.columns([3, 1, 1])
    with col1:
        fc_topic = st.text_input("Topic (optional)", placeholder="e.g. Machine Learning basics", key="fc_topic")
    with col2:
        fc_n = st.number_input("Cards", min_value=5, max_value=30, value=10, key="fc_n")
    with col3:
        st.markdown("<div style='margin-top:28px'>", unsafe_allow_html=True)
        if st.button("Generate 🎴", use_container_width=True):
            with st.spinner("Generating flashcards..."):
                cards = generate_flashcards(fc_topic, fc_n)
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
        idx = st.session_state.fc_index
        card = cards[idx]
        diff = card.get("difficulty", "medium")

        st.progress((idx + 1) / len(cards))
        st.markdown(f'<p style="color:#8b949e;font-size:0.78rem;margin:4px 0 12px">Card {idx+1} of {len(cards)} &nbsp;·&nbsp; {card.get("topic","General")}</p>', unsafe_allow_html=True)

        # Question card
        st.markdown(f'''
        <div class="fc-card">
          <div style="font-size:1.8rem">❓</div>
          <div class="fc-question">{card["question"]}</div>
          <span class="badge badge-{diff}">{diff}</span>
        </div>
        ''', unsafe_allow_html=True)

        # Answer
        if st.session_state.fc_show_answer:
            st.markdown(f'''
            <div class="fc-card" style="border-color:#10b98133;">
              <div style="font-size:1.5rem">✅</div>
              <div class="fc-answer-box">
                <div class="fc-answer">{card["answer"]}</div>
              </div>
            </div>
            ''', unsafe_allow_html=True)
            st.markdown("**How well did you know this?**")
            c1, c2, c3, c4 = st.columns(4)
            for col, (label, q) in zip([c1,c2,c3,c4], [("😞 Again",1),("😐 Hard",2),("🙂 Good",4),("😄 Easy",5)]):
                with col:
                    if st.button(label, key=f"r_{q}", use_container_width=True):
                        st.session_state.flashcards[idx] = sm2_update(card, q)
                        st.session_state.fc_index = (idx + 1) % len(cards)
                        st.session_state.fc_show_answer = False
                        st.rerun()
        else:
            if st.button("👁️ Reveal Answer", use_container_width=True):
                st.session_state.fc_show_answer = True
                st.rerun()

        c1, c2, c3 = st.columns([1,2,1])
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
        if st.button("📥 Export to Anki (.apkg)", use_container_width=True):
            with st.spinner("Exporting..."):
                path = export_anki(cards)
            if not path.startswith("Error"):
                with open(path, "rb") as f:
                    st.download_button("⬇️ Download Anki Deck", f, file_name="neuranote.apkg")
            else:
                st.error(path)

# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 — QUIZ
# ══════════════════════════════════════════════════════════════════════════════
with tab3:
    col1, col2, col3, col4 = st.columns([3,1,1,1])
    with col1:
        q_topic = st.text_input("Topic", placeholder="e.g. Neural Networks", key="q_topic")
    with col2:
        q_n = st.number_input("Questions", min_value=3, max_value=15, value=5, key="q_n")
    with col3:
        q_diff = st.selectbox("Difficulty", ["easy","medium","hard"], index=1, key="q_diff")
    with col4:
        st.markdown("<div style='margin-top:28px'>", unsafe_allow_html=True)
        if st.button("Start 🚀", use_container_width=True):
            with st.spinner("Generating quiz..."):
                qs = generate_quiz(q_topic, q_n, q_diff)
            if qs:
                st.session_state.quiz_questions = qs
                st.session_state.quiz_index = 0
                st.session_state.quiz_score = 0
                st.session_state.quiz_answered = False
                st.rerun()
            else:
                st.error("Add sources first!")
        st.markdown("</div>", unsafe_allow_html=True)

    if st.session_state.quiz_questions:
        qs = st.session_state.quiz_questions
        qi = st.session_state.quiz_index

        if qi >= len(qs):
            score = st.session_state.quiz_score
            total = len(qs)
            pct = int(score/total*100)
            emoji = "🏆" if pct >= 80 else "👍" if pct >= 60 else "📚"
            st.markdown(f'''
            <div class="score-box">
              <div style="font-size:2.5rem">{emoji}</div>
              <div class="score-num">{score}/{total}</div>
              <div class="score-label">{pct}% — {"Excellent!" if pct>=80 else "Good job!" if pct>=60 else "Keep studying!"}</div>
            </div>
            ''', unsafe_allow_html=True)
            if st.button("🔄 Try Again"):
                st.session_state.quiz_index = 0
                st.session_state.quiz_score = 0
                st.session_state.quiz_answered = False
                st.rerun()
        else:
            q = qs[qi]
            st.progress((qi+1)/len(qs))
            st.markdown(f'<p style="color:#8b949e;font-size:0.78rem;margin:4px 0 12px">Question {qi+1} of {len(qs)} &nbsp;·&nbsp; Score: {st.session_state.quiz_score}</p>', unsafe_allow_html=True)
            st.markdown(f'<div class="quiz-q">{q["question"]}</div>', unsafe_allow_html=True)

            if not st.session_state.quiz_answered:
                for opt in q["options"]:
                    if st.button(opt, key=f"opt_{qi}_{opt[0]}", use_container_width=True):
                        st.session_state.quiz_answered = True
                        if opt[0] == q["correct"]:
                            st.session_state.quiz_score += 1
                        st.session_state[f"last_{qi}"] = opt[0]
                        st.rerun()
            else:
                last = st.session_state.get(f"last_{qi}", "")
                for opt in q["options"]:
                    if opt[0] == q["correct"]:
                        st.success(f"✅ {opt}")
                    elif opt[0] == last:
                        st.error(f"❌ {opt}")
                    else:
                        st.markdown(f'<div style="padding:8px 12px;color:#8b949e;font-size:0.875rem">○ {opt}</div>', unsafe_allow_html=True)
                st.info(f"💡 {q.get('explanation','')}")
                if st.button("Next Question ➡"):
                    st.session_state.quiz_index += 1
                    st.session_state.quiz_answered = False
                    st.rerun()

# ══════════════════════════════════════════════════════════════════════════════
# TAB 4 — MIND MAP
# ══════════════════════════════════════════════════════════════════════════════
with tab4:
    col1, col2 = st.columns([4,1])
    with col1:
        mm_topic = st.text_input("Topic", placeholder="e.g. Deep Learning", key="mm_topic")
    with col2:
        st.markdown("<div style='margin-top:28px'>", unsafe_allow_html=True)
        gen_mm = st.button("Generate 🗺️", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    if gen_mm:
        with st.spinner("Building mind map..."):
            html_content = generate_mindmap_html(mm_topic)
        mm_path = "/tmp/neuranote_mindmap.html"
        with open(mm_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        st.success("Mind map generated!")
        st.components.v1.html(html_content, height=600, scrolling=False)
        with open(mm_path) as f:
            st.download_button("⬇️ Download HTML", f, file_name="mindmap.html", mime="text/html")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 5 — PODCAST
# ══════════════════════════════════════════════════════════════════════════════
with tab5:
    st.markdown('<p style="color:#8b949e;font-size:0.82rem;margin-bottom:12px">Generate a 2-host AI podcast from your sources 🎙️</p>', unsafe_allow_html=True)
    col1, col2 = st.columns([4,1])
    with col1:
        pod_topic = st.text_input("Topic (optional)", placeholder="e.g. Introduction to AI", key="pod_topic")
    with col2:
        st.markdown("<div style='margin-top:28px'>", unsafe_allow_html=True)
        gen_pod = st.button("Generate 🎙️", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    if gen_pod:
        with st.spinner("Writing podcast script..."):
            script = generate_podcast_script(pod_topic)
        if script:
            st.session_state.podcast_script = script
            st.success(f"✅ Script ready! ({len(script)} lines)")
        else:
            st.error("Add sources first!")

    if st.session_state.podcast_script:
        script = st.session_state.podcast_script
        st.markdown("#### 📜 Script")
        for line in script:
            speaker = line.get("speaker","Alex")
            text = line.get("text","")
            css = "pod-alex" if speaker == "Alex" else "pod-sam"
            icon = "🎤" if speaker == "Alex" else "🎓"
            st.markdown(f'''
            <div class="{css}">
              <div class="pod-speaker">{icon} {speaker}</div>
              {text}
            </div>
            ''', unsafe_allow_html=True)

        st.divider()
        if st.button("🔊 Generate Audio", use_container_width=True):
            with st.spinner("Generating audio..."):
                audio_path = generate_podcast_audio(script)
            if audio_path and not audio_path.startswith("Error") and os.path.exists(audio_path):
                st.success("✅ Audio ready!")
                with open(audio_path, "rb") as f:
                    audio_bytes = f.read()
                st.audio(audio_bytes, format="audio/mp3")
                st.download_button("⬇️ Download MP3", audio_bytes, file_name="neuranote_podcast.mp3", mime="audio/mpeg")
            else:
                st.error(f"Audio failed: {audio_path}")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 6 — SUMMARY
# ══════════════════════════════════════════════════════════════════════════════
with tab6:
    col1, col2, col3 = st.columns([3,1,1])
    with col1:
        sum_topic = st.text_input("Topic (optional)", placeholder="e.g. Neural Networks", key="sum_topic")
    with col2:
        sum_style = st.selectbox("Style", ["detailed","brief","bullet","eli5"], key="sum_style")
    with col3:
        st.markdown("<div style='margin-top:28px'>", unsafe_allow_html=True)
        gen_sum = st.button("Summarize 📝", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    if gen_sum:
        with st.spinner("Generating summary..."):
            summary = generate_summary(sum_topic, sum_style)
        st.markdown(f'''
        <div style="background:var(--card,#1c2128);border:1px solid #30363d;border-radius:12px;padding:20px 24px;margin-top:12px;line-height:1.7;font-size:0.9rem;color:#e6edf3">
        {summary.replace(chr(10), "<br>")}
        </div>
        ''', unsafe_allow_html=True)
        st.download_button("⬇️ Download", summary, file_name="summary.txt", mime="text/plain")
