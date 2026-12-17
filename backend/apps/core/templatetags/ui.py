"""Мелкие шаблонные фильтры для интерфейса."""

import os

from django import template
from django.contrib.staticfiles import finders
from django.templatetags.static import static

register = template.Library()


@register.simple_tag
def static_v(path):
    """Адрес статического файла с версией по времени изменения.

    В dev-режиме браузер может держать старый CSS/JS в кэше. Параметр
    ``?v=<mtime>`` меняет адрес после правки файла, и страница сразу
    подхватывает новую версию без жёсткого обновления.
    """
    url = static(path)
    file_path = finders.find(path)
    if file_path:
        try:
            url += '?v=%s' % int(os.path.getmtime(file_path))
        except OSError:
            pass
    return url


@register.filter
def plural_uk(number, forms):
    """Украинские формы множественного числа.

    Использование: {{ count|plural_uk:"документ,документи,документів" }}
    Для 1 → «документ», для 2–4 → «документи», иначе — «документів».
    """
    try:
        value = abs(int(number))
    except (TypeError, ValueError):
        return forms.split(',')[-1].strip()

    one, few, many = [form.strip() for form in forms.split(',')]
    if value % 10 == 1 and value % 100 != 11:
        return one
    if 2 <= value % 10 <= 4 and not 12 <= value % 100 <= 14:
        return few
    return many
