import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from rag.vectorstore import query
from rag.llm import get_llm_response

def generate_quiz(topic: str = "", n: int = 5, difficulty: str = "medium") -> list:
    """Generate MCQ quiz from stored sources."""
    search_q = topic if topic else "main concepts key points"
    chunks = query(search_q, n_results=8)
    if not chunks:
        return []
    
    context = "\n\n".join(c["text"] for c in chunks[:6])
    
    prompt = f"""Generate {n} multiple choice questions ({difficulty} difficulty) from this content.
Each question must have exactly 4 options with only one correct answer.
Include a brief explanation for the correct answer.

CONTENT:
{context}

Return ONLY valid JSON:
{{
  "questions": [
    {{
      "question": "...",
      "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
      "correct": "A",
      "explanation": "...",
      "difficulty": "{difficulty}"
    }}
  ]
}}"""
    
    raw = get_llm_response(prompt, json_mode=True)
    try:
        data = json.loads(raw)
        return data.get("questions", [])
    except Exception:
        return []
