"""Представления раздела «Герої не вмирають»."""

from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .constants import PERIOD_CARDS
from .models import Hero

# какой период открывается по умолчанию, если в адресе ничего не указано
DEFAULT_PERIOD = Hero.Period.INVASION

# маршруты списков по периодам
PERIOD_ROUTES = {
    Hero.Period.ATO: 'heroes:list-2014',
    Hero.Period.INVASION: 'heroes:list-2022',
}


def period_url(value):
    """Адрес списка героев выбранного периода."""
    try:
        return reverse(PERIOD_ROUTES[value])
    except KeyError as error:
        raise Http404('Невідомий період') from error


def published_heroes(period=None):
    """Опубликованные герои с подгруженными связями, в украинском порядке."""
    queryset = (
        Hero.objects
        .filter(is_published=True)
        .select_related('branch')
        .prefetch_related('photos')
    )
    if period:
        queryset = queryset.filter(period=period)
    return queryset


def period_counts():
    """Сколько опубликованных героев в каждом периоде."""
    # order_by() обязателен: иначе Meta.ordering попадает в GROUP BY
    rows = (
        Hero.objects
        .filter(is_published=True)
        .order_by()
        .values('period')
        .annotate(total=Count('id'))
    )
    return {row['period']: row['total'] for row in rows}


def period_cards():
    """Карточки выбора периода для портала раздела."""
    counts = period_counts()
    cards = []
    for value, label in Hero.Period.choices:
        meta = PERIOD_CARDS.get(value, {})
        cards.append({
            'value': value,
            'label': label,
            'years': meta.get('years', label),
            'subtitle': meta.get('subtitle', ''),
            'count': counts.get(value, 0),
            'url': period_url(value),
        })
    return cards


def group_by_letter(heroes):
    """Группирует отсортированный список героев по первой букве фамилии.

    Возвращает список словарей: [{'letter': 'А', 'heroes': [...]}, ...]
    """
    groups = []
    for hero in heroes:
        letter = hero.first_letter
        if not groups or groups[-1]['letter'] != letter:
            groups.append({'letter': letter, 'heroes': []})
        groups[-1]['heroes'].append(hero)
    return groups


def hero_portal(request):
    """Портал раздела: выбор периода войны перед списком героев."""
    # старая ссылка вида ?period=2022 ведёт сразу на список
    legacy = (request.GET.get('period') or '').strip()
    if legacy in PERIOD_ROUTES:
        return redirect(period_url(legacy))

    return render(request, 'heroes/hero_portal.html', {'periods': period_cards()})


def hero_list(request, period):
    """Список героев выбранного периода с поиском и алфавитным указателем."""
    if period not in PERIOD_ROUTES:
        raise Http404('Невідомий період')

    query = (request.GET.get('q') or '').strip()

    heroes = list(published_heroes(period))

    if query:
        needle = query.casefold()
        heroes = [h for h in heroes if needle in (h.full_name or '').casefold()]

    groups = group_by_letter(heroes)
    counts = period_counts()
    period_total = counts.get(period, 0)

    context = {
        'groups': groups,
        # буквы для алфавитной линейки: только те, что реально есть в выборке
        'letters': [group['letter'] for group in groups],
        'query': query,
        'found_count': len(heroes),
        'period': period,
        'period_label': dict(Hero.Period.choices)[period],
        'period_url': period_url(period),
        'period_total': period_total,
        'period_is_empty': period_total == 0,
    }
    return render(request, 'heroes/hero_list.html', context)


def hero_detail(request, slug):
    """Страница героя с галереей и переходом к соседним записям того же периода."""
    hero = get_object_or_404(published_heroes(), slug=slug)

    # Соседи считаются внутри периода: из 2022 нельзя уехать в 2014.
    slugs = list(
        Hero.objects
        .filter(is_published=True, period=hero.period)
        .order_by('sort_key', 'full_name')
        .values_list('slug', flat=True)
    )
    prev_hero = next_hero = None
    if len(slugs) > 1 and slug in slugs:
        index = slugs.index(slug)
        prev_hero = Hero.objects.filter(slug=slugs[index - 1]).first()
        next_hero = Hero.objects.filter(slug=slugs[(index + 1) % len(slugs)]).first()

    context = {
        'hero': hero,
        'paragraphs': hero.biography_paragraphs,
        'gallery': hero.gallery,
        'prev_hero': prev_hero,
        'next_hero': next_hero,
        'period': hero.period,
        'period_label': dict(Hero.Period.choices)[hero.period],
        'period_url': period_url(hero.period),
    }
    return render(request, 'heroes/hero_detail.html', context)
