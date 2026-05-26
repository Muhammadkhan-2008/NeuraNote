import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class UserProfile(models.Model):
    user         = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    avatar_emoji = models.CharField(max_length=10, default='🧠')
    created_at   = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.user.username}'s profile"


class Notebook(models.Model):
    user            = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notebooks')
    name            = models.CharField(max_length=200, default='Untitled Notebook')
    emoji           = models.CharField(max_length=10, default='📓')
    description     = models.TextField(blank=True, default='')
    collection_name = models.CharField(max_length=100, unique=True)  # chromadb collection id
    created_at      = models.DateTimeField(default=timezone.now)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"{self.emoji} {self.name}"

    def save(self, *args, **kwargs):
        if not self.collection_name:
            self.collection_name = f"nb_{uuid.uuid4().hex[:12]}"
        super().save(*args, **kwargs)


class Source(models.Model):
    SOURCE_TYPES = [
        ('youtube',   '🎬 YouTube'),
        ('website',   '🌐 Website'),
        ('pdf',       '📄 PDF'),
        ('docx',      '📝 DOCX'),
        ('txt',       '📃 TXT'),
        ('audio',     '🎧 Audio'),
        ('image',     '🖼️ Image'),
        ('wikipedia', '📖 Wikipedia'),
        ('arxiv',     '📚 arXiv'),
        ('rss',       '📡 RSS'),
    ]
    notebook      = models.ForeignKey(Notebook, on_delete=models.CASCADE, related_name='sources')
    source_type   = models.CharField(max_length=20, choices=SOURCE_TYPES)
    title         = models.CharField(max_length=500)
    url_or_path   = models.TextField()
    chunk_count   = models.IntegerField(default=0)
    added_at      = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-added_at']

    def __str__(self):
        return f"{self.title[:60]} [{self.source_type}]"


class ChatMessage(models.Model):
    ROLES = [('user', 'User'), ('assistant', 'Assistant')]
    notebook     = models.ForeignKey(Notebook, on_delete=models.CASCADE, related_name='messages')
    role         = models.CharField(max_length=10, choices=ROLES)
    content      = models.TextField()
    sources_json = models.TextField(default='[]')  # JSON list of source titles
    created_at   = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['created_at']


class QuizResult(models.Model):
    notebook   = models.ForeignKey(Notebook, on_delete=models.CASCADE, related_name='quiz_results')
    topic      = models.CharField(max_length=200, blank=True)
    score      = models.IntegerField()
    total      = models.IntegerField()
    difficulty = models.CharField(max_length=20, default='medium')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']

    @property
    def percentage(self):
        return int(self.score / self.total * 100) if self.total else 0


class StudioOutput(models.Model):
    OUTPUT_TYPES = [
        ('flashcard', '🃏 Flashcards'),
        ('quiz',      '❓ Quiz'),
        ('mindmap',   '🗺️ Mind Map'),
        ('podcast',   '🎙️ Podcast'),
        ('summary',   '📝 Summary'),
        ('report',    '📊 Report'),
    ]
    notebook      = models.ForeignKey(Notebook, on_delete=models.CASCADE, related_name='outputs')
    output_type   = models.CharField(max_length=20, choices=OUTPUT_TYPES)
    title         = models.CharField(max_length=300)
    html_content  = models.TextField(blank=True, default='')  # AI-generated HTML (mindmap, flashcard)
    data_json     = models.TextField(default='{}')            # raw data JSON
    created_at    = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.output_type}: {self.title[:60]}"
