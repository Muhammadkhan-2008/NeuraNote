import uuid
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.utils import timezone
from .models import Notebook, UserProfile


def landing_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'landing.html')


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            next_url = request.GET.get('next', '/dashboard/')
            return redirect(next_url)
        else:
            messages.error(request, 'Invalid username or password.')
    return render(request, 'auth/login.html')


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email    = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm  = request.POST.get('confirm_password', '')
        if not username or not password:
            messages.error(request, 'Username and password are required.')
        elif password != confirm:
            messages.error(request, 'Passwords do not match.')
        elif User.objects.filter(username__iexact=username).exists():
            messages.error(request, 'Username already taken.')
        elif len(password) < 6:
            messages.error(request, 'Password must be at least 6 characters.')
        else:
            from django.db import IntegrityError
            try:
                user = User.objects.create_user(username=username, email=email, password=password)
                UserProfile.objects.create(user=user)
                login(request, user)
                return redirect('dashboard')
            except IntegrityError:
                messages.error(request, 'Username already taken or database conflict occurred.')
    return render(request, 'auth/register.html')


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def dashboard_view(request):
    notebooks = Notebook.objects.filter(user=request.user)
    # Stats for dashboard
    from .models import Source, QuizResult
    total_sources = Source.objects.filter(notebook__user=request.user).count()
    quiz_results  = QuizResult.objects.filter(notebook__user=request.user)
    avg_score     = 0
    if quiz_results.exists():
        avg_score = int(sum(r.percentage for r in quiz_results) / quiz_results.count())
    return render(request, 'dashboard.html', {
        'notebooks':      notebooks,
        'total_sources':  total_sources,
        'total_quizzes':  quiz_results.count(),
        'avg_score':      avg_score,
    })


@login_required
def create_notebook_view(request):
    if request.method == 'POST':
        name  = request.POST.get('name', 'Untitled Notebook').strip() or 'Untitled Notebook'
        emoji = request.POST.get('emoji', '📓').strip() or '📓'
        collection_name = f"nb_{uuid.uuid4().hex[:12]}"
        nb = Notebook.objects.create(
            user=request.user,
            name=name,
            emoji=emoji,
            collection_name=collection_name,
        )
        return redirect('notebook', pk=nb.pk)
    return redirect('dashboard')


@login_required
def delete_notebook_view(request, pk):
    nb = get_object_or_404(Notebook, pk=pk, user=request.user)
    if request.method == 'POST':
        # Delete chromadb collection too
        try:
            import sys, os
            sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
            import chromadb
            from config import CHROMA_PATH
            client = chromadb.PersistentClient(path=CHROMA_PATH)
            try:
                client.delete_collection(nb.collection_name)
            except Exception:
                pass
        except Exception:
            pass
        nb.delete()
        messages.success(request, f'Notebook "{nb.name}" deleted.')
    return redirect('dashboard')


@login_required
def notebook_view(request, pk):
    nb = get_object_or_404(Notebook, pk=pk, user=request.user)
    sources  = nb.sources.all()
    messages_qs = nb.messages.all()
    outputs  = nb.outputs.all()
    return render(request, 'notebook.html', {
        'notebook': nb,
        'sources':  sources,
        'chat_messages': messages_qs,
        'outputs':  outputs,
    })
