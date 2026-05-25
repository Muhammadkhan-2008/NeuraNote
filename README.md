# 🧠 NeuraNote — Your AI-Powered Learning Companion

> Open-source NotebookLM alternative with flashcards, mind maps, quiz, and podcast generation!

## 🚀 Quick Start

### 1. Set your API key (FREE option: Groq)
Get free API key from https://console.groq.com

```bash
export GROQ_API_KEY="your_key_here"
```
Or edit `config.py` directly.

### 2. Run
```bash
cd projects/neuranote
streamlit run app.py
```

## ✨ Features

| Feature | Description |
|---|---|
| 🎬 YouTube | Auto-fetch video transcripts |
| 🌐 Website | Scrape any webpage cleanly |
| 📄 PDF/DOCX | Upload documents |
| 💬 RAG Chat | Q&A with citations from YOUR sources |
| 🃏 Flashcards | Auto-generate + SM-2 spaced repetition + Anki export |
| ❓ Quiz | MCQ with explanations + scoring |
| 🗺️ Mind Map | Interactive visual knowledge map |
| 🎙️ Podcast | 2-host AI podcast from your sources |
| 📝 Summary | Multiple styles (detailed, bullet, ELI5) |

## 🛠️ Tech Stack
- **LLM:** Groq (free) or OpenAI
- **Embeddings:** sentence-transformers (local, free)
- **Vector DB:** ChromaDB (local)
- **TTS:** gTTS (free)
- **UI:** Streamlit

## 📁 Structure
```
neuranote/
├── app.py                  # Main UI
├── config.py               # Settings & API keys
├── ingestion/              # Source loaders
├── rag/                    # Vector DB + LLM
└── generators/             # Flashcard, Quiz, MindMap, Podcast
```
