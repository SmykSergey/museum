"""Попередній перегляд чернеток для персоналу.

Публічні сторінки показують лише опублікований вміст. Адміністратор може
відкрити ту саму адресу з параметром ``?preview=1`` — тоді фільтр
``is_published`` не застосовується. Анонімні відвідувачі такого режиму не
отримують.
"""

PREVIEW_PARAM = 'preview'


def is_preview_request(request):
    """Чи має право цей запит показати чернетку (лише персонал)."""
    return (
        request.GET.get(PREVIEW_PARAM) == '1'
        and request.user.is_authenticated
        and request.user.is_staff
    )
