"""Представления раздела «Герои не умирают»."""

from collections import Counter
from urllib.parse import urlencode

from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.core.preview import is_preview_request

from .constants import BRANCH_ORDER, PERIOD_CARDS, UKRAINIAN_ALPHABET
from .models import Branch, Hero

# какой период открывается по умолчанию, если в адресе ничего не указано
DEFAULT_PERIOD = Hero.Period.INVASION

# страница периода: выбор алфавита, рода войск или района на карте
PERIOD_ROUTES = {
    Hero.Period.ATO: 'heroes:period-2014',
    Hero.Period.INVASION: 'heroes:period-2022',
}

# отдельная страница с отсортированным списком героев периода
PERIOD_LIST_ROUTES = {
    Hero.Period.ATO: 'heroes:list-2014',
    Hero.Period.INVASION: 'heroes:list-2022',
}


def period_url(value):
    """Адрес страницы выбора фильтров для выбранного периода."""
    try:
        return reverse(PERIOD_ROUTES[value])
    except KeyError as error:
        raise Http404('Невідомий період') from error


def period_list_url(value):
    """Адрес отсортированного списка героев выбранного периода."""
    try:
        return reverse(PERIOD_LIST_ROUTES[value])
    except KeyError as error:
        raise Http404('Невідомий період') from error


def published_heroes(period=None, include_unpublished=False):
    """Опубликованные герои с подгруженными связями, в украинском порядке.

    ``include_unpublished`` используется только для попереднього перегляду
    администратором.
    """
    queryset = Hero.objects.select_related('branch').prefetch_related('photos')
    if not include_unpublished:
        queryset = queryset.filter(is_published=True)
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


def branch_sort_key(branch):
    """Порядок родів військ: спочатку Branch.order, потім як у старому кіоску."""
    try:
        rank = BRANCH_ORDER.index(branch.name)
    except ValueError:
        rank = len(BRANCH_ORDER)
    return (branch.order, rank, branch.name)


def branch_filters(period_heroes):
    """Все роди військ з кількістю героїв у цьому періоді.

    Показываем и те, где в периоде пока нет героев, чтобы выбор был
    доступен и на пустом периоде (например, 2014).
    """
    totals = Counter(hero.branch_id for hero in period_heroes if hero.branch_id)
    branches = list(Branch.objects.all())
    branches.sort(key=branch_sort_key)
    return [
        {
            'id': branch.pk,
            'name': branch.name,
            'total': totals.get(branch.pk, 0),
        }
        for branch in branches
    ]


def alphabet_filters(period_heroes):
    """Полная украинская абетка со счётчиками героев периода."""
    totals = Counter(hero.first_letter for hero in period_heroes)
    return [
        {'letter': letter, 'count': totals.get(letter, 0)}
        for letter in UKRAINIAN_ALPHABET
    ]


def normalize_raion(value):
    """«Одеський район» → «Одеський» (карта присылает район с суффиксом)."""
    words = (value or '').split()
    if words and words[-1].casefold() in {'район', 'р-н', 'р-н.'}:
        words = words[:-1]
    return ' '.join(words)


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
    # старая ссылка вида ?period=2022 ведёт на страницу периода
    legacy = (request.GET.get('period') or '').strip()
    if legacy in PERIOD_ROUTES:
        return redirect(period_url(legacy))

    return render(request, 'heroes/hero_portal.html', {'periods': period_cards()})


def hero_period(request, period):
    """Страница периода: алфавит, рода войск и карта — без списка героев."""
    if period not in PERIOD_ROUTES:
        raise Http404('Невідомий період')

    period_heroes = list(published_heroes(period))
    context = {
        'period': period,
        'period_label': dict(Hero.Period.choices)[period],
        'period_total': len(period_heroes),
        'period_is_empty': not period_heroes,
        'list_url': period_list_url(period),
        'alphabet': alphabet_filters(period_heroes),
        'branch_filters': branch_filters(period_heroes),
    }
    return render(request, 'heroes/hero_period.html', context)


def hero_list(request, period):
    """Отсортированный список героев периода с фильтрами и поиском."""
    if period not in PERIOD_ROUTES:
        raise Http404('Невідомий період')

    query = (request.GET.get('q') or '').strip()

    branch_value = (request.GET.get('branch') or '').strip()
    selected_branch = None
    if branch_value.isdigit():
        selected_branch = Branch.objects.filter(pk=int(branch_value)).first()

    selected_letter = (request.GET.get('letter') or '').strip()[:1].upper()
    selected_raion = normalize_raion(request.GET.get('raion'))

    period_heroes = list(published_heroes(period))
    heroes = period_heroes

    if query:
        needle = query.casefold()
        heroes = [h for h in heroes if needle in (h.full_name or '').casefold()]

    if selected_branch:
        heroes = [h for h in heroes if h.branch_id == selected_branch.pk]

    if selected_letter:
        heroes = [h for h in heroes if h.first_letter == selected_letter]

    if selected_raion:
        heroes = [
            h for h in heroes
            if (h.birth_raion or '').casefold() == selected_raion.casefold()
        ]

    groups = group_by_letter(heroes)
    period_total = len(period_heroes)
    list_url = period_list_url(period)

    active_params = {}
    if selected_branch:
        active_params['branch'] = selected_branch.pk
    if selected_letter:
        active_params['letter'] = selected_letter
    if selected_raion:
        active_params['raion'] = selected_raion
    search_reset_url = list_url + (
        '?' + urlencode(active_params) if active_params else ''
    )

    context = {
        'groups': groups,
        # буквы для алфавитной линейки: только те, что реально есть в выборке
        'letters': [group['letter'] for group in groups],
        'query': query,
        'found_count': len(heroes),
        'period': period,
        'period_label': dict(Hero.Period.choices)[period],
        'period_url': period_url(period),
        'list_url': list_url,
        'period_total': period_total,
        'period_is_empty': period_total == 0,
        'selected_branch': selected_branch,
        'selected_letter': selected_letter,
        'selected_raion': selected_raion,
        'search_reset_url': search_reset_url,
    }
    return render(request, 'heroes/hero_list.html', context)


def hero_detail(request, slug):
    """Страница героя с галереей и переходом к соседним записям того же периода."""
    hero = get_object_or_404(
        published_heroes(include_unpublished=is_preview_request(request)),
        slug=slug,
    )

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
        'back_url': period_list_url(hero.period),
    }
    return render(request, 'heroes/hero_detail.html', context)
