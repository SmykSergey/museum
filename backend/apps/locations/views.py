"""Представления локаций."""

from django.views.generic import DetailView, ListView

from apps.core.preview import is_preview_request
from apps.core.utils import neighbors
from apps.events.models import Event

from .contacts import LOCATION_PHONES, MAIN_LOCATION_EMAIL
from .models import Location


class LocationListView(ListView):
    """Все площадки музея."""

    model = Location
    template_name = 'locations/location_list.html'
    context_object_name = 'locations'
    paginate_by = 12

    def get_queryset(self):
        return Location.objects.filter(is_published=True).order_by('order', 'name')


class LocationDetailView(DetailView):
    """Страница локации: адрес, график, цены, описание и события площадки."""

    model = Location
    template_name = 'locations/location_detail.html'
    context_object_name = 'location'

    def get_queryset(self):
        queryset = Location.objects.all()
        if not is_preview_request(self.request):
            queryset = queryset.filter(is_published=True)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['upcoming_events'] = Event.objects.upcoming().filter(location=self.object)[:4]

        locations = list(
            Location.objects.filter(is_published=True).order_by('order', 'name')
        )
        previous, following = neighbors(locations, self.object)
        context['prev_location'] = previous
        context['next_location'] = following
        context['phones'] = LOCATION_PHONES.get(self.object.slug, [])
        main_location = locations[0] if locations else None
        context['email'] = (
            MAIN_LOCATION_EMAIL if self.object == main_location else ''
        )
        return context
