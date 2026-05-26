"""
All AJAX / JSON API endpoints for NeuraNote.
Every view returns JsonResponse({'success': bool, 'data': ...) or {'error': ...}
"""
import json
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET

from .models import Notebook, Source, ChatMessage, QuizResult, StudioOutput


def _nb(request, pk):
    """Helper: get notebook owned by request.user or 404."""
    return get_object_or_404(Notebook, pk=pk, user=request.user)


# ─── SOURCES ──────────────────────────────────────────────────────────────────

@login_required
@require_POST
def add_source(request, pk):
    nb = _nb(request, pk)
    data        = json.loads(request.body)
    source_type = data.get('source_type', '')

    from rag.vectorstore import add_source as vs_add

    doc = None
    try:
        if source_type == 'youtube':
            from ingestion.youtube_loader import load_youtube
            doc = load_youtube(data.get('url', ''))

        elif source_type == 'website':
            from ingestion.web_scraper import load_website
            doc = load_website(data.get('url', ''))

        elif source_type == 'wikipedia':
            from ingestion.wikipedia_loader import load_wikipedia
            doc = load_wikipedia(data.get('query', ''), lang=data.get('lang', 'en'))

        elif source_type == 'arxiv':
            from ingestion.arxiv_loader import load_arxiv
            doc = load_arxiv(data.get('query', ''))

        elif source_type == 'rss':
            from ingestion.rss_loader import load_rss
            doc = load_rss(data.get('url', ''), max_articles=int(data.get('max_articles', 5)))

        else:
            return JsonResponse({'error': 'Use /api/source/upload/ for file uploads'}, status=400)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

    if not doc or doc.get('error'):
        return JsonResponse({'error': doc.get('error', 'Failed to load source') if doc else 'Failed'}, status=400)

    n = vs_add(doc, collection_name=nb.collection_name)
    src = Source.objects.create(
        notebook=nb,
        source_type=source_type,
        title=doc.get('title', doc.get('source', '')[:200]),
        url_or_path=doc.get('source', ''),
        chunk_count=n,
    )
    nb.save()  # bump updated_at
    return JsonResponse({'success': True, 'data': {
        'id': src.id, 'title': src.title, 'source_type': src.source_type,
        'chunk_count': n,
    }})


@login_required
@require_POST
def upload_source(request, pk):
    """Handle file upload sources (pdf, docx, txt, audio, image)."""
    nb   = _nb(request, pk)
    file = request.FILES.get('file')
    if not file:
        return JsonResponse({'error': 'No file uploaded'}, status=400)

    suffix      = os.path.splitext(file.name)[1].lower()
    source_type = request.POST.get('source_type', 'pdf')

    from rag.vectorstore import add_source as vs_add

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            for chunk in file.chunks():
                tmp.write(chunk)
            tmp_path = tmp.name

        doc = None
        if source_type == 'audio':
            from ingestion.audio_loader import load_audio
            doc = load_audio(tmp_path)
        elif source_type == 'image':
            from ingestion.image_loader import load_image
            doc = load_image(tmp_path)
        else:
            from ingestion.document_loader import load_document
            doc = load_document(tmp_path)

        doc['title'] = file.name
        os.unlink(tmp_path)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

    if not doc or doc.get('error'):
        return JsonResponse({'error': doc.get('error', 'Failed') if doc else 'Failed'}, status=400)

    n = vs_add(doc, collection_name=nb.collection_name)
    src = Source.objects.create(
        notebook=nb,
        source_type=source_type,
        title=file.name,
        url_or_path=file.name,
        chunk_count=n,
    )
    nb.save()
    return JsonResponse({'success': True, 'data': {
        'id': src.id, 'title': src.title, 'source_type': source_type,
        'chunk_count': n,
    }})


@login_required
@require_POST
def delete_source(request, pk):
    nb   = _nb(request, pk)
    data = json.loads(request.body)
    src  = get_object_or_404(Source, pk=data.get('source_id'), notebook=nb)

    from rag.vectorstore import delete_source as vs_del
    vs_del(src.url_or_path, collection_name=nb.collection_name)
    src.delete()
    return JsonResponse({'success': True})


@login_required
@require_GET
def list_sources(request, pk):
    nb      = _nb(request, pk)
    sources = nb.sources.values('id', 'source_type', 'title', 'url_or_path', 'chunk_count', 'added_at')
    return JsonResponse({'success': True, 'data': list(sources)})


# ─── CHAT ─────────────────────────────────────────────────────────────────────

@login_required
@require_POST
def chat(request, pk):
    nb       = _nb(request, pk)
    data     = json.loads(request.body)
    question = data.get('question', '').strip()
    if not question:
        return JsonResponse({'error': 'Empty question'}, status=400)

    # Build history for context
    history = []
    msgs    = nb.messages.all()
    for i in range(0, len(msgs) - 1, 2):
        if msgs[i].role == 'user' and i + 1 < len(msgs) and msgs[i+1].role == 'assistant':
            history.append({'user': msgs[i].content, 'assistant': msgs[i+1].content, 'sources': []})

    try:
        from rag.chat import ask
        result = ask(question, history, collection_name=nb.collection_name)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

    # Auto-name notebook with first message
    if nb.messages.count() == 0 and nb.name in ('Untitled Notebook', 'New Notebook', ''):
        nb.name = question[:50]
        nb.save()

    ChatMessage.objects.create(notebook=nb, role='user',    content=question)
    ChatMessage.objects.create(notebook=nb, role='assistant',
                               content=result['answer'],
                               sources_json=json.dumps([s.get('title','') for s in result.get('sources', [])]))

    return JsonResponse({'success': True, 'data': {
        'answer':  result['answer'],
        'sources': result.get('sources', []),
    }})


@login_required
@require_GET
def chat_history(request, pk):
    nb   = _nb(request, pk)
    msgs = nb.messages.values('id', 'role', 'content', 'sources_json', 'created_at')
    data = []
    for m in msgs:
        data.append({
            'id':      m['id'],
            'role':    m['role'],
            'content': m['content'],
            'sources': json.loads(m['sources_json'] or '[]'),
        })
    return JsonResponse({'success': True, 'data': data})


# ─── STUDIO GENERATORS ────────────────────────────────────────────────────────

def _patch_vs(nb):
    """Monkey-patch vectorstore to use notebook's collection."""
    from rag import vectorstore as vs
    orig = vs.query
    def patched(q, n_results=5, collection_name='neuranote'):
        return orig(q, n_results=n_results, collection_name=nb.collection_name)
    vs.query = patched
    return vs, orig


def _unpatch_vs(vs, orig):
    vs.query = orig


@login_required
@require_POST
def generate_flashcards(request, pk):
    nb   = _nb(request, pk)
    data = json.loads(request.body)
    topic, n, lang = data.get('topic',''), int(data.get('n', 10)), data.get('lang','en')

    vs, orig = _patch_vs(nb)
    try:
        from generators.flashcard_gen import generate_flashcards as gen_fc
        cards = gen_fc(topic, n, lang=lang)
    finally:
        _unpatch_vs(vs, orig)

    if not cards:
        return JsonResponse({'error': 'No sources found. Add a source first!'}, status=400)
    return JsonResponse({'success': True, 'data': cards})


@login_required
@require_POST
def generate_flashcard_html(request, pk):
    """Ask LLM to generate a beautiful self-contained HTML flashcard viewer."""
    nb   = _nb(request, pk)
    data = json.loads(request.body)
    cards = data.get('cards', [])
    topic = data.get('topic', 'Flashcards')
    if not cards:
        return JsonResponse({'error': 'No cards data provided'}, status=400)

    from rag.llm import get_llm_response
    prompt = f"""Generate a COMPLETE, self-contained HTML page for an interactive, jaw-droppingly beautiful flashcard deck.
NO external CSS or JS dependencies allowed — everything must be fully inline.

DESIGN SYSTEM (Futuristic Glassmorphic Cyberpunk):
- Fonts: Import and use Google Font 'Outfit' (or 'Plus Jakarta Sans') and 'Syne' for headings.
- Background: A hypnotic, premium radial cosmic gradient from #130a2e (center) to #05050f (edges) with subtle floating, glowing glass dust particles (using CSS keyframe animations for floating elements).
- Cards: Double-sided glassmorphism with dynamic glowing neon borders using `border-image` or a custom container wrapper with multiple layered box-shadows. Glow accent must transition from deep purple (#7c3aed) to electric cyan (#06b6d4).
- Glass elements: background: rgba(255, 255, 255, 0.04); backdrop-filter: blur(25px); border: 1px solid rgba(255, 255, 255, 0.1).
- Typography: Large, premium typography with smooth letter spacing. Title/badges should glow subtly (`text-shadow: 0 0 10px rgba(124,58,237,0.5)`).
- Flip Interaction: An ultra-smooth, physics-based elastic 3D flip animation. To prevent the back-face text from being mirrored or inverted, you MUST implement standard CSS 3D structure:
  1. The card container has `perspective: 1000px;`.
  2. The inner card has `transform-style: preserve-3d; transition: transform 0.6s cubic-bezier(0.4, 0, 0.2, 1); position: relative; width: 100%; height: 100%;`.
  3. Both the `.card-front` and `.card-back` MUST be absolute positioned (`position: absolute; top: 0; left: 0; width: 100%; height: 100%;`), occupy 100% height and width, and have `backface-visibility: hidden; -webkit-backface-visibility: hidden;`.
  4. Crucially, the `.card-back` must have `transform: rotateY(180deg);` from the start. When the parent inner card gets flipped by 180 degrees, the back face rotates back to 360 degrees (0 relative to viewer) and its text is perfectly normal and legible, never mirrored!

FEATURES:
- Front of Card: Clear, large, glowing Question, with a sleek, vibrant difficulty badge (Easy: emerald glow, Medium: amber glow, Hard: rose/crimson glow).
- Back of Card: Clear Answer with a highly-polished light emerald translucent glow backing.
- Top Control Bar: Premium glass deck container showing the Topic and a glowing SVG card progress bar (e.g. "Card 3 of 10") with custom fluid progress animation.
- Bottom Controls: Sleek glass navigation buttons ("← Previous", "Flip Card 🔄", "Next →") with gorgeous hover scale and active bounce effects.
- Keyboard Support: Left/Right arrow keys navigate, Spacebar flips the card.
- Spaced Repetition (SM-2): Show 4 sleek rating buttons on the back: "Again 🔴", "Hard 🟡", "Good 🟢", "Easy 🔵" with distinctive neon hover glows.
- Completion State: When all cards are reviewed, display an immersive, animated completion screen with floating confetti particles and stats (Total Reviewed, Study Streak, Mastery Score), plus a glowing "Restart Session" button.

CARDS DATA (JSON):
{json.dumps(cards[:20], ensure_ascii=False)}

Return ONLY the complete, raw HTML code starting with <!DOCTYPE html>. Do NOT wrap the code in markdown blocks (no ```html), do NOT write any intro/outro explanations."""

    try:
        html = get_llm_response(prompt)
        # Clean up if LLM wrapped in markdown
        if html.strip().startswith('```'):
            lines = html.strip().split('\n')
            html  = '\n'.join(lines[1:-1]) if lines[-1].strip() == '```' else '\n'.join(lines[1:])
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

    out = StudioOutput.objects.create(
        notebook=nb, output_type='flashcard',
        title=f"Flashcards: {topic or 'Generated'}",
        html_content=html, data_json=json.dumps(cards),
    )
    return JsonResponse({'success': True, 'data': {'html': html, 'output_id': out.id}})


@login_required
@require_POST
def generate_quiz(request, pk):
    nb   = _nb(request, pk)
    data = json.loads(request.body)
    topic, n, diff, lang = (data.get('topic',''), int(data.get('n', 5)),
                            data.get('difficulty','medium'), data.get('lang','en'))

    vs, orig = _patch_vs(nb)
    try:
        from generators.quiz_gen import generate_quiz as gen_q
        questions = gen_q(topic, n, diff, lang=lang)
    finally:
        _unpatch_vs(vs, orig)

    if not questions:
        return JsonResponse({'error': 'No sources found. Add a source first!'}, status=400)
    return JsonResponse({'success': True, 'data': questions})


@login_required
@require_POST
def generate_quiz_html(request, pk):
    """Ask LLM to generate a beautiful self-contained HTML quiz app."""
    nb   = _nb(request, pk)
    data = json.loads(request.body)
    questions = data.get('questions', [])
    topic     = data.get('topic', 'Quiz')
    if not questions:
        return JsonResponse({'error': 'No questions provided'}, status=400)

    from rag.llm import get_llm_response
    prompt = f"""Generate a COMPLETE, self-contained HTML page for an interactive, premium, game-like quiz experience.
NO external CSS or JS dependencies allowed — everything must be fully inline.

DESIGN SYSTEM (Futuristic Cyberpunk Arcade):
- Fonts: Import Google Fonts 'Outfit' and 'Syne' for headings.
- Background: Immersive radial gradient from #0e0524 (center) to #04020a (edges) with subtle glowing starfield particles drifting slowly in the background.
- Cards: Premium glassmorphic interface with rounded corners (24px) and glowing cyan/magenta outline glow shadows.
- Active states: background: rgba(255, 255, 255, 0.045); backdrop-filter: blur(30px); border: 1px solid rgba(255,255,255,0.15).

FEATURES:
- Large, bold Question display with high readability.
- 4 gorgeous, glassmorphic Option Buttons (A/B/C/D) featuring:
  - Custom neon left border colors (purple, blue, pink, cyan).
  - Hover states that glow intensely and lift the button slightly.
  - Interactive click effects: Correct option bursts with a vibrant emerald pulse (#10b981) and a checkmark; Wrong option flashes with a neon rose pulse (#ef4444) and an X.
- Detailed explanation pane that slides open with a smooth height transition after an option is clicked, complete with custom styled text.
- Glass Control Header: Displays the Quiz Topic, a glowing progress ring or circular SVG progress meter, and live score counter.
- Interactive Next Button: "Next Question 🚀" button that slides in from the bottom with a pulsing purple gradient after answering.
- Final scoreboard screen: Animated completion card displaying a letter grade (A+, B, etc.), accurate score percentage, visual breakdown charts, custom congratulatory messages with glowing emoji symbols, and a neon restart button.
- Smooth transition animations (fade-in, slide-out) between questions to make it feel like a professional native app.

QUIZ DATA (JSON):
{json.dumps(questions[:20], ensure_ascii=False)}

Return ONLY the complete, raw HTML code starting with <!DOCTYPE html>. Do NOT wrap the code in markdown (no ```html), do NOT write any intro/outro explanations."""

    try:
        html = get_llm_response(prompt)
        if html.strip().startswith('```'):
            lines = html.strip().split('\n')
            html  = '\n'.join(lines[1:-1]) if lines[-1].strip() == '```' else '\n'.join(lines[1:])
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

    out = StudioOutput.objects.create(
        notebook=nb, output_type='quiz',
        title=f"Quiz: {topic or 'Generated'}",
        html_content=html, data_json=json.dumps(questions),
    )
    return JsonResponse({'success': True, 'data': {'html': html, 'output_id': out.id}})


@login_required
@require_POST
def generate_mindmap(request, pk):
    nb    = _nb(request, pk)
    data  = json.loads(request.body)
    topic = data.get('topic', '')

    vs, orig = _patch_vs(nb)
    try:
        from generators.mindmap_gen import generate_mindmap_html
        html = generate_mindmap_html(topic)
    finally:
        _unpatch_vs(vs, orig)

    if not html or 'No sources' in html:
        return JsonResponse({'error': 'No sources found. Add a source first!'}, status=400)

    out = StudioOutput.objects.create(
        notebook=nb, output_type='mindmap',
        title=f"Mind Map: {topic or 'All Sources'}",
        html_content=html,
    )
    return JsonResponse({'success': True, 'data': {'html': html, 'output_id': out.id}})


@login_required
@require_POST
def generate_ai_mindmap(request, pk):
    """AI generates full custom D3.js mind map HTML from scratch."""
    nb    = _nb(request, pk)
    data  = json.loads(request.body)
    topic = data.get('topic', '')

    from rag import vectorstore as vs_mod
    orig_q = vs_mod.query
    def patched_q(q, n_results=5, collection_name='neuranote'):
        return orig_q(q, n_results=n_results, collection_name=nb.collection_name)
    vs_mod.query = patched_q

    try:
        chunks = vs_mod.query(topic or 'main topics key concepts', n_results=8)
    finally:
        vs_mod.query = orig_q

    if not chunks:
        return JsonResponse({'error': 'No sources found. Add a source first!'}, status=400)

    context = '\n\n'.join(c['text'] for c in chunks[:5])
    from rag.llm import get_llm_response

    prompt = f"""Generate a COMPLETE, self-contained HTML page containing a breathtakingly beautiful, interactive, physics-based D3.js mind map.
Use CDN: <script src="https://cdn.jsdelivr.net/npm/d3@7"></script>
NO external CSS or JS dependencies — everything must be fully inline.

DESIGN SYSTEM (Neon Quantum Brain Mesh):
- Fonts: Import Google Font 'Outfit' for all typography.
- Background: Cosmic deep-space radial gradient from #12082b center to #05020c edges with a subtle, animated glowing grid pattern or neural network vector lines floating in the background.
- Nodes Design: 
  - Root Node: Large, glowing neon magenta orb (#ec4899) with radial gradient, bright white label, and intense outer glow shadow.
  - Category Nodes: Vibrant neon violet/indigo gradient orbs (#7c3aed) with bright labels.
  - Sub-category Nodes: Neon cyan/blue gradient orbs (#06b6d4) with readable text.
  - Leaf Nodes: Smaller, sleek emerald/teal gradient nodes (#10b981).
- Links: Beautiful, glowing curved bezier paths (`d3.linkHorizontal` or custom curves) with color gradient transitions (e.g. matching parent-to-child colors) and animated flow particles (dashes travelling along the links) to simulate data flowing through neurons.

FEATURES:
- Zoom & Pan: Fully drag-and-zoom enabled with absolute responsiveness (d3.zoom), bound to both mouse controls and custom glass buttons.
- Drag & Drop: Drag-to-arrange nodes with dynamic spring forces (d3.forceSimulation).
- Expansions: Double-click or single-click any node to trigger a gorgeous "pop-out" bubble containing detailed context/descriptions in a sleek glass side-panel.
- Dynamic Collapse: Click leaf nodes or branch nodes to collapse/expand their child branches dynamically with smooth transition animations.
- Hover Effects: Hovering over a node makes it glow brightly, enlarges it slightly, and highlights all its connected branches while dimming the rest of the map (focus mode).
- Glass Control Center: Floating futuristic glass control dock at the top/bottom left with zoom-in, zoom-out, fit-to-screen, and physics-reset buttons.
- Fully Responsive: Instantly fits any device screen size.

CONTENT EXTRACTION & NODE STRATIFICATION (Exhaustive & Structured):
- Avoid lazy, generic, or extremely brief one-word nodes (like "Info" or "Details").
- Every node must represent a clear, meaningful, and specific key concept, mechanism, theory, or factual detail from the source text.
- Nodes must display structured, highly descriptive titles (e.g. "Gradient Descent Optimization" instead of "GD").
- The hierarchy must be dense and highly educational:
  1. Root Node: The core subject/topic.
  2. Category Nodes: Major thematic areas or chapters from the text.
  3. Sub-category Nodes: Detailed subtopics, specific features, processes, or formulas.
  4. Leaf Nodes: Concrete real-world examples, core definitions, statistics, exceptions, or key facts.
- Include a descriptive context/detail string for every node (accessible when hovered or clicked) containing a full summary of that specific node's topic.

Topic: {topic or 'Knowledge Network'}

SOURCE CONTENT:
{context}

First extract the hierarchical structure of key concepts, subtopics, and details from the content, then construct the D3 simulation. Ensure the mind map is rich, branching 3-4 levels deep with 4-8 main nodes.

Return ONLY the complete, raw HTML code starting with <!DOCTYPE html>. Do NOT wrap the code in markdown (no ```html), do NOT write any intro/outro explanations."""

    try:
        html = get_llm_response(prompt)
        if html.strip().startswith('```'):
            lines = html.strip().split('\n')
            html  = '\n'.join(lines[1:-1]) if lines[-1].strip() == '```' else '\n'.join(lines[1:])
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

    out = StudioOutput.objects.create(
        notebook=nb, output_type='mindmap',
        title=f"AI Mind Map: {topic or 'All Sources'}",
        html_content=html,
    )
    return JsonResponse({'success': True, 'data': {'html': html, 'output_id': out.id}})


@login_required
@require_POST
def generate_summary(request, pk):
    nb   = _nb(request, pk)
    data = json.loads(request.body)
    topic, style, lang = data.get('topic',''), data.get('style','detailed'), data.get('lang','en')

    vs, orig = _patch_vs(nb)
    try:
        from generators.summary_gen import generate_summary as gen_sum
        text = gen_sum(topic, style, lang=lang)
    finally:
        _unpatch_vs(vs, orig)

    if not text or text == 'No sources added yet.':
        return JsonResponse({'error': 'No sources found. Add a source first!'}, status=400)

    out = StudioOutput.objects.create(
        notebook=nb, output_type='summary',
        title=f"Summary: {topic or 'All Sources'} ({style})",
        data_json=json.dumps({'text': text, 'style': style, 'lang': lang}),
    )
    return JsonResponse({'success': True, 'data': {'text': text, 'output_id': out.id}})


@login_required
@require_POST
def generate_podcast(request, pk):
    nb    = _nb(request, pk)
    data  = json.loads(request.body)
    topic = data.get('topic', '')

    vs, orig = _patch_vs(nb)
    try:
        from generators.podcast_gen import generate_podcast_script, generate_podcast_audio
        script = generate_podcast_script(topic)
    finally:
        _unpatch_vs(vs, orig)

    if not script:
        return JsonResponse({'error': 'No sources found. Add a source first!'}, status=400)

    out = StudioOutput.objects.create(
        notebook=nb, output_type='podcast',
        title=f"Podcast: {topic or 'All Sources'}",
        data_json=json.dumps(script),
    )

    audio_url = ""
    try:
        from django.conf import settings
        media_podcasts_dir = os.path.join(settings.MEDIA_ROOT, 'podcasts')
        os.makedirs(media_podcasts_dir, exist_ok=True)
        audio_filename = f"podcast_{out.id}.mp3"
        audio_path = os.path.join(media_podcasts_dir, audio_filename)
        
        # Synthesize audio file using gTTS & pydub
        generate_podcast_audio(script, output_path=audio_path)
        audio_url = f"{settings.MEDIA_URL}podcasts/{audio_filename}"
    except Exception as e:
        pass

    return JsonResponse({'success': True, 'data': {
        'script': script, 
        'output_id': out.id,
        'audio_url': audio_url
    }})


@login_required
@require_POST
def generate_report(request, pk):
    """Generate a structured analysis report - Executive Summary, Key Findings, etc."""
    nb    = _nb(request, pk)
    data  = json.loads(request.body)
    topic = data.get('topic', '')

    from rag import vectorstore as vs_mod
    orig_q = vs_mod.query
    def patched(q, n_results=5, collection_name='neuranote'):
        return orig_q(q, n_results=n_results, collection_name=nb.collection_name)
    vs_mod.query = patched

    try:
        chunks = vs_mod.query(topic or 'main findings conclusions overview', n_results=12)
    finally:
        vs_mod.query = orig_q

    if not chunks:
        return JsonResponse({'error': 'No sources found. Add a source first!'}, status=400)

    context = '\n\n'.join(c['text'] for c in chunks[:10])
    from rag.llm import get_llm_response

    prompt = f"""Generate a comprehensive research report on: {topic or 'all sources'}

SOURCE CONTENT:
{context}

Write a structured report in Markdown with these sections:
# 📊 Research Report: {topic or 'Analysis'}

## 🎯 Executive Summary
(3-4 sentences overview)

## 🔍 Key Findings
(bullet points, most important discoveries)

## 📈 Detailed Analysis
(thorough analysis with subsections if needed)

## 💡 Insights & Implications
(what this means, why it matters)

## ✅ Conclusions
(final takeaways)

## 📚 Sources Referenced
(list the source titles used)

Make it professional, informative, and well-structured. Use markdown formatting."""

    try:
        report_text = get_llm_response(prompt)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

    out = StudioOutput.objects.create(
        notebook=nb, output_type='report',
        title=f"Report: {topic or 'All Sources'}",
        data_json=json.dumps({'text': report_text, 'topic': topic}),
    )
    return JsonResponse({'success': True, 'data': {'text': report_text, 'output_id': out.id}})


# ─── OUTPUTS & STATS ──────────────────────────────────────────────────────────

@login_required
@require_GET
def list_outputs(request, pk):
    nb      = _nb(request, pk)
    outputs = nb.outputs.values('id', 'output_type', 'title', 'created_at')
    return JsonResponse({'success': True, 'data': list(outputs)})


@login_required
@require_GET
def get_output(request, pk, output_id):
    nb  = _nb(request, pk)
    out = get_object_or_404(StudioOutput, pk=output_id, notebook=nb)
    
    audio_url = ""
    if out.output_type == 'podcast':
        from django.conf import settings
        audio_filename = f"podcast_{out.id}.mp3"
        audio_path = os.path.join(settings.MEDIA_ROOT, 'podcasts', audio_filename)
        if os.path.exists(audio_path):
            audio_url = f"{settings.MEDIA_URL}podcasts/{audio_filename}"
            
    return JsonResponse({'success': True, 'data': {
        'id':           out.id,
        'output_type':  out.output_type,
        'title':        out.title,
        'html_content': out.html_content,
        'data_json':    out.data_json,
        'audio_url':    audio_url,
    }})


@login_required
@require_POST
def delete_output(request, pk):
    nb   = _nb(request, pk)
    data = json.loads(request.body)
    out  = get_object_or_404(StudioOutput, pk=data.get('output_id'), notebook=nb)
    out.delete()
    return JsonResponse({'success': True})


@login_required
@require_POST
def save_quiz_result(request, pk):
    nb   = _nb(request, pk)
    data = json.loads(request.body)
    QuizResult.objects.create(
        notebook=nb,
        topic=data.get('topic', ''),
        score=int(data.get('score', 0)),
        total=int(data.get('total', 1)),
        difficulty=data.get('difficulty', 'medium'),
    )
    return JsonResponse({'success': True})


@login_required
@require_GET
def get_stats(request, pk):
    nb      = _nb(request, pk)
    results = nb.quiz_results.all()
    if not results.exists():
        return JsonResponse({'success': True, 'data': {
            'total_quizzes': 0, 'avg_score': 0, 'best_score': 0, 'history': []
        }})
    total  = results.count()
    avg    = int(sum(r.percentage for r in results) / total)
    best   = max(r.percentage for r in results)
    history = list(results.values('topic', 'score', 'total', 'difficulty', 'created_at')[:20])
    return JsonResponse({'success': True, 'data': {
        'total_quizzes': total, 'avg_score': avg, 'best_score': best, 'history': history,
    }})


@login_required
@require_POST
def rename_notebook(request, pk):
    nb   = _nb(request, pk)
    data = json.loads(request.body)
    name  = data.get('name', '').strip()
    emoji = data.get('emoji', '').strip()
    if name:
        nb.name = name
    if emoji:
        nb.emoji = emoji
    nb.save()
    return JsonResponse({'success': True, 'data': {'name': nb.name, 'emoji': nb.emoji}})


@login_required
@require_POST
def export_pdf(request, pk):
    nb   = _nb(request, pk)
    data = json.loads(request.body)
    output_id = data.get('output_id')
    out = get_object_or_404(StudioOutput, pk=output_id, notebook=nb)

    from django.http import HttpResponse
    try:
        from generators.export_utils import summary_to_pdf, quiz_to_pdf
        if out.output_type in ('summary', 'report'):
            d    = json.loads(out.data_json)
            pdf  = summary_to_pdf(d.get('text', ''), out.title)
        elif out.output_type == 'quiz':
            qs   = json.loads(out.data_json)
            pdf  = quiz_to_pdf(qs, out.title)
        else:
            return JsonResponse({'error': 'PDF export not supported for this type'}, status=400)

        response = HttpResponse(bytes(pdf), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="neuranote_{out.output_type}.pdf"'
        return response
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
