import os

# Load .env file if it exists (python-dotenv)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# === API KEYS ===
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GROQ_API_KEY   = os.getenv("GROQ_API_KEY", "")

# === LLM CONFIG ===
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq")   # "groq" or "openai"
GROQ_MODEL   = "llama-3.3-70b-versatile"            # free + fast
OPENAI_MODEL = "gpt-4o-mini"

# === EMBEDDING ===
EMBED_MODEL = "all-MiniLM-L6-v2"   # local, no cost

# === VECTOR DB ===
CHROMA_PATH = "./neuranote_db"

# === SQLITE (chat history, quiz stats) ===
DB_PATH = "./neuranote_history.db"

# === CHUNKING ===
CHUNK_SIZE    = 1000
CHUNK_OVERLAP = 200

# === APP ===
APP_TITLE    = "🧠 NeuraNote"
APP_SUBTITLE = "Your AI-Powered Learning Companion"
