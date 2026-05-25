import trafilatura

def load_website(url: str) -> dict:
    """Scrape clean text from any website."""
    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        return {"error": "Could not fetch URL", "source": url, "content": ""}
    
    text = trafilatura.extract(
        downloaded,
        include_comments=False,
        include_tables=True,
        no_fallback=False,
    )
    if not text:
        return {"error": "No content extracted", "source": url, "content": ""}
    
    return {
        "source": url,
        "source_type": "website",
        "title": f"Web: {url[:60]}...",
        "content": text,
    }
