from youtube_transcript_api import YouTubeTranscriptApi
import re

def extract_video_id(url: str) -> str:
    patterns = [
        r"(?:v=|\/)([0-9A-Za-z_-]{11})",
        r"youtu\.be\/([0-9A-Za-z_-]{11})",
    ]
    for p in patterns:
        m = re.search(p, url)
        if m:
            return m.group(1)
    raise ValueError(f"Could not extract video ID from: {url}")

def load_youtube(url: str) -> dict:
    """Fetch transcript from a YouTube URL."""
    vid_id = extract_video_id(url)
    try:
        ytt = YouTubeTranscriptApi()
        fetched = ytt.fetch(vid_id)
        full_text = " ".join(t.text for t in fetched)
        return {
            "source": url,
            "source_type": "youtube",
            "title": f"YouTube: {vid_id}",
            "content": full_text,
        }
    except Exception as e:
        return {"error": str(e), "source": url, "source_type": "youtube", "content": ""}
