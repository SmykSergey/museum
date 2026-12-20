"""Представления экспонатов."""

from django.db.models import Q
from django.views.generic import DetailView, ListView

from apps.core.preview import is_preview_request

from .models import Exhibit


class ExhibitListView(ListView):
    """Страница «Експозиція»: список экспонатов с поиском и категориями."""

    model = Exhibit
    template_name = 'exhibits/exhibit_list.html'
    context_object_name = 'exhibits'
    paginate_by = 9

    def get_queryset(self):
        queryset = Exhibit.objects.filter(is_published=True)

        query = (self.request.GET.get('q') or '').strip()
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query)
                | Q(summary__icontains=query)
                | Q(category__icontains=query)
            )

        category = (self.request.GET.get('category') or '').strip()
        if category:
            queryset = queryset.filter(category=category)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        published = Exhibit.objects.filter(is_published=True)
        categories = (
            published.exclude(category='')
            .values_list('category', flat=True)
            .order_by('category')
            .distinct()
        )

        context['categories'] = list(categories)
        context['active_category'] = (self.request.GET.get('category') or '').strip()
        context['query'] = (self.request.GET.get('q') or '').strip()
        context['total'] = context['paginator'].count if context.get('paginator') else published.count()
        return context


class ExhibitDetailView(DetailView):
    """Страница экспоната."""

    model = Exhibit
    template_name = 'exhibits/exhibit_detail.html'
    context_object_name = 'exhibit'

    def get_queryset(self):
        queryset = Exhibit.objects.all()
        if not is_preview_request(self.request):
            queryset = queryset.filter(is_published=True)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['other_exhibits'] = (
            Exhibit.objects.filter(is_published=True).exclude(pk=self.object.pk)[:3]
        )
        return context
