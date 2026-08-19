"""Server-rendered views for the news app (registration, articles, review, newsletters)."""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.generic import CreateView, DetailView, ListView

from .forms import ArticleForm, NewsletterForm, RegisterForm
from .models import Article, Newsletter, Publisher


def register(request):
    """Sign up a new user with their chosen role and log them in immediately."""
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome, {user.username}!')
            return redirect('news:home')
    else:
        form = RegisterForm()
    return render(request, 'news/register.html', {'form': form})


class HomeView(LoginRequiredMixin, ListView):
    """Every approved article, newest first."""

    model = Article
    template_name = 'news/home.html'
    context_object_name = 'articles'
    paginate_by = 10

    def get_queryset(self):
        return Article.objects.filter(approved=True)


class MyFeedView(LoginRequiredMixin, ListView):
    """A reader's approved articles from publishers/journalists they subscribe to."""

    model = Article
    template_name = 'news/my_feed.html'
    context_object_name = 'articles'
    paginate_by = 10

    def get_queryset(self):
        user = self.request.user
        return Article.objects.filter(approved=True).filter(
            Q(author__in=user.subscriptions_journalists.all())
            | Q(publisher__in=user.subscriptions_publishers.all())
        ).distinct()


class ArticleDetailView(LoginRequiredMixin, UserPassesTestMixin, DetailView):
    """A single article, visible once approved or to its author/editors/staff."""

    model = Article
    template_name = 'news/article_detail.html'
    context_object_name = 'article'

    def test_func(self):
        article = self.get_object()
        user = self.request.user
        return article.approved or article.author_id == user.id or user.is_editor() or user.is_staff


class ArticleCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    """Lets a journalist submit a new article for editorial review."""

    model = Article
    form_class = ArticleForm
    template_name = 'news/article_form.html'
    success_url = '/'

    def test_func(self):
        return self.request.user.is_journalist()

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['author'] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.author = self.request.user
        messages.success(self.request, 'Article submitted for editorial review.')
        return super().form_valid(form)


@login_required
@permission_required('news.change_article', raise_exception=True)
def pending_review(request):
    """List unapproved articles for editors to review."""
    articles = Article.objects.filter(approved=False)
    return render(request, 'news/pending_review.html', {'articles': articles})


@login_required
@permission_required('news.change_article', raise_exception=True)
def approve_article(request, pk):
    """Mark an article approved, triggering the notification signal on save."""
    if not request.user.is_editor():
        messages.error(request, 'Only editors may approve articles.')
        return redirect('news:pending_review')
    article = get_object_or_404(Article, pk=pk)
    if request.method == 'POST':
        article.approved = True
        article.approved_by = request.user
        article.approved_at = timezone.now()
        article.save()  # fires the article_approved signal (email + /api/approved/ POST)
        messages.success(request, f'"{article.title}" approved and published.')
    return redirect('news:pending_review')


class NewsletterListView(LoginRequiredMixin, ListView):
    """All newsletters, newest first."""

    model = Newsletter
    template_name = 'news/newsletter_list.html'
    context_object_name = 'newsletters'


class NewsletterDetailView(LoginRequiredMixin, DetailView):
    """A single newsletter and the articles bundled into it."""

    model = Newsletter
    template_name = 'news/newsletter_detail.html'
    context_object_name = 'newsletter'


class NewsletterCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    """Lets a journalist or editor assemble a newsletter from existing articles."""

    model = Newsletter
    form_class = NewsletterForm
    template_name = 'news/newsletter_form.html'
    success_url = '/newsletters/'

    def test_func(self):
        return self.request.user.is_journalist() or self.request.user.is_editor()

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['author'] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)


@login_required
def manage_subscriptions(request):
    """Let a reader choose which publishers/journalists appear in their feed."""
    if not request.user.is_reader():
        messages.error(request, 'Only readers have subscriptions.')
        return redirect('news:home')

    publishers = Publisher.objects.all()
    journalists = type(request.user).objects.filter(role='journalist')

    if request.method == 'POST':
        request.user.subscriptions_publishers.set(request.POST.getlist('publishers'))
        request.user.subscriptions_journalists.set(request.POST.getlist('journalists'))
        messages.success(request, 'Subscriptions updated.')
        return redirect('news:subscriptions')

    return render(request, 'news/subscriptions.html', {
        'publishers': publishers,
        'journalists': journalists,
        'subscribed_publisher_ids': set(request.user.subscriptions_publishers.values_list('id', flat=True)),
        'subscribed_journalist_ids': set(request.user.subscriptions_journalists.values_list('id', flat=True)),
    })
