"""
RSS / Atom feed ingestion — completely free.
Fetches the latest N articles from any RSS feed URL.
Uses `feedparser` (pip install feedparser).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def load_rss(feed_url: str, max_articles: int = 5) -> dict:
    """Parse an RSS feed and return combined text of recent articles."""
    if not feed_url.strip():
        return {"error": "Please enter an RSS feed URL", "content": None}

    try:
        import feedparser
        feed = feedparser.parse(feed_url)

        if not feed.entries:
            return {"error": "No articles found in this RSS feed", "content": None}

        entries = feed.entries[:max_articles]
        parts   = []
        for entry in entries:
            title   = entry.get("title", "No title")
            summary = entry.get("summary", entry.get("description", ""))
            # Strip basic HTML tags
            import re
            summary = re.sub(r"<[^>]+>", "", summary).strip()
            parts.append(f"## {title}\n{summary}")

        feed_title = feed.feed.get("title", feed_url)
        content    = f"# {feed_title}\n\n" + "\n\n---\n\n".join(parts)

        return {
            "source":      feed_url,
            "source_type": "rss",
            "title":       feed_title,
            "content":     content,
        }

    except ImportError:
        return {"error": "Run: pip install feedparser", "content": None}
    except Exception as e:
        return {"error": str(e), "content": None}
