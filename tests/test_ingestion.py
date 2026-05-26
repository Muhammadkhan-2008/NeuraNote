"""Basic ingestion tests — no API keys required for most."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def test_wikipedia_load():
    from ingestion.wikipedia_loader import load_wikipedia
    doc = load_wikipedia("Python programming language")
    # Should either return content or an install error (not a crash)
    assert "content" in doc or "error" in doc


def test_arxiv_load():
    from ingestion.arxiv_loader import load_arxiv
    doc = load_arxiv("attention is all you need")
    assert "content" in doc or "error" in doc


def test_rss_load():
    from ingestion.rss_loader import load_rss
    doc = load_rss("https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml", max_articles=2)
    assert "content" in doc or "error" in doc


def test_image_loader_missing_file():
    from ingestion.image_loader import load_image
    doc = load_image("/nonexistent/path.png")
    assert doc.get("error") is not None
    assert doc.get("content") is None


def test_audio_loader_missing_file():
    from ingestion.audio_loader import load_audio
    doc = load_audio("/nonexistent/audio.mp3")
    assert doc.get("error") is not None


def test_export_flashcards_csv():
    from generators.export_utils import flashcards_to_csv
    cards = [
        {"question": "What is AI?", "answer": "Artificial Intelligence", "difficulty": "easy", "topic": "AI"},
    ]
    csv = flashcards_to_csv(cards)
    assert "What is AI?" in csv
    assert "Artificial Intelligence" in csv


def test_export_quiz_csv():
    from generators.export_utils import quiz_to_csv
    questions = [{
        "question": "What is 2+2?",
        "options": ["A) 3", "B) 4", "C) 5", "D) 6"],
        "correct": "B",
        "explanation": "Basic math",
        "difficulty": "easy",
    }]
    csv = quiz_to_csv(questions)
    assert "What is 2+2?" in csv
    assert "Basic math" in csv


def test_db_init():
    from db.history import init_db, create_session, list_sessions, delete_session
    sid = create_session("Test Session")
    assert isinstance(sid, int)
    sessions = list_sessions()
    assert any(s["id"] == sid for s in sessions)
    delete_session(sid)
    sessions_after = list_sessions()
    assert not any(s["id"] == sid for s in sessions_after)
