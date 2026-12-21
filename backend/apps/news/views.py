"""Представления новостей."""

from django.views.generic import DetailView, ListView

from apps.core.preview import is_preview_request
from apps.core.utils import neighbors

from .models import NewsItem


class NewsListView(ListView):
    """Список новостей: свежие первыми, с постраничной навигацией."""

    model = NewsItem
    template_name = 'news/news_list.html'
    context_object_name = 'news_list'
    paginate_by = 6

    def get_queryset(self):
        return NewsItem.objects.recent().prefetch_related('photos')


class NewsDetailView(DetailView):
    """Страница новости."""

    model = NewsItem
    template_name = 'news/news_detail.html'
    context_object_name = 'item'

    def get_queryset(self):
        # черновики по прямой ссылке не показываем, но администратор
        # может открыть их в режиме попереднього перегляду (?preview=1)
        queryset = NewsItem.objects.prefetch_related('photos')
        if not is_preview_request(self.request):
            queryset = queryset.published()
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        previous, following = neighbors(NewsItem.objects.recent(), self.object)
        context['prev_item'] = previous
        context['next_item'] = following
        return context
