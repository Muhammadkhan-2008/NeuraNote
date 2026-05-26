/* ═══════════════════════════════════════════════════════════════════════════
   NeuraNote — Notebook JS
   ═══════════════════════════════════════════════════════════════════════════ */

// State
let currentFlashcards = [];
let currentQuizQuestions = [];
let currentSummaryText = '';
let currentReportText = '';
let currentOutputId = null;
let previewHtml = '';

// ─── HELPERS ─────────────────────────────────────────────────────────────────

function api(path, method = 'GET', body = null) {
  const opts = {
    method,
    headers: { 'X-CSRFToken': CSRF_TOKEN, 'Content-Type': 'application/json' },
  };
  if (body) opts.body = JSON.stringify(body);
  return fetch(`/api/notebook/${NOTEBOOK_ID}/${path}`, opts).then(r => r.json());
}

function apiUpload(path, formData) {
  return fetch(`/api/notebook/${NOTEBOOK_ID}/${path}`, {
    method: 'POST',
    headers: { 'X-CSRFToken': CSRF_TOKEN },
    body: formData,
  }).then(r => r.json());
}

function showStudioLoading(text = 'Generating…') {
  document.getElementById('studio-loading-text').textContent = text;
  document.getElementById('studio-loading').style.display = 'flex';
}
function hideStudioLoading() {
  document.getElementById('studio-loading').style.display = 'none';
}
function toast(msg, type = 'info') {
  const t = document.createElement('div');
  t.style.cssText = `position:fixed;bottom:24px;right:24px;z-index:9999;padding:12px 18px;border-radius:10px;font-size:0.85rem;font-weight:500;backdrop-filter:blur(12px);animation:toastIn 0.3s ease;max-width:320px;`;
  const colors = { info:'rgba(124,58,237,0.9)', success:'rgba(16,185,129,0.9)', error:'rgba(239,68,68,0.9)' };
  t.style.background = colors[type] || colors.info;
  t.style.color = '#fff';
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(() => t.remove(), 3500);
}
// Add toast animation
const style = document.createElement('style');
style.textContent = '@keyframes toastIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}';
document.head.appendChild(style);

function getLang() { return document.getElementById('lang-select')?.value || 'en'; }

// ─── SOURCES ─────────────────────────────────────────────────────────────────

function toggleAddSource() {
  const form = document.getElementById('add-source-form');
  form.style.display = form.style.display === 'none' ? 'block' : 'none';
}

// Tab switching for source types
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.src-tab').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.src-tab').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const type = btn.dataset.type;
      document.querySelectorAll('.src-input-group').forEach(g => {
        g.style.display = g.dataset.for === type ? 'flex' : 'none';
      });
    });
  });

  // Studio tab switching
  document.querySelectorAll('.studio-tab').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.studio-tab').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.studio-pane').forEach(p => p.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById(`pane-${btn.dataset.tab}`)?.classList.add('active');
    });
  });

  // Auto-resize chat input
  const chatInput = document.getElementById('chat-input');
  chatInput?.addEventListener('input', () => {
    chatInput.style.height = 'auto';
    chatInput.style.height = Math.min(chatInput.scrollHeight, 120) + 'px';
  });

  // Render existing assistant messages as markdown
  document.querySelectorAll('.chat-assistant .markdown-content').forEach(el => {
    if (window.marked) el.innerHTML = marked.parse(el.textContent);
  });

  scrollChatBottom();
});

async function addSource(type) {
  const loading = document.getElementById('src-loading');
  loading.style.display = 'flex';
  let payload = { source_type: type };

  if (type === 'youtube')   payload.url   = document.getElementById('yt-url').value.trim();
  if (type === 'website')   payload.url   = document.getElementById('web-url').value.trim();
  if (type === 'wikipedia') payload.query = document.getElementById('wiki-query').value.trim();
  if (type === 'arxiv')     payload.query = document.getElementById('arxiv-query').value.trim();
  if (type === 'rss')       payload.url   = document.getElementById('rss-url').value.trim();

  const res = await api('source/add/', 'POST', payload);
  loading.style.display = 'none';

  if (res.error) { toast(`❌ ${res.error}`, 'error'); return; }

  appendSourceItem(res.data);
  document.getElementById('sources-empty')?.remove();
  toast(`✅ Added: ${res.data.title.slice(0,40)}`, 'success');
}

async function uploadFile(input, type) {
  const file = input.files[0];
  if (!file) return;
  const loading = document.getElementById('src-loading');
  loading.style.display = 'flex';

  const fd = new FormData();
  fd.append('file', file);
  fd.append('source_type', type);

  const res = await apiUpload('source/upload/', fd);
  loading.style.display = 'none';
  input.value = '';

  if (res.error) { toast(`❌ ${res.error}`, 'error'); return; }
  appendSourceItem(res.data);
  document.getElementById('sources-empty')?.remove();
  toast(`✅ Added: ${res.data.title.slice(0,40)}`, 'success');
}

function appendSourceItem(src) {
  const icons = { youtube:'🎬', website:'🌐', pdf:'📄', docx:'📝', txt:'📃',
                  audio:'🎧', image:'🖼️', wikipedia:'📖', arxiv:'📚', rss:'📡' };
  const icon = icons[src.source_type] || '📌';
  const div  = document.createElement('div');
  div.className = 'src-item';
  div.id = `src-item-${src.id}`;
  div.dataset.id = src.id;
  div.innerHTML = `
    <span class="src-icon">${icon}</span>
    <div class="src-info">
      <div class="src-title">${src.title.slice(0,38)}</div>
      <div class="src-meta">${src.chunk_count} chunks</div>
    </div>
    <button class="src-del-btn" onclick="deleteSource(${src.id})" title="Remove">✕</button>`;
  document.getElementById('sources-list').appendChild(div);
}

async function deleteSource(id) {
  if (!confirm('Remove this source?')) return;
  const res = await api('source/delete/', 'POST', { source_id: id });
  if (res.success) {
    document.getElementById(`src-item-${id}`)?.remove();
    toast('Source removed', 'info');
  } else {
    toast('Failed to remove', 'error');
  }
}

// ─── CHAT ─────────────────────────────────────────────────────────────────────

function handleChatKey(e) {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
}

async function sendMessage() {
  const input = document.getElementById('chat-input');
  const q     = input.value.trim();
  if (!q) return;

  input.value = '';
  input.style.height = 'auto';
  document.getElementById('send-btn').disabled = true;

  // Remove empty state
  document.getElementById('chat-empty')?.remove();

  // Append user message
  appendChatMsg('user', q);

  // Thinking indicator
  const thinkEl = document.createElement('div');
  thinkEl.className = 'chat-msg chat-assistant';
  thinkEl.id = 'thinking';
  thinkEl.innerHTML = `<div class="msg-label">🤖 NeuraNote</div>
    <div class="chat-thinking"><span></span><span></span><span></span></div>`;
  document.getElementById('chat-messages').appendChild(thinkEl);
  scrollChatBottom();

  const res = await api('chat/', 'POST', { question: q });
  document.getElementById('thinking')?.remove();
  document.getElementById('send-btn').disabled = false;

  if (res.error) { appendChatMsg('assistant', `❌ ${res.error}`); return; }

  const answer = res.data.answer;
  const sources = res.data.sources || [];
  appendChatMsg('assistant', answer, sources);
}

function appendChatMsg(role, text, sources = []) {
  const div = document.createElement('div');
  div.className = `chat-msg chat-${role}`;

  let sourcesHtml = '';
  if (sources.length > 0) {
    sourcesHtml = `<div style="margin-top:8px;padding-top:8px;border-top:1px solid rgba(255,255,255,0.08);font-size:0.72rem;color:var(--muted)">
      📎 ${sources.map(s => s.title || s).join(' · ')}
    </div>`;
  }

  const label = role === 'user' ? '🧑 You' : '🤖 NeuraNote';
  const contentHtml = role === 'assistant'
    ? `<div class="msg-content markdown-content">${window.marked ? marked.parse(text) : text}</div>${sourcesHtml}`
    : `<div class="msg-content">${text}</div>`;

  div.innerHTML = `<div class="msg-label">${label}</div>${contentHtml}`;
  document.getElementById('chat-messages').appendChild(div);
  scrollChatBottom();
}

function scrollChatBottom() {
  const c = document.getElementById('chat-messages');
  if (c) c.scrollTop = c.scrollHeight;
}

async function clearChat() {
  if (!confirm('Clear chat history?')) return;
  // Just clear UI — actual clearing would need an API endpoint
  document.getElementById('chat-messages').innerHTML =
    `<div class="chat-empty" id="chat-empty">
      <div style="font-size:3rem;margin-bottom:12px">💬</div>
      <div style="font-size:1rem;font-weight:600;margin-bottom:6px">Ask anything</div>
      <div style="font-size:0.85rem;color:var(--muted)">Add sources then ask questions.</div>
    </div>`;
}

// ─── STUDIO — FLASHCARDS ─────────────────────────────────────────────────────

async function generateFlashcards() {
  const topic = document.getElementById('fc-topic').value.trim();
  const n     = parseInt(document.getElementById('fc-n').value);
  const lang  = document.getElementById('fc-lang').value;

  showStudioLoading('Generating flashcards…');
  const res = await api('generate/flashcards/', 'POST', { topic, n, lang });
  hideStudioLoading();

  if (res.error) { toast(`❌ ${res.error}`, 'error'); return; }

  currentFlashcards = res.data;
  renderFlashcardPreview(res.data);
  document.getElementById('fc-output').style.display = 'flex';
  toast(`✅ ${res.data.length} flashcards generated!`, 'success');
}

function renderFlashcardPreview(cards) {
  const container = document.getElementById('fc-preview');
  container.innerHTML = '';
  cards.slice(0, 5).forEach((c, i) => {
    const d = c.difficulty || 'medium';
    const div = document.createElement('div');
    div.className = 'fc-mini';
    div.innerHTML = `
      <div class="fc-mini-q">${c.question.slice(0, 80)}${c.question.length > 80 ? '…' : ''}</div>
      <span class="fc-mini-diff diff-${d}">${d}</span>`;
    container.appendChild(div);
  });
  if (cards.length > 5) {
    const more = document.createElement('div');
    more.style.cssText = 'font-size:0.75rem;color:var(--muted);text-align:center;padding:6px';
    more.textContent = `+ ${cards.length - 5} more cards`;
    container.appendChild(more);
  }
}

async function generateFlashcardHTML() {
  if (!currentFlashcards.length) { toast('Generate flashcards first!', 'error'); return; }
  showStudioLoading('AI is designing your flashcard viewer…');
  const topic = document.getElementById('fc-topic').value.trim();
  const res = await api('generate/flashcard-html/', 'POST', { cards: currentFlashcards, topic });
  hideStudioLoading();

  if (res.error) { toast(`❌ ${res.error}`, 'error'); return; }
  currentOutputId = res.data.output_id;
  openPreview(res.data.html, '🃏 Flashcard Viewer');
}

function exportFlashcardCSV() {
  if (!currentFlashcards.length) return;
  const rows = [['Question','Answer','Difficulty','Topic'],
    ...currentFlashcards.map(c => [c.question, c.answer, c.difficulty, c.topic])];
  downloadCSV(rows, 'neuranote_flashcards.csv');
}

function exportAnki() {
  toast('Anki export: use the old Streamlit app.py for Anki export (genanki needed).', 'info');
}

// ─── STUDIO — QUIZ ───────────────────────────────────────────────────────────

async function generateQuiz() {
  const topic = document.getElementById('q-topic').value.trim();
  const n     = parseInt(document.getElementById('q-n').value);
  const diff  = document.getElementById('q-diff').value;

  showStudioLoading('Generating quiz…');
  const res = await api('generate/quiz/', 'POST', { topic, n, difficulty: diff });
  hideStudioLoading();

  if (res.error) { toast(`❌ ${res.error}`, 'error'); return; }
  currentQuizQuestions = res.data;
  document.getElementById('quiz-output').style.display = 'flex';
  toast(`✅ ${res.data.length} questions generated!`, 'success');
}

async function generateQuizHTML() {
  if (!currentQuizQuestions.length) { toast('Generate quiz first!', 'error'); return; }
  showStudioLoading('AI is designing your quiz app…');
  const topic = document.getElementById('q-topic').value.trim();
  const res = await api('generate/quiz-html/', 'POST', { questions: currentQuizQuestions, topic });
  hideStudioLoading();

  if (res.error) { toast(`❌ ${res.error}`, 'error'); return; }
  currentOutputId = res.data.output_id;
  openPreview(res.data.html, '❓ Interactive Quiz');
}

function exportQuizCSV() {
  if (!currentQuizQuestions.length) return;
  const rows = [['Question','A','B','C','D','Correct','Explanation'],
    ...currentQuizQuestions.map(q => {
      const opts = q.options || ['','','',''];
      return [q.question, opts[0], opts[1], opts[2], opts[3], q.correct, q.explanation];
    })];
  downloadCSV(rows, 'neuranote_quiz.csv');
}

// ─── STUDIO — MIND MAP ───────────────────────────────────────────────────────

async function generateMindmap() {
  const topic = document.getElementById('mm-topic').value.trim();
  showStudioLoading('Building mind map…');
  const res = await api('generate/mindmap/', 'POST', { topic });
  hideStudioLoading();
  if (res.error) { toast(`❌ ${res.error}`, 'error'); return; }
  currentOutputId = res.data.output_id;
  openPreview(res.data.html, '🗺️ Mind Map');
}

async function generateMindmapAI() {
  const topic = document.getElementById('mm-topic').value.trim();
  showStudioLoading('AI is crafting your mind map…');
  const res = await api('generate/mindmap-ai/', 'POST', { topic });
  hideStudioLoading();
  if (res.error) { toast(`❌ ${res.error}`, 'error'); return; }
  currentOutputId = res.data.output_id;
  openPreview(res.data.html, '🤖 AI Mind Map');
}

// ─── STUDIO — PODCAST ────────────────────────────────────────────────────────

async function generatePodcast() {
  const topic = document.getElementById('pod-topic').value.trim();
  showStudioLoading('Writing script & generating voice podcast…');
  const res = await api('generate/podcast/', 'POST', { topic });
  hideStudioLoading();
  if (res.error) { toast(`❌ ${res.error}`, 'error'); return; }

  const script = res.data.script;
  const container = document.getElementById('podcast-script');
  container.innerHTML = '';
  script.forEach(line => {
    const div = document.createElement('div');
    div.className = line.speaker === 'Alex' ? 'pod-alex' : 'pod-sam';
    div.innerHTML = `<div class="pod-speaker">${line.speaker}</div>${line.text}`;
    container.appendChild(div);
  });

  // Load and display dynamic audio player
  const playerContainer = document.getElementById('podcast-player-container');
  const audioPlayer = document.getElementById('podcast-audio');
  if (res.data.audio_url) {
    audioPlayer.src = res.data.audio_url;
    playerContainer.style.display = 'block';
  } else {
    playerContainer.style.display = 'none';
  }

  document.getElementById('podcast-output').style.display = 'flex';
  toast('✅ Podcast generated successfully!', 'success');
}

// ─── STUDIO — SUMMARY ────────────────────────────────────────────────────────

async function generateSummary() {
  const topic = document.getElementById('sum-topic').value.trim();
  const style = document.getElementById('sum-style').value;
  const lang  = document.getElementById('sum-lang').value;

  showStudioLoading('Summarizing…');
  const res = await api('generate/summary/', 'POST', { topic, style, lang });
  hideStudioLoading();
  if (res.error) { toast(`❌ ${res.error}`, 'error'); return; }

  currentSummaryText = res.data.text;
  currentOutputId    = res.data.output_id;
  const el = document.getElementById('summary-text');
  el.innerHTML = window.marked ? marked.parse(res.data.text) : res.data.text;
  document.getElementById('summary-output').style.display = 'flex';
  toast('✅ Summary ready!', 'success');
}

async function exportSummaryPDF() {
  if (!currentOutputId) return;
  window.location.href = `/api/notebook/${NOTEBOOK_ID}/export/pdf/`;
  // POST needed — quick workaround with form submit
  const form = document.createElement('form');
  form.method = 'POST';
  form.action = `/api/notebook/${NOTEBOOK_ID}/export/pdf/`;
  form.innerHTML = `<input type="hidden" name="csrfmiddlewaretoken" value="${CSRF_TOKEN}">
    <input type="hidden" name="output_id" value="${currentOutputId}">`;
  document.body.appendChild(form);
  // Use fetch for blob
  fetch(`/api/notebook/${NOTEBOOK_ID}/export/pdf/`, {
    method: 'POST',
    headers: { 'X-CSRFToken': CSRF_TOKEN, 'Content-Type': 'application/json' },
    body: JSON.stringify({ output_id: currentOutputId }),
  }).then(r => r.blob()).then(blob => {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = 'neuranote_summary.pdf';
    a.click(); URL.revokeObjectURL(url);
  });
  form.remove();
}

function exportSummaryTXT() {
  if (!currentSummaryText) return;
  const blob = new Blob([currentSummaryText], { type: 'text/plain' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'neuranote_summary.txt';
  a.click();
}

// ─── STUDIO — REPORT ─────────────────────────────────────────────────────────

async function generateReport() {
  const topic = document.getElementById('rep-topic').value.trim();
  showStudioLoading('Generating research report…');
  const res = await api('generate/report/', 'POST', { topic });
  hideStudioLoading();
  if (res.error) { toast(`❌ ${res.error}`, 'error'); return; }

  currentReportText = res.data.text;
  currentOutputId   = res.data.output_id;
  const el = document.getElementById('report-text');
  el.innerHTML = window.marked ? marked.parse(res.data.text) : res.data.text;
  document.getElementById('report-output').style.display = 'flex';
  toast('✅ Report ready!', 'success');
}

async function exportReportPDF() {
  if (!currentOutputId) return;
  fetch(`/api/notebook/${NOTEBOOK_ID}/export/pdf/`, {
    method: 'POST',
    headers: { 'X-CSRFToken': CSRF_TOKEN, 'Content-Type': 'application/json' },
    body: JSON.stringify({ output_id: currentOutputId }),
  }).then(r => r.blob()).then(blob => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'neuranote_report.pdf';
    a.click();
  });
}

// ─── PREVIEW MODAL ───────────────────────────────────────────────────────────

function openPreview(html, title = 'Preview') {
  previewHtml = html;
  document.getElementById('preview-title').textContent = title;
  const iframe = document.getElementById('preview-iframe');
  iframe.srcdoc = html;
  document.getElementById('preview-modal').classList.add('open');
}

function closePreview() {
  document.getElementById('preview-modal').classList.remove('open');
}

function downloadPreview() {
  const blob = new Blob([previewHtml], { type: 'text/html' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'neuranote_output.html';
  a.click();
}

document.getElementById('preview-modal')?.addEventListener('click', function(e) {
  if (e.target === this) closePreview();
});

// ─── RENAME MODAL ────────────────────────────────────────────────────────────

function openRenameModal() {
  document.getElementById('rename-modal').classList.add('open');
}
function closeRenameModal() {
  document.getElementById('rename-modal').classList.remove('open');
}

async function saveRename() {
  const name  = document.getElementById('rename-name').value.trim();
  const emoji = document.getElementById('rename-emoji').value.trim();
  if (!name && !emoji) return;

  const res = await api('rename/', 'POST', { name, emoji });
  if (res.success) {
    if (res.data.name) document.getElementById('nb-name').textContent = res.data.name;
    if (res.data.emoji) document.getElementById('nb-emoji').textContent = res.data.emoji;
    closeRenameModal();
    toast('✅ Notebook renamed!', 'success');
  }
}

document.getElementById('rename-modal')?.addEventListener('click', function(e) {
  if (e.target === this) closeRenameModal();
});

// ─── UTILITIES ───────────────────────────────────────────────────────────────

function downloadCSV(rows, filename) {
  const csv = rows.map(r => r.map(v => `"${String(v||'').replace(/"/g,'""')}"`).join(',')).join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
}

function toggleStudioHistory() {
  toast('Output history: saved outputs shown in saved items — coming soon!', 'info');
}
