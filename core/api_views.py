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
        # Temporarily patch vectorstore to use notebook's collection
        from rag import vectorstore as vs
        original_query = vs.query

        def patched_query(q, n_results=5, collection_name='neuranote'):
            return original_query(q, n_results=n_results, collection_name=nb.collection_name)

        vs.query = patched_query
        result   = ask(question, history)
        vs.query = original_query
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
    prompt = f"""Generate a complete self-contained HTML page for displaying flashcards.
NO external CSS or JS dependencies — everything must be inline.

DESIGN:
- Background: deep gradient from #0f0c29 via #302b63 to #1a1a2e
- Cards: glassmorphism (rgba(255,255,255,0.08), backdrop-filter:blur(20px), border: 1px solid rgba(255,255,255,0.15))
- Purple accent: #7c3aed, glow effects
- Flip animation: CSS 3D transform rotateY(180deg) on click
- Font: Inter or system sans-serif
- Smooth transitions everywhere

FEATURES:
- Front: question + difficulty badge (easy=green, medium=yellow, hard=red)
- Back: answer with green tint background
- Progress bar at top
- Navigation: Prev / Next buttons + keyboard arrows
- Space bar = flip card
- After reveal: SM-2 rating buttons: Again / Hard / Good / Easy (with distinct colors)
- Card counter: "3 / 10"
- Topic label shown
- On completion: show summary screen with total reviewed

CARDS DATA (JSON):
{json.dumps(cards[:20], ensure_ascii=False)}

Return ONLY the complete HTML starting with <!DOCTYPE html>. No markdown, no explanation."""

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
    prompt = f"""Generate a complete self-contained HTML page for an interactive quiz.
NO external CSS or JS dependencies — everything inline.

DESIGN:
- Background: gradient #0f0c29 → #302b63 → #1a1a2e
- Cards: glassmorphism effect
- Accent color: #7c3aed (purple)
- Correct answer: green glow (#10b981)
- Wrong answer: red glow (#ef4444)
- Clean Inter/system font, large readable text

FEATURES:
- Show one question at a time
- 4 clickable option buttons (A/B/C/D)
- On click: instantly show correct (green) / wrong (red) highlight
- Show explanation below after answering
- "Next →" button to proceed
- Progress bar at top
- Score counter
- Final score screen with percentage, emoji based on score, restart button
- Smooth fade animations between questions

QUIZ DATA (JSON):
{json.dumps(questions[:20], ensure_ascii=False)}

Return ONLY complete HTML starting with <!DOCTYPE html>. No markdown, no explanation."""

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

    prompt = f"""Generate a COMPLETE self-contained HTML page with an interactive mind map using D3.js from CDN.
Use: <script src="https://cdn.jsdelivr.net/npm/d3@7"></script>

DESIGN:
- Background: radial gradient from #1a0a2e center to #0a0a1a edges
- Nodes: circles with purple/cyan gradient fills (#7c3aed center, #06b6d4 leaves)
- Root node: large glowing circle with white text
- Links: curved paths with gradient stroke
- Text: white, Inter font, readable sizes
- Animated: nodes fade in with stagger, links draw themselves

FEATURES:
- Draggable nodes (d3.drag)
- Zoom and pan (d3.zoom)
- Click node to collapse/expand children
- Hover: node glows, shows tooltip with full text
- Legend at bottom right
- Title at top

Topic: {topic or 'Knowledge Map'}

SOURCE CONTENT:
{context}

First extract the hierarchical structure from the content, then build the D3 visualization.
The mind map should have 3-4 levels deep, 4-8 main branches.

Return ONLY complete HTML starting with <!DOCTYPE html>. No markdown, no explanation."""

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
        from generators.podcast_gen import generate_podcast_script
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
    return JsonResponse({'success': True, 'data': {'script': script, 'output_id': out.id}})


@login_required
@require_POST
def generate_report(request, pk):
    """Generate a structured analysis report — Executive Summary, Key Findings, etc."""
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
    return JsonResponse({'success': True, 'data': {
        'id':           out.id,
        'output_type':  out.output_type,
        'title':        out.title,
        'html_content': out.html_content,
        'data_json':    out.data_json,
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
