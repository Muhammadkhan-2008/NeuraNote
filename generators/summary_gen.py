import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from rag.vectorstore import query
from rag.llm import get_llm_response

LANG_NAMES = {
    "en": "English", "ur": "Urdu", "hi": "Hindi",
    "ar": "Arabic",  "fr": "French", "de": "German",
    "es": "Spanish", "zh": "Chinese",
}


def generate_summary(topic: str = "", style: str = "detailed", lang: str = "en") -> str:
    """Generate summary from sources in the chosen language."""
    search_q  = topic if topic else "overview main points key concepts"
    chunks    = query(search_q, n_results=10)
    if not chunks:
        return "No sources added yet."

    context   = "\n\n".join(c["text"] for c in chunks[:8])
    title     = topic if topic else "All Sources"
    lang_name = LANG_NAMES.get(lang, "English")

    styles = {
        "brief":    "Write a brief 3-4 sentence summary.",
        "detailed": "Write a detailed summary with key points, organized in sections.",
        "bullet":   "Write a bullet-point summary with main takeaways (use • for bullets).",
        "eli5":     "Explain this in simple terms that a 12-year-old could understand.",
    }
    instruction = styles.get(style, styles["detailed"])

    prompt = f"""{instruction}
IMPORTANT: Write the entire summary in {lang_name}.
Topic: {title}

CONTENT:
{context}

SUMMARY:"""

    return get_llm_response(prompt)
