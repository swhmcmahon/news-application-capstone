"""Server-rendered views for the news app: registration, articles,
review, and newsletters.
"""

from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import (
    CreateView, DeleteView, DetailView, ListView, UpdateView,
)

from .forms import ArticleForm, NewsletterForm, RegisterForm
from .models import Article, CustomUser, Newsletter, Publisher


def has_editor_access(user):
    """True for an editor, whether by role or by group membership.

    The task asks for the review queue to be reachable by "users with an
    Editor role or assigned to the Editor group", so either is enough -
    and an account stays usable even if its group somehow doesn't match
    its role. Superusers are included since Django already grants them
    every permission.

    Deliberately *not* a ``news.change_article`` permission check:
    journalists hold that permission too (they can edit their own
    articles), and they must not see other people's drafts in the queue.
    """
    return (
        user.is_editor()
        or user.groups.filter(name='Editor').exists()
        or user.is_superuser
    )


def editor_required(view_func):
    """Restrict a view to editors, raising 403 for everyone else."""

    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if not has_editor_access(request.user):
            raise PermissionDenied(
                'Only editors can review and approve articles.'
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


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
        return (
            article.approved or article.author_id == user.id
            or user.is_editor() or user.is_staff
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['can_manage'] = can_manage_article(self.request.user, self.object)
        return context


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


def can_manage_article(user, article):
    """An editor may manage any article; a journalist only their own."""
    return user.is_editor() or (user.is_journalist() and article.author_id == user.id)


class ArticleUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    """Lets the article's author (journalist) or an editor edit it."""

    model = Article
    form_class = ArticleForm
    template_name = 'news/article_form.html'

    def test_func(self):
        return can_manage_article(self.request.user, self.get_object())

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['author'] = self.object.author
        return kwargs

    def get_success_url(self):
        return reverse('news:article_detail', args=[self.object.pk])

    def form_valid(self, form):
        messages.success(self.request, 'Article updated.')
        return super().form_valid(form)


class ArticleDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    """Lets the article's author (journalist) or an editor delete it."""

    model = Article
    template_name = 'news/article_confirm_delete.html'
    success_url = reverse_lazy('news:home')

    def test_func(self):
        return can_manage_article(self.request.user, self.get_object())

    def form_valid(self, form):
        messages.success(self.request, 'Article deleted.')
        return super().form_valid(form)


@editor_required
def pending_review(request):
    """List unapproved articles for editors to review."""
    articles = Article.objects.filter(approved=False)
    return render(request, 'news/pending_review.html', {'articles': articles})


@editor_required
def approve_article(request, pk):
    """Mark an article approved, triggering the notification signal on save."""
    article = get_object_or_404(Article, pk=pk)
    if request.method == 'POST':
        article.approved = True
        article.approved_by = request.user
        article.approved_at = timezone.now()
        article.save()  # fires article_approved (email + /api/approved/ POST)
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

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['can_manage'] = can_manage_newsletter(self.request.user, self.object)
        return context


class NewsletterCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    """Lets a journalist assemble a newsletter from existing articles.

    Editors may review/edit/delete newsletters but, per the task's group
    permissions (Editor has no add_newsletter permission), may not create
    one - only journalists can.
    """

    model = Newsletter
    form_class = NewsletterForm
    template_name = 'news/newsletter_form.html'
    success_url = '/newsletters/'

    def test_func(self):
        return self.request.user.is_journalist()

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['author'] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)


def can_manage_newsletter(user, newsletter):
    """An editor may manage any newsletter; a journalist only their own."""
    return user.is_editor() or (
        user.is_journalist() and newsletter.author_id == user.id
    )


class NewsletterUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    """Lets the newsletter's author (journalist) or an editor edit it."""

    model = Newsletter
    form_class = NewsletterForm
    template_name = 'news/newsletter_form.html'

    def test_func(self):
        return can_manage_newsletter(self.request.user, self.get_object())

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['author'] = self.object.author
        return kwargs

    def get_success_url(self):
        return reverse('news:newsletter_detail', args=[self.object.pk])

    def form_valid(self, form):
        messages.success(self.request, 'Newsletter updated.')
        return super().form_valid(form)


class NewsletterDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    """Lets the newsletter's author (journalist) or an editor delete it."""

    model = Newsletter
    template_name = 'news/newsletter_confirm_delete.html'
    success_url = reverse_lazy('news:newsletter_list')

    def test_func(self):
        return can_manage_newsletter(self.request.user, self.get_object())

    def form_valid(self, form):
        messages.success(self.request, 'Newsletter deleted.')
        return super().form_valid(form)


@login_required
def manage_subscriptions(request):
    """Let a reader choose which publishers/journalists appear in their feed."""
    if not request.user.is_reader():
        messages.error(request, 'Only readers have subscriptions.')
        return redirect('news:home')

    publishers = Publisher.objects.all()
    journalists = CustomUser.objects.filter(role=CustomUser.Role.JOURNALIST)

    if request.method == 'POST':
        request.user.subscriptions_publishers.set(request.POST.getlist('publishers'))
        request.user.subscriptions_journalists.set(request.POST.getlist('journalists'))
        messages.success(request, 'Subscriptions updated.')
        return redirect('news:subscriptions')

    subscribed_publisher_ids = set(
        request.user.subscriptions_publishers.values_list('id', flat=True)
    )
    subscribed_journalist_ids = set(
        request.user.subscriptions_journalists.values_list('id', flat=True)
    )
    return render(request, 'news/subscriptions.html', {
        'publishers': publishers,
        'journalists': journalists,
        'subscribed_publisher_ids': subscribed_publisher_ids,
        'subscribed_journalist_ids': subscribed_journalist_ids,
    })
