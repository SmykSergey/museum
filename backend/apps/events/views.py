"""Представления событий."""

from django.views.generic import DetailView, ListView

from apps.core.preview import is_preview_request
from apps.core.utils import neighbors

from .models import Event


class EventListView(ListView):
    """Все опубликованные события: сначала новые."""

    model = Event
    template_name = 'events/event_list.html'
    context_object_name = 'events'
    paginate_by = 6

    def get_queryset(self):
        return Event.objects.published().order_by('-starts_at', '-id')


class EventArchiveView(ListView):
    """Архив: прошедшие события и то, что убрали в архив вручную."""

    model = Event
    template_name = 'events/event_archive.html'
    context_object_name = 'events'
    paginate_by = 6

    def get_queryset(self):
        return Event.objects.archive()


class EventDetailView(DetailView):
    """Страница события."""

    model = Event
    template_name = 'events/event_detail.html'
    context_object_name = 'event'

    def get_queryset(self):
        queryset = Event.objects.select_related('location')
        if not is_preview_request(self.request):
            queryset = queryset.published()
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        event = self.object
        if event.is_archived or event.is_past:
            siblings = Event.objects.archive()
        else:
            siblings = Event.objects.upcoming()
        previous, following = neighbors(siblings, event)
        context['prev_event'] = previous
        context['next_event'] = following
        return context
