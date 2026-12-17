"""Спільні домішки для адмінки сайту."""

from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.admin.utils import quote
from django.http import HttpResponseRedirect
from django.urls import reverse


class PreviewAdminMixin:
    """Кнопка «Зберегти й переглянути» на формі редагування.

    Кнопка надсилає форму звичайним POST із полем ``_preview``. Новий об'єкт
    завжди зберігається як чернетка (навіть якщо у формі стоїть прапорець
    «опубліковано»), а вже існуючий — у тому стані, який у формі. Після
    цього адміністратор потрапляє на публічну сторінку в режимі перегляду.
    """

    def render_change_form(self, request, context, *args, **kwargs):
        context['can_preview'] = True
        return super().render_change_form(request, context, *args, **kwargs)

    def get_preview_url(self, obj):
        """Публічна адреса об'єкта + параметри перегляду й повернення."""
        back = reverse(
            'admin:%s_%s_change' % (obj._meta.app_label, obj._meta.model_name),
            args=(quote(obj.pk),),
        )
        return '%s?%s' % (
            obj.get_absolute_url(),
            urlencode({'preview': '1', 'back': back}),
        )

    def save_model(self, request, obj, form, change):
        """Новий об'єкт, збережений для перегляду, не публікуємо."""
        if not change and '_preview' in request.POST and getattr(obj, 'is_published', False):
            obj.is_published = False
        return super().save_model(request, obj, form, change)

    def response_change(self, request, obj):
        if '_preview' in request.POST:
            return HttpResponseRedirect(self.get_preview_url(obj))
        return super().response_change(request, obj)

    def response_add(self, request, obj, post_url_continue=None):
        if '_preview' in request.POST:
            if hasattr(obj, 'is_published'):
                self.message_user(
                    request,
                    'Збережено як чернетку. Щоб опублікувати, увімкніть '
                    '«опубліковано» та збережіть ще раз.',
                    messages.INFO,
                )
            return HttpResponseRedirect(self.get_preview_url(obj))
        return super().response_add(request, obj, post_url_continue)
