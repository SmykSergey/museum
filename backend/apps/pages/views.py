"""Представления страниц «Про музей», «Історія музею» и «Відвідувачам»."""

from django.shortcuts import render

from apps.exhibits.models import Exhibit
from apps.locations.models import Location

from .models import AboutPage, AnticorruptionDocument, AnticorruptionPage, HistoryPage

# Телефоны площадок для страницы «Відвідувачам». В модели Location отдельных
# полей для контактов пока нет, поэтому храним их здесь до появления такой модели.
VISITOR_PHONES = {
    'odeskyi-istoryko-kraieznavchyi-muzei': [
        ('+38 (048) 726-26-08', 'Масовий відділ (замовлення екскурсій)'),
        ('+38 (048) 725-52-02', 'Каса музею'),
        ('+38 (048) 722-84-90', 'Приймальня музею'),
    ],
    'muzei-stepova-ukraina': [
        ('+38 (048) 722-48-67', 'Каса'),
    ],
    'memorial-heroichnoi-oborony-odesy-411-yi-berehovoi-batarei': [
        ('+38 (048) 746-72-29', 'Каса'),
    ],
}
VISITOR_EMAIL = 'orhmuseum@gmail.com'


def _schedule_rows(lines):
    """Строки графика «Пн–Пт: 10:00 – 18:00» → пары label/value для шаблона."""
    rows = []
    for line in lines:
        label, separator, value = line.partition(':')
        if separator:
            rows.append({'label': label.strip(), 'value': value.strip()})
        else:
            rows.append({'label': line.strip(), 'value': ''})
    return rows


def about(request):
    """Страница «Про музей»: карточки-разделы, экспозиция и контакты."""
    page = AboutPage.load()
    exhibits = Exhibit.objects.filter(is_published=True)

    context = {
        'page': page,
        'exhibits': exhibits,
        'location': page.main_location,
    }
    return render(request, 'pages/about.html', context)


def history(request):
    """Страница «Історія музею»."""
    page = HistoryPage.load()
    return render(request, 'pages/history.html', {'page': page})


def visitors(request):
    """Страница «Відвідувачам»: графік, ціни, маршрут, правила та контакти."""
    locations = list(
        Location.objects.filter(is_published=True).order_by('order', 'name')
    )
    main_location = locations[0] if locations else None
    page = AboutPage.load()

    schedule_cards = []
    contact_cards = []
    for location in locations:
        schedule_cards.append({
            'location': location,
            'hours': _schedule_rows(location.schedule_lines),
        })
        contact_cards.append({
            'location': location,
            'phones': VISITOR_PHONES.get(location.slug, []),
            'email': VISITOR_EMAIL if location == main_location else '',
        })

    context = {
        'locations': locations,
        'main_location': main_location,
        'main_schedule': main_location.schedule_lines if main_location else [],
        'schedule_cards': schedule_cards,
        'contact_cards': contact_cards,
        'map_embed_url': page.map_embed_url,
    }
    return render(request, 'pages/visitors.html', context)


def anticorruption(request):
    """Страница «Запобігання корупції»: документи, канали звернення, уповноважена особа."""
    page = AnticorruptionPage.load()

    documents = AnticorruptionDocument.objects.filter(is_published=True)

    year = (request.GET.get('year') or '').strip()
    if year.isdigit():
        documents = documents.filter(date__year=int(year))

    published = AnticorruptionDocument.objects.filter(is_published=True)
    years = (
        published
        .values_list('date__year', flat=True)
        .order_by('-date__year')
        .distinct()
    )

    context = {
        'page': page,
        'documents': documents,
        'years': list(years),
        'active_year': year,
        'total': published.count(),
    }
    return render(request, 'pages/anticorruption.html', context)