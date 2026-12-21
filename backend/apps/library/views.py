"""Представления библиотеки."""

from django.db.models import Q
from django.views.generic import DetailView, ListView

from apps.core.utils import neighbors

from .models import LibraryArticle, LibraryIssue


class LibraryListView(ListView):
    """Список выпусков «Вісника» с поиском по названию и номеру."""

    model = LibraryIssue
    template_name = 'library/library_list.html'
    context_object_name = 'issues'
    paginate_by = 24

    def get_queryset(self):
        queryset = LibraryIssue.objects.filter(is_published=True)

        query = (self.request.GET.get('q') or '').strip()
        if query:
            # поиск и по названию, и по номеру выпуска
            condition = Q(title__icontains=query)
            if query.isdigit():
                condition |= Q(number=int(query))
            queryset = queryset.filter(condition)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['query'] = (self.request.GET.get('q') or '').strip()
        context['total'] = LibraryIssue.objects.filter(is_published=True).count()
        return context


class LibraryIssueDetailView(DetailView):
    """Страница выпуска «Вісника» со списком статей и поиском по ним."""

    model = LibraryIssue
    template_name = 'library/issue_detail.html'
    context_object_name = 'issue'
    slug_field = 'number'
    slug_url_kwarg = 'number'

    def get_queryset(self):
        return (
            LibraryIssue.objects
            .prefetch_related('articles')
            .filter(is_published=True)
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        all_articles = list(self.object.articles.all())
        for index, article in enumerate(all_articles, start=1):
            article.position = index

        query = (self.request.GET.get('q') or '').strip()
        articles = all_articles
        if query:
            needle = query.casefold()
            articles = [
                article for article in articles
                if needle in (article.title or '').casefold()
                or needle in (article.author or '').casefold()
            ]

        published = LibraryIssue.objects.filter(is_published=True)
        context.update({
            'articles': articles,
            'query': query,
            'total_articles': len(all_articles),
            'prev_issue': (
                published.filter(number__lt=self.object.number)
                .order_by('-number').first()
            ),
            'next_issue': (
                published.filter(number__gt=self.object.number)
                .order_by('number').first()
            ),
        })
        return context


class LibraryArticleDetailView(DetailView):
    """Страница статьи «Вісника» с полным текстом и ссылкой на PDF."""

    model = LibraryArticle
    template_name = 'library/article_detail.html'
    context_object_name = 'article'

    def get_queryset(self):
        return (
            LibraryArticle.objects
            .select_related('issue')
            .filter(issue__is_published=True, issue__number=self.kwargs['number'])
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        siblings = list(self.object.issue.articles.all())
        previous, following = neighbors(siblings, self.object)
        context['prev_article'] = previous
        context['next_article'] = following
        context['total_articles'] = len(siblings)
        return context
