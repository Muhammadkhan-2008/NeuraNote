import sys, os, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from rag.vectorstore import query, get_all_sources
from rag.llm import get_llm_response

def generate_podcast_script(topic: str = "") -> list:
    """Generate a 2-host podcast script from sources."""
    search_q = topic if topic else "main concepts overview summary"
    chunks = query(search_q, n_results=10)
    if not chunks:
        return []
    
    context = "\n\n".join(c["text"] for c in chunks[:8])
    
    prompt = f"""Create an engaging podcast script between two hosts: Alex (curious learner) and Sam (expert).
Make it conversational, informative, and 8-10 exchanges long.
Alex asks questions, Sam explains. Include real facts from the content.
Start with a brief intro, cover key points, end with a summary.

CONTENT:
{context}

Return ONLY valid JSON:
{{
  "title": "Podcast title",
  "script": [
    {{"speaker": "Alex", "text": "..."}},
    {{"speaker": "Sam", "text": "..."}}
  ]
}}"""
    
    raw = get_llm_response(prompt, json_mode=True)
    try:
        data = json.loads(raw)
        return data.get("script", [])
    except Exception:
        return []

def generate_podcast_audio(script: list, output_path: str = None) -> str:
    """Convert script to audio using gTTS (free, no API key needed)."""
    if output_path is None:
        output_path = os.path.join(tempfile.gettempdir(), "neuranote_podcast.mp3")
    try:
        from gtts import gTTS
        from pydub import AudioSegment
        import io

        segments = []
        for line in script:
            speaker = line.get("speaker", "Alex")
            text = line.get("text", "")
            if not text:
                continue
            
            lang = "en"
            tld = "com" if speaker == "Sam" else "co.uk"  # Different accents
            tts = gTTS(text=text, lang=lang, tld=tld, slow=False)
            
            buf = io.BytesIO()
            tts.write_to_fp(buf)
            buf.seek(0)
            seg = AudioSegment.from_mp3(buf)
            
            # Distinct voices: Sam is male (lower pitch), Alex is female (slightly higher pitch)
            if speaker == "Sam":
                # Lower pitch by ~22% to sound male
                new_rate = int(seg.frame_rate * 0.78)
                seg = seg._spawn(seg.raw_data, overrides={'frame_rate': new_rate})
                seg = seg.set_frame_rate(44100)
            else:
                # Raise pitch by ~5% for distinct female voice
                new_rate = int(seg.frame_rate * 1.05)
                seg = seg._spawn(seg.raw_data, overrides={'frame_rate': new_rate})
                seg = seg.set_frame_rate(44100)

            # Add small pause between lines
            seg = seg + AudioSegment.silent(duration=400)
            segments.append(seg)
        
        if not segments:
            return ""
        
        combined = segments[0]
        for s in segments[1:]:
            combined += s
        
        combined.export(output_path, format="mp3")
        return output_path
    except Exception as e:
        return f"Error: {e}"
