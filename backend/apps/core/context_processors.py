"""Контекст для шаблонів, спільний для всього сайту."""

from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from .preview import is_preview_request


def preview(request):
    """Прапорець режиму попереднього перегляду для шаблону base.html.

    ``back`` — куди повернутися зі сторінки перегляду; приймаємо лише
    безпечне внутрішнє посилання, інакше ведемо на головну адмінки.
    """
    if not is_preview_request(request):
        return {'is_preview': False}

    back = request.GET.get('back') or ''
    if not back or not url_has_allowed_host_and_scheme(
        back,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        back = reverse('admin:index')

    return {'is_preview': True, 'preview_back_url': back}
