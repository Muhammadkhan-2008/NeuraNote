import json, sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from rag.vectorstore import query
from rag.llm import get_llm_response

LANG_NAMES = {
    "en": "English", "ur": "Urdu", "hi": "Hindi",
    "ar": "Arabic",  "fr": "French", "de": "German",
    "es": "Spanish", "zh": "Chinese",
}


def generate_flashcards(topic: str = "", n: int = 10, lang: str = "en") -> list:
    """Generate flashcards from stored sources in the chosen language."""
    search_q = topic if topic else "key concepts definitions important facts"
    chunks = query(search_q, n_results=8)
    if not chunks:
        return []

    context   = "\n\n".join(c["text"] for c in chunks[:6])
    lang_name = LANG_NAMES.get(lang, "English")

    prompt = f"""Generate {n} high-quality flashcards from this content.
IMPORTANT: Write ALL questions and answers in {lang_name}.
Each flashcard should test an important concept, definition, or fact.
Make questions clear and specific. Answers should be concise but complete.

CONTENT:
{context}

Return ONLY valid JSON in this exact format:
{{
  "flashcards": [
    {{
      "question": "What is ...?",
      "answer": "...",
      "difficulty": "easy|medium|hard",
      "topic": "subtopic name"
    }}
  ]
}}"""

    raw = get_llm_response(prompt, json_mode=True)
    try:
        data  = json.loads(raw)
        cards = data.get("flashcards", [])
        for c in cards:
            c["interval"]    = 1
            c["ease"]        = 2.5
            c["next_review"] = time.time()
            c["reviews"]     = 0
        return cards
    except Exception:
        return []


def export_anki(flashcards: list, deck_name: str = "NeuraNote Deck") -> str:
    """Export flashcards to Anki .apkg file."""
    try:
        import genanki, random
        model = genanki.Model(
            random.randrange(1 << 30, 1 << 31),
            "NeuraNote Model",
            fields=[{"name": "Question"}, {"name": "Answer"}, {"name": "Difficulty"}],
            templates=[{
                "name": "Card 1",
                "qfmt": "<b>{{Question}}</b><br><small>Difficulty: {{Difficulty}}</small>",
                "afmt": "{{FrontSide}}<hr id='answer'>{{Answer}}",
            }],
        )
        deck = genanki.Deck(random.randrange(1 << 30, 1 << 31), deck_name)
        for fc in flashcards:
            note = genanki.Note(
                model=model,
                fields=[fc["question"], fc["answer"], fc.get("difficulty", "medium")]
            )
            deck.add_note(note)
        import tempfile
        out_path = os.path.join(tempfile.gettempdir(), "neuranote_anki.apkg")
        genanki.Package(deck).write_to_file(out_path)
        return out_path
    except Exception as e:
        return f"Error: {e}"


def sm2_update(card: dict, quality: int) -> dict:
    """Update card using SM-2 spaced repetition algorithm. quality: 0-5"""
    if quality >= 3:
        if card["reviews"] == 0:
            card["interval"] = 1
        elif card["reviews"] == 1:
            card["interval"] = 6
        else:
            card["interval"] = round(card["interval"] * card["ease"])
        card["ease"] = max(1.3, card["ease"] + 0.1 - (5 - quality) * 0.08)
    else:
        card["interval"] = 1
    card["reviews"]     += 1
    card["next_review"]  = time.time() + card["interval"] * 86400
    return card
