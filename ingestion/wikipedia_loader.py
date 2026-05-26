"""
Wikipedia article ingestion — completely free, no API key needed.
Uses the `wikipedia-api` library (pip install wikipedia-api).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def load_wikipedia(query: str, lang: str = "en") -> dict:
    """Fetch a Wikipedia article by title/search query."""
    if not query.strip():
        return {"error": "Please enter a topic", "content": None}

    try:
        import wikipediaapi
        wiki = wikipediaapi.Wikipedia(
            user_agent="NeuraNote/1.0 (github.com/Muhammadkhan-2008/NeuraNote)",
            language=lang,
        )
        page = wiki.page(query)

        if not page.exists():
            return {"error": f"Wikipedia page not found for: '{query}'", "content": None}

        content = page.summary + "\n\n" + page.text
        return {
            "source":      page.fullurl,
            "source_type": "wikipedia",
            "title":       page.title,
            "content":     content[:50000],   # cap at 50k chars
        }

    except ImportError:
        return {"error": "Run: pip install wikipedia-api", "content": None}
    except Exception as e:
        return {"error": str(e), "content": None}
