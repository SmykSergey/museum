"""Представления экспонатов."""

from django.views.generic import DetailView

from apps.core.preview import is_preview_request

from .models import Exhibit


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
