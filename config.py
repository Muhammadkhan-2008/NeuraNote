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
GROQ_MODEL   = "llama-3.1-8b-instant"            # free + fast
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

# === CUSTOMIZATIONS ===
THEME_COLOR = "Purple"
RAG_RESULTS = 5
LIGHT_DARK_MODE = "Dark"
LANGUAGE = "English"

def update_config(updates: dict):
    """Dynamically update config.py variables from the app."""
    config_path = __file__
    with open(config_path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    
    new_lines = []
    for line in lines:
        stripped = line.strip()
        updated = False
        for key, val in updates.items():
            if stripped.startswith(f"{key} =") or stripped.startswith(f"{key}="):
                if key in ("GROQ_API_KEY", "OPENAI_API_KEY"):
                    new_lines.append(f'{key} = os.getenv("{key}", "{val}")\n')
                elif isinstance(val, str):
                    new_lines.append(f'{key} = "{val}"\n')
                else:
                    new_lines.append(f'{key} = {val}\n')
                updated = True
                break
        if not updated:
            new_lines.append(line)
            
    with open(config_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

