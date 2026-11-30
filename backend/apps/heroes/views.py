"""Представления раздела «Герої не вмирають»."""

from django.db.models import Count
from django.shortcuts import get_object_or_404, render

from .models import Hero

# какой период открывается по умолчанию, если в адресе ничего не указано
DEFAULT_PERIOD = Hero.Period.INVASION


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


def resolve_period(value):
    """Приводит параметр из адреса к известному периоду."""
    valid = {choice for choice, _ in Hero.Period.choices}
    return value if value in valid else DEFAULT_PERIOD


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


def period_tabs(active):
    """Вкладки переключения периодов для шаблона."""
    counts = period_counts()
    return [
        {
            'value': value,
            'label': label,
            'count': counts.get(value, 0),
            'is_active': value == active,
        }
        for value, label in Hero.Period.choices
    ]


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


def hero_list(request):
    """Список героев выбранного периода с поиском и алфавитным указателем."""
    query = (request.GET.get('q') or '').strip()
    period = resolve_period((request.GET.get('period') or '').strip())

    heroes = list(published_heroes(period))

    if query:
        needle = query.casefold()
        heroes = [h for h in heroes if needle in (h.full_name or '').casefold()]

    groups = group_by_letter(heroes)
    tabs = period_tabs(period)
    period_total = next((tab['count'] for tab in tabs if tab['is_active']), 0)

    context = {
        'groups': groups,
        # буквы для алфавитной линейки: только те, что реально есть в выборке
        'letters': [group['letter'] for group in groups],
        'query': query,
        'found_count': len(heroes),
        'period': period,
        'period_tabs': tabs,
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
    }
    return render(request, 'heroes/hero_detail.html', context)
