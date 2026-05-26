"""
Audio file ingestion (.mp3 / .wav / .ogg / .m4a)
Uses OpenAI-Whisper API via Groq (free tier) for transcription.
Falls back to a simple error if API key is missing.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import GROQ_API_KEY


def load_audio(file_path: str) -> dict:
    """Transcribe a local audio file and return a source doc."""
    if not os.path.isfile(file_path):
        return {"error": "File not found", "content": None}

    if not GROQ_API_KEY:
        return {"error": "GROQ_API_KEY not set. Add it to your .env file.", "content": None}

    try:
        from groq import Groq
        client = Groq(api_key=GROQ_API_KEY)

        with open(file_path, "rb") as f:
            transcription = client.audio.transcriptions.create(
                file=(os.path.basename(file_path), f),
                model="whisper-large-v3-turbo",   # free on Groq
                response_format="text",
            )

        text = transcription if isinstance(transcription, str) else transcription.text
        filename = os.path.basename(file_path)

        return {
            "source":      file_path,
            "source_type": "audio",
            "title":       filename,
            "content":     text,
        }

    except Exception as e:
        return {"error": str(e), "content": None}
