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

# ─── CUSTOM CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
  .main { background-color: #0f172a; color: #e2e8f0; }
  .stButton>button { background: linear-gradient(135deg,#6366f1,#8b5cf6); color:white; border:none; border-radius:8px; padding:8px 20px; font-weight:600; }
  .stButton>button:hover { opacity:0.9; transform:translateY(-1px); }
  .source-card { background:#1e293b; border-radius:10px; padding:12px; margin:6px 0; border-left:3px solid #6366f1; }
  .chat-user { background:#1e3a5f; border-radius:10px; padding:12px; margin:6px 0; }
  .chat-bot { background:#1e293b; border-radius:10px; padding:12px; margin:6px 0; border-left:3px solid #6366f1; }
  .flashcard { background:#1e293b; border-radius:12px; padding:20px; text-align:center; min-height:150px; }
  .badge-easy { background:#059669; color:white; padding:2px 8px; border-radius:4px; font-size:0.7em; }
  .badge-medium { background:#d97706; color:white; padding:2px 8px; border-radius:4px; font-size:0.7em; }
  .badge-hard { background:#dc2626; color:white; padding:2px 8px; border-radius:4px; font-size:0.7em; }
  h1 { color: #6366f1 !important; }
  .stTabs [data-baseweb="tab"] { color: #94a3b8; }
  .stTabs [aria-selected="true"] { color: #6366f1 !important; border-bottom-color: #6366f1 !important; }
</style>
""", unsafe_allow_html=True)

# ─── SESSION STATE ─────────────────────────────────────────────────────────────
for key, default in {
    "chat_history": [],
    "flashcards": [],
    "fc_index": 0,
    "fc_show_answer": False,
    "quiz_questions": [],
    "quiz_index": 0,
    "quiz_score": 0,
    "quiz_answered": False,
    "podcast_script": [],
    "sources_loaded": [],
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

# ─── SIDEBAR: SOURCE MANAGEMENT ───────────────────────────────────────────────
with st.sidebar:
    st.markdown(f"# {APP_TITLE}")
    st.markdown(f"*{APP_SUBTITLE}*")
    st.divider()
    
    st.markdown("### ➕ Add Sources")
    
    source_type = st.selectbox("Source Type", ["🎬 YouTube URL", "🌐 Website URL", "📄 Upload File"])
    
    if source_type == "🎬 YouTube URL":
        yt_url = st.text_input("YouTube URL", placeholder="https://youtube.com/watch?v=...")
        if st.button("Add YouTube", use_container_width=True):
            with st.spinner("Fetching transcript..."):
                doc = load_youtube(yt_url)
                if doc.get("error"):
                    st.error(f"Error: {doc['error']}")
                elif doc.get("content"):
                    n = add_source(doc)
                    st.success(f"✅ Added! ({n} chunks)")
                    st.session_state.sources_loaded.append(doc["source"])
    
    elif source_type == "🌐 Website URL":
        web_url = st.text_input("Website URL", placeholder="https://example.com/article")
        if st.button("Add Website", use_container_width=True):
            with st.spinner("Scraping website..."):
                doc = load_website(web_url)
                if doc.get("error"):
                    st.error(f"Error: {doc['error']}")
                elif doc.get("content"):
                    n = add_source(doc)
                    st.success(f"✅ Added! ({n} chunks)")
                    st.session_state.sources_loaded.append(doc["source"])
    
    elif source_type == "📄 Upload File":
        uploaded = st.file_uploader("Upload PDF/DOCX/TXT", type=["pdf", "docx", "txt"])
        if uploaded and st.button("Add File", use_container_width=True):
            with st.spinner("Processing file..."):
                tmp_path = f"/tmp/{uploaded.name}"
                with open(tmp_path, "wb") as f:
                    f.write(uploaded.getbuffer())
                doc = load_document(tmp_path)
                n = add_source(doc)
                st.success(f"✅ Added! ({n} chunks)")
                st.session_state.sources_loaded.append(doc["source"])
    
    st.divider()
    st.markdown("### 📚 Your Sources")
    sources = get_all_sources()
    if sources:
        for s in sources:
            emoji = {"youtube": "🎬", "website": "🌐", "pdf": "📄", "docx": "📝", "txt": "📃"}.get(s.get("source_type",""), "📌")
            col1, col2 = st.columns([4,1])
            with col1:
                st.markdown(f'<div class="source-card">{emoji} <small>{s["title"][:40]}</small></div>', unsafe_allow_html=True)
            with col2:
                if st.button("🗑️", key=f"del_{s['source'][:20]}"):
                    delete_source(s["source"])
                    st.rerun()
    else:
        st.info("No sources yet. Add YouTube, websites, or files above!")
    
    st.divider()
    st.markdown("### ⚙️ Settings")
    st.caption("Edit config.py to set your API keys")

# ─── MAIN CONTENT ─────────────────────────────────────────────────────────────
st.markdown(f"# 🧠 NeuraNote")

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "💬 Chat", "🃏 Flashcards", "❓ Quiz", "🗺️ Mind Map", "🎙️ Podcast", "📝 Summary"
])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1: CHAT
# ══════════════════════════════════════════════════════════════════════════════
with tab1:
    st.markdown("### 💬 Chat with Your Sources")
    st.caption("Ask anything — answers come from YOUR sources with citations.")
    
    # Display history
    for msg in st.session_state.chat_history:
        st.markdown(f'<div class="chat-user">🧑 <b>You:</b> {msg["user"]}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="chat-bot">🤖 <b>NeuraNote:</b> {msg["assistant"]}</div>', unsafe_allow_html=True)
        if msg.get("sources"):
            with st.expander("📎 Sources used"):
                for s in msg["sources"]:
                    st.caption(f"• {s['title']}")
    
    # Input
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
    
    if st.button("🗑️ Clear Chat"):
        st.session_state.chat_history = []
        st.rerun()

# ══════════════════════════════════════════════════════════════════════════════
# TAB 2: FLASHCARDS
# ══════════════════════════════════════════════════════════════════════════════
with tab2:
    st.markdown("### 🃏 Flashcards")
    
    col1, col2, col3 = st.columns([3, 1, 1])
    with col1:
        fc_topic = st.text_input("Topic (optional)", placeholder="e.g. Machine Learning basics", key="fc_topic")
    with col2:
        fc_n = st.number_input("# Cards", min_value=5, max_value=30, value=10, key="fc_n")
    with col3:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Generate 🎴", use_container_width=True):
            with st.spinner("Generating flashcards..."):
                cards = generate_flashcards(fc_topic, fc_n)
            if cards:
                st.session_state.flashcards = cards
                st.session_state.fc_index = 0
                st.session_state.fc_show_answer = False
                st.success(f"✅ {len(cards)} flashcards generated!")
                st.rerun()
            else:
                st.error("No sources found. Add sources first!")
    
    if st.session_state.flashcards:
        cards = st.session_state.flashcards
        idx = st.session_state.fc_index
        card = cards[idx]
        
        diff = card.get("difficulty", "medium")
        badge = f'<span class="badge-{diff}">{diff.upper()}</span>'
        
        # Progress
        st.progress((idx + 1) / len(cards))
        st.caption(f"Card {idx + 1} of {len(cards)} | Topic: {card.get('topic', 'General')}")
        
        # Card display
        st.markdown(f"""
        <div class="flashcard">
            <h3>❓ {card['question']}</h3>
            {badge}
        </div>
        """, unsafe_allow_html=True)
        
        if st.session_state.fc_show_answer:
            st.markdown(f"""
            <div class="flashcard" style="border-left:4px solid #059669;">
                <h4>✅ Answer:</h4>
                <p>{card['answer']}</p>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown("**How well did you know this?**")
            cols = st.columns(4)
            ratings = [("😞 Again", 1), ("😐 Hard", 2), ("🙂 Good", 4), ("😄 Easy", 5)]
            for col, (label, q) in zip(cols, ratings):
                with col:
                    if st.button(label, key=f"rate_{q}", use_container_width=True):
                        st.session_state.flashcards[idx] = sm2_update(card, q)
                        st.session_state.fc_index = (idx + 1) % len(cards)
                        st.session_state.fc_show_answer = False
                        st.rerun()
        else:
            if st.button("👁️ Show Answer", use_container_width=True):
                st.session_state.fc_show_answer = True
                st.rerun()
        
        col1, col2, col3 = st.columns([1, 2, 1])
        with col1:
            if st.button("⬅️ Prev"):
                st.session_state.fc_index = max(0, idx - 1)
                st.session_state.fc_show_answer = False
                st.rerun()
        with col3:
            if st.button("Next ➡️"):
                st.session_state.fc_index = min(len(cards) - 1, idx + 1)
                st.session_state.fc_show_answer = False
                st.rerun()
        
        # Export
        st.divider()
        if st.button("📥 Export to Anki (.apkg)", use_container_width=True):
            with st.spinner("Exporting..."):
                path = export_anki(cards)
            if not path.startswith("Error"):
                with open(path, "rb") as f:
                    st.download_button("⬇️ Download Anki Deck", f, file_name="neuranote.apkg", mime="application/octet-stream")
            else:
                st.error(path)

# ══════════════════════════════════════════════════════════════════════════════
# TAB 3: QUIZ
# ══════════════════════════════════════════════════════════════════════════════
with tab3:
    st.markdown("### ❓ Quiz Time!")
    
    col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
    with col1:
        q_topic = st.text_input("Topic (optional)", placeholder="e.g. Neural Networks", key="q_topic")
    with col2:
        q_n = st.number_input("# Questions", min_value=3, max_value=15, value=5, key="q_n")
    with col3:
        q_diff = st.selectbox("Difficulty", ["easy", "medium", "hard"], index=1, key="q_diff")
    with col4:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Start Quiz! 🚀", use_container_width=True):
            with st.spinner("Generating quiz..."):
                qs = generate_quiz(q_topic, q_n, q_diff)
            if qs:
                st.session_state.quiz_questions = qs
                st.session_state.quiz_index = 0
                st.session_state.quiz_score = 0
                st.session_state.quiz_answered = False
                st.rerun()
            else:
                st.error("No sources found. Add sources first!")
    
    if st.session_state.quiz_questions:
        qs = st.session_state.quiz_questions
        qi = st.session_state.quiz_index
        
        if qi >= len(qs):
            # Quiz complete
            score = st.session_state.quiz_score
            total = len(qs)
            pct = int(score / total * 100)
            emoji = "🏆" if pct >= 80 else "👍" if pct >= 60 else "📚"
            st.markdown(f"## {emoji} Quiz Complete!")
            st.markdown(f"### Score: {score}/{total} ({pct}%)")
            if pct >= 80:
                st.success("Excellent! You really know this material!")
            elif pct >= 60:
                st.warning("Good job! Review the topics you missed.")
            else:
                st.error("Keep studying! You'll get it next time.")
            
            if st.button("🔄 Restart Quiz"):
                st.session_state.quiz_index = 0
                st.session_state.quiz_score = 0
                st.session_state.quiz_answered = False
                st.rerun()
        else:
            q = qs[qi]
            st.progress((qi + 1) / len(qs))
            st.caption(f"Question {qi + 1} of {len(qs)} | Score: {st.session_state.quiz_score}")
            
            st.markdown(f"### {q['question']}")
            
            if not st.session_state.quiz_answered:
                for opt in q["options"]:
                    letter = opt[0]
                    if st.button(opt, key=f"opt_{qi}_{letter}", use_container_width=True):
                        st.session_state.quiz_answered = True
                        if letter == q["correct"]:
                            st.session_state.quiz_score += 1
                            st.session_state[f"quiz_last_correct_{qi}"] = True
                        else:
                            st.session_state[f"quiz_last_correct_{qi}"] = False
                        st.session_state[f"quiz_last_answer_{qi}"] = letter
                        st.rerun()
            else:
                last_answer = st.session_state.get(f"quiz_last_answer_{qi}", "")
                was_correct = st.session_state.get(f"quiz_last_correct_{qi}", False)
                
                for opt in q["options"]:
                    letter = opt[0]
                    if letter == q["correct"]:
                        st.success(f"✅ {opt}")
                    elif letter == last_answer and not was_correct:
                        st.error(f"❌ {opt}")
                    else:
                        st.markdown(f"○ {opt}")
                
                if was_correct:
                    st.success("🎉 Correct!")
                else:
                    st.error(f"❌ Incorrect. Correct answer: {q['correct']}")
                
                st.info(f"💡 **Explanation:** {q.get('explanation', 'N/A')}")
                
                if st.button("Next Question ➡️"):
                    st.session_state.quiz_index += 1
                    st.session_state.quiz_answered = False
                    st.rerun()

# ══════════════════════════════════════════════════════════════════════════════
# TAB 4: MIND MAP
# ══════════════════════════════════════════════════════════════════════════════
with tab4:
    st.markdown("### 🗺️ Mind Map")
    
    col1, col2 = st.columns([4, 1])
    with col1:
        mm_topic = st.text_input("Topic", placeholder="e.g. Deep Learning", key="mm_topic")
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)
        gen_mm = st.button("Generate 🗺️", use_container_width=True)
    
    if gen_mm:
        with st.spinner("Building mind map..."):
            html_content = generate_mindmap_html(mm_topic)
        
        # Save to file
        mm_path = "/tmp/neuranote_mindmap.html"
        with open(mm_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        
        st.success("Mind map generated!")
        st.components.v1.html(html_content, height=600, scrolling=False)
        
        with open(mm_path, "r") as f:
            st.download_button("⬇️ Download Mind Map (HTML)", f, file_name="mindmap.html", mime="text/html")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 5: PODCAST
# ══════════════════════════════════════════════════════════════════════════════
with tab5:
    st.markdown("### 🎙️ AI Podcast Generator")
    st.caption("Generate a conversational podcast between two AI hosts about your sources.")
    
    col1, col2 = st.columns([4, 1])
    with col1:
        pod_topic = st.text_input("Topic (optional)", placeholder="e.g. Introduction to AI", key="pod_topic")
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)
        gen_pod = st.button("Generate 🎙️", use_container_width=True)
    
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
        
        st.markdown("#### 📜 Script Preview")
        for line in script:
            speaker = line.get("speaker", "Host")
            text = line.get("text", "")
            icon = "🎤" if speaker == "Alex" else "🎓"
            color = "#1e3a5f" if speaker == "Alex" else "#1e293b"
            st.markdown(f"""
            <div style="background:{color};border-radius:8px;padding:10px;margin:4px 0;">
                {icon} <b>{speaker}:</b> {text}
            </div>
            """, unsafe_allow_html=True)
        
        st.divider()
        if st.button("🔊 Generate Audio (MP3)", use_container_width=True):
            with st.spinner("Generating audio... (may take a minute)"):
                audio_path = generate_podcast_audio(script)
            if not audio_path.startswith("Error") and os.path.exists(audio_path):
                st.success("✅ Audio ready!")
                with open(audio_path, "rb") as f:
                    audio_bytes = f.read()
                st.audio(audio_bytes, format="audio/mp3")
                st.download_button("⬇️ Download Podcast", audio_bytes, file_name="neuranote_podcast.mp3", mime="audio/mpeg")
            else:
                st.error(f"Audio generation failed: {audio_path}")
                st.info("💡 Tip: Install pydub and ffmpeg for audio generation.")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 6: SUMMARY
# ══════════════════════════════════════════════════════════════════════════════
with tab6:
    st.markdown("### 📝 Smart Summary")
    
    col1, col2, col3 = st.columns([3, 1, 1])
    with col1:
        sum_topic = st.text_input("Topic (optional)", placeholder="e.g. Neural Networks", key="sum_topic")
    with col2:
        sum_style = st.selectbox("Style", ["detailed", "brief", "bullet", "eli5"], key="sum_style")
    with col3:
        st.markdown("<br>", unsafe_allow_html=True)
        gen_sum = st.button("Summarize 📝", use_container_width=True)
    
    if gen_sum:
        with st.spinner("Generating summary..."):
            summary = generate_summary(sum_topic, sum_style)
        st.markdown("---")
        st.markdown(summary)
        st.download_button("⬇️ Download Summary", summary, file_name="summary.txt", mime="text/plain")
