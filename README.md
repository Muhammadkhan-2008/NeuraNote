# 🧠 NeuraNote — AI-Powered Learning Companion

> Full-stack Django web app — NotebookLM alternative with auth, 3-panel UI, AI-generated mind maps, flashcards, quizzes, podcasts, reports and more.

## 🚀 Quick Start

```bash
git clone https://github.com/Muhammadkhan-2008/NeuraNote.git
cd NeuraNote
pip install -r requirements.txt
cp .env.example .env         # add your GROQ_API_KEY
python manage.py migrate
python manage.py runserver
```

Open **http://127.0.0.1:8000** → Register → Create a Notebook → Start learning!

---

## ✨ Features

### App
- 🔒 **Auth** — Register / Login / Logout (Django built-in)
- 📓 **Notebooks** — Each notebook is a separate learning space (isolated sources, chat, outputs)
- 🎛️ **3-Panel Layout** — Sources | Chat | Studio (side by side)
- 🌍 **8 Languages** — EN, UR, HI, AR, FR, DE, ES, ZH

### Sources (8 types)
| Source | Details |
|--------|---------|
| 🎬 YouTube | Auto-fetch video transcripts |
| 🌐 Website | Scrape any webpage |
| 📄 PDF/DOCX/TXT | Upload documents |
| 🎧 Audio | MP3/WAV → Groq Whisper (free) |
| 🖼️ Image | OCR via pytesseract |
| 📖 Wikipedia | Instant article import |
| 📚 arXiv | Research papers by ID or search |
| 📡 RSS | Latest articles from any feed |

### Studio (6 generators)
| Tool | Output |
|------|--------|
| 🃏 Flashcards | SM-2 spaced repetition + **AI-designed HTML viewer** + CSV/Anki |
| ❓ Quiz | MCQ + scoring + **AI-designed HTML app** + CSV/PDF |
| 🗺️ Mind Map | **AI D3.js custom mind map** + markmap quick view |
| 🎙️ Podcast | 2-host AI podcast script |
| 📝 Summary | Detailed/Brief/Bullets/ELI5 + PDF/TXT export |
| 📊 Report | Structured report (Executive Summary, Findings, Analysis) + PDF |

### Chat
- RAG-based Q&A with source citations
- Persistent per-notebook chat history
- Auto-rename notebook from first message
- Markdown rendering

---

## 🗂️ Project Structure

```
NeuraNote/
├── manage.py
├── neuranote_project/        # Django settings, urls
│   ├── settings.py
│   └── urls.py
├── core/                     # Main Django app
│   ├── models.py             # Notebook, Source, Chat, Quiz, Output
│   ├── views.py              # Page views + auth
│   ├── api_views.py          # All AJAX/JSON endpoints
│   └── urls.py               # URL routing
├── templates/
│   ├── landing.html          # Homepage
│   ├── dashboard.html        # Notebook grid
│   ├── notebook.html         # 3-panel main app
│   └── auth/                 # Login, Register
├── static/
│   ├── css/main.css          # Full design system
│   └── js/notebook.js        # All frontend logic
├── ingestion/                # Source loaders
├── rag/                      # Vector DB + LLM
├── generators/               # Flashcard, Quiz, MindMap, Podcast, Summary
├── db/                       # Legacy SQLite history
└── .env.example
```

---

## 🛠️ Tech Stack

| Component | Tool | Cost |
|-----------|------|------|
| Backend | Django 5 | Free |
| LLM | Groq (llama-3.3-70b) | **Free** |
| Audio Transcription | Groq Whisper | **Free** |
| Embeddings | sentence-transformers | **Free (local)** |
| Vector DB | ChromaDB (local) | **Free** |
| App DB | SQLite (built-in) | **Free** |
| TTS | gTTS | **Free** |
| OCR | pytesseract | **Free (local)** |
| UI | Vanilla HTML/CSS/JS | Free |

---

## 🔧 Optional Setup

### OCR (Image sources)
```bash
pip install pytesseract Pillow
# Windows: https://github.com/UB-Mannheim/tesseract/wiki
# Ubuntu:  sudo apt install tesseract-ocr
# Mac:     brew install tesseract
```

### PDF Export
```bash
pip install fpdf2
```

---

## 🖥️ Auto-Pull (Windows)

`auto_pull.bat` auto-pulls latest changes. Run it or add to Task Scheduler.

---

## 📄 License

MIT — free to use, modify, and distribute.
