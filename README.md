# 🧠 NeuraNote — Your AI-Powered Learning Companion

> Open-source NotebookLM alternative with flashcards, mind maps, quiz, podcast generation, persistent chat history, multi-language support, and much more!

## 🚀 Quick Start

### 1. Clone the repo
```bash
git clone https://github.com/Muhammadkhan-2008/NeuraNote.git
cd NeuraNote
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Set your API key
```bash
cp .env.example .env
# Open .env and paste your Groq API key
# Get FREE key from: https://console.groq.com
```

### 4. Run
```bash
streamlit run app.py
```

---

## ✨ Features

| Feature | Description |
|---|---|
| 🎬 YouTube | Auto-fetch video transcripts |
| 🌐 Website | Scrape any webpage cleanly |
| 📄 PDF/DOCX/TXT | Upload documents |
| 🎧 Audio File | mp3/wav — transcribed via Groq Whisper (free) |
| 🖼️ Image/Screenshot | OCR via pytesseract |
| 📖 Wikipedia | Instant article import |
| 📚 arXiv | Import research papers by ID or search |
| 📡 RSS Feed | Import latest articles from any feed |
| 💬 Chat (Persistent) | Q&A with citations, saved chat sessions |
| 🃏 Flashcards | Auto-generate + SM-2 spaced repetition + Anki + CSV export |
| ❓ Quiz | MCQ with explanations + scoring + PDF/CSV export |
| 🗺️ Mind Map | Interactive visual knowledge map |
| 🎙️ Podcast | 2-host AI podcast from your sources |
| 📝 Summary | Multiple styles (detailed, brief, bullet, ELI5) + PDF export |
| 📊 Stats | Quiz history & learning progress dashboard |
| 🌍 Multi-Language | Generate content in 8 languages (English, Urdu, Hindi, Arabic, French, German, Spanish, Chinese) |

---

## 🛠️ Tech Stack

| Component | Tool | Cost |
|---|---|---|
| LLM | Groq (llama-3.3-70b) | **Free** |
| Audio Transcription | Groq Whisper | **Free** |
| Embeddings | sentence-transformers | **Free (local)** |
| Vector DB | ChromaDB | **Free (local)** |
| History DB | SQLite (stdlib) | **Free** |
| TTS | gTTS | **Free** |
| OCR | pytesseract | **Free (local)** |
| UI | Streamlit | **Free** |

---

## 📁 Project Structure

```
NeuraNote/
├── app.py                        # Main UI (Streamlit)
├── config.py                     # Settings — reads from .env
├── .env.example                  # Copy to .env, add API key
├── requirements.txt
│
├── ingestion/                    # Source loaders
│   ├── youtube_loader.py
│   ├── web_scraper.py
│   ├── document_loader.py
│   ├── audio_loader.py           # NEW: mp3/wav → Groq Whisper
│   ├── image_loader.py           # NEW: image → OCR
│   ├── wikipedia_loader.py       # NEW: Wikipedia
│   ├── arxiv_loader.py           # NEW: arXiv papers
│   └── rss_loader.py             # NEW: RSS feeds
│
├── rag/                          # Vector DB + LLM
│   ├── vectorstore.py
│   ├── chat.py
│   └── llm.py
│
├── generators/                   # Content generators
│   ├── flashcard_gen.py          # + multi-language
│   ├── quiz_gen.py               # + multi-language
│   ├── summary_gen.py            # + multi-language
│   ├── mindmap_gen.py
│   ├── podcast_gen.py
│   └── export_utils.py           # NEW: PDF + CSV exports
│
├── db/                           # NEW: Persistence
│   └── history.py                # SQLite chat + quiz stats
│
└── tests/                        # NEW: Tests
    └── test_ingestion.py
```

---

## 🔧 Optional Setup

### OCR (Image support)
```bash
pip install pytesseract Pillow
# Windows: download Tesseract from https://github.com/UB-Mannheim/tesseract/wiki
# Ubuntu:  sudo apt install tesseract-ocr
# Mac:     brew install tesseract
```

### PDF Export
```bash
pip install fpdf2
```

### Wikipedia / arXiv / RSS
```bash
pip install wikipedia-api arxiv feedparser
```

---

## 🖥️ Auto-Pull Bot (Windows)

The `auto_pull.bat` script automatically pulls latest changes. 
Double-click it or add it to Windows Task Scheduler to keep your local copy updated.

---

## 📄 License

MIT — free to use, modify, and distribute.
