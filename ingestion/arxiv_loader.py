"""
arXiv paper ingestion — free, no API key needed.
Uses the official `arxiv` Python library.
Accepts:  arxiv ID  (e.g. 2301.07041)
       or search query (e.g. "attention is all you need")
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def load_arxiv(query: str) -> dict:
    """Fetch an arXiv paper abstract + metadata."""
    if not query.strip():
        return {"error": "Please enter an arXiv ID or search query", "content": None}

    try:
        import arxiv

        # Detect if it looks like an arXiv ID (digits and dots)
        clean = query.strip().replace("https://arxiv.org/abs/", "").replace("arxiv:", "")
        is_id = all(c.isdigit() or c in "." for c in clean.split("v")[0])

        if is_id:
            search = arxiv.Search(id_list=[clean], max_results=1)
        else:
            search = arxiv.Search(query=query, max_results=1,
                                  sort_by=arxiv.SortCriterion.Relevance)

        client = arxiv.Client()
        results = list(client.results(search))

        if not results:
            return {"error": f"No arXiv paper found for: '{query}'", "content": None}

        paper = results[0]
        content = (
            f"Title: {paper.title}\n"
            f"Authors: {', '.join(str(a) for a in paper.authors)}\n"
            f"Published: {paper.published.strftime('%Y-%m-%d')}\n"
            f"Categories: {', '.join(paper.categories)}\n\n"
            f"Abstract:\n{paper.summary}\n"
        )

        return {
            "source":      paper.entry_id,
            "source_type": "arxiv",
            "title":       paper.title,
            "content":     content,
        }

    except ImportError:
        return {"error": "Run: pip install arxiv", "content": None}
    except Exception as e:
        return {"error": str(e), "content": None}
