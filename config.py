import os

# === API KEYS ===
# Set these as environment variables or fill here directly
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "YOUR_GROQ_API_KEY_HERE")  # Free + Fast!

# === LLM CONFIG ===
# Use "groq" for free/fast, "openai" for best quality
LLM_PROVIDER = "groq"  # "groq" or "openai"
GROQ_MODEL = "llama-3.3-70b-versatile"
OPENAI_MODEL = "gpt-4o-mini"

# === EMBEDDING ===
EMBED_MODEL = "all-MiniLM-L6-v2"  # Free, local

# === VECTOR DB ===
CHROMA_PATH = "./neuranote_db"

# === CHUNKING ===
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

# === APP ===
APP_TITLE = "🧠 NeuraNote"
APP_SUBTITLE = "Your AI-Powered Learning Companion"
